# 电力现货价格预测与发电侧交易策略分析

用历史同期电价预测次日各小时价格，在机组出力和爬坡约束下优化发电计划，再按历史实际价模拟核算。项目把预测误差和排程收益放在同一流程中比较，并用单日案例展示逐时模拟成交与机组实际可执行出力之间的偏差。完整说明见[中文项目报告](reports/project_report_zh.md)。

## 2018 年最终评估

以交付日前 7、14、21、28 天的马德里当地同小时电价为输入。线性回归在 2015—2016 年拟合，2017 年验证，2018 年使用固定参数评估。两种方法共有 8,750 个有效预测小时，占 8,760 小时的 99.89%。排程回测共同纳入 355 个完整的 24 小时当地日，跳过 10 天。

| 指标 | 上周同小时 | 线性回归 | 差额（线性回归减基线） |
| --- | ---: | ---: | ---: |
| MAE（EUR/MWh） | 6.3648 | 5.7985 | −0.5662 |
| 累计模拟收益（EUR） | 17,575,167.20 | 17,690,301.20 | +115,134.00 |

年度模拟收益按各方案的计划出力及历史实际电价核算，口径为售电收入减变动成本。最差日为 2018-03-11，线性回归方案相对基线少 16,863.30 EUR。[2018 年逐小时预测](reports/linear_price_model_2018.csv) · [2018 年逐日回测](reports/daily_dispatch_backtest_2018.csv)

## 历史数据与教学模拟

- **历史数据**来自西班牙 2015—2018 年的小时级记录。`price_actual` 是历史实际电价，单位为 EUR/MWh。预测特征按 `Europe/Madrid` 的当地日期和小时匹配，跳过夏令时造成的无法唯一匹配的小时。[预处理报告](reports/preprocessing_report.md)
- **教学模拟**采用一台持续开机的机组，出力范围 50–150 MW，小时爬坡上限 30 MW，变动成本 50 EUR/MWh。单日案例逐小时按参考价是否达到报价判断增量成交，再求可行出力。2017-12-30 的最小逐时绝对偏差为 340 MWh，案例未设偏差结算价。[模拟成交](reports/simulated_incremental_clearing_2017-12-30.csv) · [可行出力与偏差](reports/feasible_dispatch_reconciliation_2017-12-30.csv)

## 克隆后运行演示

进入克隆后的仓库根目录，使用 **Python 3.12** 创建虚拟环境。

```sh
python -m venv .venv
```

Windows PowerShell 使用 `.\.venv\Scripts\Activate.ps1` 激活，macOS 或 Linux 使用 `source .venv/bin/activate`。激活后执行以下命令。

```sh
python -m pip install -r requirements.txt
python -m streamlit run app/streamlit_app.py
```

在浏览器打开终端提示的本地地址。默认进入「项目总览」，可在侧栏切换到「成交后的履约偏差」。两个视图直接读取 `reports/` 中的逐小时预测、逐日回测和履约偏差 CSV。浏览演示无需下载原始数据或重新训练模型。

## 原始数据获取与复现

从 Kaggle 的 *Hourly energy demand generation and weather* 数据页下载并解压，将 `energy_dataset.csv` 和 `weather_features.csv` 放到 `data/raw/`。原始文件与完整融合表均排除在 Git 发布范围之外。[Kaggle 数据页](https://www.kaggle.com/datasets/nicholasjhana/energy-consumption-generation-prices-and-weather) · [文件布局与复现步骤](data/README.md)

| 路径 | 内容 |
| --- | --- |
| `app/` | Streamlit 两个视图 |
| `scripts/` | 数据处理、预测、线性规划及模拟回测 |
| `config/` | 2015—2016 年拟合的固定线性回归参数 |
| `reports/` | 项目报告、分析图表、评估与案例结果 |
