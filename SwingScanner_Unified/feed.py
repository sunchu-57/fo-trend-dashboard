"""Yahoo chart reader with a fixed scan cutoff."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import requests,pandas as pd
from quality import features,ZONE

def fetch(ticker,alternate=False,*,minute=False):
    host='query2' if alternate else 'query1'
    url=f'https://{host}.finance.yahoo.com/v8/finance/chart/'+quote(ticker,safe='')+'?range=5d&interval='+('1m' if minute else '5m')
    res=requests.get(url,headers={'User-Agent':'Mozilla/5.0'},timeout=5 if alternate else 12)
    res.raise_for_status()
    a=res.json()['chart']['result'][0]
    if a['meta']['symbol']!=ticker:raise ValueError('Symbol mismatch')
    ix=pd.to_datetime(a['timestamp'],unit='s',utc=True).tz_convert(ZONE)
    f=pd.DataFrame(a['indicators']['quote'][0],index=ix).rename(columns=str.title)
    if minute:return f[ix.second==0].sort_index()
    return f[(ix.minute%5==0)&(ix.second==0)]

def download(watch,now):
    def read(pair):
        sym,ticker=pair
        try:
            bars=features(sym,fetch(ticker),now)
            if bars.empty:raise ValueError('No full bars')
            return sym,bars,None
        except Exception as e:return sym,None,type(e).__name__
    results,errors={},{}
    with ThreadPoolExecutor(10) as pool:
        for sym,bars,err in pool.map(read,watch.items()):
            if err:errors[sym]=err
            else:results[sym]=bars
    return results,errors

def spot(t,history=None):
    try:
        f=fetch('^NSEI')
        f=f.between_time('09:15','15:25').sort_index()
        f.index+=pd.Timedelta(minutes=5)
        if history is not None:
            for stamp,row in f.loc[f.index.normalize()==t.normalize()].iterrows():
                if pd.notna(row.Close):history[stamp.strftime('%H:%M')]=float(row.Close)
                if stamp.strftime('%H:%M')=='09:20' and pd.notna(row.Open):history['open']=float(row.Open)
        f=f.loc[:t].dropna(subset=['Close'])
        g=f.Close.groupby(f.index.ceil('15min'))
        c=g.last()[g.count()==3]
        if c.index[-1]!=t or len(c)<9:return None
        def bias(series):
            a=series.ewm(span=5,adjust=False).mean().iloc[-1]
            d=series.ewm(span=9,adjust=False).mean()
            return 'Bullish' if series.iloc[-1]>a>d.iloc[-1]>d.iloc[-2] else 'Bearish' if series.iloc[-1]<a<d.iloc[-1]<d.iloc[-2] else 'Mixed'
        return f'{c.iloc[-1]:,.2f}  •  5m {bias(f.Close)}  •  15m {bias(c)}'
    except Exception:return None

_retry_order={}
def recover(watch,results,errors,now):
    # Retry one small batch at the same cutoff. Never synthesize missing bars.
    start=now.normalize()+pd.Timedelta('9h30min')
    end=min(now.floor('15min'),now.normalize()+pd.Timedelta('15h30min'))
    if end<start:return
    slots=pd.date_range(start,end,freq='15min')
    def complete(b):
        if b is None:return False
        a=b.loc[start:end]
        return pd.Timestamp((b.attrs.get('last5') or {}).get('stamp'))==min(now.floor('5min'),now.normalize()+pd.Timedelta('15h30min')) and a.index.equals(slots) and a.valid.all() and a.warm.all() and a.norm.notna().all()
    pending=[s for s in watch if not complete(results.get(s))]
    pending.sort(key=lambda s:_retry_order.get(s,0))
    def retry(s):
        try:
            b=features(s,fetch(watch[s],alternate=True),now)
            if complete(b) and pd.Timestamp((b.attrs.get('last5') or {}).get('stamp'))==min(now.floor('5min'),now.normalize()+pd.Timedelta('15h30min')):return s,b
        except Exception:pass
        return s,None
    if not pending:return
    with ThreadPoolExecutor(6) as pool:
        for s,b in pool.map(retry,pending[:12]):
            _retry_order[s]=now.value
            if b is not None:
                results[s]=b
                errors.pop(s,None)
