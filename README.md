# KuaiSAR 搜索推荐用户行为分析

已运行真实数据分析。先看 [分析报告](docs/分析报告.md)、[六页图册](portfolio/分析图册.pdf) 和 [SQL验证](docs/SQL验证.md)。Tableau本地包与原生验证状态见 [使用说明](docs/Tableau使用说明.md)。

## 真实发现

- 固定种子20261203抽5,000名用户：1,459,136条推荐记录、640,407条搜索结果、51,564个搜索会话。
- 完整日05-23..30：搜索会话有点击率66.52%、用户日加权搜索渗透61.55%、推荐点赞率3.34%。
- 05-28→05-29搜索渗透下降17.01pp：历史活跃层内贡献-17.15pp，结构贡献+0.14pp。全体小版本下降16.44pp，仅作描述性复核。
- 已设计两条策略假设和一份未执行A/B实验，未声称业务提升或上线结果。

## 数据、许可与局限

[官网](https://kuaisar.github.io/) · [字段](https://kuaisar.github.io/detailed_statistics.html) · [Zenodo](https://zenodo.org/records/8181109) · [论文](https://doi.org/10.1145/3583780.3615123)

使用官方KuaiSAR.zip小版本，MD5 `daea8cbf605db6bd5841740f0e4a12d9`。CC BY-NC-SA 4.0，署名KuaiSAR作者Sun等（CIKM 2023）；分析与聚合数据为非商业学习改编，遵循同许可。代码与聚合结果在 GitHub 公开发布（仓库 `kuaisar-analysis`），原始日志、用户/会话明细和数据库目录均被 Git 忽略、不在公开范围。

先对全部25,877个user_id排序，再以numpy.default_rng无放回抽5,000人；保留其小版本全窗口两场景数据和关联内容。官方数据预先筛选双场景用户，不能估计全站渗透或人口画像。推荐时间是下发时间，搜索点击不等于满意，相关内容标签极稀疏。完整日不代表确认不存在日志漏采。详细见数据质量报告。

## 本地复现（PowerShell，在此目录运行）

```powershell
python -m pip install -r requirements.txt
python scripts/prepare.py --users 5000 --seed 20261203
python scripts/analyze.py
python scripts/check_coverage.py
python scripts/test_core.py
python scripts/visualize.py
python scripts/build_docs.py
python scripts/build_tableau.py
```

已有已校验原始包时prepare不会重下；坏包会显式报MD5不匹配，不静默继续。脚本下载遵循本机HTTPS代理设置。约需1GB文件空间（另加MySQL实例）和数GB内存；无需实时服务或网页后端。

MySQL8独立对账：运行 scripts/start_mysql.ps1 在系统临时目录创建仅绑定本机的隔离实例（避免深层中文路径导致 mysqld 静默退出）后，执行 `python scripts/verify_mysql.py --port 13308`，结束运行 scripts/stop_mysql.ps1。若自行使用已有开发库，请先检查端口与脚本的库名 `kuaisar_analysis`；导入会清空该库内本项目四张表。SQL脚本包含中文注释、索引、CTE、JOIN、窗口、条件聚合与回访。

## 文件入口

| 目录 | 内容 |
|---|---|
| sql/ | 建表、加载、清洗视图、8条核心分析查询 |
| scripts/ | 获取/清洗、聚合、覆盖核查、图表、文档、Tableau生成与校验 |
| data/processed/ | 允许用于本地展示的聚合CSV与指标/实验规划JSON |
| data/private/ | 用户、会话、清洗日志，仅本地且Git忽略 |
| docs/ | 数据字典、指标字典、质量、业务报告、实验、面试稿、验证与验收 |
| portfolio/ | 六张PNG、PDF图册、Tableau工作簿/包及聚合数据 |

图表是Python生成的可展示备用成果，不冒充Tableau原生截图。Tableau工作簿已在Tableau Public 2026.3原生打开验证通过。聚合率均按分子分母加总，零分母为空。不要把用户日总量当区间去重人数。
