"""Check dispatch plans for a continuously online teaching simulation unit."""

MIN_OUTPUT_MW = 50
MAX_OUTPUT_MW = 150
RAMP_LIMIT_MW = 30
VARIABLE_COST_EUR_PER_MWH = 50
PERIOD_HOURS = 1
INITIAL_OUTPUT_MW = 80
PLAN_A_MW = (100, 130, 150)


def check_plan(name: str, outputs_mw: tuple[float, ...], *,
               initial_output_mw: float = INITIAL_OUTPUT_MW, verbose: bool = True) -> bool:
    previous_mw = initial_output_mw
    feasible = True
    if verbose:
        print(f"\n计划 {name}")
        print("时段 | 上一出力(MW) | 本时段出力(MW) | 变化量(MW) | 出力范围 | 变化限制")
    for period, output_mw in enumerate(outputs_mw, start=1):
        change_mw = output_mw - previous_mw
        within_range = MIN_OUTPUT_MW <= output_mw <= MAX_OUTPUT_MW
        within_ramp = abs(change_mw) <= RAMP_LIMIT_MW
        feasible = feasible and within_range and within_ramp
        if verbose:
            print(f"{period} | {previous_mw:g} | {output_mw:g} | {change_mw:+g} | "
                  f"{'满足' if within_range else '不满足'} | {'满足' if within_ramp else '不满足'}")
        previous_mw = output_mw

    if verbose:
        print(f"计划 {name} {'可行' if feasible else '不可行'}")
        if feasible:
            energy_mwh = sum(outputs_mw) * PERIOD_HOURS
            cost_eur = energy_mwh * VARIABLE_COST_EUR_PER_MWH
            print(f"总发电量 {energy_mwh:,.2f} MWh，总变动成本 {cost_eur:,.2f} EUR")
    return feasible


def main() -> None:
    print("以下均为教学模拟参数。机组已开机并持续运行。")
    print(f"初始出力 {INITIAL_OUTPUT_MW} MW，出力范围 {MIN_OUTPUT_MW}–{MAX_OUTPUT_MW} MW，"
          f"相邻小时变化上限 {RAMP_LIMIT_MW} MW，变动成本 {VARIABLE_COST_EUR_PER_MWH} EUR/MWh，"
          f"每个时段 {PERIOD_HOURS} 小时。")
    check_plan("A", PLAN_A_MW)
    check_plan("B", (100, 145, 150))


if __name__ == "__main__":
    main()
