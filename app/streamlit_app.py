"""Present the saved project evaluation and post-clearing delivery deviation case."""

from decimal import Decimal
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


REPORTS = Path(__file__).resolve().parents[1] / "reports"
REPORT = REPORTS / "feasible_dispatch_reconciliation_2017-12-30.csv"
PREDICTIONS = REPORTS / "linear_price_model_2018.csv"
BACKTEST = REPORTS / "daily_dispatch_backtest_2018.csv"
TIMEZONE = "Europe/Madrid"
SERIES = {"target_energy_mwh": "交付目标", "feasible_energy_mwh": "可行发电量"}
DAILY_DIFFERENCE = "simulated_settlement_difference_eur"


def project_overview() -> None:
    st.title("项目总览")
    st.write("用历史同期电价预测次日各小时价格，在机组出力和爬坡约束下优化发电计划，再按历史实际价格模拟核算。")
    st.subheader("2018 年最终评估")

    actual = "actual_eur_per_mwh"
    linear = "linear_prediction_eur_per_mwh"
    weekly = "price_7d_eur_per_mwh"
    predictions = pd.read_csv(PREDICTIONS, usecols=[actual, linear, weekly]).dropna()
    mae = predictions[[linear, weekly]].sub(predictions[actual], axis=0).abs().mean()

    daily = pd.read_csv(BACKTEST, usecols=["local_date", "status", DAILY_DIFFERENCE], dtype=str)
    included = daily.loc[daily["status"].eq("included")].copy()
    included["date"] = pd.to_datetime(included["local_date"], format="%Y-%m-%d", utc=True)
    included = included.sort_values("date")
    difference = included[DAILY_DIFFERENCE].map(Decimal)
    cumulative = difference.cumsum()
    worst = difference.idxmin()

    accuracy, annual, day = st.columns(3)
    accuracy.metric("线性回归 MAE", f"{mae[linear]:.4f} EUR/MWh")
    accuracy.caption(f"上周同小时 MAE　{mae[weekly]:.4f} EUR/MWh")
    annual.metric("累计模拟收益差额", f"{cumulative.iloc[-1]:+,.2f} EUR")
    annual.caption(f"纳入 {len(included)} 天，跳过 {len(daily) - len(included)} 天")
    day.metric("最差日差额", f"{difference.loc[worst]:+,.2f} EUR")
    day.caption(included.at[worst, "local_date"])

    st.subheader("累计模拟收益差额")
    st.caption("线性回归方案减上周同小时方案。仅累加纳入日期的差额。")
    chart_data = included[["date", "local_date"]].assign(
        daily_difference_eur=difference.astype(float), cumulative_difference_eur=cumulative.astype(float),
    )
    chart = alt.Chart(chart_data).mark_line(color="#2563eb", strokeWidth=2.5).encode(
        x=alt.X("date:T", title="马德里当地日期", scale=alt.Scale(type="utc"), axis=alt.Axis(format="%m月")),
        y=alt.Y("cumulative_difference_eur:Q", title="累计模拟收益差额（EUR）"),
        order=alt.Order("date:T"),
        tooltip=[alt.Tooltip("local_date:N", title="当地日期"),
                 alt.Tooltip("daily_difference_eur:Q", title="当日差额（EUR）", format="+,.2f"),
                 alt.Tooltip("cumulative_difference_eur:Q", title="累计差额（EUR）", format="+,.2f")],
    )
    st.altair_chart(chart.properties(height=365), use_container_width=True)

    st.markdown(
        "**年度收益**按各方案的计划出力和历史实际价格模拟核算，收益为售电收入减变动成本。\n\n"
        "**2017-12-30 案例**单独展示模拟报价成交后的履约偏差。"
    )


