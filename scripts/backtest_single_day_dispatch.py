"""Compare two forecast-driven plans in a single-day teaching simulation."""

from pathlib import Path

import numpy as np
import pandas as pd

from check_simulated_dispatch import PERIOD_HOURS, VARIABLE_COST_EUR_PER_MWH, check_plan
from optimize_simulated_dispatch import optimize_dispatch


REPORTS = Path(__file__).resolve().parents[1] / "reports"
INPUT = REPORTS / "linear_price_model_2017.csv"
OUTPUT = REPORTS / "single_day_dispatch_backtest_2017.csv"
TIMEZONE = "Europe/Madrid"
ACTUAL_PRICE = "actual_eur_per_mwh"
FORECASTS = {"linear": "linear_prediction_eur_per_mwh", "weekly": "price_7d_eur_per_mwh"}


def load_validation_prices(path: Path = INPUT, year: int = 2017) -> pd.DataFrame:
    price_columns = [*FORECASTS.values(), ACTUAL_PRICE]
    prices = pd.read_csv(path, usecols=["target_time", *price_columns])
    prices["target_time"] = pd.to_datetime(prices["target_time"], utc=True).dt.tz_convert(TIMEZONE)
    return prices.loc[prices["target_time"].dt.year.eq(year)].sort_values("target_time")


def incomplete_day_reason(day: pd.DataFrame) -> str:
    hours = day["target_time"].dt.hour.value_counts()
    missing = [f"{hour:02d}:00" for hour in range(24) if hour not in hours]
    repeated = [f"{hour:02d}:00" for hour in sorted(hours[hours.gt(1)].index)]
    reasons = []
    if missing:
        reasons.append(f"missing local hours: {', '.join(missing)}")
    if repeated:
        reasons.append(f"repeated local hours: {', '.join(repeated)}")
    prices = day[[*FORECASTS.values(), ACTUAL_PRICE]]
    incomplete = prices.columns[(~np.isfinite(prices)).any()]
    if len(incomplete):
        reasons.append(f"missing or non-finite prices: {', '.join(incomplete)}")
    return "; ".join(reasons)


def select_first_complete_day() -> pd.DataFrame:
    prices = load_validation_prices()
    for _, day in prices.groupby(prices["target_time"].dt.date, sort=True):
        if not incomplete_day_reason(day):
            return day.reset_index(drop=True)
    raise ValueError("2017 年没有预测价和实际价均完整的 24 小时当地日期")


def main() -> None:
    day = select_first_complete_day()
    print(f"教学模拟回测日期（{TIMEZONE}）：{day['target_time'].iloc[0].date()}")
    plans = {method: optimize_dispatch(tuple(day[column])) for method, column in FORECASTS.items()}
    for method, outputs in plans.items():
        if not check_plan(method, outputs):
            raise RuntimeError(f"模拟出力计划未通过校验：{method}")

    # Both plans are fixed and feasible before the historical price is used for settlement.
    summary = []
    for method, forecast_column in FORECASTS.items():
        day[f"{method}_output_mw"] = plans[method]
        energy = day[f"{method}_output_mw"] * PERIOD_HOURS
        cost = energy * VARIABLE_COST_EUR_PER_MWH
        day[f"{method}_energy_mwh"] = energy
        day[f"{method}_variable_cost_eur"] = cost
        day[f"{method}_forecast_margin_eur"] = day[forecast_column] * energy - cost
        day[f"{method}_simulated_settlement_margin_eur"] = day[ACTUAL_PRICE] * energy - cost
        summary.append({
            "method": method,
            "energy_mwh": energy.sum(),
            "forecast_margin_eur": day[f"{method}_forecast_margin_eur"].sum(),
            "simulated_settlement_margin_eur": day[f"{method}_simulated_settlement_margin_eur"].sum(),
        })

    day["output_difference_mw"] = day["linear_output_mw"] - day["weekly_output_mw"]
    day["simulated_settlement_difference_eur"] = (
        day["linear_simulated_settlement_margin_eur"] - day["weekly_simulated_settlement_margin_eur"]
    )
    day.to_csv(OUTPUT, index=False, float_format="%.9f")

    print(pd.DataFrame(summary).to_string(index=False, float_format="%.2f"))
    print(f"模拟结算差额（线性回归 − 上周同小时）：{day['simulated_settlement_difference_eur'].sum():+,.2f} EUR")
    # Rows are chronological, so idxmax selects the earliest hour in a tie.
    largest_gap = day.loc[day["output_difference_mw"].abs().idxmax()]
    print("出力差异最大的小时：")
    print(largest_gap[["target_time", *FORECASTS.values(), ACTUAL_PRICE,
                       "linear_output_mw", "weekly_output_mw", "output_difference_mw"]].to_string())
    print(OUTPUT)


if __name__ == "__main__":
    main()
