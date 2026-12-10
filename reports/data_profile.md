# 数据检查报告

本报告由 `scripts/inspect_data.py` 读取原始 CSV 后自动生成，数值均来自本次运行，未做清洗或改写。

## 检查对象

- 电力数据：`data/raw/energy_dataset.csv`（西班牙电力市场小时发电、负荷与电价）
- 气象数据：`data/raw/weather_features.csv`（西班牙五座城市的小时气象）
- Pandas 2.2.2，NumPy 1.26.4

## 电力数据 energy_dataset

- 文件：`data/raw/energy_dataset.csv`
- 行数：35064
- 列数：29
- 时间字段：`time`
- 时间范围（UTC）：2014-12-31T23:00:00+00:00 至 2018-12-31T22:00:00+00:00
- 完全重复行数量：0
- 时间字段重复行数量（不含首次出现）：0

### 字段名称

`time`、`generation biomass`、`generation fossil brown coal/lignite`、`generation fossil coal-derived gas`、`generation fossil gas`、`generation fossil hard coal`、`generation fossil oil`、`generation fossil oil shale`、`generation fossil peat`、`generation geothermal`、`generation hydro pumped storage aggregated`、`generation hydro pumped storage consumption`、`generation hydro run-of-river and poundage`、`generation hydro water reservoir`、`generation marine`、`generation nuclear`、`generation other`、`generation other renewable`、`generation solar`、`generation waste`、`generation wind offshore`、`generation wind onshore`、`forecast solar day ahead`、`forecast wind offshore eday ahead`、`forecast wind onshore day ahead`、`total load forecast`、`total load actual`、`price day ahead`、`price actual`

### 前五条数据

```text
                     time  generation biomass  generation fossil brown coal/lignite  generation fossil coal-derived gas  generation fossil gas  generation fossil hard coal  generation fossil oil  generation fossil oil shale  generation fossil peat  generation geothermal  generation hydro pumped storage aggregated  generation hydro pumped storage consumption  generation hydro run-of-river and poundage  generation hydro water reservoir  generation marine  generation nuclear  generation other  generation other renewable  generation solar  generation waste  generation wind offshore  generation wind onshore  forecast solar day ahead  forecast wind offshore eday ahead  forecast wind onshore day ahead  total load forecast  total load actual  price day ahead  price actual
2015-01-01 00:00:00+01:00               447.0                                 329.0                                 0.0                 4844.0                       4821.0                  162.0                          0.0                     0.0                    0.0                                         NaN                                        863.0                                      1051.0                            1899.0                0.0              7096.0              43.0                        73.0              49.0             196.0                       0.0                   6378.0                      17.0                                NaN                           6436.0              26118.0            25385.0            50.10         65.41
2015-01-01 01:00:00+01:00               449.0                                 328.0                                 0.0                 5196.0                       4755.0                  158.0                          0.0                     0.0                    0.0                                         NaN                                        920.0                                      1009.0                            1658.0                0.0              7096.0              43.0                        71.0              50.0             195.0                       0.0                   5890.0                      16.0                                NaN                           5856.0              24934.0            24382.0            48.10         64.92
2015-01-01 02:00:00+01:00               448.0                                 323.0                                 0.0                 4857.0                       4581.0                  157.0                          0.0                     0.0                    0.0                                         NaN                                       1164.0                                       973.0                            1371.0                0.0              7099.0              43.0                        73.0              50.0             196.0                       0.0                   5461.0                       8.0                                NaN                           5454.0              23515.0            22734.0            47.33         64.48
2015-01-01 03:00:00+01:00               438.0                                 254.0                                 0.0                 4314.0                       4131.0                  160.0                          0.0                     0.0                    0.0                                         NaN                                       1503.0                                       949.0                             779.0                0.0              7098.0              43.0                        75.0              50.0             191.0                       0.0                   5238.0                       2.0                                NaN                           5151.0              22642.0            21286.0            42.27         59.32
2015-01-01 04:00:00+01:00               428.0                                 187.0                                 0.0                 4130.0                       3840.0                  156.0                          0.0                     0.0                    0.0                                         NaN                                       1826.0                                       953.0                             720.0                0.0              7097.0              43.0                        74.0              42.0             189.0                       0.0                   4935.0                       9.0                                NaN                           4861.0              21785.0            20264.0            38.41         56.04
```

### 字段数据类型

