"""Validate local-hour actual price baselines for 2017."""

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/processed/merged_energy_weather.csv"
OUTPUT = ROOT / "reports/weekly_price_baseline_2017.csv"
COMPARISON_OUTPUT = ROOT / "reports/price_baseline_comparison_2017.csv"
TIMEZONE = "Europe/Madrid"
LAG_DAYS = (7, 14, 21, 28)
PRICE_FEATURES = [f"price_{days}d_eur_per_mwh" for days in LAG_DAYS]


def match_history(targets: pd.DataFrame, history: pd.DataFrame, days: int) -> pd.DataFrame:
    dated_targets = targets.assign(history_date=targets["local_date"] - pd.DateOffset(days=days))
    return dated_targets.merge(history, on=["history_date", "local_hour"], how="left", validate="many_to_one")


def add_history_prices(rows: pd.DataFrame, targets: pd.DataFrame, history: pd.DataFrame,
                       lag_days: tuple[int, ...]) -> pd.DataFrame:
    for days in lag_days:
        matches = match_history(targets, history, days)
        valid = matches.loc[matches["history_key_count"].eq(1)
                            & matches["prediction_eur_per_mwh"].notna()]
        if not valid["history_time"].lt(valid["time"]).all():
            raise ValueError("Expected history strictly earlier than the target hour")
        price_column = f"price_{days}d_eur_per_mwh"
        lag = valid[["time", "history_time", "prediction_eur_per_mwh"]].rename(
            columns={"time": "target_time", "history_time": f"history_time_{days}d",
                     "prediction_eur_per_mwh": price_column}
        )
        rows = rows.merge(lag, on="target_time", how="inner", validate="one_to_one")
    return rows


def compare_baselines(weekly: pd.DataFrame, targets: pd.DataFrame, history: pd.DataFrame) -> None:
    comparison = weekly.rename(columns={"history_time": "history_time_7d",
                                        "prediction_eur_per_mwh": "price_7d_eur_per_mwh",
                                        "absolute_error_eur_per_mwh": "weekly_absolute_error_eur_per_mwh"})
    comparison = add_history_prices(comparison, targets, history, LAG_DAYS[1:])

    if comparison.empty:
        raise ValueError("No common evaluation hours for the two baselines")
    comparison["four_week_prediction_eur_per_mwh"] = comparison[PRICE_FEATURES].mean(axis=1, skipna=False)
    comparison["four_week_absolute_error_eur_per_mwh"] = (
        comparison["four_week_prediction_eur_per_mwh"] - comparison["actual_eur_per_mwh"]
    ).abs()
    weekly_mae = comparison["weekly_absolute_error_eur_per_mwh"].mean()
    four_week_mae = comparison["four_week_absolute_error_eur_per_mwh"].mean()
    comparison.to_csv(COMPARISON_OUTPUT, index=False, float_format="%.6f")
    print(f"Common hours: {len(comparison)}, excluded: {len(targets) - len(comparison)}")
    print(f"Common weekly MAE: {weekly_mae:.9f} EUR/MWh")
    print(f"Common four-week MAE: {four_week_mae:.9f} EUR/MWh")
    print(f"MAE change (four-week minus weekly): {four_week_mae - weekly_mae:+.9f} EUR/MWh")
    print(COMPARISON_OUTPUT)


def load_price_history(last_year: int = 2017) -> tuple[pd.DataFrame, pd.DataFrame]:
    prices = pd.read_csv(INPUT, usecols=["timestamp", "price_actual"])
    prices["time"] = pd.to_datetime(prices.pop("timestamp"), utc=True).dt.tz_convert(TIMEZONE)
    if prices["time"].isna().any() or prices["time"].duplicated().any():
        raise ValueError("Expected one valid timestamp per physical delivery hour")
    prices = prices.loc[prices["time"].dt.year.le(last_year)].copy()

    # Compare local wall-clock keys so a calendar week can cross a DST change.
    wall_time = prices["time"].dt.tz_localize(None)
    prices["local_date"] = wall_time.dt.normalize()
    prices["local_hour"] = wall_time.dt.hour
    key = ["local_date", "local_hour"]
    prices["key_count"] = prices.groupby(key)["time"].transform("size")

    # Retain the multiplicity of each source key, then join one representative
    # so ambiguous sources can be counted without multiplying target rows.
    history = prices.drop_duplicates(key)[[*key, "key_count", "time", "price_actual"]].rename(
        columns={"local_date": "history_date", "key_count": "history_key_count",
                 "time": "history_time", "price_actual": "prediction_eur_per_mwh"}
    )
    return prices, history


def match_four_week_targets(targets: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    eligible = targets.loc[targets["key_count"].eq(1) & targets["price_actual"].notna(),
                           ["time", "price_actual"]]
    rows = eligible.rename(columns={"time": "target_time", "price_actual": "actual_eur_per_mwh"})
    return add_history_prices(rows, targets, history, LAG_DAYS).sort_values("target_time")


def main() -> None:
    prices, history = load_price_history()
    targets = prices.loc[prices["time"].dt.year.eq(2017)]
    matches = match_history(targets, history, 7)

    ambiguous_target = matches["key_count"].ne(1)
    missing_history = ~ambiguous_target & matches["history_key_count"].isna()
    ambiguous_history = ~ambiguous_target & matches["history_key_count"].gt(1)
    unique_pair = ~ambiguous_target & matches["history_key_count"].eq(1)
    missing_price = unique_pair & matches[["price_actual", "prediction_eur_per_mwh"]].isna().any(axis=1)
    valid = matches.loc[unique_pair & ~missing_price].copy().sort_values("time")
    if valid.empty or not valid["history_time"].lt(valid["time"]).all():
        raise ValueError("Expected valid predictions using only earlier delivery hours")

    valid = valid.rename(columns={"time": "target_time", "price_actual": "actual_eur_per_mwh"})
    valid["absolute_error_eur_per_mwh"] = (
        valid["prediction_eur_per_mwh"] - valid["actual_eur_per_mwh"]
    ).abs()
    result = valid[["target_time", "history_time", "prediction_eur_per_mwh",
                    "actual_eur_per_mwh", "absolute_error_eur_per_mwh"]]
    skipped = pd.DataFrame({"duplicate_target_hour": ambiguous_target,
                            "missing_history_hour": missing_history,
                            "duplicate_history_hour": ambiguous_history,
                            "missing_price": missing_price})
    if len(result) + int(skipped.sum().sum()) != len(targets):
        raise ValueError("Prediction and skip counts do not reconcile")

    result.to_csv(OUTPUT, index=False, float_format="%.6f")
    print(f"Targets: {len(targets)}, valid: {len(result)}, coverage: {len(result) / len(targets):.8%}")
    print(f"MAE: {result['absolute_error_eur_per_mwh'].mean():.9f} EUR/MWh")
    print(skipped.sum().to_string())
    print(matches.loc[skipped.any(axis=1), ["time", "history_date", "history_key_count"]].to_string(index=False))
    print(result.head(3).to_string(index=False))
    print(OUTPUT)
    compare_baselines(result, targets, history)


if __name__ == "__main__":
    main()
