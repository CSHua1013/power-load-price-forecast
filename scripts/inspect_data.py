"""只读检查 data/raw 中的电力与气象 CSV，并生成中文数据画像报告。

不修改原始文件，不做清洗、合并或建模。
"""

from pathlib import Path

import numpy as np
import pandas as pd

# 项目根目录：scripts/ 的上一级
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
REPORT_PATH = ROOT / "reports" / "data_profile.md"

ENERGY_PATH = RAW_DIR / "energy_dataset.csv"
WEATHER_PATH = RAW_DIR / "weather_features.csv"

# 电力数据中与负荷、电价、风电、光伏直接相关的字段
CORE_COLUMNS = [
    "total load actual",
    "total load forecast",
    "price actual",
    "price day ahead",
    "generation wind onshore",
    "generation wind offshore",
    "forecast wind onshore day ahead",
    "forecast wind offshore eday ahead",
    "generation solar",
    "forecast solar day ahead",
]


def load_csv(path: Path) -> pd.DataFrame:
    """按原样读取 CSV，不改写磁盘文件。"""
    if not path.is_file():
        raise FileNotFoundError(f"找不到数据文件：{path}")
    return pd.read_csv(path)


def time_bounds(series: pd.Series) -> tuple[pd.Timestamp, pd.Timestamp]:
    """解析带时区的时间列，返回最小、最大时间。"""
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    if parsed.isna().all():
        raise ValueError(f"时间列无法解析：{series.name}")
    return parsed.min(), parsed.max()


def missing_table(frame: pd.DataFrame) -> pd.DataFrame:
    """统计每个字段的缺失条数与缺失比例。"""
    missing = frame.isna().sum()
    ratio = missing / len(frame)
    table = pd.DataFrame(
        {
            "缺失数量": missing.astype(int),
            "缺失比例": ratio,
        }
    )
    table.index.name = "字段"
    return table


def duplicate_summary(frame: pd.DataFrame, subset: list[str] | None = None) -> int:
    """统计完全重复行，或指定键上的重复行（不含首次出现）。"""
    return int(frame.duplicated(subset=subset).sum())


def format_ratio(value: float) -> str:
    return f"{value:.4%}"


