"""Paper-only comparison of immediate vs one-minute confirmation. IST bar starts."""
import numpy as np
import pandas as pd

M=pd.Timedelta(minutes=1)

def passes(first,direction,level,reference):
    extreme=first.Low if direction==1 else first.High
    return bool(direction*(extreme-level)>=0 and direction*(first.Close-reference)>0)

def fill(bars,d,stop,level):
    entry=float(bars.Open.iloc[0])
    if d*(entry-stop)<=0:return None
    extreme=bars.Low if d==1 else bars.High
    hits=extreme[d*(extreme-stop)<=0]
    if hits.empty:
        exit_price=float(bars.Close.iloc[-1])
        until=bars.index[-1]+M
        reason='Five-minute close'
    else:
        t=hits.index[0]
        exit_price=float(d*min(d*stop,d*bars.loc[t,'Open']))
        until=t+M
        reason='Stop touched'
    return dict(entry=entry,at=bars.index[0].strftime('%H:%M'),exit=exit_price,
                end=until.strftime('%H:%M'),reason=reason,
                bp=10000*d*(exit_price/entry-1),held=bool((d*(extreme-level)>=0).all()))

def compare(row,five,minute,now):
    t=pd.Timestamp(row['day']+' '+row['at'],tz='Asia/Kolkata')
    if t+6*M>min(now,t.normalize()+pd.Timedelta('15h30min')):return None
    d=1 if row['side']=='BUY' else -1
    cols=['Open','High','Low','Close']
    if minute.index.has_duplicates or five.index.has_duplicates:return None
    a=minute.reindex(pd.date_range(t,periods=6,freq=M))[cols]
    pair=five.reindex([t-10*M,t-5*M])[cols]
    for b in (a,pair):
        if not np.isfinite(b.values).all() or (b<=0).any().any():return None
        if (b.High<b[['Open','Close','Low']].max(axis=1)).any() or (b.Low>b[['Open','Close']].min(axis=1)).any():return None
    level=float(pair.iloc[0].High if d==1 else pair.iloc[0].Low)
    accepted=passes(a.iloc[0],d,level,pair.iloc[1].Close)
    baseline=fill(a.iloc[:5],d,row['stop'],level)
    if not baseline:return None
    delayed=fill(a.iloc[1:],d,row['stop'],level) if accepted else None
    return dict(level=level,early=early(row,minute,level),immediate=baseline,accepted=accepted,delayed=delayed)

def summary(rows):
    valid=[r['comparison'] for r in rows if r.get('comparison')]
    out=dict(missing=len(rows)-len(valid))
    for key in ('immediate','early','delayed'):
        group=([c['immediate'] for c in valid if c['early']] if key=='early' else [c[key] for c in valid if c[key]])
        out[key]=dict(count=len(group),wins=sum(x['bp']>0 for x in group),
                      held=sum(x['held'] for x in group),
                      meanBP=round(sum(x['bp'] for x in group)/len(group),3) if group else None)
    return out

def early(row,minute,level):
    """Only the last two completed minutes of the signal candle are visible here."""
    t=pd.Timestamp(row['day']+' '+row['at'],tz='Asia/Kolkata')
    closes=minute.Close.reindex([t-2*M,t-M])
    if not np.isfinite(closes).all() or closes.min()<=0:return None
    d=1 if row['side']=='BUY' else -1
    return bool(d*(closes.iloc[0]-level)>0 and d*(closes.iloc[1]-closes.iloc[0])>0)
