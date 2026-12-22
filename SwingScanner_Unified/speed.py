"""Independent quote monitor. Trading decisions consume closed candles only."""
import json,math,time,threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import requests,pandas as pd
from quality import ZONE
import calls,paper,opening

prices={}
morning_prices={}
def opening_low(a,end):
    # Only contiguous, completed 1m bars starting at 09:15 IST.
    start=end.normalize()+pd.Timedelta(hours=9,minutes=15)
    count=int((end-start).total_seconds()/60)
    if not 1<=count<=75:return
    try:
        stamps=a['timestamp']
        q=a['indicators']['quote'][0]
        i=stamps.index(int(start.timestamp()))
        if stamps[i:i+count]!=list(range(int(start.timestamp()),int(end.timestamp()),60)):return
        lows=q['low'][i:i+count]
        op=q['open'][i]
        if len(lows)!=count or not all(math.isfinite(v) and v>0 for v in [op,*lows]):return
        op=round(op,2)
        return op if round(min(lows),2)==op else 0
    except (ValueError,TypeError,IndexError,KeyError):return

def morning(plan,now):
    at=now.strftime('%H:%M')
    if now.weekday()>4 or not '09:15'<=at<='10:30':return None
    out=dict(at=at,rows=[],checked=0,total=0)
    if plan.get('session')!=str(now.date()):return out
    bases=plan.get('plan',[])
    out['total']=len({r['symbol'] for r in bases})
    checked=set()
    with price_lock:
        for r in bases:
            sym=r['symbol']
            if sym not in morning_prices:continue
            stamp,op,last=morning_prices[sym]
            if stamp.date()!=now.date() or not 0<=(now-stamp).total_seconds()<=110:continue
            if op is None:continue
            checked.add(sym)
            if op>0 and last>=op:
                out['rows'].append(dict(symbol=sym,window=r['window'],daily=r['daily'],pivot=r['pivot'],
                    opening=op,last=last,at=stamp.strftime('%H:%M')))
    out['checked']=len(checked)
    return out
price_lock=threading.Lock()
def current():return pd.Timestamp.now(tz=ZONE)
def eligible(n,minutes):
    t=(n-pd.Timedelta(seconds=10)).floor(str(minutes)+'min')
    return t if n.weekday()<5 and '09:15'<t.strftime('%H:%M')<='15:30' else None

def monitor_quote(symbol,ticker,cutoff):
    try:
        span='5d' if opening.source=='Yahoo' and symbol!='NIFTY 50' and opening.need_history(symbol,cutoff) else '1d'
        url='https://query1.finance.yahoo.com/v8/finance/chart/'+quote(ticker,safe='')+f'?range={span}&interval=1m'
        response=requests.get(url,headers={'User-Agent':'Mozilla/5.0'},timeout=6)
        response.raise_for_status()
        a=response.json()['chart']['result'][0]
        if a['meta']['symbol']!=ticker:return
        for ts,price in reversed(list(zip(a['timestamp'],a['indicators']['quote'][0]['close']))):
            if ts%60 or not price or price<=0 or not math.isfinite(price):continue
            end=pd.Timestamp(ts+60,unit='s',tz='UTC').tz_convert(ZONE)
            if end>cutoff:continue
            if end.date()!=cutoff.date() or not '09:15'<end.strftime('%H:%M')<='15:30':return
            early=end.strftime('%H:%M')<='10:30'
            if early and end==cutoff and opening.source=='Yahoo':opening.observe(symbol,a,end)
            op=opening_low(a,end) if early else None
            with price_lock:
                if early and end>=morning_prices.get(symbol,(end,None,None))[0]:
                    morning_prices[symbol]=(end,op,round(price,2))
                if end>=prices.get(symbol,(end,None))[0]:prices[symbol]=(end,round(price,2))
            break
    except Exception:pass

def quotes():
    n=current()
    with price_lock:
        return {sym:dict(at=t.strftime('%H:%M'),value=v,stale=(n-t).total_seconds()>110) for sym,(t,v) in prices.items() if t.date()==n.date()}

