"""Closed-bar NIFTY signals. The ETF is compared only to its own session VWAP."""
import numpy as np
import pandas as pd

ROOM=.001

def bars(raw,end,volume=False):
    cols=['Open','High','Low','Close']+(['Volume'] if volume else [])
    f=raw[cols].sort_index().between_time('09:15','15:25').copy()
    f.index+=pd.Timedelta(minutes=5)
    f=f.loc[:end]
    today=f.loc[end.normalize():]
    expected=pd.date_range(end.normalize()+pd.Timedelta('9h20min'),end,freq='5min')
    if not today.index.equals(expected) or f.index.has_duplicates:raise ValueError('Missing or duplicate bars')
    if not np.isfinite(today.values).all() or (today<=0).any().any():raise ValueError('Invalid data')
    if (today.High<today[['Open','Close','Low']].max(axis=1)).any() or (today.Low>today[['Open','Close']].min(axis=1)).any():raise ValueError('Invalid range')
    return f.dropna(),today

def trend(c):
    a=c.ewm(span=5,adjust=False).mean().iloc[-1]
    b=c.ewm(span=9,adjust=False).mean()
    return ('Bullish' if c.iloc[-1]>a>b.iloc[-1]>b.iloc[-2] else
            'Bearish' if c.iloc[-1]<a<b.iloc[-1]<b.iloc[-2] else 'Mixed'),float(b.iloc[-1])

def assess(spot,etf,end,history=None,*,research_anchor=False):
    at=end.strftime('%H:%M')
    out=dict(at=at,reason='Incomplete NIFTY candles')
    if not '09:30'<=at<='15:30' or end!=end.floor('5min'):return None,out
    f,today=bars(spot,end)
    if history is not None:
        history.update({t.strftime('%H:%M'):float(v) for t,v in today.Close.items()})
        history['open']=float(today.Open.iloc[0])
    grouped=f.Close.groupby(f.index.ceil('15min'))
    c=grouped.last()[grouped.count()==3]
    if len(c)<9 or c.index[-1]!=end.floor('15min'):return None,out
    b5,ema=trend(f.Close)
    b15,_=trend(c)
    x,p=today.iloc[-1],today.iloc[-2]
    price=float(x.Close)
    label=f'{price:,.2f}  •  5m {b5}  •  15m {b15}'
    out.update(price=round(price,2),ema=round(ema,2),slow=c.index[-1].strftime('%H:%M'))
    if b5!=b15 or b5=='Mixed':return label,dict(out,reason='Trends not aligned')
    up=b5=='Bullish'
    d=1 if up else -1
    failures=[]
    if d*(price-ema)<=0:failures.append('EMA 9')
    if d*(price-x.Open)<=0 or d*(price-(p.High if up else p.Low))<=0:
        failures.append('Need close above prior high' if up else 'Need close below prior low')
    if d*(x.High-p.High)<=0 or d*(x.Low-p.Low)<=0:
        failures.append('Need higher high and low' if up else 'Need lower high and low')
    # Completed local pivots and prior session extreme, never future bars.
    prior=f.loc[f.index<end.normalize()]
    if prior.empty:failures.append('Prior levels unavailable')
    else:
        prev=prior.loc[prior.index[-1].normalize():]
        levels=today.High if up else -today.Low
        peaks=levels[(levels>=levels.shift(1))&(levels>=levels.shift(-1))]
        refs=[*peaks,levels.iloc[0],prev.High.max() if up else -prev.Low.min()]
        ahead=[v-d*price for v in refs if v>=d*price]
        if ahead:
            gap=min(ahead)
            out['level']=round(float(price+d*gap),2)
            if gap<price*ROOM:failures.append('Nearby resistance' if up else 'Nearby support')
    try:
        if research_anchor:
            _,e=anchored(etf,end)
        else:
            _,e=bars(etf,end,True)
        vwap=float((e[['High','Low','Close']].mean(axis=1)*e.Volume).sum()/e.Volume.sum())
        out.update(vwap=round(vwap,3),etf=round(float(e.Close.iloc[-1]),3))
        if d*(e.Close.iloc[-1]-vwap)<=0:failures.append('NIFTYBEES VWAP failed')
    except Exception:failures.append('NIFTYBEES VWAP unavailable')
    if at>='15:30':failures.append('Session review')
    if not failures:out['side']='BUY' if up else 'SELL'
    out['reason']=' · '.join(failures) or ('Higher high and low' if up else 'Lower high and low')
    return label,out

def read(fetch,end,history=None):
    from concurrent.futures import ThreadPoolExecutor
    try:
        with ThreadPoolExecutor(2) as pool:
            proxy=pool.submit(fetch,'NIFTYBEES.NS')
            spot=fetch('^NSEI')
            try:etf=proxy.result()
            except Exception:etf=None
        return assess(spot,etf,end,history)
    except Exception:return None,dict(reason='NIFTY feed incomplete')

def current(s,now):
    n=s.get('niftyCall') or {}
    total=s.get('total',0)
    return bool(total and not s.get('reviewOnly') and now.weekday()<5 and s.get('day')==str(now.date())
        and '09:30'<=now.strftime('%H:%M')<'15:30'
        and n.get('at')==s.get('fastTime')==now.floor('5min').strftime('%H:%M')
        and n.get('slow')==s.get('bar')==now.floor('15min').strftime('%H:%M')
        and min(s.get('coverage',0),s.get('fastCoverage',0))>=.8*total)


def anchored(raw,end):
    """Replay only. Exclude the first five minutes consistently on every day."""
    full,today=bars(raw,end)
    full=full.join(raw[['Volume']].shift(freq='5min'))
    current=full.loc[today.index[1:]]
    if len(current)<2 or not np.isfinite(current.Volume).all() or (current.Volume<=0).any():
        raise ValueError('Missing research volume')
    return full,current
