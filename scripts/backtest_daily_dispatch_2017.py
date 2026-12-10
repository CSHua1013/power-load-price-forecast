"""Run a teaching simulation with daily forecasts and continuous dispatch across included dates."""

from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from backtest_single_day_dispatch import (
    ACTUAL_PRICE, FORECASTS, REPORTS, incomplete_day_reason, load_validation_prices,
)
from check_simulated_dispatch import INITIAL_OUTPUT_MW, PERIOD_HOURS, VARIABLE_COST_EUR_PER_MWH, check_plan
from optimize_simulated_dispatch import optimize_dispatch


OUTPUT = REPORTS / "daily_dispatch_backtest_2017.csv"
CENT = Decimal("0.01")
DIFFERENCE = "simulated_settlement_difference_eur"


def hourly_settlement_margins(outputs: tuple[float, ...], actual_prices: pd.Series) -> list[Decimal]:
    return [
        Decimal(str(output)) * PERIOD_HOURS * (Decimal(str(price)) - VARIABLE_COST_EUR_PER_MWH)
        for output, price in zip(outputs, actual_prices, strict=True)
    ]


def schedule_day(day: pd.DataFrame, initial_outputs: dict[str, float]) -> dict[str, tuple[float, ...]]:
    plans = {
        method: optimize_dispatch(tuple(day[column]), initial_output_mw=initial_outputs[method])
        for method, column in FORECASTS.items()
    }
    for method, outputs in plans.items():
        if not check_plan(method, outputs, initial_output_mw=initial_outputs[method], verbose=False):
            raise RuntimeError(f"模拟出力计划未通过校验：{day['target_time'].iloc[0].date()} {method}")
    return plans


def backtest_dates(prices: pd.DataFrame, year: int) -> pd.DataFrame:
    days = dict(tuple(prices.groupby(prices["target_time"].dt.date)))
    initial_outputs = dict.fromkeys(FORECASTS, INITIAL_OUTPUT_MW)
    reset = True
    records = []

    for date in pd.date_range(f"{year}-01-01", f"{year}-12-31").date:
        day = days.get(date, prices.iloc[:0])
        reason = incomplete_day_reason(day)
        if reason:
            records.append({"local_date": date, "status": "skipped", "skip_reason": reason})
            initial_outputs = dict.fromkeys(FORECASTS, INITIAL_OUTPUT_MW)
            reset = True
            continue

        plans = schedule_day(day, initial_outputs)

        record = {"local_date": date, "status": "included", "reset_to_80_mw": reset}
        # The checker uses each plan's previous final output for the first-hour ramp check.
        margins = {}
        for method, outputs in plans.items():
            margins[method] = sum(hourly_settlement_margins(outputs, day[ACTUAL_PRICE]))
            record.update({
                f"{method}_initial_output_mw": initial_outputs[method],
                f"{method}_first_hour_output_mw": outputs[0],
                f"{method}_last_hour_output_mw": outputs[-1],
                f"{method}_energy_mwh": sum(outputs) * PERIOD_HOURS,
                f"{method}_simulated_settlement_margin_eur": margins[method],
            })
            initial_outputs[method] = outputs[-1]

        difference = margins["linear"] - margins["weekly"]
        rounded = difference.quantize(CENT, rounding=ROUND_HALF_UP)
        record[DIFFERENCE] = difference
        record["difference_rounded_to_cent_eur"] = rounded
        record["linear_result"] = "tie" if rounded == 0 else "ahead" if rounded > 0 else "behind"
        records.append(record)
        reset = False

    return pd.DataFrame(records)


def main() -> None:
    results = backtest_dates(load_validation_prices(), 2017)
    included = results.loc[results["status"].eq("included")]
    skipped = results.loc[results["status"].eq("skipped")]
    if included.empty:
        raise ValueError("2017 年没有可结算的完整日期")
    results.to_csv(OUTPUT, index=False)

    print(f"Included days: {len(included)}, skipped days: {len(skipped)}")
    for method in FORECASTS:
        print(f"{method} settlement: {included[f'{method}_simulated_settlement_margin_eur'].sum():,.2f} EUR")
    print(f"Cumulative difference (linear minus weekly): {included[DIFFERENCE].sum():+,.2f} EUR")
    print(included["linear_result"].value_counts().reindex(["ahead", "tie", "behind"], fill_value=0).to_string())
    first = included.iloc[0]
    worst = included.sort_values(DIFFERENCE, kind="stable").iloc[0]
    print(f"First day: {first['local_date']} {first[DIFFERENCE]:+,.2f} EUR")
    print(f"Worst day: {worst['local_date']} {worst[DIFFERENCE]:+,.2f} EUR")
    print("Reset dates:", ", ".join(included.loc[included["reset_to_80_mw"].eq(True), "local_date"].astype(str)))
    print(skipped[["local_date", "skip_reason"]].to_string(index=False))
    print(OUTPUT)


if __name__ == "__main__":
    main()
