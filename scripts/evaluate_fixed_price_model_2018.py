"""Evaluate the frozen 2015–2016 model and dispatch policy on 2018."""

from decimal import Decimal
import json

import pandas as pd

from backtest_daily_dispatch_2017 import DIFFERENCE, backtest_dates
from backtest_daily_dispatch_2017 import OUTPUT as VALIDATION_DISPATCH
from backtest_single_day_dispatch import ACTUAL_PRICE, FORECASTS, REPORTS, load_validation_prices
from validate_weekly_price_baseline import PRICE_FEATURES, ROOT, load_price_history, match_four_week_targets


PARAMETERS = ROOT / "config/linear_price_model_2015_2016.json"
PREDICTIONS = REPORTS / "linear_price_model_2018.csv"
DISPATCH = REPORTS / "daily_dispatch_backtest_2018.csv"


def summarize_predictions(prices: pd.DataFrame, target_hours: int) -> dict:
    weekly, linear = (
        (prices[FORECASTS[method]] - prices[ACTUAL_PRICE]).abs().mean()
        for method in ("weekly", "linear")
    )
    return {"common_hours": len(prices), "target_hours": target_hours,
            "coverage_pct": 100 * len(prices) / target_hours,
            "weekly_mae": weekly, "linear_mae": linear, "mae_difference": linear - weekly}


def summarize_dispatch(path) -> dict:
    report = pd.read_csv(path, dtype=str)
    included = report.loc[report["status"].eq("included")]
    linear = included["linear_simulated_settlement_margin_eur"].map(Decimal)
    weekly = included["weekly_simulated_settlement_margin_eur"].map(Decimal)
    differences = included[DIFFERENCE].map(Decimal)
    total_difference = linear.sum() - weekly.sum()
    if not (linear - weekly).equals(differences) or differences.sum() != total_difference:
        raise ValueError(f"Daily and cumulative settlement differences do not reconcile: {path}")
    worst = differences.idxmin()
    counts = included["linear_result"].value_counts().reindex(["ahead", "tie", "behind"], fill_value=0)
    return {"included_days": len(included), "skipped_days": int(report["status"].eq("skipped").sum()),
            "weekly_settlement_eur": weekly.sum(), "linear_settlement_eur": linear.sum(),
            "cumulative_difference_eur": total_difference, **counts.to_dict(),
            "worst_day": included.at[worst, "local_date"], "worst_difference_eur": differences.at[worst]}


def main() -> None:
    parameters = json.loads(PARAMETERS.read_text(encoding="utf-8"))
    if parameters["training_years"] != [2015, 2016]:
        raise ValueError("Expected parameters frozen on 2015–2016 only")
    coefficients = [parameters["coefficients_by_feature"][feature] for feature in PRICE_FEATURES]

    prices, history = load_price_history(last_year=2018)
    years = prices["time"].dt.year
    targets = prices.loc[years.eq(2018)]
    predictions = match_four_week_targets(targets, history)
    predictions[FORECASTS["linear"]] = (
        predictions[PRICE_FEATURES].to_numpy() @ coefficients + parameters["intercept_eur_per_mwh"]
    )
    for method, column in FORECASTS.items():
        predictions[f"{method}_absolute_error_eur_per_mwh"] = (predictions[column] - predictions[ACTUAL_PRICE]).abs()
    predictions.to_csv(PREDICTIONS, index=False, float_format="%.9f")

    # Use the same persisted forecast precision as the 2017 dispatch run.
    final_prices = load_validation_prices(PREDICTIONS, year=2018)
    backtest_dates(final_prices, 2018).to_csv(DISPATCH, index=False)

    prediction_summary = pd.DataFrame({
        "2017 validation": summarize_predictions(load_validation_prices(), int(years.eq(2017).sum())),
        "2018 final": summarize_predictions(final_prices, len(targets)),
    }).T
    dispatch_summary = pd.DataFrame({
        "2017 validation": summarize_dispatch(VALIDATION_DISPATCH),
        "2018 final": summarize_dispatch(DISPATCH),
    }).T
    print(prediction_summary.to_string(float_format="%.9f"))
    print(dispatch_summary.to_string())
    print("Verified sum of daily differences equals difference of annual settlement totals for both years.")
    print(PREDICTIONS)
    print(DISPATCH)


if __name__ == "__main__":
    main()
