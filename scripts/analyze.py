"""All reported metrics are computed from the verified sampled real logs."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]

def sessions(s):
    return s.groupby(['user_id','session_id'],as_index=False).agg(
        session_time=('session_time','min'),event_date=('event_date','min'),
        search_source=('search_source','first'),result_rows=('click_cnt','size'),
        clicked_results=('click_cnt',lambda x:int(x.gt(0).sum())),has_click=('click_cnt',lambda x:int(x.gt(0).any())))

def daily_metrics(r,s,first_full='2023-05-23',last_full='2023-05-30'):
    ru=r.groupby(['event_date','user_id']).size().rename('rec_events')
    su=s.groupby(['event_date','user_id']).size().rename('search_sessions')
    ud=pd.concat([ru,su],axis=1).fillna(0).astype(int).reset_index()
    ud['has_search']=ud.search_sessions.gt(0).astype(int);ud['has_rec']=ud.rec_events.gt(0).astype(int)
    ud['day_segment']=np.select([ud.has_search.eq(1)&ud.has_rec.eq(1),ud.has_search.eq(1)],['混合使用','仅搜索'],default='仅推荐')
    next_keys=set(zip(ud.event_date,ud.user_id))
    ud['next_day_return']=[int(((pd.Timestamp(d)+pd.Timedelta(days=1)).strftime('%Y-%m-%d'),u) in next_keys) for d,u in zip(ud.event_date,ud.user_id)]
    d=ud.groupby('event_date').agg(dau=('user_id','size'),search_users=('has_search','sum'),rec_users=('has_rec','sum'),next_day_users=('next_day_return','sum'))
    rr=r.assign(play_sum=r.playing_time.where(r.valid_play.eq(1),0)).groupby('event_date').agg(
        rec_events=('user_id','size'),rec_likes=('like_flag','sum'),rec_search_flags=('search_flag','sum'),
        play_ms_sum=('play_sum','sum'),valid_play_events=('valid_play','sum'),valid_duration_events=('valid_duration','sum'),completions=('complete_proxy','sum'))
    ss=s.groupby('event_date').agg(search_sessions=('session_id','size'),search_clicked_sessions=('has_click','sum'))
    d=d.join(rr).join(ss).fillna(0)
    for metric,num,den in [('search_penetration','search_users','dau'),('rec_like_rate','rec_likes','rec_events'),
        ('rec_search_flag_rate','rec_search_flags','rec_events'),('avg_play_ms','play_ms_sum','valid_play_events'),
        ('completion_proxy_rate','completions','valid_duration_events'),('search_session_ctr','search_clicked_sessions','search_sessions'),
        ('next_day_return_rate','next_day_users','dau')]:
        d[metric]=d[num]/d[den].replace(0,np.nan)
    d['is_complete_day']=(d.index>=first_full)&(d.index<=last_full)
    d['retention_eligible']=(d.index>=first_full)&(d.index<last_full)
    d.loc[~d.retention_eligible,['next_day_users','next_day_return_rate']]=np.nan
    ud.loc[(ud.event_date<first_full)|(ud.event_date>=last_full),'next_day_return']=np.nan
    return d.reset_index(),ud

def decompose(c):
    c=c.copy()
    for i in [0,1]:
        c[f'weight_{i}']=c[f'users_{i}']/c[f'users_{i}'].sum()
        c[f'rate_{i}']=c[f'searchers_{i}']/c[f'users_{i}'].replace(0,np.nan)
    # For a missing stratum, its unobserved rate borrows the other date; all change is mix.
    c['rate_0']=c.rate_0.fillna(c.rate_1);c['rate_1']=c.rate_1.fillna(c.rate_0)
    c['structure_contribution']=(c.weight_1-c.weight_0)*(c.rate_1+c.rate_0)/2
    c['within_contribution']=(c.rate_1-c.rate_0)*(c.weight_1+c.weight_0)/2
    c['total_contribution']=c.structure_contribution+c.within_contribution
    return c

def main():
    private=ROOT/'data/private';out=ROOT/'data/processed';out.mkdir(exist_ok=True)
    r=pd.read_csv(private/'rec_clean.csv');s0=pd.read_csv(private/'search_results_clean.csv');u=pd.read_csv(private/'user_features.csv');items=pd.read_csv(private/'item_features.csv')
    s=sessions(s0);s.to_csv(private/'session_metrics.csv',index=False)
    d,ud=daily_metrics(r,s);d.to_csv(out/'daily_metrics.csv',index=False)
    ud=ud.merge(u,on='user_id',validate='many_to_one');ud.to_csv(private/'user_day.csv',index=False)
    seg=ud.groupby('user_id',as_index=False).agg(rec_events=('rec_events','sum'),search_sessions=('search_sessions','sum'),active_days=('event_date','size'),search_days=('has_search','sum'),rec_days=('has_rec','sum'))
    seg['window_segment']=np.select([seg.rec_events.gt(0)&seg.search_sessions.gt(0),seg.search_sessions.gt(0)],['混合使用','仅搜索'],default='仅推荐')
    seg=seg.merge(u,on='user_id',validate='one_to_one');seg.to_csv(private/'user_segments.csv',index=False)
    seg.groupby('window_segment').agg(users=('user_id','size'),rec_events=('rec_events','sum'),search_sessions=('search_sessions','sum')).reset_index().to_csv(out/'window_segments.csv',index=False)
    ud.groupby(['event_date','day_segment']).agg(users=('user_id','size'),rec_events=('rec_events','sum'),search_sessions=('search_sessions','sum')).reset_index().to_csv(out/'daily_segments.csv',index=False)
    full=ud[ud.event_date.between('2023-05-23','2023-05-30')]
    strata=full.groupby(['event_date','search_active_level']).agg(users=('user_id','size'),searchers=('has_search','sum'),rec_users=('has_rec','sum'),return_users=('next_day_return',lambda x:x.sum(min_count=1))).reset_index()
    strata.to_csv(out/'daily_strata.csv',index=False)
    trend=d[d.is_complete_day].copy();trend['change']=trend.search_penetration.diff();j=trend.change.abs().idxmax()
    date1=d.loc[j,'event_date'];date0=d.loc[j-1,'event_date']
    c=strata[strata.event_date==date0][['search_active_level','users','searchers']].merge(strata[strata.event_date==date1][['search_active_level','users','searchers']],on='search_active_level',suffixes=('_0','_1'),how='outer').fillna(0)
    c=decompose(c);c['date_0']=date0;c['date_1']=date1;c.to_csv(out/'decomposition.csv',index=False)
    assert np.isclose(c.total_contribution.sum(),d.loc[j,'search_penetration']-d.loc[j-1,'search_penetration'])
    sf=s[s.event_date.between('2023-05-23','2023-05-30')]
    sources=sf.groupby('search_source').agg(sessions=('session_id','size'),clicked_sessions=('has_click','sum'),users=('user_id','nunique')).reset_index()
    sources['session_ctr']=sources.clicked_sessions/sources.sessions;sources.to_csv(out/'search_sources.csv',index=False)
    srcdaily=s.groupby(['event_date','search_source']).agg(sessions=('session_id','size'),clicked_sessions=('has_click','sum')).reset_index();srcdaily.to_csv(out/'daily_search_sources.csv',index=False)
    rf=r[r.event_date.between('2023-05-23','2023-05-30')].merge(items,on='item_id',how='left',validate='many_to_one')
    rf['first_level_category_name']=rf.first_level_category_name.fillna('未匹配')
    cat=rf.groupby('first_level_category_name').agg(rec_events=('event_id','size'),likes=('like_flag','sum'),search_flags=('search_flag','sum'),related_search_flags=('search_item_related',lambda x:0)).reset_index()
    related=rf[rf.search_flag.eq(1)].groupby('first_level_category_name').search_item_related.sum()
    cat['related_search_flags']=cat.first_level_category_name.map(related).fillna(0).astype(int)
    cat['like_rate']=cat.likes/cat.rec_events;cat['search_flag_rate']=cat.search_flags/cat.rec_events;cat.to_csv(out/'category_metrics.csv',index=False)
    paths=pd.DataFrame({'measure':['推荐交互','含主动搜索标记','搜索标记且与内容相关'], 'events':[len(rf),int(rf.search_flag.sum()),int(rf.loc[rf.search_flag.eq(1),'search_item_related'].sum())]});paths.to_csv(out/'search_flag_path.csv',index=False)
    # Quantify timestamp ambiguity without fabricating watch sequences.
    summary={'sample_users':len(u),'rec_rows':len(r),'search_result_rows':len(s0),'search_sessions':len(s),
      'complete_days':int(d.is_complete_day.sum()),'full_rec_events':len(rf),'full_search_sessions':len(sf),
      'search_user_days':int(trend.search_users.sum()),'active_user_days':int(trend.dau.sum()),
      'weighted_search_penetration':float(trend.search_users.sum()/trend.dau.sum()),
      'weighted_search_session_ctr':float(sf.has_click.mean()),'rec_like_rate':float(rf.like_flag.mean()),
      'rec_search_flag_rate':float(rf.search_flag.mean()),'related_among_search_flags':float(rf.loc[rf.search_flag.eq(1),'search_item_related'].mean()),
      'avg_play_seconds':float(rf.loc[rf.valid_play.eq(1),'playing_time'].mean()/1000),
      'completion_proxy_rate':float(rf.completions.mean()) if 'completions' in rf else float(rf.complete_proxy.sum()/rf.valid_duration.sum()),
      'next_day_return_rate':float(d.loc[d.retention_eligible,'next_day_users'].sum()/d.loc[d.retention_eligible,'dau'].sum()),
      'change_date_0':date0,'change_date_1':date1,'change_pp':float(c.total_contribution.sum()*100),
      'structure_pp':float(c.structure_contribution.sum()*100),'within_pp':float(c.within_contribution.sum()*100)}
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=True,indent=2))

if __name__=='__main__':main()
