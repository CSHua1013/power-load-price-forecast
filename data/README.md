# 数据来源与本地文件

原始数据为 `nicholasjhana/energy-consumption-generation-prices-and-weather`，覆盖西班牙 2015—2018 年。发布说明将电力用量及出力归于 ENTSO-E，电价归于 Red Eléctrica de España，气象信息来自 OpenWeather。[Kaggle 下载页](https://www.kaggle.com/datasets/nicholasjhana/energy-consumption-generation-prices-and-weather) · [IEEE PES 数据目录](https://ieee-pes-data-sharing.org/datasets/detail/3259fba3-11d6-4d26-aad9-4b9c67e4d10b)

Streamlit 演示从 `reports/` 读取已生成结果。复现数据处理时，在 Kaggle 下载数据集压缩包并解压，把以下文件放入 `data/raw/`。

| 文件 | 内容 |
| --- | --- |
| `data/raw/energy_dataset.csv` | 小时负荷、分电源出力和电价 |
| `data/raw/weather_features.csv` | 西班牙五个城市的小时气象记录 |

安装根目录的依赖后，从仓库根目录运行以下命令。脚本会更新数据画像和预处理报告，并在 `data/processed/merged_energy_weather.csv` 生成融合表。原始文件、完整融合表及其他本地数据目录内的产物由 Git 忽略。[依赖与演示启动步骤](../README.md#克隆后运行演示) · [预处理说明及原始文件摘要](../reports/preprocessing_report.md)

```sh
python scripts/inspect_data.py
python scripts/preprocess_data.py
```
