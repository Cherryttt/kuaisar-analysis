"""Download the official small archive, sample users, retain their entire window."""
from pathlib import Path
import argparse, hashlib, json, subprocess, urllib.request, zipfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://zenodo.org/api/records/8181109/files/KuaiSAR.zip/content'
MD5 = 'daea8cbf605db6bd5841740f0e4a12d9'

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--users',type=int,default=5000); ap.add_argument('--seed',type=int,default=20261203)
    args=ap.parse_args()
    raw=ROOT/'data/raw'; private=ROOT/'data/private'; raw.mkdir(parents=True,exist_ok=True);private.mkdir(parents=True,exist_ok=True)
    archive=raw/'KuaiSAR.zip'
    if not archive.exists():
        cmd=['curl.exe','-f','-L','--retry','3','--connect-timeout','30',URL,'-o',str(archive)]
        proxy=urllib.request.getproxies().get('https')
        if proxy:cmd.extend(['--proxy',proxy])
        subprocess.run(cmd,check=True)
    digest=hashlib.file_digest(archive.open('rb'),'md5').hexdigest()
    if digest!=MD5:raise ValueError('Archive MD5 mismatch; remove incomplete archive and retry download')
    quality={'source':URL,'md5':digest,'seed':args.seed,'sample_users_requested':args.users,'tables':{}}
    with zipfile.ZipFile(archive) as z:
        def member(name):
            matches=[s for s in z.namelist() if s.endswith('/'+name) or s==name]
            if len(matches)!=1:raise ValueError((name,matches))
            return matches[0]
        users=pd.read_csv(z.open(member('user_features.csv')))
        quality['user_feature_source_columns']=users.columns.tolist()
        # Official small archive spells this field reco_active_level.
        users=users.rename(columns={'reco_active_level':'rec_active_level'})
        quality['population_users']=len(users)
        if users.user_id.duplicated().any():raise ValueError('Duplicate user feature primary key')
        if not 0<args.users<=len(users):raise ValueError('Sample size outside user population')
        ids=np.sort(np.random.default_rng(args.seed).choice(np.sort(users.user_id.unique()),args.users,replace=False))
        users=users[users.user_id.isin(ids)][['user_id','search_active_level','rec_active_level']].sort_values('user_id')
        users.to_csv(private/'user_features.csv',index=False)
        tables={}
        for name in ['rec_inter.csv','src_inter.csv']:
            parts=[];n=0
            for c in pd.read_csv(z.open(member(name)),chunksize=250000):
                n+=len(c);parts.append(c[c.user_id.isin(ids)])
            df=pd.concat(parts,ignore_index=True)
            q={'source_rows':n,'sample_rows_before_dedup':len(df),'columns':df.columns.tolist(),
               'missing':df.isna().sum().to_dict(),'exact_duplicate_rows':int(df.duplicated().sum())}
            # Exact repeated source records removed only; timestamp ties and repeat items survive.
            df=df.drop_duplicates().reset_index(drop=True)
            q['sample_rows']=len(df);quality['tables'][name]=q;tables[name]=df
            print(name,q['source_rows'],q['sample_rows'],flush=True)
        rec=tables['rec_inter.csv'];src=tables['src_inter.csv']
        for df,col,unix in [(rec,'time','timestamp'),(src,'search_session_time','search_session_timestamp')]:
            dt=pd.to_datetime(df[col],errors='coerce')
            if dt.isna().any() or df[['user_id','item_id']].isna().any().any():raise ValueError('Invalid key/time')
            df[col]=dt;df['event_date']=dt.dt.strftime('%Y-%m-%d')
            q=quality['tables']['rec_inter.csv' if col=='time' else 'src_inter.csv']
            q['time_min']=str(dt.min());q['time_max']=str(dt.max())
            ts=pd.to_datetime(df[unix],unit='ms',utc=True).dt.tz_convert('Asia/Shanghai').dt.tz_localize(None)
            q['unix_time_difference_over_1sec']=int(((dt-ts).abs().dt.total_seconds()>1).sum())
        for col in ['click','like','search','search_item_related']:
            if not rec[col].isin([0,1]).all():raise ValueError('Invalid binary: '+col)
        if not src.click_cnt.ge(0).all():raise ValueError('Invalid click count')
        rec=rec.rename(columns={'time':'event_time','like':'like_flag','search':'search_flag'})
        rec['valid_play']=(np.isfinite(rec.playing_time)&rec.playing_time.ge(0)).astype(int)
        rec['valid_duration']=(rec.valid_play.eq(1)&np.isfinite(rec.duration_ms)&rec.duration_ms.gt(0)).astype(int)
        rec['complete_proxy']=(rec.valid_duration.eq(1)&rec.playing_time.ge(rec.duration_ms)).astype(int)
        rec['event_id']=np.arange(1,len(rec)+1)
        rq=quality['tables']['rec_inter.csv']
        rq.update({'invalid_play_rows':int(rec.valid_play.eq(0).sum()),'invalid_completion_denominator_rows':int(rec.valid_duration.eq(0).sum()),
                   'playing_exceeds_duration_valid':int((rec.valid_duration.eq(1)&rec.playing_time.gt(rec.duration_ms)).sum()),
                   'same_user_timestamp_rows':int(rec.duplicated(['user_id','event_time'],keep=False).sum())})
        src=src.rename(columns={'search_session_id':'session_id','search_session_time':'session_time'})
        src['search_source']=src.search_source.fillna('UNKNOWN');src['item_type']=src.item_type.fillna('UNKNOWN');src['result_id']=np.arange(1,len(src)+1)
        sq=quality['tables']['src_inter.csv'];g=src.groupby(['user_id','session_id'])
        sq['session_id_shared_across_users']=int(src.groupby('session_id').user_id.nunique().gt(1).sum())
        sq['sessions_with_conflicting_time']=int(g.session_time.nunique().gt(1).sum())
        sq['sessions_with_conflicting_source']=int(g.search_source.nunique().gt(1).sum())
        if sq['sessions_with_conflicting_time'] or sq['sessions_with_conflicting_source']:raise ValueError('Conflicting session metadata')
        wanted=set(rec.item_id)|set(src.item_id);parts=[];n=0;all_ids=[]
        for c in pd.read_csv(z.open(member('item_features.csv')),usecols=['item_id','first_level_category_name'],chunksize=250000):
            n+=len(c);all_ids.append(c.item_id);parts.append(c[c.item_id.isin(wanted)])
        keys=pd.concat(all_ids,ignore_index=True)
        if keys.duplicated().any():raise ValueError('Duplicate item feature primary key')
        items=pd.concat(parts,ignore_index=True)
        quality['tables']['item_features.csv']={'source_rows':n,'retained_rows':len(items),'primary_key_duplicates':0,'missing_category':int(items.first_level_category_name.isna().sum())}
        for name,df in [('rec_inter.csv',rec),('src_inter.csv',src)]:
            quality['tables'][name]['user_match_rate']=float(df.user_id.isin(users.user_id).mean())
            quality['tables'][name]['item_match_rate']=float(df.item_id.isin(items.item_id).mean())
        items['first_level_category_name']=items.first_level_category_name.fillna('未知')
        items.to_csv(private/'item_features.csv',index=False)
        rec[['event_id','user_id','item_id','event_time','event_date','playing_time','duration_ms','click','like_flag','search_flag','search_item_related','valid_play','valid_duration','complete_proxy']].to_csv(private/'rec_clean.csv',index=False)
        src[['result_id','user_id','session_id','session_time','event_date','search_source','item_id','item_type','click_cnt']].to_csv(private/'search_results_clean.csv',index=False)
    (ROOT/'docs/quality.json').write_text(json.dumps(quality,ensure_ascii=False,indent=2,default=int),encoding='utf-8')
    print('Prepared real user sample and quality.json',flush=True)

if __name__=='__main__':main()
