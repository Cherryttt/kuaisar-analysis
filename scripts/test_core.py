"""Small, synthetic edge-case fixture; never used as project findings."""
import pandas as pd
from analyze import sessions, daily_metrics, decompose

r = pd.DataFrame(dict(user_id=[1,1,2,1], event_date=['2023-05-23']*3+['2023-05-24'],
    playing_time=[10,20,0,10], like_flag=[1,0,0,0], search_flag=[1,0,0,0],
    valid_play=[1]*4, valid_duration=[1,1,0,1], complete_proxy=[1,1,0,1]))
s = pd.DataFrame(dict(user_id=[1,1,2,3], session_id=[9,9,9,10],
    session_time=['2023-05-23 09:00:00']*3+['2023-05-24 09:00:00'],
    event_date=['2023-05-23']*3+['2023-05-24'], search_source=['USER_INPUT']*4,
    click_cnt=[0,1,0,0]))
ss=sessions(s)
assert len(ss)==3 and ss.has_click.sum()==1, 'session key must include user'
d, ud=daily_metrics(r,ss,first_full='2023-05-23',last_full='2023-05-24')
a=d.iloc[0]
assert a.dau==2 and a.search_users==2 and a.search_sessions==2
assert a.search_clicked_sessions==1 and a.search_session_ctr==.5
assert a.rec_like_rate==1/3 and a.completion_proxy_rate==1
assert a.next_day_users==1 and a.next_day_return_rate==.5
assert pd.isna(d.iloc[-1].next_day_return_rate), 'censored final day must be null'
c=decompose(pd.DataFrame({'group':['a','b'],'users_0':[50,50], 'searchers_0':[10,40],
    'users_1':[75,25],'searchers_1':[30,20]}))
assert abs(c.total_contribution.sum())<1e-12
assert abs(c.structure_contribution.sum()+c.within_contribution.sum())<1e-12
print('PASS: session grain, union DAU, denominators, censoring, exact decomposition')
