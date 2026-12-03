# Tableau 使用说明

用 Tableau Public 2026.3 或更新版本打开 `portfolio/KuaiSAR.twbx`。包内自带 `.hyper` 数据提取（8 行每日聚合），双击即可加载，无需任何手动操作。也可打开 `portfolio/KuaiSAR.twb`，需保留同级的 `Data/Extracts/daily_metrics.hyper`。`Data/KuaiSAR/daily_metrics.csv` 是同一份聚合数据的可读副本，仅供查阅，工作簿不依赖它。

“搜索与推荐概览”仪表板包含四张可编辑的日趋势工作表。在底部切换到对应工作表，可查看日期与指标字段的配置。数据源只包含日期和计数，未打包用户、会话或曝光明细标识。

| 工作表 | 指标口径 |
| --- | --- |
| 日活跃用户 | 当天通过搜索或推荐产生行为的去重样本用户数 |
| 搜索渗透率 | `SUM(search_users) / SUM(dau)` |
| 搜索会话点击率 | `SUM(search_clicked_sessions) / SUM(search_sessions)` |
| 推荐点赞率 | `SUM(rec_likes) / SUM(rec_events)` |

三个比率均在分母为零时返回空值。看板仅覆盖 2023 年 5 月 23 日至 30 日的八个完整观测日。按分母加权汇总，搜索渗透率为 61.55%，搜索会话点击率为 66.52%，推荐点赞率为 3.34%。跨日汇总搜索渗透率时，活跃用户按用户日计数。KuaiSAR 官方按搜索与推荐双服务行为预筛选用户，本项目用种子 20261203 抽取 5,000 人，结果用于描述样本行为，无法据此作因果判断。

在项目根目录执行 `python scripts/build_tableau.py` 可由 `data/processed/daily_metrics.csv` 重新生成工作簿、`.hyper` 提取和 CSV 副本。脚本自检核对包内文件、字段引用、八个完整日期与三项加权指标。**已在 Tableau Public 2026.3 中原生打开并渲染验证通过**（2026-12-03），仪表板四张工作表正常显示。生成时用 tableauhyperapi 官方库写入数据提取，工作簿 XML 采用 Tableau 实际保存的 18.1 稳定格式。项目里的 PNG 和 PDF 图表由 Python 生成，不冒充 Tableau 原生截图。

Tableau Public 的工作簿若需保存到云端主页，必须使用数据提取（`.hyper`）而非实时连接；本项目已满足该要求，但仓库不含 Tableau Public 上传动作或公开链接。

XML 结构参考 [Tableau 官方文档架构](https://github.com/tableau/tableau-document-schemas) 和 [Tableau 官方连接器示例](https://github.com/tableau/connector-plugin-sdk/blob/master/tdvt/TDVT%20Results.twb)。
