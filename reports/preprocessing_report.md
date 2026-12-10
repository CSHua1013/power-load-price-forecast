# 数据清洗与融合报告

本报告由 `scripts/preprocess_data.py` 在本次运行中生成。原始 CSV 只读，没有插值，也没有用未来数据填补历史缺失。

## 原始文件

- `data/raw/energy_dataset.csv` MD5 运行前 `63afe36eed077c06fe342a7274d0e2e3`，运行后 `63afe36eed077c06fe342a7274d0e2e3`。
- `data/raw/weather_features.csv` MD5 运行前 `88e107d38ff66af919e781d339314cfe`，运行后 `88e107d38ff66af919e781d339314cfe`。
- 原始文件是否改动：否。

## 电力数据

- 清洗前行数：35064
- 清洗后行数：35064
- 时间字段由 `time` 转为 UTC 的 `timestamp`，并按时间升序排列。
- 起始：2014-12-31 23:00:00+00:00
- 结束：2018-12-31 22:00:00+00:00
- 唯一时间戳：35064
- 重复时间戳：0
- 非 1 小时间隔的步数：0

删除的字段：

| 字段 | 删除原因 | 缺失数量 | 非空取值个数 | 唯一非空值 |
| --- | --- | --- | --- | --- |
| generation fossil coal-derived gas | 非空值没有变化，属于常量字段 | 18 | 1 | 0 |
| generation fossil oil shale | 非空值没有变化，属于常量字段 | 18 | 1 | 0 |
| generation fossil peat | 非空值没有变化，属于常量字段 | 18 | 1 | 0 |
| generation geothermal | 非空值没有变化，属于常量字段 | 18 | 1 | 0 |
| generation hydro pumped storage aggregated | 整列为空 | 35064 | 0 |  |
| generation marine | 非空值没有变化，属于常量字段 | 19 | 1 | 0 |
| generation wind offshore | 非空值没有变化，属于常量字段 | 18 | 1 | 0 |
| forecast wind offshore eday ahead | 整列为空 | 35064 | 0 |  |

保留字段的重命名和角色：

| 原始字段 | 清洗后字段 | 角色 |
| --- | --- | --- |
| total load actual | load_actual | 事后观测目标 |
| total load forecast | load_forecast | 日前预测或日前出清 |
| price actual | price_actual | 事后观测目标 |
| price day ahead | price_day_ahead | 日前预测或日前出清 |
| generation biomass | generation_biomass | 事后实际出力 |
| generation fossil brown coal/lignite | generation_lignite | 事后实际出力 |
| generation fossil gas | generation_gas | 事后实际出力 |
| generation fossil hard coal | generation_hard_coal | 事后实际出力 |
| generation fossil oil | generation_oil | 事后实际出力 |
| generation hydro pumped storage consumption | hydro_pumped_consumption | 事后实际出力 |
| generation hydro run-of-river and poundage | hydro_run_of_river | 事后实际出力 |
| generation hydro water reservoir | hydro_reservoir | 事后实际出力 |
| generation nuclear | generation_nuclear | 事后实际出力 |
| generation other | generation_other | 事后实际出力 |
| generation other renewable | generation_other_renewable | 事后实际出力 |
| generation solar | solar | 事后实际出力 |
| generation waste | generation_waste | 事后实际出力 |
| generation wind onshore | wind_onshore | 事后实际出力 |
| forecast solar day ahead | solar_day_ahead | 日前预测或日前出清 |
| forecast wind onshore day ahead | wind_onshore_day_ahead | 日前预测或日前出清 |

缺失标记只加在清洗后仍然存在缺失的电力字段上，取值为 1 表示该小时原始值缺失。数值本身保持缺失。

新增标记：`load_actual_is_missing`、`generation_biomass_is_missing`、`generation_lignite_is_missing`、`generation_gas_is_missing`、`generation_hard_coal_is_missing`、`generation_oil_is_missing`、`hydro_pumped_consumption_is_missing`、`hydro_run_of_river_is_missing`、`hydro_reservoir_is_missing`、`generation_nuclear_is_missing`、`generation_other_is_missing`、`generation_other_renewable_is_missing`、`solar_is_missing`、`generation_waste_is_missing`、`wind_onshore_is_missing`

预测目标缺失数量（清洗前后相同）：

- `load_actual`：36
- `price_actual`：0

## 气象数据

- 清洗前行数：178396
- 城市名首尾有空白、被 `str.strip()` 处理的行数：35476
- 清理后的城市：Barcelona、Bilbao、Madrid、Seville、Valencia
- 完全重复行删除数量：21
- 删除完全重复行后的行数：178375
- 同一 `timestamp` + `city_name` 的额外重复行：3055
- 涉及的城市-小时组数：2777
- 这些组里的行数：5832

