"""清洗西班牙电力与城市气象数据，并按小时融合。

只读 data/raw 下的原始 CSV，写出 data/processed 与报告。
不做插值、不用未来值填历史值，也不划分训练集或训练模型。
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORT_PATH = ROOT / "reports" / "preprocessing_report.md"
OUTPUT_PATH = PROCESSED_DIR / "merged_energy_weather.csv"

ENERGY_PATH = RAW_DIR / "energy_dataset.csv"
WEATHER_PATH = RAW_DIR / "weather_features.csv"

# 西班牙城市地面气压的合理小时范围（hPa）。低于 900 或高于 1100 的记录
# 与本数据里的极端离群点（0、594、10 万以上）一致，视为无效测量，只置空、不填补。
PRESSURE_MIN_HPA = 900
PRESSURE_MAX_HPA = 1100
# 小时风速单位为 m/s。超过 40 的只有极少数点，且高于常见强风记录，置空、不填补。
WIND_SPEED_MAX_MPS = 40.0

# 整列删除后仍保留的字段：原名 -> 清洗后列名
ENERGY_RENAME = {
    "total load actual": "load_actual",
    "total load forecast": "load_forecast",
    "price actual": "price_actual",
    "price day ahead": "price_day_ahead",
    "generation biomass": "generation_biomass",
    "generation fossil brown coal/lignite": "generation_lignite",
    "generation fossil gas": "generation_gas",
    "generation fossil hard coal": "generation_hard_coal",
    "generation fossil oil": "generation_oil",
    "generation hydro pumped storage consumption": "hydro_pumped_consumption",
    "generation hydro run-of-river and poundage": "hydro_run_of_river",
    "generation hydro water reservoir": "hydro_reservoir",
    "generation nuclear": "generation_nuclear",
    "generation other": "generation_other",
    "generation other renewable": "generation_other_renewable",
    "generation solar": "solar",
    "generation waste": "generation_waste",
    "generation wind onshore": "wind_onshore",
    "forecast solar day ahead": "solar_day_ahead",
    "forecast wind onshore day ahead": "wind_onshore_day_ahead",
}

# 预测目标：实际负荷与实际电价。缺失保持原样，禁止填充。
TARGET_COLUMNS = ["load_actual", "price_actual"]
# 日前已经发布的预测或出清结果，不是同一小时的事后实测。
DAY_AHEAD_COLUMNS = [
    "load_forecast",
    "price_day_ahead",
    "solar_day_ahead",
    "wind_onshore_day_ahead",
]
# 同一小时才知道的实际出力。
OBSERVED_GENERATION = [
    "generation_biomass",
    "generation_lignite",
    "generation_gas",
    "generation_hard_coal",
    "generation_oil",
    "hydro_pumped_consumption",
    "hydro_run_of_river",
    "hydro_reservoir",
    "generation_nuclear",
    "generation_other",
    "generation_other_renewable",
    "solar",
    "generation_waste",
    "wind_onshore",
]

WEATHER_NUMERIC = [
    "temp",
    "temp_min",
    "temp_max",
    "pressure",
    "humidity",
    "wind_speed",
    "wind_deg",
    "rain_1h",
    "rain_3h",
    "snow_3h",
    "clouds_all",
]
WEATHER_CATEGORY = [
    "weather_id",
    "weather_main",
    "weather_description",
    "weather_icon",
]
# 五城等权聚合时，用类别集合统计这些天气现象出现的城市占比。
SHARE_TOKENS = ["clear", "clouds", "rain", "drizzle", "snow", "thunderstorm"]


def file_md5(path: Path) -> str:
    """计算文件摘要，用来确认原始 CSV 未被改写。"""
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_raw(path: Path) -> pd.DataFrame:
    """只读读取 CSV。"""
    if not path.is_file():
        raise FileNotFoundError(f"找不到数据文件：{path}")
    return pd.read_csv(path)


def to_utc(series: pd.Series) -> pd.Series:
    """把带偏移的时间字符串转为 UTC。解析失败保留为 NaT，不做填补。"""
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    if parsed.isna().any():
        raise ValueError(f"{series.name} 存在无法解析的时间")
    return parsed


def markdown_table(frame: pd.DataFrame) -> str:
    """不依赖 tabulate，把统计表写成 Markdown。"""
    display = frame.copy()
    if display.index.name is not None or not isinstance(display.index, pd.RangeIndex):
        display = display.reset_index()
    headers = [str(col) for col in display.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in display.iterrows():
        cells = []
        for item in row.tolist():
            if isinstance(item, float):
                cells.append(f"{item:.6g}")
            else:
                cells.append(str(item))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def continuity_stats(timestamps: pd.Series) -> dict:
    """检查是否严格按 1 小时连续、无重复。"""
    ordered = pd.Series(timestamps).sort_values().reset_index(drop=True)
    steps = ordered.diff().dropna()
    hour = pd.Timedelta(hours=1)
    return {
        "rows": int(len(ordered)),
        "unique": int(ordered.nunique()),
        "duplicate_timestamps": int(ordered.duplicated().sum()),
        "start": ordered.iloc[0],
        "end": ordered.iloc[-1],
        "non_hourly_steps": int((steps != hour).sum()),
        "monotonic": bool(pd.Series(timestamps).is_monotonic_increasing),
    }


def drop_empty_and_constant(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """删除整列为空、或非空取值只有一个的字段，并记录原因。"""
    reasons = []
    keep = []
    for column in frame.columns:
        if column == "timestamp":
            keep.append(column)
            continue
        series = frame[column]
        missing = int(series.isna().sum())
        observed = series.dropna()
        distinct = int(observed.nunique())
        if missing == len(series):
            reasons.append(
                {
                    "字段": column,
                    "删除原因": "整列为空",
                    "缺失数量": missing,
                    "非空取值个数": 0,
                    "唯一非空值": "",
                }
            )
            continue
        if distinct <= 1:
            only = observed.iloc[0] if len(observed) else ""
            reasons.append(
                {
                    "字段": column,
                    "删除原因": "非空值没有变化，属于常量字段",
                    "缺失数量": missing,
                    "非空取值个数": distinct,
                    "唯一非空值": only,
                }
            )
            continue
        keep.append(column)
    return frame.loc[:, keep].copy(), pd.DataFrame(reasons)


def missing_flags(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """为仍有缺失的字段增加 0/1 标记，不改原值。"""
    flagged = frame.copy()
    created = []
    for column in columns:
        if column not in flagged.columns:
            continue
        if flagged[column].isna().any():
            flag = f"{column}_is_missing"
            flagged[flag] = flagged[column].isna().astype("int8")
            created.append(flag)
    return flagged, created


def varying_columns(frame: pd.DataFrame, keys: list[str], columns: list[str]) -> pd.DataFrame:
    """统计同一键下哪些字段出现了不同取值，用于解释重复原因。"""
    duplicate_rows = frame[frame.duplicated(keys, keep=False)]
    grouped = duplicate_rows.groupby(keys, sort=False)
    n_groups = int(duplicate_rows.groupby(keys).ngroups) if len(duplicate_rows) else 0
    rows = []
    for column in columns:
        if n_groups == 0:
            varied = 0
        else:
            varied = int((grouped[column].nunique(dropna=False) > 1).sum())
        rows.append({"字段": column, "取值不一致的城市-小时组数": varied, "重复组总数": n_groups})
    return pd.DataFrame(rows), duplicate_rows, n_groups


def join_unique(series: pd.Series) -> str:
    """同一城市同一小时的多个类别按字典序拼接，避免随便留一条。"""
    values = sorted({str(value) for value in series.dropna().unique()})
    return "|".join(values)


def circular_mean_degrees(degrees: pd.Series) -> float:
    """等权圆周均值。风向 0° 与 360° 是同一方向，不能直接算术平均。"""
    values = pd.to_numeric(degrees, errors="coerce").to_numpy(dtype=float)
    mask = np.isfinite(values)
    if not mask.any():
        return np.nan
    radians = np.deg2rad(values[mask])
    sin_mean = np.sin(radians).mean()
    cos_mean = np.cos(radians).mean()
    if sin_mean == 0.0 and cos_mean == 0.0:
        return np.nan
    return float(np.rad2deg(np.arctan2(sin_mean, cos_mean)) % 360.0)


def token_share(labels: pd.Series, token: str) -> float:
    """计算该小时中，天气类别集合包含某个现象的城市占比。"""
    if len(labels) == 0:
        return np.nan

    def contains(label: str) -> bool:
        return token in str(label).split("|")

    return float(labels.map(contains).mean())


def clean_energy(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """电力数据：统一时间、删空列和常量列、重命名，保留缺失。"""
    frame = raw.copy()
    rows_before = len(frame)
    frame["timestamp"] = to_utc(frame["time"])
    frame = frame.drop(columns=["time"])
    frame = frame.sort_values("timestamp").reset_index(drop=True)
    before_drop = continuity_stats(frame["timestamp"])
    missing_before = frame.isna().sum()

    cleaned, dropped = drop_empty_and_constant(frame)
    unknown = [col for col in cleaned.columns if col != "timestamp" and col not in ENERGY_RENAME]
    if unknown:
        raise RuntimeError(f"存在未登记的保留字段，请先补充映射：{unknown}")
    cleaned = cleaned.rename(columns=ENERGY_RENAME)
    renamed_columns = [ENERGY_RENAME[col] for col in ENERGY_RENAME if col in frame.columns]
    # 常量列已被删除，映射里若有被删字段不会出现在结果中。
    present = ["timestamp"] + [name for name in renamed_columns if name in cleaned.columns]
    cleaned = cleaned.loc[:, present]
    cleaned, flag_columns = missing_flags(
        cleaned, [col for col in cleaned.columns if col != "timestamp"]
    )

    # 目标字段的缺失数量必须与清洗前一致，确认没有被填充。
    target_check = {}
    reverse = {new: old for old, new in ENERGY_RENAME.items()}
    for target in TARGET_COLUMNS:
        original = reverse[target]
        after = int(cleaned[target].isna().sum())
        before = int(missing_before[original])
        if after != before:
            raise RuntimeError(f"{target} 缺失数量发生变化：{before} -> {after}")
        target_check[target] = after

    info = {
        "rows_before": rows_before,
        "rows_after": len(cleaned),
        "continuity": continuity_stats(cleaned["timestamp"]),
        "continuity_before_column_drop": before_drop,
        "dropped": dropped,
        "missing_before": missing_before,
        "flag_columns": flag_columns,
        "target_missing": target_check,
    }
    return cleaned, info


def clean_weather(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """气象数据：去空格、转 UTC、去完全重复，并让 timestamp + city_name 唯一。"""
    frame = raw.copy()
    rows_before = len(frame)
    stripped_rows = int((frame["city_name"] != frame["city_name"].str.strip()).sum())
    frame["city_name"] = frame["city_name"].str.strip()
    frame["timestamp"] = to_utc(frame["dt_iso"])
    frame = frame.drop(columns=["dt_iso"])

    exact_duplicates = int(frame.duplicated().sum())
    frame = frame.drop_duplicates().reset_index(drop=True)

    key = ["timestamp", "city_name"]
    vary_table, duplicate_rows, n_dup_groups = varying_columns(
        frame, key, WEATHER_NUMERIC + WEATHER_CATEGORY
    )
    extra_key_rows = int(frame.duplicated(key).sum())

    # 只把明显不可能的测量置空。同一重复组内这些数值原本一致，置空后仍然一致。
    pressure_invalid = int(
        ((frame["pressure"] < PRESSURE_MIN_HPA) | (frame["pressure"] > PRESSURE_MAX_HPA)).sum()
    )
    wind_invalid = int((frame["wind_speed"] > WIND_SPEED_MAX_MPS).sum())
    frame.loc[
        (frame["pressure"] < PRESSURE_MIN_HPA) | (frame["pressure"] > PRESSURE_MAX_HPA),
        "pressure",
    ] = np.nan
    frame.loc[frame["wind_speed"] > WIND_SPEED_MAX_MPS, "wind_speed"] = np.nan

    numeric = (
        frame.groupby(key, sort=True, as_index=False)[WEATHER_NUMERIC]
        .first()
    )
    categories = frame[key + ["weather_main"]].drop_duplicates()
    categories = (
        categories.sort_values("weather_main")
        .groupby(key, sort=True, as_index=False)["weather_main"]
        .agg(join_unique)
    )
    city_hour = numeric.merge(categories, on=key, how="left", validate="one_to_one")
    if city_hour.duplicated(key).any():
        raise RuntimeError("城市-小时聚合后键不唯一")

    # 开尔文转为摄氏度，只改变单位，不填补缺失。
    for source, target in (
        ("temp", "temp_c"),
        ("temp_min", "temp_min_c"),
        ("temp_max", "temp_max_c"),
    ):
        city_hour[target] = city_hour[source] - 273.15

    info = {
        "rows_before": rows_before,
        "stripped_rows": stripped_rows,
        "cities": sorted(frame["city_name"].unique().tolist()),
        "exact_duplicates": exact_duplicates,
        "rows_after_exact_dedup": len(frame),
        "extra_key_rows": extra_key_rows,
        "duplicate_groups": n_dup_groups,
        "duplicate_rows": len(duplicate_rows),
        "vary_table": vary_table,
        "pressure_invalid_rows": pressure_invalid,
        "wind_invalid_rows": wind_invalid,
        # 原始气压、风速没有缺失，聚合后的缺失就是被置空的无效值。
        "pressure_invalid_city_hours": int(city_hour["pressure"].isna().sum()),
        "wind_invalid_city_hours": int(city_hour["wind_speed"].isna().sum()),
        "city_hour_rows": len(city_hour),
        "city_hour_unique": not city_hour.duplicated(key).any(),
    }
    return city_hour, info


def aggregate_cities(city_hour: pd.DataFrame) -> pd.DataFrame:
    """五个城市等权合成全国小时气象。某个城市缺测时，只对有值的城市取平均。"""
    records = []
    for timestamp, group in city_hour.groupby("timestamp", sort=True):
        record = {
            "timestamp": timestamp,
            "wx_n_cities": int(group["city_name"].nunique()),
            "wx_temp_c_mean": group["temp_c"].mean(skipna=True),
            "wx_temp_c_min": group["temp_c"].min(skipna=True),
            "wx_temp_c_max": group["temp_c"].max(skipna=True),
            "wx_temp_min_c_mean": group["temp_min_c"].mean(skipna=True),
            "wx_temp_max_c_mean": group["temp_max_c"].mean(skipna=True),
            "wx_humidity_mean": group["humidity"].mean(skipna=True),
            "wx_pressure_hpa_mean": group["pressure"].mean(skipna=True),
            "wx_n_cities_pressure": int(group["pressure"].notna().sum()),
            "wx_wind_speed_mean": group["wind_speed"].mean(skipna=True),
            "wx_n_cities_wind_speed": int(group["wind_speed"].notna().sum()),
            "wx_wind_deg_mean": circular_mean_degrees(group["wind_deg"]),
            "wx_clouds_mean": group["clouds_all"].mean(skipna=True),
            "wx_rain_1h_mean": group["rain_1h"].mean(skipna=True),
            "wx_rain_3h_mean": group["rain_3h"].mean(skipna=True),
            "wx_snow_3h_mean": group["snow_3h"].mean(skipna=True),
        }
        for token in SHARE_TOKENS:
            record[f"wx_share_{token}"] = token_share(group["weather_main"], token)
        records.append(record)
    hourly = pd.DataFrame.from_records(records)
    if hourly["timestamp"].duplicated().any():
        raise RuntimeError("城市聚合后时间戳不唯一")
    return hourly


def merge_sources(energy: pd.DataFrame, weather_hourly: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """以电力小时表为主表左连接气象。连接失败时保留电力行，气象留空。"""
    rows_before = len(energy)
    merged = energy.merge(weather_hourly, on="timestamp", how="left", validate="one_to_one")
    if len(merged) != rows_before:
        raise RuntimeError(f"左连接改变了行数：{rows_before} -> {len(merged)}")
    if merged["timestamp"].duplicated().any():
        raise RuntimeError("融合后时间戳不唯一")
    if not merged["timestamp"].is_monotonic_increasing:
        raise RuntimeError("融合后时间未保持升序")

    matched = int(merged["wx_n_cities"].notna().sum())
    info = {
        "rows_before": rows_before,
        "rows_after": len(merged),
        "matched_hours": matched,
        "match_rate": matched / rows_before if rows_before else np.nan,
        "continuity": continuity_stats(merged["timestamp"]),
        "weather_only_hours": int(
            (~weather_hourly["timestamp"].isin(energy["timestamp"])).sum()
        ),
    }
    return merged, info


def na_count_table(frame: pd.DataFrame) -> pd.DataFrame:
    """输出全部字段的缺失数量，供报告核对。"""
    missing = frame.isna().sum()
    table = pd.DataFrame({"缺失数量": missing.astype(int), "缺失比例": missing / len(frame)})
    table.index.name = "字段"
    return table


def build_report(
    energy_hash_before: str,
    weather_hash_before: str,
    energy_hash_after: str,
    weather_hash_after: str,
    energy_info: dict,
    weather_info: dict,
    weather_hourly: pd.DataFrame,
    merged: pd.DataFrame,
    merge_info: dict,
) -> str:
    """用本次运行得到的统计量编写中文报告。"""
    continuity = merge_info["continuity"]
    city_counts = (
        weather_hourly["wx_n_cities"].value_counts().sort_index().rename("小时数").to_frame()
    )
    city_counts.index.name = "参与聚合的城市数"
    dropped = energy_info["dropped"].copy()
    mapping_rows = []
    for original, renamed in ENERGY_RENAME.items():
        if renamed in merged.columns:
            if renamed in TARGET_COLUMNS:
                role = "事后观测目标"
            elif renamed in DAY_AHEAD_COLUMNS:
                role = "日前预测或日前出清"
            else:
                role = "事后实际出力"
            mapping_rows.append({"原始字段": original, "清洗后字段": renamed, "角色": role})
    mapping = pd.DataFrame(mapping_rows)

    weather_feature_notes = pd.DataFrame(
        [
            ["wx_temp_c_mean / wx_temp_c_min / wx_temp_c_max", "五城气温（°C）等权均值，以及五城之间的最小、最大"],
            ["wx_temp_min_c_mean / wx_temp_max_c_mean", "各城市自身 temp_min、temp_max 转摄氏度后的等权均值"],
            ["wx_humidity_mean", "五城相对湿度等权均值"],
            ["wx_pressure_hpa_mean", "五城有效气压等权均值；无效气压不参与"],
            ["wx_wind_speed_mean", "五城有效风速等权均值"],
            ["wx_wind_deg_mean", "五城风向的等权圆周均值，单位度"],
            ["wx_clouds_mean", "五城云量等权均值"],
            ["wx_rain_1h_mean / wx_rain_3h_mean / wx_snow_3h_mean", "降水、降雪的五城等权均值"],
            ["wx_share_*", "该天气现象出现在城市类别集合中的城市占比"],
            ["wx_n_cities", "该小时有气象记录的城市数"],
            ["wx_n_cities_pressure / wx_n_cities_wind_speed", "气压、风速在剔除无效值后仍有观测的城市数"],
        ],
        columns=["字段", "含义"],
    )

    lines = [
        "# 数据清洗与融合报告",
        "",
        "本报告由 `scripts/preprocess_data.py` 在本次运行中生成。原始 CSV 只读，没有插值，也没有用未来数据填补历史缺失。",
        "",
        "## 原始文件",
        "",
        f"- `data/raw/energy_dataset.csv` MD5 运行前 `{energy_hash_before}`，运行后 `{energy_hash_after}`。",
        f"- `data/raw/weather_features.csv` MD5 运行前 `{weather_hash_before}`，运行后 `{weather_hash_after}`。",
        f"- 原始文件是否改动：{'否' if energy_hash_before == energy_hash_after and weather_hash_before == weather_hash_after else '是'}。",
        "",
        "## 电力数据",
        "",
        f"- 清洗前行数：{energy_info['rows_before']}",
        f"- 清洗后行数：{energy_info['rows_after']}",
        f"- 时间字段由 `time` 转为 UTC 的 `timestamp`，并按时间升序排列。",
        f"- 起始：{continuity['start']}",
        f"- 结束：{continuity['end']}",
        f"- 唯一时间戳：{continuity['unique']}",
        f"- 重复时间戳：{continuity['duplicate_timestamps']}",
        f"- 非 1 小时间隔的步数：{continuity['non_hourly_steps']}",
        "",
        "删除的字段：",
        "",
        markdown_table(dropped),
        "",
        "保留字段的重命名和角色：",
        "",
        markdown_table(mapping),
        "",
        "缺失标记只加在清洗后仍然存在缺失的电力字段上，取值为 1 表示该小时原始值缺失。数值本身保持缺失。",
        "",
        "新增标记：" + ("、".join(f"`{name}`" for name in energy_info["flag_columns"]) or "无"),
        "",
        "预测目标缺失数量（清洗前后相同）：",
        "",
    ]
    for target, count in energy_info["target_missing"].items():
        lines.append(f"- `{target}`：{count}")
    lines.extend(
        [
            "",
            "## 气象数据",
            "",
            f"- 清洗前行数：{weather_info['rows_before']}",
            f"- 城市名首尾有空白、被 `str.strip()` 处理的行数：{weather_info['stripped_rows']}",
            f"- 清理后的城市：{'、'.join(weather_info['cities'])}",
            f"- 完全重复行删除数量：{weather_info['exact_duplicates']}",
            f"- 删除完全重复行后的行数：{weather_info['rows_after_exact_dedup']}",
            f"- 同一 `timestamp` + `city_name` 的额外重复行：{weather_info['extra_key_rows']}",
            f"- 涉及的城市-小时组数：{weather_info['duplicate_groups']}",
            f"- 这些组里的行数：{weather_info['duplicate_rows']}",
            "",
            "同一城市、同一小时内，各字段取值不一致的组数如下。数值字段为 0 表示重复不是由测量值冲突造成的。",
            "",
            markdown_table(weather_info["vary_table"]),
            "",
            "重复原因：同一城市同一小时的气温、湿度、风速、风向、气压、降水和云量完全相同，变化的是 `weather_id`、`weather_main`、`weather_description`、`weather_icon`。这是一条小时观测附带了多个天气现象标签，不是两条互相矛盾的气象测量。",
            "",
            "处理方式：",
            "",
            "- 数值字段在组内取值相同，保留该值（实现上使用 `first`，与组内均值等价）。",
            "- 风向在城市内部没有冲突；五个城市合成时再做等权圆周均值，避免 0° 与 360° 被算术平均拉到错误方向。",
            "- 类别字段不选取任意一条。`weather_main` 保留该小时该城市的全部不重复标签，按字母排序后用 `|` 连接。",
            f"- 气压不在 [{PRESSURE_MIN_HPA}, {PRESSURE_MAX_HPA}] hPa 的原始行数：{weather_info['pressure_invalid_rows']}，对应城市-小时数：{weather_info['pressure_invalid_city_hours']}。这些值置为缺失，不填补。",
            f"- 风速大于 {WIND_SPEED_MAX_MPS:g} m/s 的原始行数：{weather_info['wind_invalid_rows']}，对应城市-小时数：{weather_info['wind_invalid_city_hours']}。这些值置为缺失，不填补。",
            f"- 城市-小时结果行数：{weather_info['city_hour_rows']}",
            f"- `timestamp` + `city_name` 是否唯一：{'是' if weather_info['city_hour_unique'] else '否'}。",
            "",
            "## 五城等权聚合",
            "",
            "每个小时对有记录的城市做等权平均，不按城市人口或电量加权。气温先由开尔文减去 273.15 转为摄氏度。某个城市的气压或风速被置空时，该城市不进入对应变量的平均，并在城市计数字段中反映。",
            "",
            markdown_table(weather_feature_notes),
            "",
            f"- 聚合后行数：{len(weather_hourly)}",
            f"- 聚合后唯一时间戳：{weather_hourly['timestamp'].nunique()}",
            "",
            "每个小时参与聚合的城市数：",
            "",
            markdown_table(city_counts),
            "",
            "## 融合结果",
            "",
            f"- 主表为电力数据，按 `timestamp` 左连接气象聚合表。",
            f"- 连接前电力行数：{merge_info['rows_before']}",
            f"- 连接后行数：{merge_info['rows_after']}",
            f"- 行数是否一致：{'是' if merge_info['rows_before'] == merge_info['rows_after'] else '否'}。",
            f"- 气象匹配上的小时数：{merge_info['matched_hours']}",
            f"- 匹配率：{merge_info['match_rate']:.4%}",
            f"- 只出现在气象表、电力表中没有的小时数：{merge_info['weather_only_hours']}",
            f"- 融合后重复时间戳：{continuity['duplicate_timestamps']}",
            f"- 融合后非 1 小时间隔步数：{continuity['non_hourly_steps']}",
            f"- 输出文件：`data/processed/merged_energy_weather.csv`",
            "",
            "融合后各字段缺失：",
            "",
            markdown_table(na_count_table(merged)),
            "",
            "## 观测值、预测值与泄漏风险",
            "",
            "字段分三类，后续做日前预测时不能混用。",
            "",
            "**事后才能观测到的预测目标**",
            "",
            "- `load_actual`、`price_actual` 是实际负荷和实际电价。它们是监督标签。",
            "- 这两个字段的缺失没有被填充。当前 `price_actual` 没有缺失，`load_actual` 的缺失小时不能拿未来小时的负荷补上。",
            "",
            "**同一小时的实际出力**",
            "",
            "、".join(f"`{name}`" for name in OBSERVED_GENERATION),
            "",
            "这些是发电实绩。做日前负荷或日前现货电价预测时，同一小时的实绩尚未发生，不能当作特征。若要使用，只能使用严格早于预测时刻的滞后值。",
            "",
            "**日前已经形成的预测或价格**",
            "",
            "、".join(f"`{name}`" for name in DAY_AHEAD_COLUMNS),
            "",
            "- `load_forecast`、`solar_day_ahead`、`wind_onshore_day_ahead` 是日前预测，不是实测。",
            "- `price_day_ahead` 是日前市场出清价格，不是实际电价。若建模目标是 `price_actual`，它在出清之后可知；若建模目标是日前价格本身，它就是标签，不能再作为特征。",
            "",
            "**气象字段**",
            "",
            "本次融合的 `wx_*` 来自历史气象观测（及其中的天气现象标签），不是气象预报。在事后分析中它们与负荷、电价时间对齐；在真实的日前预测时点，同一小时的气象观测还不存在。日前模型应使用更早时刻的气象，或单独的气象预报，不能直接使用同一 `timestamp` 的 `wx_*`。",
            "",
            "## 本阶段没有做的处理",
            "",
            "- 没有修改 `data/raw` 中的原始 CSV。",
            "- 没有使用线性插值、双向插值、前向填充或后向填充。",
            "- 没有删除负荷或电价缺失的小时。",
            "- 没有划分训练集、验证集或测试集。",
            "- 没有训练模型，也没有编写前端。",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    energy_hash_before = file_md5(ENERGY_PATH)
    weather_hash_before = file_md5(WEATHER_PATH)

    energy_raw = read_raw(ENERGY_PATH)
    weather_raw = read_raw(WEATHER_PATH)
    energy, energy_info = clean_energy(energy_raw)
    city_hour, weather_info = clean_weather(weather_raw)
    weather_hourly = aggregate_cities(city_hour)
    merged, merge_info = merge_sources(energy, weather_hourly)

    if not str(OUTPUT_PATH.resolve()).startswith(str(PROCESSED_DIR.resolve())):
        raise RuntimeError("输出路径不在 data/processed 内")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    merged.to_csv(OUTPUT_PATH, index=False)

    energy_hash_after = file_md5(ENERGY_PATH)
    weather_hash_after = file_md5(WEATHER_PATH)
    if energy_hash_before != energy_hash_after or weather_hash_before != weather_hash_after:
        raise RuntimeError("原始 CSV 的摘要发生变化")

    report = build_report(
        energy_hash_before,
        weather_hash_before,
        energy_hash_after,
        weather_hash_after,
        energy_info,
        weather_info,
        weather_hourly,
        merged,
        merge_info,
    )
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8")

    print("energy_rows", energy_info["rows_before"], "->", energy_info["rows_after"])
    print("dropped_columns", energy_info["dropped"]["字段"].tolist())
    print("flags", energy_info["flag_columns"])
    print("target_missing", energy_info["target_missing"])
    print("weather_exact_dups", weather_info["exact_duplicates"])
    print("weather_key_extra", weather_info["extra_key_rows"], "groups", weather_info["duplicate_groups"])
    print("city_hour", weather_info["city_hour_rows"], "unique", weather_info["city_hour_unique"])
    print("hourly_weather", len(weather_hourly), "unique_ts", weather_hourly["timestamp"].nunique())
    print("n_cities_counts", weather_hourly["wx_n_cities"].value_counts().sort_index().to_dict())
    print("merged_rows", merge_info["rows_after"], "match_rate", round(merge_info["match_rate"], 6))
    print("continuity_bad_steps", merge_info["continuity"]["non_hourly_steps"])
    print("output", OUTPUT_PATH)
    print("report", REPORT_PATH)
    print("raw_unchanged", True)


if __name__ == "__main__":
    main()