def monitor(watch,getstate):
    previous=None
    # Dedicated capacity for open positions even if the equity universe is slow.
    pools=[ThreadPoolExecutor(4),ThreadPoolExecutor(8)]
    jobs={}
    while True:
        t=eligible(current(),1)
        if t is not None and t!=previous:
            previous=t
            try:
                priority={'NIFTY 50'}
                for path in (calls.BOOK,paper.BOOK):
                    if path.exists():
                        book=json.loads(path.read_text(encoding='utf8'))
                        if path==calls.BOOK:priority.update(x['stock'] for x in book if 'SELL' not in x)
                        else:priority.update(x['Stock'] for x in paper.trades(book) if x['State'] in ('Open','Exit pending','Pending entry'))
                priority.update(e['symbol'] for e in getstate().get('dayEvents',[]) if not e.get('closed'))
                priority.update(r['symbol'] for r in getstate().get('rows',[]) if r['status']=='BUY')
                for job in jobs.values():job.cancel()
                latest=quotes()
                for sym,ticker in sorted(dict(watch,**{'NIFTY 50':'^NSEI'}).items(),key=lambda x:latest.get(x[0],{}).get('at','')):
                    if sym in jobs and not jobs[sym].done():continue
                    jobs[sym]=pools[0 if sym in priority else 1].submit(monitor_quote,sym,ticker,t)
                calls.mark()
            except Exception as e:print('Minute monitor',type(e).__name__,flush=True)
        time.sleep(1)

def last5(f,vw,bad):
    c=f.Close
    e=c.ewm(span=5,adjust=False).mean()
    d=c.ewm(span=9,adjust=False).mean()
    if len(f)<21 or bad.iloc[-1] or not math.isfinite(vw.iloc[-1]):return None
    base=f.Volume.iloc[-21:-1].mean()
    if base<=0:return None
    x,y,z=c.iloc[-1],e.iloc[-1],d.iloc[-1]
    today=f.loc[f.index.normalize()==f.index[-1].normalize()]
    op,lo,hi=[round(float(v),2) for v in (today.Open.iloc[0],today.Low.min(),today.High.max())]
    rule='Flat' if hi==lo else 'O=L' if op==lo else 'O=H' if op==hi else 'Near low' if (op-lo)/op<=.0005 else 'Near high' if (hi-op)/op<=.0005 else 'Neither'
    return dict(stamp=f.index[-1].isoformat(),price=float(x),fast5=float(y),slow5=float(z),openRule=rule,
        dayHigh=hi,dayLow=lo,side5='Above both' if x>max(y,z) else 'Below both' if x<min(y,z) else 'In zone',
        bias5='Bullish' if x>y>z>d.iloc[-2] else 'Bearish' if x<y<z<d.iloc[-2] else 'Mixed',
        rv5=float(f.Volume.iloc[-1]/base),vwap=float(vw.iloc[-1]),hold=float((c.iloc[-12:]>=vw.iloc[-12:]).mean()*100))

def combine(rows,frames,t,cutoff):
    out=[]
    if cutoff.floor('15min')!=t:return out
    for r in rows:
        f=frames[r['symbol']]
        x=f.attrs.get('last5')
        if not x or pd.Timestamp(x['stamp'])!=cutoff:continue
        b=f.loc[t]
        p=x['price']
        passed=(x['bias5']=='Bullish' and r['bias15']=='Bullish' and x['rv5']>=1 and b.rv>=1.5
                and p>max(b.ema23,x['vwap'],b.fast15))
        v=dict(r,**x,confirmed=bool(passed),test='Passed' if passed else 'Blocked',
               bar=cutoff.strftime('%H:%M'),swingBar=r['bar'],swingPrice=r['price'],
               distance=float((p-b.ema9)/b.atr))
        blocks=calls.reasons(v)
        if v['bar']>'15:00':blocks.insert(0,'Entry window closed')
        v['blockers']=' • '.join(blocks) or 'Entry checks passed'
        out.append(v)
    return out

def signals(s,folder):
    path=folder/(s['day']+'-5m.json')
    events=json.loads(path.read_text(encoding='utf8')) if path.exists() else []
    for r in s['rows']:
        sym=r['symbol']
        last=next((e for e in reversed(events) if e['symbol']==sym),None)
        why=''
        if last:
            if last['status']!='BUY' or s['bar']<=last['changed']:continue
            if r['price']<=last['sl']:why='5m close at or below initial support'
            elif r['strength']=='Support lost':why='15m support lost'
            if not why:continue
            side='SELL';stop=last['sl']
        elif '11:15'<=s['bar']<='15:00' and calls.qualified(r):
            side='BUY';stop=max(r['vwap'],r['ema23']);why='5m confirmed with strong 15m trend and 1h hold'
        else:continue
        events.append(dict(day=s['day'],symbol=sym,changed=s['bar'],status=side,opening=r.get('openRule'),price=round(r['price'],2),sl=round(stop,2),reason=why))
    paper.write(path,json.dumps(events))
    return events
