"""Fit ordinary least squares on 2015–2016 and validate on 2017."""

import pandas as pd
from sklearn.linear_model import LinearRegression

from validate_weekly_price_baseline import (
    COMPARISON_OUTPUT, LAG_DAYS, PRICE_FEATURES, ROOT, load_price_history, match_four_week_targets,
)


OUTPUT = ROOT / "reports/linear_price_model_2017.csv"
ACTUAL = "actual_eur_per_mwh"


def main() -> None:
    prices, history = load_price_history()
    targets = prices.loc[prices["time"].dt.year.between(2015, 2017)]
    matched = match_four_week_targets(targets, history)
    training = matched.loc[matched["target_time"].dt.year.lt(2017)]
    validation = matched.loc[matched["target_time"].dt.year.eq(2017)].reset_index(drop=True)

    baseline = pd.read_csv(COMPARISON_OUTPUT)
    baseline_times = pd.Index(pd.to_datetime(baseline["target_time"], utc=True))
    validation_times = pd.Index(validation["target_time"].dt.tz_convert("UTC"))
    if not baseline_times.is_unique or not baseline_times.equals(validation_times):
        raise ValueError(
            f"Validation hours differ from baseline: {len(baseline_times)} baseline, "
            f"{len(validation_times)} model, {len(baseline_times.difference(validation_times))} baseline-only, "
            f"{len(validation_times.difference(baseline_times))} model-only. Check ordering and duplicates too."
        )
    pd.testing.assert_frame_equal(validation[[ACTUAL, *PRICE_FEATURES]], baseline[[ACTUAL, *PRICE_FEATURES]])

    model = LinearRegression(fit_intercept=True)
    model.fit(training[PRICE_FEATURES], training[ACTUAL])
    predictions = baseline.assign(linear_prediction_eur_per_mwh=model.predict(validation[PRICE_FEATURES]))
    predictions["linear_absolute_error_eur_per_mwh"] = (
        predictions["linear_prediction_eur_per_mwh"] - predictions[ACTUAL]
    ).abs()
    predictions.to_csv(OUTPUT, index=False, float_format="%.9f")

    print(f"Training samples: {len(training)}")
    print(training.groupby(training["target_time"].dt.year).size().to_string())
    print(f"Training range: {training['target_time'].min()} to {training['target_time'].max()}")
    print(f"Intercept: {model.intercept_:.12f}")
    for days, coefficient in zip(LAG_DAYS, model.coef_):
        print(f"Coefficient {days}d: {coefficient:.12f}")
    print(f"Identical validation hours: {len(validation)}")
    for method in ("weekly", "four_week", "linear"):
        print(f"{method} MAE: {predictions[f'{method}_absolute_error_eur_per_mwh'].mean():.9f}")
    print(OUTPUT)


if __name__ == "__main__":
    main()
