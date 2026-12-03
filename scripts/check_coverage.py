"""Read-only full-small-population sensitivity check, export aggregate counts only."""
from pathlib import Path
import json,zipfile
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]

def main():
    frames=[];flag_counts={};hours=[]
    with zipfile.ZipFile(ROOT/'data/raw/KuaiSAR.zip') as z:
        for name,col,scene in [('rec_inter.csv','time','rec'),('src_inter.csv','search_session_time','search')]:
            f=next(n for n in z.namelist() if n.endswith('/'+name));parts=[]
            cols=['user_id',col]+(['search','search_item_related'] if scene=='rec' else [])
            for chunk in pd.read_csv(z.open(f),usecols=cols,chunksize=300000):
                chunk['event_date']=chunk[col].str[:10]
                parts.append(chunk[['user_id','event_date']].drop_duplicates())
                if scene=='rec':
                    for key,n in chunk.groupby(['search','search_item_related']).size().items():flag_counts[str(key)]=flag_counts.get(str(key),0)+int(n)
            pairs=pd.concat(parts).drop_duplicates();pairs[scene]=1;frames.append(pairs)
    both=frames[0].merge(frames[1],on=['user_id','event_date'],how='outer').fillna(0)
    daily=both.groupby('event_date').agg(dau=('user_id','size'),rec_users=('rec','sum'),search_users=('search','sum')).reset_index()
    daily['search_penetration']=daily.search_users/daily.dau;daily.to_csv(ROOT/'data/processed/population_daily_check.csv',index=False)
    for file,col,scene in [('rec_clean.csv','event_time','rec'),('search_results_clean.csv','session_time','search')]:
        d=pd.read_csv(ROOT/'data/private'/file,usecols=[col]);t=pd.to_datetime(d[col]);v=pd.DataFrame({'event_date':t.dt.strftime('%Y-%m-%d'),'hour':t.dt.hour})
        v=v.groupby(['event_date','hour']).size().rename('rows').reset_index();v['scene']=scene;hours.append(v)
    pd.concat(hours).to_csv(ROOT/'data/processed/hourly_coverage.csv',index=False)
    (ROOT/'docs/coverage_check.json').write_text(json.dumps({'full_population_rec_flags':flag_counts},indent=2),encoding='utf-8')
    print(daily.to_string(index=False));print(flag_counts)

if __name__=='__main__':main()