| 字段 | 数据类型 |
| --- | --- |
| time | object |
| generation biomass | float64 |
| generation fossil brown coal/lignite | float64 |
| generation fossil coal-derived gas | float64 |
| generation fossil gas | float64 |
| generation fossil hard coal | float64 |
| generation fossil oil | float64 |
| generation fossil oil shale | float64 |
| generation fossil peat | float64 |
| generation geothermal | float64 |
| generation hydro pumped storage aggregated | float64 |
| generation hydro pumped storage consumption | float64 |
| generation hydro run-of-river and poundage | float64 |
| generation hydro water reservoir | float64 |
| generation marine | float64 |
| generation nuclear | float64 |
| generation other | float64 |
| generation other renewable | float64 |
| generation solar | float64 |
| generation waste | float64 |
| generation wind offshore | float64 |
| generation wind onshore | float64 |
| forecast solar day ahead | float64 |
| forecast wind offshore eday ahead | float64 |
| forecast wind onshore day ahead | float64 |
| total load forecast | float64 |
| total load actual | float64 |
| price day ahead | float64 |
| price actual | float64 |

### 缺失值

| 字段 | 缺失数量 | 缺失比例 |
| --- | --- | --- |
| time | 0 | 0.0000% |
| generation biomass | 19 | 0.0542% |
| generation fossil brown coal/lignite | 18 | 0.0513% |
| generation fossil coal-derived gas | 18 | 0.0513% |
| generation fossil gas | 18 | 0.0513% |
| generation fossil hard coal | 18 | 0.0513% |
| generation fossil oil | 19 | 0.0542% |
| generation fossil oil shale | 18 | 0.0513% |
| generation fossil peat | 18 | 0.0513% |
| generation geothermal | 18 | 0.0513% |
| generation hydro pumped storage aggregated | 35064 | 100.0000% |
| generation hydro pumped storage consumption | 19 | 0.0542% |
| generation hydro run-of-river and poundage | 19 | 0.0542% |
| generation hydro water reservoir | 18 | 0.0513% |
| generation marine | 19 | 0.0542% |
| generation nuclear | 17 | 0.0485% |
| generation other | 18 | 0.0513% |
| generation other renewable | 18 | 0.0513% |
| generation solar | 18 | 0.0513% |
| generation waste | 19 | 0.0542% |
| generation wind offshore | 18 | 0.0513% |
| generation wind onshore | 18 | 0.0513% |
| forecast solar day ahead | 0 | 0.0000% |
| forecast wind offshore eday ahead | 35064 | 100.0000% |
| forecast wind onshore day ahead | 0 | 0.0000% |
| total load forecast | 0 | 0.0000% |
| total load actual | 36 | 0.1027% |
| price day ahead | 0 | 0.0000% |
| price actual | 0 | 0.0000% |

## 气象数据 weather_features

- 文件：`data/raw/weather_features.csv`
- 行数：178396
- 列数：17
- 时间字段：`dt_iso`
- 时间范围（UTC）：2014-12-31T23:00:00+00:00 至 2018-12-31T22:00:00+00:00
- 完全重复行数量：21
- 时间字段重复行数量（不含首次出现）：143332

### 字段名称

`dt_iso`、`city_name`、`temp`、`temp_min`、`temp_max`、`pressure`、`humidity`、`wind_speed`、`wind_deg`、`rain_1h`、`rain_3h`、`snow_3h`、`clouds_all`、`weather_id`、`weather_main`、`weather_description`、`weather_icon`

### 前五条数据

```text
                   dt_iso city_name    temp  temp_min  temp_max  pressure  humidity  wind_speed  wind_deg  rain_1h  rain_3h  snow_3h  clouds_all  weather_id weather_main weather_description weather_icon
2015-01-01 00:00:00+01:00  Valencia 270.475   270.475   270.475      1001        77           1        62      0.0      0.0      0.0           0         800        clear        sky is clear          01n
2015-01-01 01:00:00+01:00  Valencia 270.475   270.475   270.475      1001        77           1        62      0.0      0.0      0.0           0         800        clear        sky is clear          01n
2015-01-01 02:00:00+01:00  Valencia 269.686   269.686   269.686      1002        78           0        23      0.0      0.0      0.0           0         800        clear        sky is clear          01n
2015-01-01 03:00:00+01:00  Valencia 269.686   269.686   269.686      1002        78           0        23      0.0      0.0      0.0           0         800        clear        sky is clear          01n
2015-01-01 04:00:00+01:00  Valencia 269.686   269.686   269.686      1002        78           0        23      0.0      0.0      0.0           0         800        clear        sky is clear          01n
```

