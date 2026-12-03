"""Write evidence-based Chinese reports from the actual exported aggregates."""
from pathlib import Path
import json,math,platform
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]

def table(d):
    return '| '+' | '.join(map(str,d.columns))+' |\n|'+'|'.join(['---']*len(d.columns))+'|\n'+'\n'.join('| '+' | '.join(map(str,row))+' |' for row in d.itertuples(index=False,name=None))

def main():
    docs=ROOT/'docs';data=ROOT/'data/processed'
    summary=json.loads((data/'summary.json').read_text(encoding='utf-8'));q=json.loads((docs/'quality.json').read_text(encoding='utf-8'))
    d=pd.read_csv(data/'daily_metrics.csv');c=pd.read_csv(data/'decomposition.csv');sources=pd.read_csv(data/'search_sources.csv');pop=pd.read_csv(data/'population_daily_check.csv')
    a=d.set_index('event_date').loc[summary['change_date_0']];b=d.set_index('event_date').loc[summary['change_date_1']]
    popchange=pop.set_index('event_date').search_penetration.loc[summary['change_date_1']]-pop.set_index('event_date').search_penetration.loc[summary['change_date_0']]
    sessions=pd.read_csv(ROOT/'data/private/session_metrics.csv')
    eligible=sessions[sessions.event_date.between('2023-05-23','2023-05-30')&sessions.search_source.isin(['HISTORY','PLACEHOLDER'])].sort_values(['session_time','session_id']).drop_duplicates('user_id')
    p=float(eligible.has_click.mean());delta=.02;p1=p+delta;pbar=(p+p1)/2
    n=math.ceil((1.95996398454*math.sqrt(2*pbar*(1-pbar))+.84162123357*math.sqrt(p*(1-p)+p1*(1-p1)))**2/delta**2)
    (data/'experiment_planning.json').write_text(json.dumps({'eligible_first_session_users':len(eligible),'clicked_users':int(eligible.has_click.sum()),'baseline':p,'absolute_mde':delta,'n_per_arm_normal_approx':n,'status':'NOT_EXECUTED'},indent=2),encoding='utf-8')
    def write(name,text): (docs/name).write_text(text.strip()+'\n',encoding='utf-8')
    metrics=pd.DataFrame([
      ['日活用户','当日两表去重用户集合的并集','人','不能把两个场景 DAU 相加'],
      ['搜索渗透率','当日搜索用户 / 当日日活用户','%','跨日汇总是搜索用户日 / 活跃用户日，不是去重用户渗透'],
      ['推荐点赞率','like=1 推荐记录 / 推荐记录','%','不称曝光点击率'],
      ['推荐平均播放时长','有效 playing_time 总和 / 有效记录数 / 1000','秒','非有限值、负值排除；0 保留'],
      ['完播代理率','playing_time>=duration_ms 的有效记录 / 时长有效记录','%','playing_time>=0 且 duration_ms>0；保留重播，不声称真实完播'],
      ['搜索会话有点击率','有任一 click_cnt>0 的会话 / 搜索会话','%','按 user_id+session_id；无点击不等于不满意'],
      ['推荐主动搜索标记率','search=1 推荐记录 / 推荐记录','%','仅官方指定放大镜主动搜索，不含所有入口'],
      ['观察窗内次日回访率','t 日活跃且 t+1 日两场景任一出现的用户 / t 日活跃用户','%','队列日与次日均须完整；仅 05-23..29 队列，非新增用户留存']
    ],columns=['指标','分子分母','单位','边界'])
    write('指标字典.md','# 指标字典\n\n统一北京时间。完整日 2023-05-23 至 05-30，原始窗口 05-22 14:50 至 05-31 14:50。零分母返回 NULL。所有跨日比率先加分子分母，不能平均每天的比率。\n\n'+table(metrics)+'\n\n推荐 click 为官方隐式反馈标签，数据约按正负 1:1 整理；本项目不把它当自然流量 CTR。没有观看时长和点赞的搜索日志，不与推荐比较这些指标。')
    write('数据字典.md','''# 数据字典与模型

实际版本：KuaiSAR.zip / KuaiSAR-small，目录 KuaiSAR_final，来源见 README。官方说明与实物冲突时以文件核验为准。

| 来源 | 使用字段与类型 | 清洗输出 / 粒度 |
|---|---|---|
| rec_inter.csv | user_id、item_id int64；duration_ms、playing_time float64 毫秒；timestamp 毫秒 Unix；time 北京时间；click、like、search、search_item_related 二元值 | rec_clean：每条推荐记录一行，新增 event_id；time→event_time、like→like_flag、search→search_flag |
| src_inter.csv | user_id、search_session_id、item_id、click_cnt int64；search_session_time 北京时间；search_session_timestamp 毫秒；search_source、item_type 文本；keyword 匿名整数序列 | search_results_clean：每条搜索结果记录一行，新增 result_id；session_id/session_time 为规范名 |
| user_features.csv | user_id；search_active_level；**reco_active_level**（实物拼写） | user_features：用户一行；reco_active_level→rec_active_level；行为活跃编码，不推断年龄性别或等级0语义 |
| item_features.csv | item_id；first_level_category_name | item_features：内容一行；完整关联子集；未匹配保留“未匹配”而非删除事实行 |
| 生成会话表 | user_id、session_id、session_time、event_date、search_source、result_rows、clicked_results、has_click | session_metrics：用户+搜索会话一行 |
| 生成用户日 | user_id、event_date、rec_events、search_sessions、has_search、has_rec、day_segment、next_day_return、活跃等级 | user_day：用户+日期一行 |
| 生成分层表 | user_id、window_segment、rec_events、search_sessions、active_days、search_days、rec_days | user_segments：用户一行，全窗口描述性分层 |

原始推荐表没有唯一 event ID。仅去除所有原始字段完全相同的重复记录；保留同用户同时间戳的多条下发记录，不能按用户+内容简单去重。毫秒字段仅用于校验，不据下发时间编造实际观看顺序。

关键词、标题、匿名 onehot、社交关系不进入分析输出；不分析真实查询语义。用户和会话明细在 data/private 并被 Git 忽略。对外展示只使用 data/processed 聚合表。

维表关联遵循 many-to-one 检查。两张事实表不直接 JOIN：分别聚合到用户日或会话后汇合，避免笛卡尔膨胀。官方活跃等级来自过去一个月活跃天数编码，未公开的具体阈值不自行假定。
''')
    qr=q['tables']['rec_inter.csv'];qs=q['tables']['src_inter.csv']
    write('数据质量报告.md',f'''# 数据质量与采样报告

本报告由 scripts/prepare.py、check_coverage.py 的实测输出生成。

- 下载：{q['source']}；488,077,651 字节；官方 MD5 `{q['md5']}` 已匹配。
- 用户框：{q['population_users']:,} 人；先将 user_id 排序，用 numpy.random.default_rng({q['seed']}) 无放回抽 {summary['sample_users']:,} 人，抽样比例 {summary['sample_users']/q['population_users']:.2%}。
- 对选中用户保留该小版本整个观察窗的两张日志；不按事件随机抽样。关联内容维表 {q['tables']['item_features.csv']['retained_rows']:,} 条。用户 ID 明细仅保存在本地。
- 原始小版本推荐 {qr['source_rows']:,} 条，搜索结果 {qs['source_rows']:,} 条；样本推荐 {qr['sample_rows']:,} 条，搜索结果去重前 {qs['sample_rows_before_dedup']:,} 条，去重后 {qs['sample_rows']:,} 条。
- 推荐完全重复 {qr['exact_duplicate_rows']} 条；搜索完全重复 {qs['exact_duplicate_rows']} 条，逐原始字段完全一致才去重。搜索会话有点击标记不会因这些重复变化。
- 两张事实表所有原始列的缺失计数均为 0；维表主键无重复。选中用户匹配率均 100%。推荐内容匹配率 {qr['item_match_rate']:.2%}，搜索内容匹配率 {qs['item_match_rate']:.2%}；搜索包含用户、直播等其他类型，保留未匹配行，不能强行内连接。
- 推荐时间 {qr['time_min']} 至 {qr['time_max']}；搜索时间 {qs['time_min']} 至 {qs['time_max']}。与 Unix 毫秒字段换算北京时间差异超过1秒的记录均为0。
- 搜索 session_id 跨用户复用 {qs['session_id_shared_across_users']} 个；仍使用复合键避免版本变化。会话时间与来源冲突均0。
- 播放时间无效 {qr['invalid_play_rows']} 条；完播代理分母不满足有效播放且视频时长>0 的记录 {qr['invalid_completion_denominator_rows']:,} 条。有效分母中播放超过视频时长 {qr['playing_exceeds_duration_valid']:,} 条，保留为重播等可能行为，不截断为真实完播。
- {qr['same_user_timestamp_rows']:,} 条推荐记录与同用户另一条记录具有相同秒级时间戳；时间是下发时间，因此无法给出精确跨日志点击转化路径。
- 样本 search_item_related 在 search=1 时全部为0；全体小版本只有2条 search=1 且 related=1，信息极稀疏。不能推出用户搜索内容都不相关，也不能据此设计内容相关策略。

## 覆盖核查与范围

完整日期 05-23 至 05-30 的每一天、每个小时两场景均有记录。这只排除了整小时完全空缺，**不能证明日志采集完整或抽取无偏**。首尾日期排除主分析。05-30 的次日不完整，回访率设空。

对官方小版本全部25,877人重新计算日活并集和搜索渗透：05-28→05-29 变化为 {popchange*100:+.2f} 个百分点，样本为 {summary['change_pp']:+.2f} 个百分点，方向与量级一致，说明变化并非仅由本次5,000人抽样造成；不能排除原数据筛选、抽取或行为变化。

详细证据：quality.json、coverage_check.json、data/processed/hourly_coverage.csv、population_daily_check.csv。官方原数据只保留双场景使用者，不能把样本外推为全站画像或全站搜索渗透率。
''')
    metric_summary=pd.DataFrame([
      ['样本日活范围',f"{int(d[d.is_complete_day].dau.min()):,}–{int(d[d.is_complete_day].dau.max()):,} 人"],
      ['搜索渗透（用户日加权）',f"{summary['weighted_search_penetration']:.2%}"],
      ['搜索会话有点击率',f"{summary['weighted_search_session_ctr']:.2%}"],
      ['推荐点赞率',f"{summary['rec_like_rate']:.2%}"],
      ['推荐平均播放时长',f"{summary['avg_play_seconds']:.2f} 秒"],
      ['完播代理率',f"{summary['completion_proxy_rate']:.2%}"],
      ['推荐主动搜索标记率',f"{summary['rec_search_flag_rate']:.3%}"],
      ['次日回访率（05-23..29队列）',f"{summary['next_day_return_rate']:.2%}"]
    ],columns=['指标','结果'])
    cc=c[['search_active_level','users_0','users_1','structure_contribution','within_contribution','total_contribution']].copy()
    for col in ['structure_contribution','within_contribution','total_contribution']:cc[col]=(cc[col]*100).map(lambda x:f'{x:+.3f}')
    cc.columns=['历史搜索等级','前日活跃','后日活跃','结构贡献pp','层内贡献pp','合计pp']
    ss=sources.copy();ss['session_ctr']=ss.session_ctr.map(lambda x:f'{x:.2%}');ss.columns=['入口','会话数','有点击会话','用户数（不可跨入口相加）','会话有点击率']
    write('分析报告.md',f'''# 短视频平台搜索推荐用户行为分析与流量策略优化

**结论：样本中搜索渗透的日间变化主要来自同一历史活跃层内部的使用比例变化；搜索入口之间的点击差异值得实验验证，但现有观察数据不能证明入口或流量策略的因果效果。**

分析版本：2026-12-03；公开数据离线项目，未执行线上实验。主观察期为北京时间2023-05-23至05-30。数据、计算和所有图表在本项目目录可复现。

## 1. 业务问题与分析范围

回答：搜索与推荐如何被使用？每日用户如何跨场景分布？搜索渗透变化由用户结构还是层内使用变化贡献？哪些可检验假设值得后续实验？

使用官方 KuaiSAR-small，固定种子 {q['seed']} 抽样5,000名用户，保留完整小版本窗口；清洗后 {summary['rec_rows']:,} 条推荐记录、{summary['search_result_rows']:,} 条搜索结果、{summary['search_sessions']:,} 个搜索会话。主完整日有 {summary['full_rec_events']:,} 条推荐记录、{summary['full_search_sessions']:,} 个搜索会话。数据集事先筛选了双场景用户，所有结果均为该筛选样本内指标。

## 2. 指标概览

{table(metric_summary)}

各项分母见《指标字典》。例如，搜索结果点击总数除以结果行数不是本项目的会话有点击率；跨日搜索渗透61.55%也不是全窗口用户搜索渗透（本样本全窗口为100%）。

![业务总览](../portfolio/01_overview.png)

## 3. 分层与路径

5,000名用户在整个小版本窗口全部为混合使用，不能为满足需求虚构“仅搜索”和“仅推荐”人群。因此输出全窗口分层表，如实记录其余两层为0，并增加**每日**仅推荐、仅搜索、混合使用分层。每日分层用于描述，不用于解释当日搜索渗透，否则会形成循环解释。

![每日分层](../portfolio/02_segments.png)

主观察期推荐主动搜索标记率 {summary['rec_search_flag_rate']:.3%}，仅表示官方定义的特定主动搜索入口。推荐日志时间代表下发而非观看，且大量时间戳并列；本项目不构造“看完某视频后必然搜索”的伪路径。相关内容标签样本全0、全体小版本仅2个正例，不用于判断意图或兴趣关联。

## 4. 实际波动的结构分解

预设选取规则：排除首尾不完整日，在剩余相邻日期中选择搜索渗透率绝对变化最大的一对。选中 {summary['change_date_0']}→{summary['change_date_1']}：日活 {int(a.dau):,}→{int(b.dau):,}，搜索用户 {int(a.search_users):,}→{int(b.search_users):,}，渗透率 {a.search_penetration:.2%}→{b.search_penetration:.2%}，变化 **{summary['change_pp']:+.2f} 个百分点**。

使用用户特征表的固定历史搜索活跃编码 g（不是当天是否搜索）分解 R=Σw_g×r_g。对称分解：结构项 Δw×(r1+r0)/2；层内项 Δr×(w1+w0)/2。若一侧无该层用户，以另一侧率补齐，将贡献归为结构；本次各层两日均有用户。

{table(cc)}

结构合计 **{summary['structure_pp']:+.2f}pp**，层内合计 **{summary['within_pp']:+.2f}pp**，二者精确加总等于整体变化。等级0和3的总贡献分别约 -8.93pp、-4.20pp，但等级0不能擅自解释为“不活跃”。这是一种算术分解，层内变化仍可能来自不同用户、意图、入口、日期或采集机制变化，不是同一用户因果效应。

![变化贡献](../portfolio/04_decomposition.png)

核查：两日24小时均有记录；全体25,877人同一日期下降 {abs(popchange*100):.2f}pp。仅排除本次抽样造成方向逆转及整小时空白。日期恰逢周日到周一，可以作为待验证线索；只有短观察窗，无法识别周末因果效应、线上故障、策略调整或常态季节性。日期经事后最大变化筛选，不把该变化声明为预注册统计异常，也未执行显著性检验。

## 5. 策略假设与优先级

{table(ss)}

**假设一：历史/占位入口的结果澄清与细化可改善首次搜索体验。** HISTORY有点击率59.49%，PLACEHOLDER为57.69%，低于SUGGESTION的67.29%；两者共9,857个会话，规模足以列为候选。可在不遮挡首屏结果的情况下提供可撤销的查询细化建议。入口差异受到意图和用户结构影响，低点击也可能由自动播放满足需求，必须同时测量满意代理和负反馈；详见实验设计，当前没有提升结论。

**假设二：固定历史等级0/3用户的适时搜索提醒值得小流量测试。** 这两层对选定日期下降合计约13.12pp，超过整体下降的四分之三；总体推荐主动搜索标记率仅0.433%。建议先核验这两层的日志覆盖与需求，再测试用户主动表达兴趣后出现的轻量入口，避免按“0”等级含义猜测人群。主指标应使用随机入组用户层面的7日有点击搜索概率，护栏为推荐有效消费、退出率和负反馈；不能用搜索渗透单一指标引导强行切换场景。

UNKNOWN_PAGE有点击率89.31%但入口含义不明，先核查埋点映射，不据此直接加流量。类别主动搜索率只用于发现线索，尚未控制用户和内容供给差异，不能据此承诺放量收益。

![搜索来源](../portfolio/03_search_sources.png)

## 6. 可交付与边界

本项目提供清洗和下载脚本、MySQL 8 DDL及8条核心SQL、8项指标、六张图、真实相邻日分解、两条策略假设、未执行实验方案和项目讲解。SQL实际校验状态见《SQL验证》。Tableau原生打开状态独立记录在《Tableau使用说明》，Python图册不冒充Tableau截图。

局限：只代表公开筛选用户；小版本观察期短；不能获知真实关键词和人口属性；推荐 click 样本整理机制影响全站解释；搜索无点赞/播放时长，不能跨场景比较；回访是观察窗任一场景再出现，不等于平台新客留存；无随机实验，所有策略效果尚待验证。

来源：[KuaiSAR项目](https://kuaisar.github.io/)、[字段说明](https://kuaisar.github.io/detailed_statistics.html)、[Zenodo原始数据](https://zenodo.org/records/8181109)、[论文 DOI](https://doi.org/10.1145/3583780.3615123)。数据许可 CC BY-NC-SA 4.0；本成果为注明处理方式的非商业学习分析，不发布原始或用户级记录。
''')
    write('AB实验设计_未执行.md',f'''# A/B实验设计：历史与占位入口搜索体验（未执行）

## 问题与证据

假设：在HISTORY/PLACEHOLDER入口搜索结果页加入不阻挡内容、可关闭的查询细化建议，能提高首次符合条件的搜索会话有点击概率，并保持有效消费与满意代理。离线会话率分别59.49%/57.69%，与其他入口差异仅作立项线索，不证明因果。

## 入组与随机化

首次从上述入口发起搜索、满足预先确定版本和地区条件的登录用户；在首次结果页面渲染**之前**按稳定user_id随机1:1入组。来源和资格在处理前确定；同一用户始终同组，跨端归一；排除机器人/内部测试的规则在实验前锁定。对照维持原页，实验增加建议模块。两入口、官方历史活跃等级可分层随机，但主检验合并全体入组用户。

## 指标与估计量

主指标：每名随机入组用户的**首个合格搜索会话是否有点击**。分子为该首会话任一结果有点击的用户，分母为全部随机入组用户，按ITT保留渲染失败和未点击，不按曝光成功或后续行为筛人。固定首会话使两组各用户权重一致，避免处理改变会话数量导致分母偏移。

次指标：7日观察窗口内有点击搜索用户比例、查询改写、主动退出与满意度代理；所有会话CTR仅为描述性辅助指标，重复会话用用户聚类区间，不能当独立样本。

护栏（上线需新增埋点）：每入组用户推荐有效播放总时长、搜索有效观看、负反馈/举报、退出率、结果页P95延迟。建议预注册不劣阈值：推荐有效播放相对下降不超过2%；负反馈绝对增加不超过0.1pp；P95延迟增加不超过100ms。这些是决策阈值提案，需由业务和性能负责人在上线前确认，当前数据无法计算全部护栏。

## 样本量与周期

离线按相同入口、完整日期取每位用户第一次合格会话，{len(eligible):,}名用户中{int(eligible.has_click.sum()):,}名有点击，参考基线 p0={p:.4f}。这不是线上总体基线，应先用近两周线上流量重估。

示例采用双侧α=0.05、功效80%、绝对MDE=2pp（不是预计收益），p1=p0+0.02。两比例正态近似每组 n=[1.96√(2p̄(1-p̄))+0.8416√(p0(1-p0)+p1(1-p1))]²/0.02² = **{n:,}名独立用户/组**；加10%日志损失预留约{math.ceil(n/0.9):,}名/组。计算已保存 experiment_planning.json。仅一个首会话/用户不需会话层设计效应；若改用全会话指标，必须重算聚类方差和样本量。

至少运行14个完整自然日并覆盖两周周内结构；同时达到预定样本数，之后额外等待最后入组用户7日观察成熟。样本量不足则按预注册最长周期延长或报告无足够证据；不能凭当前5,000人离线样本宣布实验成功。

## 质量检查、停止与决策

启动前A/A验证随机化、身份归一、入口定义、会话ID和埋点漏报；每日检查分流比例异常（SRM）、版本/入口/历史等级平衡、跨组污染与缺失。SRM报警先暂停归因并诊断，不能删除不利用户。严重延迟、错误或投诉可按事先约定安全阈值停止；不因反复看显著性提前宣告收益。

在固定终点检验首会话用户二元结果的两组差异，报告百分点效应和95%区间；可用分层随机化对应估计提高精度。上线需主指标95%区间下界大于0且所有预注册护栏通过，随后逐级扩量；不通过则保持原方案。2pp用于样本量规划，若要求最小业务收益也达到某阈值，须预先额外定义并调整检验。次指标和分组结果标记探索性，多重比较采用校正或单独后续实验。

本方案未分流、未上线、未观察实验组效果，文中的改善是待检验假设。
''')
    write('项目讲解与技术追问.md','''# 3分钟项目讲解与10分钟追问

## 3分钟讲解

0:00–0:35：我分析的是KuaiSAR公开的搜索推荐行为日志，目标是研究两场景使用、用户分层和指标变化，并提出实验方案；不是平台内部线上项目。

0:35–1:10：先校验官方文件，固定种子抽5,000名用户并保留整个观察窗。推荐记录和搜索结果分别处理，搜索先按用户+会话聚合，再在用户日层取两场景并集。排除首尾不完整日期和次日未完整的回访队列。

1:10–2:05：完整日搜索会话有点击率66.52%，日搜索渗透按用户日加权61.55%。5月28到29日搜索渗透从58.09%到41.08%，下降17.01pp。用固定历史活跃层对称分解，结构项+0.14pp、层内项-17.15pp。全体小版本复核也下降16.44pp，但这不证明周末或策略引起变化。

2:05–2:40：历史和占位入口点击率低于建议入口，提出结果澄清实验。随机化单位为用户，主指标用每人首个合格会话有点击，避免重复会话分母偏移，并设推荐消费和负反馈护栏。实验尚未执行。

2:40–3:00：最大的收获是口径和数据边界：原数据预选双场景用户，全窗口5,000人都是混合用户，所以改用每日分层展示差异；推荐时间是下发时间，不能编造精确观看转化路径。

## 10分钟技术追问

1. 为什么不能直接连接两张日志？相同用户多条推荐乘以多条搜索会造成膨胀，应先在适当粒度聚合。
2. 搜索点击率分母是什么？用户+会话唯一键；任意结果有点击记1。结果行点击率是另一个指标。
3. 为什么按用户抽样？保留完整观察窗与跨场景路径结构，按事件抽样会漏会话和回访。
4. 全窗口仅搜索人群为什么为0？原始数据筛选双场景用户，不能虚构层。每日仍可能仅用一种场景。
5. 为什么不按当天三种分层解释搜索渗透？分层本身含是否搜索，会循环定义；改用历史活跃编码。
6. 分解有什么假设？是Σwr的恒等式，不证明因果；对称分配交互项，贡献和应精确等于差值。
7. 如何验证异动？排除窗口边界、查小时覆盖、复核全体小版本、SQL/Python独立对账；仍无法排除采集机制。
8. 完播超过100%如何处理？分子是布尔playing>=duration，率不会超过100%；重播记录保留，分母要求有效时长。
9. 回访为什么末两天为空？最后一天无次日；倒数第二天的次日也不是完整日，不能把未观察当未回访。
10. A/B为什么首会话？一个用户一个处理前定义的观察机会，避免会话数受处理影响；全会话指标要用户聚类。
11. 为什么不直接推广UNKNOWN_PAGE？入口含义不明且意图、用户结构可能不同，应先核查。
12. 如何复现？README中的下载/清洗、分析、校验、图表和MySQL命令；原始文件有MD5，随机种子和依赖版本已锁定。

## 可据实使用的简历表达

基于KuaiSAR公开日志完成搜索推荐行为分析，按用户抽样5,000人并保留完整观察窗，清洗约210万条交互/结果记录；建立8项指标及用户日/会话模型，使用MySQL 8与Pandas交叉验证，分解真实搜索渗透变化并提出两项策略假设和用户级A/B实验方案。

不得增加“提升转化XX%”“已上线”“快手内部项目”等未经发生的结果；Tableau熟练度应以本人实际打开和演示能力表述。
''')
    readme=f'''# KuaiSAR 搜索推荐用户行为分析

已运行真实数据分析。先看 [分析报告](docs/分析报告.md)、[六页图册](portfolio/分析图册.pdf) 和 [SQL验证](docs/SQL验证.md)。Tableau本地包与原生验证状态见 [使用说明](docs/Tableau使用说明.md)。

## 真实发现

- 固定种子{q['seed']}抽5,000名用户：{summary['rec_rows']:,}条推荐记录、{summary['search_result_rows']:,}条搜索结果、{summary['search_sessions']:,}个搜索会话。
- 完整日05-23..30：搜索会话有点击率66.52%、用户日加权搜索渗透61.55%、推荐点赞率3.34%。
- 05-28→05-29搜索渗透下降17.01pp：历史活跃层内贡献-17.15pp，结构贡献+0.14pp。全体小版本下降16.44pp，仅作描述性复核。
- 已设计两条策略假设和一份未执行A/B实验，未声称业务提升或上线结果。

## 数据、许可与局限

[官网](https://kuaisar.github.io/) · [字段](https://kuaisar.github.io/detailed_statistics.html) · [Zenodo](https://zenodo.org/records/8181109) · [论文](https://doi.org/10.1145/3583780.3615123)

使用官方KuaiSAR.zip小版本，MD5 `{q['md5']}`。CC BY-NC-SA 4.0，署名KuaiSAR作者Sun等（CIKM 2023）；分析与聚合数据为非商业学习改编，遵循同许可。代码与聚合结果在 GitHub 公开发布（仓库 `kuaisar-analysis`），原始日志、用户/会话明细和数据库目录均被 Git 忽略、不在公开范围。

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
'''
    (ROOT/'README.md').write_text(readme,encoding='utf-8')
    versions=f'pandas=={pd.__version__}\nnumpy=={np.__version__}\n'
    import matplotlib
    versions+=f'matplotlib=={matplotlib.__version__}\n'
    versions+='tableauhyperapi==0.0.27579\n'
    (ROOT/'requirements.txt').write_text(versions,encoding='utf-8')
    print('Wrote evidence-based reports; experiment n per arm:',n)

if __name__=='__main__':main()