同一城市、同一小时内，各字段取值不一致的组数如下。数值字段为 0 表示重复不是由测量值冲突造成的。

| 字段 | 取值不一致的城市-小时组数 | 重复组总数 |
| --- | --- | --- |
| temp | 0 | 2777 |
| temp_min | 0 | 2777 |
| temp_max | 0 | 2777 |
| pressure | 0 | 2777 |
| humidity | 0 | 2777 |
| wind_speed | 0 | 2777 |
| wind_deg | 0 | 2777 |
| rain_1h | 0 | 2777 |
| rain_3h | 0 | 2777 |
| snow_3h | 0 | 2777 |
| clouds_all | 0 | 2777 |
| weather_id | 2777 | 2777 |
| weather_main | 2777 | 2777 |
| weather_description | 2777 | 2777 |
| weather_icon | 2032 | 2777 |

重复原因：同一城市同一小时的气温、湿度、风速、风向、气压、降水和云量完全相同，变化的是 `weather_id`、`weather_main`、`weather_description`、`weather_icon`。这是一条小时观测附带了多个天气现象标签，不是两条互相矛盾的气象测量。

处理方式：

- 数值字段在组内取值相同，保留该值（实现上使用 `first`，与组内均值等价）。
- 风向在城市内部没有冲突；五个城市合成时再做等权圆周均值，避免 0° 与 360° 被算术平均拉到错误方向。
- 类别字段不选取任意一条。`weather_main` 保留该小时该城市的全部不重复标签，按字母排序后用 `|` 连接。
- 气压不在 [900, 1100] hPa 的原始行数：48，对应城市-小时数：48。这些值置为缺失，不填补。
- 风速大于 40 m/s 的原始行数：4，对应城市-小时数：4。这些值置为缺失，不填补。
- 城市-小时结果行数：175320
- `timestamp` + `city_name` 是否唯一：是。

## 五城等权聚合

每个小时对有记录的城市做等权平均，不按城市人口或电量加权。气温先由开尔文减去 273.15 转为摄氏度。某个城市的气压或风速被置空时，该城市不进入对应变量的平均，并在城市计数字段中反映。

| 字段 | 含义 |
| --- | --- |
| wx_temp_c_mean / wx_temp_c_min / wx_temp_c_max | 五城气温（°C）等权均值，以及五城之间的最小、最大 |
| wx_temp_min_c_mean / wx_temp_max_c_mean | 各城市自身 temp_min、temp_max 转摄氏度后的等权均值 |
| wx_humidity_mean | 五城相对湿度等权均值 |
| wx_pressure_hpa_mean | 五城有效气压等权均值；无效气压不参与 |
| wx_wind_speed_mean | 五城有效风速等权均值 |
| wx_wind_deg_mean | 五城风向的等权圆周均值，单位度 |
| wx_clouds_mean | 五城云量等权均值 |
| wx_rain_1h_mean / wx_rain_3h_mean / wx_snow_3h_mean | 降水、降雪的五城等权均值 |
| wx_share_* | 该天气现象出现在城市类别集合中的城市占比 |
| wx_n_cities | 该小时有气象记录的城市数 |
| wx_n_cities_pressure / wx_n_cities_wind_speed | 气压、风速在剔除无效值后仍有观测的城市数 |

- 聚合后行数：35064
- 聚合后唯一时间戳：35064

每个小时参与聚合的城市数：

| 参与聚合的城市数 | 小时数 |
| --- | --- |
| 5 | 35064 |

## 融合结果

- 主表为电力数据，按 `timestamp` 左连接气象聚合表。
- 连接前电力行数：35064
- 连接后行数：35064
- 行数是否一致：是。
- 气象匹配上的小时数：35064
- 匹配率：100.0000%
- 只出现在气象表、电力表中没有的小时数：0
- 融合后重复时间戳：0
- 融合后非 1 小时间隔步数：0
- 输出文件：`data/processed/merged_energy_weather.csv`

融合后各字段缺失：