def delivery_chart(hours: pd.DataFrame) -> alt.LayerChart:
    hour_labels = hours["local_hour"].tolist()
    x = alt.X("local_hour:O", title="马德里当地交付时段（起始时间）", sort=hour_labels,
              axis=alt.Axis(values=[*hour_labels[::2], hour_labels[-1]], labelAngle=0))
    y = alt.Y("energy_mwh:Q", title="电量（MWh）", scale=alt.Scale(zero=True))
    series_order = list(SERIES.values())
    long = hours.melt(id_vars=["local_hour", "local_period"], value_vars=list(SERIES),
                      var_name="series", value_name="energy_mwh")
    long["series"] = long["series"].map(SERIES)
    lines = alt.Chart(long).mark_line(point=True, strokeWidth=2.5).encode(
        x=x,
        y=y,
        color=alt.Color("series:N", sort=series_order,
                        scale=alt.Scale(domain=series_order, range=["#2563eb", "#bf5118"]),
                        legend=alt.Legend(title=None, orient="top")),
        strokeDash=alt.StrokeDash("series:N", scale=alt.Scale(domain=series_order, range=[[5, 4], [1, 0]]),
                                  legend=None),
        tooltip=[alt.Tooltip("local_period:N", title="马德里当地时段"),
                 alt.Tooltip("series:N", title="序列"), alt.Tooltip("energy_mwh:Q", title="电量（MWh）")],
    )

    first = hours.iloc[0]
    annotation = pd.DataFrame({
        "local_hour": [first["local_hour"]],
        "energy_mwh": [first["feasible_energy_mwh"]],
        "label": [f"目标 {first['target_energy_mwh']:g} MWh，可行发电量 {first['feasible_energy_mwh']:g} MWh，"
                  f"多发 {first['excess_energy_mwh']:g} MWh"],
    })
    callout = alt.Chart(annotation).mark_text(align="left", dx=8, dy=-13, fontSize=12).encode(
        x=x, y=y, text="label:N",
    )
    return (lines + callout).properties(height=370)


def delivery_deviation() -> None:
    st.title("成交后的履约偏差")
    st.caption("2017-12-30 · 马德里当地时间（Europe/Madrid）")

    hours = pd.read_csv(REPORT)
    periods = hours["delivery_period_madrid"].str.split("/", expand=True)
    starts = pd.to_datetime(periods[0], utc=True).dt.tz_convert(TIMEZONE)
    ends = pd.to_datetime(periods[1], utc=True).dt.tz_convert(TIMEZONE)
    hours["local_hour"] = starts.dt.strftime("%H:%M")
    hours["local_period"] = starts.dt.strftime("%H:%M") + "–" + ends.dt.strftime("%H:%M")
    hours = hours.sort_values("local_hour")
    if hours["local_hour"].tolist() != [f"{hour:02d}:00" for hour in range(24)]:
        st.error("逐小时 CSV 必须包含 24 个唯一的马德里当地交付时段。")
        return

    st.altair_chart(delivery_chart(hours), use_container_width=True)
    net = (hours["feasible_energy_mwh"] - hours["target_energy_mwh"]).sum()
    excess = hours["excess_energy_mwh"].sum()
    shortfall = hours["shortfall_energy_mwh"].sum()
    metrics = st.columns(4)
    for column, (label, value) in zip(metrics, (
        ("全天净偏差", f"{net:+g} MWh"),
        ("累计多发", f"{excess:g} MWh"),
        ("累计少发", f"{shortfall:g} MWh"),
        ("最小绝对偏差总量", f"{excess + shortfall:g} MWh"),
    ), strict=True):
        column.metric(label, value)
    st.caption("基于全天成交结果的事后模拟。未设置偏差结算价格。")


def main() -> None:
    st.set_page_config(page_title="电力现货预测与发电侧交易策略", layout="wide")
    view = st.sidebar.radio("视图", ("项目总览", "成交后的履约偏差"))
    if view == "项目总览":
        project_overview()
    else:
        delivery_deviation()


if __name__ == "__main__":
    main()