### 字段数据类型

| 字段 | 数据类型 |
| --- | --- |
| dt_iso | object |
| city_name | object |
| temp | float64 |
| temp_min | float64 |
| temp_max | float64 |
| pressure | int64 |
| humidity | int64 |
| wind_speed | int64 |
| wind_deg | int64 |
| rain_1h | float64 |
| rain_3h | float64 |
| snow_3h | float64 |
| clouds_all | int64 |
| weather_id | int64 |
| weather_main | object |
| weather_description | object |
| weather_icon | object |

### 缺失值

| 字段 | 缺失数量 | 缺失比例 |
| --- | --- | --- |
| dt_iso | 0 | 0.0000% |
| city_name | 0 | 0.0000% |
| temp | 0 | 0.0000% |
| temp_min | 0 | 0.0000% |
| temp_max | 0 | 0.0000% |
| pressure | 0 | 0.0000% |
| humidity | 0 | 0.0000% |
| wind_speed | 0 | 0.0000% |
| wind_deg | 0 | 0.0000% |
| rain_1h | 0 | 0.0000% |
| rain_3h | 0 | 0.0000% |
| snow_3h | 0 | 0.0000% |
| clouds_all | 0 | 0.0000% |
| weather_id | 0 | 0.0000% |
| weather_main | 0 | 0.0000% |
| weather_description | 0 | 0.0000% |
| weather_icon | 0 | 0.0000% |

### 城市及数据量

气象数据共 5 个城市取值。

| 城市原始取值 | 记录数 | 占比 |
| --- | --- | --- |
| 'Madrid' | 36267 | 20.3295% |
| 'Bilbao' | 35951 | 20.1524% |
| 'Seville' | 35557 | 19.9315% |
| ' Barcelona' | 35476 | 19.8861% |
| 'Valencia' | 35145 | 19.7006% |

城市名含首尾空白的取值：' Barcelona'。这是原始字段中的字符，本阶段不改名。

`dt_iso` + `city_name` 上的重复行数量（不含首次出现）：3076。
完全重复行已在上一节给出；城市-时间重复说明同一城市同一时刻可能有多条天气记录，后续合并前需要单独处理，本阶段不处理。

## 电力核心字段

下列字段覆盖实际负荷、负荷预测、实际电价、日前电价、陆上/海上风电及其预测、光伏发电及其预测。

| 字段 | 是否存在 | 数据类型 | 缺失数量 | 缺失比例 | 非空最小值 | 非空最大值 | 非空均值 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| total load actual | 是 | float64 | 36 | 0.1027% | 18041 | 41015 | 28696.9 |
| total load forecast | 是 | float64 | 0 | 0.0000% | 18105 | 41390 | 28712.1 |
| price actual | 是 | float64 | 0 | 0.0000% | 9.33 | 116.8 | 57.884 |
| price day ahead | 是 | float64 | 0 | 0.0000% | 2.06 | 101.99 | 49.8743 |
| generation wind onshore | 是 | float64 | 18 | 0.0513% | 0 | 17436 | 5464.48 |
| generation wind offshore | 是 | float64 | 18 | 0.0513% | 0 | 0 | 0 |
| forecast wind onshore day ahead | 是 | float64 | 0 | 0.0000% | 237 | 17430 | 5471.22 |
| forecast wind offshore eday ahead | 是 | float64 | 35064 | 100.0000% | nan | nan | nan |
| generation solar | 是 | float64 | 18 | 0.0513% | 0 | 5792 | 1432.67 |
| forecast solar day ahead | 是 | float64 | 0 | 0.0000% | 0 | 5836 | 1439.07 |

由上表直接读出的情况：

- `generation wind offshore` 的非空数值全部为 0。
- `forecast wind offshore eday ahead` 全部为缺失值，没有可计算的最小、最大或均值。

## 读数说明

- 时间已用 UTC 解析，便于比较带 `+01:00` / `+02:00` 偏移的原始时间戳。
- 缺失比例 = 该字段缺失数量 / 该表行数。
- 重复记录数量指 `duplicated()` 计为重复的行，不包含每组中的第一条。
- 核心字段的最小、最大、均值只在可转为数值的非空记录上计算。
