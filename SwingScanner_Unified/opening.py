"""Live F&O opening observations. The daily swing plan is never an input."""
import math,statistics,threading,time,json
from datetime import datetime,timezone,timedelta
from urllib.parse import quote
import requests
IST=timezone(timedelta(hours=5,minutes=30))
lock=threading.Lock()
history={}
observed={}
symbols=set()
delivery=''
source='Yahoo'
feed_note=''

def active(t):
    return t.weekday()<5 and '09:15'<=t.strftime('%H:%M')<='10:30'

def need_history(sym,t):
    with lock:return active(t) and history.get(sym,(None,))[0]!=t.date()

def baseline(data,t):
    start=int(t.replace(hour=9,minute=15,second=0,microsecond=0).timestamp())
    sessions={}
    for stamp,v in zip(data['timestamp'],data['indicators']['quote'][0].get('volume') or []):
        if stamp>=start or stamp%60:continue
        idx=((stamp-start)%86400)//60
        if idx<75 and v is not None and math.isfinite(v) and v>=0:
            sessions.setdefault(stamp-60*idx,{})[idx]=v
    result=[]
    for day in sorted(sessions)[-4:]:
        acc=[];vol=0
        for i in range(75):
            if i not in sessions[day]:break
            vol+=sessions[day][i]
            acc.append(vol)
        result.append(acc)
    return result

def evaluate(sym,data,end,prior):
    start=int(end.replace(hour=9,minute=15,second=0,microsecond=0).timestamp())
    n=(int(end.timestamp())-start)//60
    if not 1<=n<=75:return None
    vols=[v[n-1] for v in prior if len(v)>=n and v[n-1]>0]
    if len(vols)<3:return None
    ticks=data['timestamp']
    if start not in ticks:return None
    p=ticks.index(start)
    if ticks[p:p+n]!=list(range(start,start+60*n,60)):return None
    q=data['indicators']['quote'][0]
    bars=[]
    for i in range(p,p+n):
        o,h,l,c,v=[q[k][i] for k in ('open','high','low','close','volume')]
        if any(x is None or not math.isfinite(x) or x<=0 for x in (o,h,l,c,v)):return None
        o,h,l,c=[round(x,2) for x in (o,h,l,c)]
        if not 0<l<=min(o,c)<=max(o,c)<=h:return None
        bars.append((o,h,l,c,v))
    op=bars[0][0]
    d=1 if bars[0][3]>op else -1
    if d*(bars[0][3]-op)<=0 or bars[0][2 if d==1 else 1]!=op:return {}
    if any(d*(b[2 if d==1 else 1]-op)<0 for b in bars):return {}
    total=sum(b[4] for b in bars)
    rv=total/statistics.median(vols)
    vw=sum((b[1]+b[2]+b[3])*b[4] for b in bars)/(3*total)
    prev=bars[-2][3] if n>1 else op
    if rv<1.5 or min(d*(c-x) for x in (prev,vw,op))<=0:return {}
    return dict(symbol=sym,side='BUY' if d==1 else 'SELL',at=end.strftime('%H:%M'),price=c,
                opening=op,rule='O=L' if d==1 else 'O=H',vwap=round(vw,2),volume=math.floor(rv*100)/100,
                change=round((c/op-1)*100,2))

def assess(sym,data,end,prior):
    # Empty dict means the opening condition has irreversibly failed.
    start=int(end.replace(hour=9,minute=15,second=0,microsecond=0).timestamp())
    n=(int(end.timestamp())-start)//60
    ticks=data['timestamp']
    if start not in ticks or not 1<=n<=75:return None
    p=ticks.index(start)
    if ticks[p:p+n]!=list(range(start,start+n*60,60)):return None
    q=data['indicators']['quote'][0]
    bars=[]
    for i in range(p,p+n):
        o,h,l,c=[round(q[k][i],2) for k in ('open','high','low','close')]
        if not (0<l<=min(o,c)<=max(o,c)<=h and all(math.isfinite(x) for x in (o,h,l,c))):return None
        bars.append((o,h,l,c))
    op=bars[0][0]
    lo=op==min(x[2] for x in bars)
    hi=op==max(x[1] for x in bars)
    if not (lo or hi):return {}
    first=(q.get('volume') or [None]*len(ticks))[p]
    price=bars[-1][3]
    watch=dict(symbol=sym,side='Watch',at=end.strftime('%H:%M'),price=price,opening=op,
               rule='O=L=H' if lo and hi else 'O=L' if lo else 'O=H',change=round((price/op-1)*100,2))
    if not first or not math.isfinite(first) or first<0:return dict(watch,reason='Opening volume missing')
    good=[x for x in prior if x and x[0]>0]
    row=evaluate(sym,data,end,good)
    if row is None:return dict(watch,reason='Volume history incomplete')
    if not row:
        total=sum(q['volume'][p:p+n])
        rv=total/statistics.median(x[n-1] for x in good if len(x)>=n and x[n-1]>0)
        return dict(watch,volume=math.floor(rv*100)/100,reason='Volume below 1.5×' if rv<1.5 else 'Momentum check failed')
    held=n>1 and bool(evaluate(sym,data,end-timedelta(minutes=1),good))
    return dict(row,reason=('Held 2 minutes' if held else 'Single minute')+(' · Extended' if abs(row['change'])>2 else ''))

