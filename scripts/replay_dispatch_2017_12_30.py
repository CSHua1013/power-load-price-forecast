"""Replay the final dispatch segment and reconcile the 2017-12-30 settlement."""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from backtest_daily_dispatch_2017 import CENT, DIFFERENCE, hourly_settlement_margins, schedule_day
from backtest_daily_dispatch_2017 import OUTPUT as DAILY_REPORT
from backtest_single_day_dispatch import (
    ACTUAL_PRICE, FORECASTS, REPORTS, incomplete_day_reason, load_validation_prices,
)
from check_simulated_dispatch import INITIAL_OUTPUT_MW, PERIOD_HOURS, VARIABLE_COST_EUR_PER_MWH


TARGET = date(2017, 12, 30)
OUTPUT = REPORTS / "dispatch_replay_2017-12-30.csv"


def replay() -> tuple[pd.DataFrame, date, dict[str, float]]:
    daily = pd.read_csv(DAILY_REPORT, dtype=str).set_index("local_date", verify_integrity=True)
    through_target = daily.sort_index().loc[:TARGET.isoformat()]
    reset_date = date.fromisoformat(through_target.index[through_target["reset_to_80_mw"].eq("True")][-1])
    previous_day = daily.loc[(TARGET - timedelta(days=1)).isoformat()]
    prior_outputs = {method: float(previous_day[f"{method}_last_hour_output_mw"]) for method in FORECASTS}

    prices = load_validation_prices()
    local_dates = prices["target_time"].dt.date
    segment = prices.loc[local_dates.between(reset_date, TARGET)]
    days = {key: day for key, day in segment.groupby(segment["target_time"].dt.date)}
    initial_outputs = dict.fromkeys(FORECASTS, INITIAL_OUTPUT_MW)
    for current in pd.date_range(reset_date, TARGET).date:
        day = days[current]
        record = daily.loc[current.isoformat()]
        if record["status"] != "included" or incomplete_day_reason(day):
            raise ValueError(f"Incomplete replay day: {current}")
        plans = schedule_day(day, initial_outputs)
        margins = {}
        for method, outputs in plans.items():
            margins[method] = hourly_settlement_margins(outputs, day[ACTUAL_PRICE])
            if (initial_outputs[method] != float(record[f"{method}_initial_output_mw"])
                    or outputs[-1] != float(record[f"{method}_last_hour_output_mw"])
                    or sum(margins[method]) != Decimal(record[f"{method}_simulated_settlement_margin_eur"])):
                raise ValueError(f"Replay differs from saved dispatch: {current}, {method}")
        if current == TARGET:
            if initial_outputs != prior_outputs:
                raise ValueError("Target day did not inherit the recorded previous-day outputs")
            detail = day[["target_time", *FORECASTS.values(), ACTUAL_PRICE]].copy()
            for method, outputs in plans.items():
                detail[f"{method}_energy_mwh"] = [Decimal(str(output)) * PERIOD_HOURS for output in outputs]
            detail[DIFFERENCE] = [a - b for a, b in zip(margins["linear"], margins["weekly"], strict=True)]
            detail.insert(1, "local_hour", detail["target_time"].dt.strftime("%H:%M"))
            total = sum(detail[DIFFERENCE]).quantize(CENT, rounding=ROUND_HALF_UP)
            if total != Decimal(record["difference_rounded_to_cent_eur"]):
                raise ValueError("Hourly settlement did not reconcile with the saved daily difference")
            return detail, reset_date, prior_outputs
        initial_outputs = {method: outputs[-1] for method, outputs in plans.items()}
    raise ValueError("Target day not replayed")


def main() -> None:
    detail, reset_date, initial_outputs = replay()
    detail.to_csv(OUTPUT, index=False)
    worst = detail.loc[detail[DIFFERENCE].lt(0)].sort_values(DIFFERENCE, kind="stable").head(3).copy()
    # A negative difference below cost implies more energy, and above cost implies less.
    worst["reason"] = (worst[ACTUAL_PRICE].lt(VARIABLE_COST_EUR_PER_MWH)
                       .map({True: "more energy below cost", False: "less energy above cost"}))
    print(f"Replay start: {reset_date}; initial outputs for {TARGET}: {initial_outputs}")
    print(f"Total difference: {sum(detail[DIFFERENCE]):+,.2f} EUR")
    print(worst.to_string(index=False))
    print(f"Combined difference of the three worst hours: {sum(worst[DIFFERENCE]):+,.2f} EUR")
    print(OUTPUT)


if __name__ == "__main__":
    main()
