"""Independent NSE chart source. No scan, ranking, account or ledger access."""
import re
from urllib.parse import quote
import pandas as pd
import requests
from chartdata import pack
from quality import ZONE

def candles(result,tf,now):
    q=result['indicators']['quote'][0]
    dates=pd.to_datetime(result['timestamp'],unit='s',utc=True).tz_convert(ZONE)
    f=pd.DataFrame({k:q[v] for k,v in zip(['o','h','l','price','vol'],['open','high','low','close','volume'])},index=dates)
    f=f.sort_index().dropna(subset=['o','h','l','price'])
    f=f[~f.index.duplicated(keep='last')]
    if tf=='1d':
        f.index=f.index.normalize()+pd.Timedelta('15h30min')
        return pack(f.loc[f.index<=now])
    step=1 if tf=='1m' else 5
    f=f.between_time('09:15','15:29' if step==1 else '15:25')
    f=f[(f.index.minute%step==0)&(f.index.second==0)]
    f.index+=pd.Timedelta(minutes=step)
    f=f.loc[f.index<=now]
    day=f.index.date
    v=f.vol.fillna(0)
    turnover=((f.h+f.l+f.price)/3*v).groupby(day).cumsum()
    f['vwap']=turnover/v.groupby(day).cumsum().replace(0,float('nan'))
    if tf=='15m':
        g=f.resample('15min',closed='right',label='right')
        f=g.agg({'o':'first','h':'max','l':'min','price':'last','vol':'sum','vwap':'last'})[g.size()==3]
    for n in (9,23):
        f['ema'+str(n)]=f.price.ewm(span=n,adjust=False).mean()
    return pack(f)

def fetch(symbol,tf):
    name=symbol.upper().strip().removeprefix('NSE:').removesuffix('.NS')
    if name in ('NIFTY','NIFTY 50','NIFTY50','^NSEI'):ticker='^NSEI'
    elif re.fullmatch(r'[A-Z0-9][A-Z0-9&.-]{0,29}',name):ticker=name+'.NS'
    else:raise ValueError('Invalid symbol')
    if tf not in ('1m','5m','15m','1d'):raise ValueError('Invalid interval')
    params='range=1y&interval=1d' if tf=='1d' else 'range=5d&interval=1m' if tf=='1m' else 'range=5d&interval=5m'
    for host in ('query1','query2'):
        try:
            url=f'https://{host}.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?{params}'
            r=requests.get(url,headers={'User-Agent':'Mozilla/5.0'},timeout=9)
            r.raise_for_status()
            result=r.json()['chart']['result'][0]
            if result['meta']['symbol'].upper()!=ticker:continue
            rows=candles(result,tf,pd.Timestamp.now(tz=ZONE))
            if rows:return rows
        except (requests.RequestException,ValueError,IndexError,KeyError,TypeError):continue
    raise ValueError('No completed candles')