| 字段 | 缺失数量 | 缺失比例 |
| --- | --- | --- |
| timestamp | 0 | 0 |
| load_actual | 36 | 0.00102669 |
| load_forecast | 0 | 0 |
| price_actual | 0 | 0 |
| price_day_ahead | 0 | 0 |
| generation_biomass | 19 | 0.000541866 |
| generation_lignite | 18 | 0.000513347 |
| generation_gas | 18 | 0.000513347 |
| generation_hard_coal | 18 | 0.000513347 |
| generation_oil | 19 | 0.000541866 |
| hydro_pumped_consumption | 19 | 0.000541866 |
| hydro_run_of_river | 19 | 0.000541866 |
| hydro_reservoir | 18 | 0.000513347 |
| generation_nuclear | 17 | 0.000484828 |
| generation_other | 18 | 0.000513347 |
| generation_other_renewable | 18 | 0.000513347 |
| solar | 18 | 0.000513347 |
| generation_waste | 19 | 0.000541866 |
| wind_onshore | 18 | 0.000513347 |
| solar_day_ahead | 0 | 0 |
| wind_onshore_day_ahead | 0 | 0 |
| load_actual_is_missing | 0 | 0 |
| generation_biomass_is_missing | 0 | 0 |
| generation_lignite_is_missing | 0 | 0 |
| generation_gas_is_missing | 0 | 0 |
| generation_hard_coal_is_missing | 0 | 0 |
| generation_oil_is_missing | 0 | 0 |
| hydro_pumped_consumption_is_missing | 0 | 0 |
| hydro_run_of_river_is_missing | 0 | 0 |
| hydro_reservoir_is_missing | 0 | 0 |
| generation_nuclear_is_missing | 0 | 0 |
| generation_other_is_missing | 0 | 0 |
| generation_other_renewable_is_missing | 0 | 0 |
| solar_is_missing | 0 | 0 |
| generation_waste_is_missing | 0 | 0 |
| wind_onshore_is_missing | 0 | 0 |
| wx_n_cities | 0 | 0 |
| wx_temp_c_mean | 0 | 0 |
| wx_temp_c_min | 0 | 0 |
| wx_temp_c_max | 0 | 0 |
| wx_temp_min_c_mean | 0 | 0 |
| wx_temp_max_c_mean | 0 | 0 |
| wx_humidity_mean | 0 | 0 |
| wx_pressure_hpa_mean | 0 | 0 |
| wx_n_cities_pressure | 0 | 0 |
| wx_wind_speed_mean | 0 | 0 |
| wx_n_cities_wind_speed | 0 | 0 |
| wx_wind_deg_mean | 0 | 0 |
| wx_clouds_mean | 0 | 0 |
| wx_rain_1h_mean | 0 | 0 |
| wx_rain_3h_mean | 0 | 0 |
| wx_snow_3h_mean | 0 | 0 |
| wx_share_clear | 0 | 0 |
| wx_share_clouds | 0 | 0 |
| wx_share_rain | 0 | 0 |
| wx_share_drizzle | 0 | 0 |
| wx_share_snow | 0 | 0 |
| wx_share_thunderstorm | 0 | 0 |

## 观测值、预测值与泄漏风险

字段分三类，后续做日前预测时不能混用。

**事后才能观测到的预测目标**

- `load_actual`、`price_actual` 是实际负荷和实际电价。它们是监督标签。
- 这两个字段的缺失没有被填充。当前 `price_actual` 没有缺失，`load_actual` 的缺失小时不能拿未来小时的负荷补上。

**同一小时的实际出力**

`generation_biomass`、`generation_lignite`、`generation_gas`、`generation_hard_coal`、`generation_oil`、`hydro_pumped_consumption`、`hydro_run_of_river`、`hydro_reservoir`、`generation_nuclear`、`generation_other`、`generation_other_renewable`、`solar`、`generation_waste`、`wind_onshore`

这些是发电实绩。做日前负荷或日前现货电价预测时，同一小时的实绩尚未发生，不能当作特征。若要使用，只能使用严格早于预测时刻的滞后值。

**日前已经形成的预测或价格**

`load_forecast`、`price_day_ahead`、`solar_day_ahead`、`wind_onshore_day_ahead`

- `load_forecast`、`solar_day_ahead`、`wind_onshore_day_ahead` 是日前预测，不是实测。
- `price_day_ahead` 是日前市场出清价格，不是实际电价。若建模目标是 `price_actual`，它在出清之后可知；若建模目标是日前价格本身，它就是标签，不能再作为特征。

**气象字段**

本次融合的 `wx_*` 来自历史气象观测（及其中的天气现象标签），不是气象预报。在事后分析中它们与负荷、电价时间对齐；在真实的日前预测时点，同一小时的气象观测还不存在。日前模型应使用更早时刻的气象，或单独的气象预报，不能直接使用同一 `timestamp` 的 `wx_*`。

## 本阶段没有做的处理

- 没有修改 `data/raw` 中的原始 CSV。
- 没有使用线性插值、双向插值、前向填充或后向填充。
- 没有删除负荷或电价缺失的小时。
- 没有划分训练集、验证集或测试集。
- 没有训练模型，也没有编写前端。
