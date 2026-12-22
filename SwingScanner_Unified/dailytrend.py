"""Daily swing eligibility. A session's own daily candle cannot qualify its entries."""
import math,time
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from urllib.parse import quote
import requests
import pandas as pd

def decode(a):
    df=pd.DataFrame(a['indicators']['quote'][0],index=pd.to_datetime(a['timestamp'],unit='s',utc=True).tz_convert('Asia/Kolkata').normalize())
    df=df[['open','high','low','close','volume']].sort_index()
    return df[~df.index.duplicated(keep='last')]

def fetch(pair,alternate=False):
    sym,ticker=pair
    try:
        host='query2' if alternate else 'query1'
        url=f'https://{host}.finance.yahoo.com/v8/finance/chart/'+quote(ticker,safe='')+'?range=1y&interval=1d'
        r=requests.get(url,headers={'User-Agent':'Mozilla/5.0'},timeout=9)
        r.raise_for_status()
        a=r.json()['chart']['result'][0]
        if a['meta']['symbol']==ticker:return sym,decode(a)
    except Exception:pass
    return sym,None

_cache={}
def load(watch,n):
    key=(str(n.date()),n.strftime('%H:%M')>='15:40',tuple(sorted(watch.items())))
    if key!=_cache.get('key'):
        _cache.clear()
        _cache.update(key=key,frames={},retry=0)
    frames=_cache['frames']
    if time.monotonic()>=_cache['retry']:
        missing=[p for p in watch.items() if p[0] not in frames]
        with ThreadPoolExecutor(8) as pool:
            for sym,f in pool.map(fetch,missing):
                if f is not None and len(f) and (not key[1] or f.index[-1]==n.normalize()):
                    frames[sym]=f
        _cache['retry']=time.monotonic()+900
    return frames

def assess(f):
    c=f.close
    e,m,l=[c.ewm(span=n,adjust=False).mean() for n in (5,9,23)]
    p=c.iloc[-1]
    up=e.iloc[-1]>m.iloc[-1]>l.iloc[-1]
    down=e.iloc[-1]<m.iloc[-1]<l.iloc[-1]
    d=1 if up else -1 if down else 0
    hold=int(((c-m)*d>0).tail(5).sum()) if d else 0
    dist=100*(p/e.iloc[-1]-1)
    side='Long' if up else 'Short' if down else 'Mixed'
    if not d:state='Mixed'
    elif ((c-m)*d<0).tail(2).all() or (p-l.iloc[-1])*d<0:state='Trend break'
    elif (p-m.iloc[-1])*d<0:state='EMA9 breached'
    elif (m.iloc[-1]-m.iloc[-4])*d<=0 or (l.iloc[-1]-l.iloc[-4])*d<=0 or hold<4:state='Unconfirmed'
    elif dist*d>3:state='Extended'
    elif dist*d<=0:state='Pullback'
    elif ((c-e)*d).iloc[-2]<=0:state='Reclaimed EMA5'
    elif (p-c.iloc[-2])*d<0:state='Pullback'
    else:state='Continuing'
    return dict(dDate=str(f.index[-1].date()),dSide=side,dState=state,dHold=hold,
        dClose=round(p,2),dEMA5=round(e.iloc[-1],2),dEMA9=round(m.iloc[-1],2),dEMA23=round(l.iloc[-1],2),
        dDist=round(dist,2),dChange=round(100*(p/c.iloc[-21]-1),4),
        dLevel=round(f.high.iloc[-1] if up else f.low.iloc[-1],2) if d else None)

def screen_daily(frames,stamp,total):
    if stamp is None:return {}
    # Require the same 21 most recent sessions for comparable return ranks.
    pool={}
    for s,raw in frames.items():
        f=raw.loc[:stamp]
        if len(f)<60 or f.index[-1]!=stamp:continue
        a=f.tail(60)
        if not ((a>0).all().all() and (a.high>=a[['open','close','low']].max(axis=1)).all()
                and (a.low<=a[['open','close']].min(axis=1)).all()):continue
        pool[s]=f
    if not pool:return {}
    dates=Counter(tuple(f.index[-21:]) for f in pool.values()).most_common(1)[0][0]
    result={s:assess(f) for s,f in pool.items() if tuple(f.index[-21:])==dates}
    ranks=pd.Series({s:r['dChange'] for s,r in result.items()},dtype=float).rank(pct=True)*100
    for s,r in result.items():
        rs=ranks[s]
        r['dRS']=round(rs,2)
        if len(result)<total*.8:why='Daily coverage below 80%'
        elif r['dState'] not in ('Pullback','Continuing','Reclaimed EMA5'):why=r['dState']
        elif (r['dSide']=='Long' and rs<80) or (r['dSide']=='Short' and rs>20):why='Outside RS band'
        else:why='Candidate'
        r['dWhy']=why
        r['dGate']=r['dSide'] if why=='Candidate' else ''
    return result

def prepare(history,frames,t,total,after=False):
    day=t.normalize()
    dates=Counter()
    for f in frames.values():
        prior=f.index[f.index<day]
        if len(prior):dates[prior[-1].normalize()]+=1
    date,count=dates.most_common(1)[0] if dates else (None,0)
    prior=screen_daily(history,date,total) if count>=.8*total else {}
    following=after and t.strftime('%H:%M')=='15:30'
    board=screen_daily(history,day,total) if following else prior
    stamp=day if following else date
    return prior,dict(dailyDate=str(stamp.date()) if stamp is not None else 'Unavailable',
        dailyFor='Next session' if following else 'Current session',dailyTotal=total,
        dailyCoverage=len(board),dailyRows=[dict(symbol=s,day=r['dDate'],**r) for s,r in board.items()])

def attach(rows,prior):
    for r in rows:
        r.update(prior.get(r['symbol'],dict(dGate='',dWhy='Daily history unavailable')))
    # Re-rank only eligible multi-day leaders for the swing watch.
    for r in rows:r.pop('swingRank',None)
    leaders=[r for r in rows if r.get('swingAt') and r['dGate']=='Long']
    for i,r in enumerate(sorted(leaders,key=lambda r:(-r['swingRS'],-r['sessionVolume'],r['symbol']))[:5],1):
        r['swingRank']=i
