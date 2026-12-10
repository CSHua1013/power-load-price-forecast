"""Find a feasible teaching-simulation dispatch closest to the saved delivery target."""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog

from check_simulated_dispatch import MAX_OUTPUT_MW, MIN_OUTPUT_MW, PERIOD_HOURS, check_plan
from optimize_simulated_dispatch import ramp_constraints


REPORTS = Path(__file__).resolve().parents[1] / "reports"
INPUT = REPORTS / "simulated_incremental_clearing_2017-12-30.csv"
OUTPUT = REPORTS / "feasible_dispatch_reconciliation_2017-12-30.csv"


def reconcile(target_mwh: np.ndarray, initial_output_mw: float) -> tuple[np.ndarray, float]:
    periods = len(target_mwh)
    ramp_matrix, ramp_limits = ramp_constraints(periods, initial_output_mw)
    identity = np.eye(periods)
    # Decision variables are output (MW), excess energy (MWh), and shortfall (MWh).
    # Generated energy - excess + shortfall equals the delivery target each hour.
    result = linprog(
        c=np.concatenate([np.zeros(periods), np.ones(2 * periods)]),
        A_ub=np.pad(ramp_matrix, ((0, 0), (0, 2 * periods))),
        b_ub=ramp_limits,
        A_eq=np.hstack([PERIOD_HOURS * identity, -identity, identity]),
        b_eq=target_mwh,
        bounds=[(MIN_OUTPUT_MW, MAX_OUTPUT_MW)] * periods + [(0, None)] * (2 * periods),
        method="highs",
    )
    if not result.success:
        raise RuntimeError(f"交付偏差优化失败：{result.message}")
    return result.x[:periods], result.fun


def main() -> None:
    columns = ["delivery_period_madrid", "forecast_price_eur_per_mwh", "planned_output_mw",
               "base_energy_mwh", "incremental_offer_mwh", "incremental_offer_price_eur_per_mwh",
               "simulated_increment_cleared_mwh", "base_plus_cleared_energy_mwh", "previous_output_mw"]
    cleared = pd.read_csv(INPUT, usecols=columns, dtype=str, keep_default_na=False)
    starts = pd.to_datetime(cleared["delivery_period_madrid"].str.split("/").str[0], utc=True)
    cleared = cleared.iloc[starts.argsort().to_numpy()].reset_index(drop=True)
    local = starts.sort_values().dt.tz_convert("Europe/Madrid")
    if local.dt.hour.tolist() != list(range(24)) or not local.dt.strftime("%Y-%m-%d").eq("2017-12-30").all():
        raise ValueError("Expected 24 unique local delivery hours for 2017-12-30")

    initial = float(cleared["previous_output_mw"].iloc[0])
    target = cleared["base_plus_cleared_energy_mwh"].to_numpy(dtype=float)
    recorded_energy = cleared[["base_energy_mwh", "simulated_increment_cleared_mwh"]].astype(float).sum(axis=1)
    np.testing.assert_array_equal(target, recorded_energy)
    outputs, minimum_deviation = reconcile(target, initial)
    if not check_plan("最小交付偏差方案", tuple(outputs), initial_output_mw=initial):
        raise RuntimeError("优化结果未通过出力范围和爬坡限制校验")

    energy = outputs * PERIOD_HOURS
    excess = np.maximum(energy - target, 0)
    shortfall = np.maximum(target - energy, 0)
    np.testing.assert_allclose(excess.sum() + shortfall.sum(), minimum_deviation, rtol=0, atol=1e-7)
    if outputs[0] < 120 or excess[0] < 70:
        raise ValueError("00:00 出力或多发电量低于由初始出力和爬坡限制推导的下限")

    detail = cleared.drop(columns=["previous_output_mw", "base_plus_cleared_energy_mwh"]).assign(
        target_energy_mwh=target,
        feasible_output_mw=outputs,
        feasible_energy_mwh=energy,
        excess_energy_mwh=excess,
        shortfall_energy_mwh=shortfall,
    )
    detail.to_csv(OUTPUT, index=False)
    print(f"Initial output: {initial:g} MW")
    print(f"Target: {target.sum():g} MWh; feasible energy: {energy.sum():g} MWh")
    print(f"Excess: {excess.sum():g} MWh; shortfall: {shortfall.sum():g} MWh; total: {minimum_deviation:g} MWh")
    print(f"00:00 output: {outputs[0]:g} MW; target: {target[0]:g} MWh; excess: {excess[0]:g} MWh")
    print(OUTPUT)


if __name__ == "__main__":
    main()