def frame_to_markdown(table: pd.DataFrame) -> str:
    """把统计表转成 Markdown，避免依赖可选的 tabulate。"""
    if table.index.name is None and isinstance(table.index, pd.RangeIndex):
        display = table.copy()
    else:
        display = table.reset_index()
    headers = [str(col) for col in display.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in display.iterrows():
        cells = []
        for header, item in zip(headers, row.tolist()):
            if isinstance(item, float) and ("比例" in header or "占比" in header):
                cells.append(format_ratio(item))
            elif isinstance(item, float):
                cells.append(f"{item:.6g}")
            else:
                cells.append(str(item))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def preview_block(frame: pd.DataFrame, n: int = 5) -> str:
    """前 n 行原文预览，宽表用等宽文本避免截断列名。"""
    text = frame.head(n).to_string(index=False)
    return f"```text\n{text}\n```"


def describe_core(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """检查核心字段是否存在，并给出非空样本的基本统计。"""
    rows = []
    for name in columns:
        if name not in frame.columns:
            rows.append(
                {
                    "字段": name,
                    "是否存在": "否",
                    "数据类型": "-",
                    "缺失数量": "-",
                    "缺失比例": "-",
                    "非空最小值": "-",
                    "非空最大值": "-",
                    "非空均值": "-",
                }
            )
            continue
        series = frame[name]
        numeric = pd.to_numeric(series, errors="coerce")
        valid = numeric.dropna()
        rows.append(
            {
                "字段": name,
                "是否存在": "是",
                "数据类型": str(series.dtype),
                "缺失数量": int(series.isna().sum()),
                "缺失比例": float(series.isna().mean()) if len(series) else np.nan,
                "非空最小值": float(valid.min()) if len(valid) else np.nan,
                "非空最大值": float(valid.max()) if len(valid) else np.nan,
                "非空均值": float(valid.mean()) if len(valid) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def section_dataset(
    title: str,
    path: Path,
    frame: pd.DataFrame,
    time_col: str,
) -> list[str]:
    """组装单个数据集的画像段落。"""
    start, end = time_bounds(frame[time_col])
    dtypes = pd.DataFrame({"数据类型": frame.dtypes.astype(str)})
    dtypes.index.name = "字段"
    missing = missing_table(frame)
    full_dups = duplicate_summary(frame)
    time_dups = duplicate_summary(frame, [time_col])

    lines = [
        f"## {title}",
        "",
        f"- 文件：`{path.relative_to(ROOT).as_posix()}`",
        f"- 行数：{len(frame)}",
        f"- 列数：{frame.shape[1]}",
        f"- 时间字段：`{time_col}`",
        f"- 时间范围（UTC）：{start.isoformat()} 至 {end.isoformat()}",
        f"- 完全重复行数量：{full_dups}",
        f"- 时间字段重复行数量（不含首次出现）：{time_dups}",
        "",
        "### 字段名称",
        "",
        "、".join(f"`{name}`" for name in frame.columns),
        "",
        "### 前五条数据",
        "",
        preview_block(frame),
        "",
        "### 字段数据类型",
        "",
        frame_to_markdown(dtypes),
        "",
        "### 缺失值",
        "",
        frame_to_markdown(missing),
        "",
    ]
    return lines


def _core_notes(core: pd.DataFrame) -> list[str]:
    """把核心字段表里已经算出来的极端情况写成短句，不额外推断。"""
    notes: list[str] = []
    for row in core.itertuples(index=False):
        if row.是否存在 != "是":
            notes.append(f"- `{row.字段}` 在电力数据中不存在。")
            continue
        if isinstance(row.缺失比例, float) and row.缺失比例 == 1.0:
            notes.append(f"- `{row.字段}` 全部为缺失值，没有可计算的最小、最大或均值。")
            continue
        minimum = row.非空最小值
        maximum = row.非空最大值
        if (
            isinstance(minimum, float)
            and isinstance(maximum, float)
            and minimum == 0.0
            and maximum == 0.0
        ):
            notes.append(f"- `{row.字段}` 的非空数值全部为 0。")
    if not notes:
        notes.append("- 核心字段均存在，且没有整列缺失或整列恒为 0 的情况。")
    return notes


def main() -> None:
    energy = load_csv(ENERGY_PATH)
    weather = load_csv(WEATHER_PATH)

    # 控制台输出，便于直接核对读取是否成功
    print("=== energy_dataset ===")
    print("shape", energy.shape)
    print("columns", list(energy.columns))
    print(energy.head())
    print(energy.dtypes)
    print("time", time_bounds(energy["time"]))
    print(missing_table(energy))
    print("full_duplicates", duplicate_summary(energy))
    print("time_duplicates", duplicate_summary(energy, ["time"]))

    print("=== weather_features ===")
    print("shape", weather.shape)
    print("columns", list(weather.columns))
    print(weather.head())
    print(weather.dtypes)
    print("time", time_bounds(weather["dt_iso"]))
    print(missing_table(weather))
    print("full_duplicates", duplicate_summary(weather))
    city_counts = weather["city_name"].value_counts(dropna=False)
    print("cities")
    print(city_counts)
    key_dups = duplicate_summary(weather, ["dt_iso", "city_name"])
    print("city_time_duplicates", key_dups)
    print("=== core ===")
    core = describe_core(energy, CORE_COLUMNS)
    print(core.to_string(index=False))

    city_table = city_counts.rename("记录数").to_frame()
    city_table["占比"] = city_table["记录数"] / len(weather)
    # 用 repr 保留城市名里的首尾空格，避免 Markdown 表格把空格吃掉后看不出来
    city_table.insert(0, "城市原始取值", [repr(name) for name in city_table.index])
    city_table = city_table.reset_index(drop=True)
    spaced_cities = [
        repr(name)
        for name in weather["city_name"].dropna().unique()
        if isinstance(name, str) and name != name.strip()
    ]

    lines = [
        "# 数据检查报告",
        "",
        "本报告由 `scripts/inspect_data.py` 读取原始 CSV 后自动生成，数值均来自本次运行，未做清洗或改写。",
        "",
        "## 检查对象",
        "",
        "- 电力数据：`data/raw/energy_dataset.csv`（西班牙电力市场小时发电、负荷与电价）",
        "- 气象数据：`data/raw/weather_features.csv`（西班牙五座城市的小时气象）",
        f"- Pandas {pd.__version__}，NumPy {np.__version__}",
        "",
    ]
    lines.extend(section_dataset("电力数据 energy_dataset", ENERGY_PATH, energy, "time"))
    lines.extend(section_dataset("气象数据 weather_features", WEATHER_PATH, weather, "dt_iso"))

    lines.extend(
        [
            "### 城市及数据量",
            "",
            f"气象数据共 {weather['city_name'].nunique(dropna=False)} 个城市取值。",
            "",
            frame_to_markdown(city_table),
            "",
            (
                "城市名含首尾空白的取值："
                + ("、".join(spaced_cities) if spaced_cities else "无")
                + "。这是原始字段中的字符，本阶段不改名。"
            ),
            "",
            f"`dt_iso` + `city_name` 上的重复行数量（不含首次出现）：{key_dups}。",
            "完全重复行已在上一节给出；城市-时间重复说明同一城市同一时刻可能有多条天气记录，后续合并前需要单独处理，本阶段不处理。",
            "",
            "## 电力核心字段",
            "",
            "下列字段覆盖实际负荷、负荷预测、实际电价、日前电价、陆上/海上风电及其预测、光伏发电及其预测。",
            "",
            frame_to_markdown(core.set_index("字段")),
            "",
            "由上表直接读出的情况：",
            "",
            *_core_notes(core),
            "",
            "## 读数说明",
            "",
            "- 时间已用 UTC 解析，便于比较带 `+01:00` / `+02:00` 偏移的原始时间戳。",
            "- 缺失比例 = 该字段缺失数量 / 该表行数。",
            "- 重复记录数量指 `duplicated()` 计为重复的行，不包含每组中的第一条。",
            "- 核心字段的最小、最大、均值只在可转为数值的非空记录上计算。",
            "",
        ]
    )

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"report_written {REPORT_PATH}")


if __name__ == "__main__":
    main()
