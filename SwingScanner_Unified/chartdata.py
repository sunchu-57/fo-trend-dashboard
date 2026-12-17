"""Keep charts tied to the exact intraday scan snapshot."""
import json
import threading
import pandas as pd
from quality import ZONE

def pack(frame):
    cols=['o','h','l','price','vol','vwap','ema9','ema23','rv','hold','clv']
    block=frame.reindex(columns=cols).round(5)
    block.insert(0,'end',frame.index.strftime('%Y-%m-%d %H:%M'))
    return json.loads(block.to_json(orient='values'))

def daily_prices(symbol,day):
    import yfinance as yf
    f=yf.Ticker(symbol+'.NS').history(period='1y',interval='1d',auto_adjust=False,actions=False,timeout=8)
    if f.empty:raise ValueError('Daily history unavailable')
    f=f[['Open','High','Low','Close','Volume']].dropna()
    if f.index.tz is not None:f.index=f.index.tz_convert(ZONE)
    f=f[f.index.strftime('%Y-%m-%d')<=day].copy()
    f.columns=['o','h','l','price','vol']
    f.index=pd.to_datetime(f.index.strftime('%Y-%m-%d')+' 15:30')
    return pack(f)

_cache={}
_lock=threading.Lock()
def daily(symbol,day,bar):
    key=(symbol,day)
    with _lock:
        if key not in _cache or (_cache[key][0]<'15:30' and bar=='15:30'):
            series=daily_prices(symbol,day)
            if not series:raise ValueError('Daily history unavailable')
            _cache[key]=bar,series
        series=_cache[key][1]
    return [v for v in series if v[0][:10]<day or bar=='15:30']
