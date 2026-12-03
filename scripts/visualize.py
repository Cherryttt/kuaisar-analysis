"""Produce shareable aggregate-only figures and a local PDF chart deck."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import PercentFormatter

ROOT=Path(__file__).resolve().parents[1]
plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,
 'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold',
 'figure.facecolor':'#f6f5f1','axes.facecolor':'#f6f5f1','axes.labelcolor':'#243746','text.color':'#243746',
 'xtick.color':'#536471','ytick.color':'#536471','pdf.fonttype':42})
BLUE='#226b91';TEAL='#238b83';ORANGE='#d27a39';GRAY='#adb8be'

def main():
    data=ROOT/'data/processed';out=ROOT/'portfolio';out.mkdir(exist_ok=True)
    d=pd.read_csv(data/'daily_metrics.csv');d=d[d.is_complete_day].copy();d['date']=pd.to_datetime(d.event_date).dt.strftime('%m-%d')
    s=json.loads((data/'summary.json').read_text(encoding='utf-8'))
    seg=pd.read_csv(data/'daily_segments.csv');seg=seg[seg.event_date.isin(d.event_date)]
    src=pd.read_csv(data/'search_sources.csv').sort_values('sessions',ascending=False)
    c=pd.read_csv(data/'decomposition.csv');cats=pd.read_csv(data/'category_metrics.csv').nlargest(10,'rec_events').sort_values('rec_events')
    figures=[]
    def finish(fig,name):
        fig.text(.04,.02,'来源：KuaiSAR-small · 固定种子抽样 5,000 人 · 2023-05-23—05-30（完整日）\n仅代表原数据已筛选的用户；描述性分析，无上线或因果结论。CC BY-NC-SA 4.0',fontsize=9,color='#667984')
        fig.subplots_adjust(bottom=.19,top=.84,left=.12,right=.95)
        fig.savefig(out/(name+'.png'),dpi=180);figures.append(fig)
    fig,axes=plt.subplots(2,2,figsize=(15,10));fig.suptitle('搜索与推荐：同一批用户的两种使用场景',x=.04,ha='left',fontsize=23,fontweight='bold',y=.97)
    fig.text(.04,.91,f"5,000 名用户    |    搜索会话有点击率 {s['weighted_search_session_ctr']:.1%}    |    主动搜索标记率 {s['rec_search_flag_rate']:.2%}",fontsize=14)
    ax=axes[0,0];ax.plot(d.date,d.dau,marker='o',color=BLUE);ax.set_title('样本内日活用户（人）',loc='left');ax.grid(axis='y',alpha=.2)
    ax=axes[0,1];ax.plot(d.date,d.search_penetration,marker='o',color=TEAL);ax.yaxis.set_major_formatter(PercentFormatter(1));ax.set_title('日搜索用户 / 日活用户',loc='left');ax.set_ylim(0,1)
    ax=axes[1,0];ax.plot(d.date,d.search_session_ctr,marker='o',color=TEAL);ax.yaxis.set_major_formatter(PercentFormatter(1));ax.set_title('有点击会话 / 搜索会话',loc='left');ax.set_ylim(0,1)
    ax=axes[1,1];ax.plot(d.date,d.rec_like_rate,marker='o',color=ORANGE);ax.yaxis.set_major_formatter(PercentFormatter(1));ax.set_title('点赞推荐记录 / 推荐交互记录',loc='left');ax.set_ylim(bottom=0)
    for ax in axes.flat:ax.tick_params(axis='x',labelsize=9)
    fig.subplots_adjust(hspace=.45,wspace=.3);finish(fig,'01_overview')
    fig,ax=plt.subplots(figsize=(12,7));p=seg.pivot(index='event_date',columns='day_segment',values='users').fillna(0)
    p.index=pd.to_datetime(p.index).strftime('%m-%d');p=p.reindex(columns=['仅推荐','混合使用','仅搜索'],fill_value=0)
    p.plot.bar(stacked=True,ax=ax,color=[BLUE,TEAL,ORANGE],rot=0);ax.set_xlabel('北京时间 / 每日重新分层');ax.set_ylabel('活跃用户数（人）');ax.legend(title='',frameon=False,ncol=3)
    fig.suptitle('每日使用方式有差异，不能用全窗口分层替代',fontsize=20,fontweight='bold');finish(fig,'02_segments')
    fig,ax=plt.subplots(figsize=(12,7));top=src.head(8).iloc[::-1];ax.barh(top.search_source,top.session_ctr,color=TEAL)
    for y,row in enumerate(top.itertuples()):ax.text(row.session_ctr+.012,y,f'{row.session_ctr:.1%}  |  {row.sessions:,} 会话',va='center',fontsize=10)
    ax.set_xlim(0,1.15);ax.xaxis.set_major_formatter(PercentFormatter(1));ax.set_xlabel('有点击会话 / 该来源会话；前 8 个来源按会话量选取')
    fig.suptitle('搜索入口表现不同，先验证意图与用户结构',fontsize=20,fontweight='bold');finish(fig,'03_search_sources');fig.subplots_adjust(left=.26);fig.savefig(out/'03_search_sources.png',dpi=180)
    fig,ax=plt.subplots(figsize=(12,7));x=np.arange(len(c));ax.bar(x-.18,c.structure_contribution*100,.36,label='用户结构贡献',color=BLUE);ax.bar(x+.18,c.within_contribution*100,.36,label='层内搜索率贡献',color=ORANGE)
    ax.axhline(0,color=GRAY);ax.set_xticks(x,labels=['等级 '+str(i) for i in c.search_active_level]);ax.set_ylabel('对整体搜索渗透变化的贡献（百分点）');ax.set_xlabel('官方历史搜索活跃等级；固定属性，不使用当日结果分层');ax.legend(frameon=False)
    fig.suptitle(f"{s['change_date_0']} → {s['change_date_1']}：搜索渗透变化 {s['change_pp']:+.2f} 个百分点",fontsize=18,fontweight='bold');finish(fig,'04_decomposition')
    fig,axes=plt.subplots(1,2,figsize=(14,7));axes[0].barh(cats.first_level_category_name,cats.rec_events/1000,color=BLUE);axes[0].set_xlabel('推荐交互（千条）')
    axes[1].barh(cats.first_level_category_name,cats.search_flag_rate,color=ORANGE);axes[1].set_xlabel('主动搜索标记 / 推荐交互');axes[1].xaxis.set_major_formatter(PercentFormatter(1));axes[1].set_yticks([])
    fig.suptitle('内容消费规模与主动搜索标记率',fontsize=21,fontweight='bold');fig.text(.12,.88,'仅展示交互量前 10 类；标记不涵盖所有搜索入口，也不是精确的转化漏斗。',fontsize=11);finish(fig,'05_categories')
    fig,axes=plt.subplots(1,2,figsize=(14,7));valid=d[d.retention_eligible];axes[0].plot(valid.date,valid.next_day_return_rate,marker='o',color=TEAL);axes[0].set_ylim(0,1);axes[0].yaxis.set_major_formatter(PercentFormatter(1));axes[0].set_title('次日在任一场景再次出现',loc='left');axes[0].set_xlabel('队列日期（05-30 的次日不完整，已排除）')
    paths=pd.read_csv(data/'search_flag_path.csv');axes[1].barh(['标记主动搜索'],[paths.events.iloc[1]],color=BLUE);axes[1].set_xlabel('推荐记录数（非唯一用户）');axes[1].set_title('内容相关标签全为 0，无法判断相关性',loc='left')
    fig.suptitle('观察窗内回访与官方主动搜索标记',fontsize=21,fontweight='bold');fig.subplots_adjust(wspace=.45);finish(fig,'06_return_and_path')
    with PdfPages(out/'分析图册.pdf') as pdf:
        for fig in figures:pdf.savefig(fig)
    for fig in figures:plt.close(fig)
    print('Saved six figures and PDF chart deck')

if __name__=='__main__':main()
