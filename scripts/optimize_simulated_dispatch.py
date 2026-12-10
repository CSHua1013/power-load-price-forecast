"""Optimize a three-hour dispatch using teaching simulation prices and parameters."""

import numpy as np
from scipy.optimize import linprog

from check_simulated_dispatch import (
    INITIAL_OUTPUT_MW,
    MAX_OUTPUT_MW,
    MIN_OUTPUT_MW,
    PERIOD_HOURS,
    PLAN_A_MW,
    RAMP_LIMIT_MW,
    VARIABLE_COST_EUR_PER_MWH,
    check_plan,
)


SIMULATED_PRICES_EUR_PER_MWH = (45, 45, 90)


def ramp_constraints(periods: int, initial_output_mw: float) -> tuple[np.ndarray, np.ndarray]:
    # Rows compute P1, P2 - P1, ..., Pn - P(n-1). The first bounds
    # account for the initial output. There is no terminal constraint.
    changes = np.eye(periods) - np.eye(periods, k=-1)
    initial = np.zeros(periods)
    initial[0] = initial_output_mw
    return np.vstack([changes, -changes]), np.concatenate([RAMP_LIMIT_MW + initial, RAMP_LIMIT_MW - initial])


def optimize_dispatch(prices: tuple[float, ...], *, initial_output_mw: float = INITIAL_OUTPUT_MW) -> tuple[float, ...]:
    ramp_matrix, ramp_limits = ramp_constraints(len(prices), initial_output_mw)
    margin = (np.asarray(prices) - VARIABLE_COST_EUR_PER_MWH) * PERIOD_HOURS
    result = linprog(
        c=-margin,
        A_ub=ramp_matrix,
        b_ub=ramp_limits,
        bounds=(MIN_OUTPUT_MW, MAX_OUTPUT_MW),
        method="highs",
    )
    if not result.success:
        raise RuntimeError(f"发电计划优化失败：{result.message}")
    return tuple(result.x.tolist())


def main() -> None:
    prices = SIMULATED_PRICES_EUR_PER_MWH
    print(f"教学模拟机组持续开机，期末出力自由。模拟预测电价（EUR/MWh）：{prices}")
    optimized = optimize_dispatch(prices)
    for name, outputs in (("线性规划", optimized), ("手工 A", PLAN_A_MW)):
        if not check_plan(name, outputs):
            raise RuntimeError(f"计划 {name} 未通过出力与变化限制校验")
        revenue_eur = sum(price * output * PERIOD_HOURS for price, output in zip(prices, outputs, strict=True))
        cost_eur = sum(outputs) * PERIOD_HOURS * VARIABLE_COST_EUR_PER_MWH
        print(f"售电收入 {revenue_eur:,.2f} EUR，收入减变动成本 {revenue_eur - cost_eur:,.2f} EUR")


if __name__ == "__main__":
    main()
