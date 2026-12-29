"""On-demand research only. Input indexes are IST candle starts. No alert or order path."""
import re
import numpy as np
import pandas as pd
import nifty

STEP=pd.Timedelta('5min')

def decide(spot,volume,end,anchor=False):
    # Reuse all production breakout, structure, trend and room gates.
    proxy,v=nifty.anchored(volume,end) if anchor else nifty.bars(volume,end,True)
    _,call=nifty.assess(spot,volume,end,research_anchor=anchor)
    if not call.get('side'):return None
    d=1 if call['side']=='BUY' else -1
    x=spot.loc[end-STEP]
    size=x.High-x.Low
    wick=x.High-x.Close if d>0 else x.Close-x.Low
    if size<=0 or abs(x.Close-x.Open)<.6*size or wick>.2*size:return None

    if len(proxy)<21:return None
    series=proxy.between_time('09:25','15:30') if anchor else proxy
    baseline=series.Volume.iloc[-21:-1]
    if len(baseline)!=20:return None
    if not np.isfinite(baseline).all() or baseline.min()<=0:return None
    ratio=v.Volume.iloc[-1]/baseline.mean()
    vw=(v[['High','Low','Close']].mean(axis=1)*v.Volume).cumsum()/v.Volume.cumsum()
    ema=proxy.Close.ewm(span=9,adjust=False).mean()
    if (ratio<1.5 or d*(ema.iloc[-1]-vw.iloc[-1])<=0 or
        d*(ema.iloc[-1]-ema.iloc[-2])<=0 or d*(v.Close.iloc[-2]-vw.iloc[-2])<=0):return None
    return dict(day=str(end.date()),at=call['at'],side=call['side'],price=call['price'],
                stop=float(x.Low if d>0 else x.High),volume=round(float(ratio),2))

def settle(row,x,end):
    d=1 if row['side']=='BUY' else -1
    stop=row['stop']
    if d*(x.Open-stop)<=0:
        return dict(row,outcome='Gap through stop · skipped')
    hit=x.Low<=stop if d>0 else x.High>=stop
    exit_price=stop if hit else x.Close
    pnl=d*(exit_price-x.Open)
    reason=('Stop touched' if hit else 'Trend deterioration' if d*(x.Close-row['price'])<0
            and d*(x.Close-x.Open)<0 else 'Pullback inside range' if d*(x.Close-row['price'])<0
            else 'No follow-through' if pnl<=0 else 'Five-minute close')
    return dict(row,entry=float(x.Open),exit=float(exit_price),until=(end+STEP).strftime('%H:%M'),
                pnl=round(float(pnl),4),false=bool(pnl<=0),outcome=reason)

def replay(spot,volume,now,anchor=False):
    trades=[]
    checked=missing=0
    f=spot.loc[spot.index+STEP<=now].sort_index().between_time('09:15','15:25')
    if f.empty or f.index.has_duplicates:raise ValueError('Missing or duplicate data')
    for date in f.index.normalize().unique()[1:]:
        for end in pd.date_range(date+pd.Timedelta('9h30min'),min(now,date+pd.Timedelta('15h25min')),freq=STEP):
            try:
                row=decide(f,volume,end,anchor)
                checked+=1
            except (IndexError,KeyError,ValueError):
                missing+=1
                continue
            if not row:continue
            try:
                _,bars=nifty.bars(f,end+STEP)
                trades.append(settle(row,bars.iloc[-1],end))
            except ValueError:
                trades.append(dict(row,outcome='Next candle unavailable'))
    filled=[t for t in trades if 'pnl' in t]
    failures=sum(t['false'] for t in filled)
    return dict(anchor=anchor,asof=str(f.index[-1]+STEP)[:16],checked=checked,missing=missing,trades=trades,
                filled=len(filled),false=failures,gross=round(sum(t['pnl'] for t in filled),4),
                rate=round(100*(1-failures/len(filled)),1) if filled else None)

def run(symbol,now,anchor=False):
    import feed
    name=symbol.upper().strip().removeprefix('NSE:').removesuffix('.NS')
    index=name in ('NIFTY','NIFTY50','NIFTY 50','^NSEI')
    if not index and not re.fullmatch(r'[A-Z0-9][A-Z0-9&.-]{0,29}',name):raise ValueError()
    spot=feed.fetch('^NSEI' if index else name+'.NS')
    proxy=feed.fetch('NIFTYBEES.NS') if index else spot
    import hold_test
    result=dict(replay(spot,proxy,now,anchor),symbol='NIFTY 50' if index else name)
    if result['trades']:
        try:
            minute=feed.fetch('^NSEI' if index else name+'.NS',minute=True)
            for row in result['trades']:
                row['comparison']=hold_test.compare(row,spot,minute,now)
            result['hold']=hold_test.summary(result['trades'])
        except Exception as exc:
            result['holdError']='One-minute comparison unavailable'
            print('Minute comparison failed',type(exc).__name__,flush=True)
    return result