def observe(sym,data,end):
    if not active(end) or sym=='NIFTY 50':return
    try:
        if need_history(sym,end):
            prior=baseline(data,end)
            if len(prior)>=3:
                with lock:history[sym]=(end.date(),prior)
        else:
            with lock:prior=history[sym][1]
        row=assess(sym,data,end,prior)
    except (ValueError,KeyError,IndexError,TypeError,ArithmeticError):row=None
    with lock:
        if sym not in observed or observed[sym][0]<=end:observed[sym]=(end,row)

    if row and row.get('side') in ('BUY','SELL'):
        import signal_log
        signal_log.update(str(end.date()),[('Opening',row['at'],[row])])

def snapshot(now):
    if not active(now):return {'active':False}
    end=(now-timedelta(seconds=10)).replace(second=0,microsecond=0)
    rows=[];checked=0;missing=0;received=0
    with lock:
        for sym in symbols:
            stamp,r=observed.get(sym,(None,None))
            if stamp!=end or r is None:continue
            received+=1
            if r and r.get('reason') in ('Opening volume missing','Volume history incomplete'):missing+=1
            else:checked+=1
            if r:rows.append(r)
        total=len(symbols)
    rows.sort(key=lambda x:(x['side']=='Watch',-x.get('volume',0),-abs(x['change']),x['symbol']))
    return dict(active=True,at=end.strftime('%H:%M') if end.hour*60+end.minute>555 else None,
                total=total,checked=checked,rows=rows,delivery=delivery,received=received,missing=missing,source=source,note=feed_note)

def picks(s,sent):
    if not s.get('at') or not s['total'] or s['checked']<.8*s['total'] or s['at'] in sent['minutes']:return []
    remaining=3-len(sent['symbols'])
    return [x for x in s['rows'] if x.get('side')!='Watch' and x['symbol'] not in sent['symbols'] and x['volume']>=2][:max(0,remaining)]

def alerts(gethook,folder):
    global delivery
    attempted=None
    while True:
        time.sleep(5)
        now=datetime.now(IST)
        if not active(now):continue
        try:
            hook=gethook()
            if not hook:
                delivery='Off'
                continue
            s=snapshot(now)
            path=folder/(str(now.date())+'-opening-alerts.json')
            sent=json.loads(path.read_text()) if path.exists() else dict(minutes=[],symbols=[])
            batch=picks(s,sent)
            if not batch or attempted==(now.date(),s["at"]):continue
            lines=[f"Opening momentum · {now.date()} {s['at']} IST · Stock references"]
            for x in batch:
                url='https://www.tradingview.com/chart/?symbol=NSE%3A'+quote(x['symbol'],safe='')
                lines.append(f"{x['side']} {x['symbol']} ₹{x['price']:.2f} · {x['rule']} ₹{x['opening']:.2f} · VWAP ₹{x['vwap']:.2f} · volume {x['volume']}× <{url}>")
            if snapshot(datetime.now(IST)).get('at')!=s['at']:continue
            attempted=(now.date(),s["at"])
            r=requests.post(hook+'?wait=true',json={'content':'\n'.join(lines),'allowed_mentions':{'parse':[]}},timeout=6,allow_redirects=False)
            if r.status_code not in (200,204):
                delivery='HTTP '+str(r.status_code)
                continue
            sent['minutes'].append(s['at'])
            sent['symbols'].extend(x['symbol'] for x in batch)
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(sent))
            tmp.replace(path)
            delivery='Delivered '+s['at']
        except Exception:delivery='Opening delivery error'
