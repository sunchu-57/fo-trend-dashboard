"""Completed 15m price breakouts with five-minute exit monitoring."""
import csv,io,json,math
from collections import defaultdict
import pandas as pd
import paper

def candles(f,vw,bad):
    c=f.Close
    day=c.index.normalize()
    vol=f.Volume
    rv=vol/vol.shift().rolling(20).mean().replace(0,float('nan'))
    tr=pd.concat([f.High-f.Low,(f.High-c.shift()).abs(),(f.Low-c.shift()).abs()],axis=1).max(axis=1)
    x=f.assign(vw=vw,e9=c.ewm(span=9,adjust=False).mean(),e23=c.ewm(span=23,adjust=False).mean(),
        rv=rv,e5=c.ewm(span=5,adjust=False).mean(),atr=tr.shift().rolling(14).mean(),bad=bad,
        top=f.High.shift().rolling(3).max(),bottom=f.Low.shift().rolling(3).min(),
        opening=f.Open.groupby(day).transform('first'),hi=f.High.groupby(day).cummax(),lo=f.Low.groupby(day).cummin())
    return x.loc[day==day[-1]].to_json(orient='split',date_format='iso')

def read(frame,day):
    z=json.loads(frame.attrs['intraday'])
    rows=[]
    for stamp,values in zip(z['index'],z['data']):
        t=pd.Timestamp(stamp).tz_convert('Asia/Kolkata')
        if str(t.date())!=day:continue
        b=dict(zip(z['columns'],values))
        if b['bad'] or b['vw'] is None or b['rv'] is None:continue
        b.update(end=t.strftime('%H:%M'),stamp=t)
        rows.append(b)
    return rows

def entry(x,prev,mother,b):
    """Use consecutive, completed intraday 15m bars. Five minutes supplies risk only."""
    if not ('10:00'<=b['end']<='14:45') or not prev or not x.ready or not prev.ready:return
    if x.Index-prev.Index!=pd.Timedelta(minutes=15):return
    a=b['atr']
    if not a or not math.isfinite(a) or a<=0:return
    p=round(x.price,2)
    inside=contract=False
    if mother is not None and prev.Index-mother.Index==pd.Timedelta(minutes=15):
        inside=prev.h<=mother.h and prev.l>=mother.l and (prev.h<mother.h or prev.l>mother.l)
        contract=round(prev.h-prev.l,2)<round(mother.h-mother.l,2)
    for d,label,rule in [(1,'BUY','O=L'),(-1,'SELL','O=H')]:
        if (x.Index.strftime("%H:%M")<="10:30" and x.openRule!=rule) or d*(p-round(x.o,2))<=0:continue
        line=prev.dayHigh if d==1 else prev.dayLow
        prior=round(prev.h if d==1 else prev.l,2)
        if d*(p-line)<=0 or d*(p-prior)<=0:continue
        untouched=(prev.l>prev.fast15 if d==1 else prev.h<prev.fast15)
        setups=[]
        if inside: setups.append('Inside')
        elif contract: setups.append('Contraction')
        if untouched: setups.append('Above EMA5' if d==1 else 'Below EMA5')
        if len(setups)!=2:continue
        if not all(math.isfinite(v) for v in (prev.rs,x.rs,prev.rv,x.rv)):continue
        if d==1 and min(prev.rs,x.rs)<80:continue
        if d==-1 and max(prev.rs,x.rs)>20:continue
        if prev.rv<1 or x.rv<1.5:continue
        stop=round(p-d*a,2)
        if stop<=0 or d*(p-stop)<=0:continue
        return dict(status=label,price=p,sl=stop,rs=round(x.rs,2),
            volume=round(b['rv'],2),vol15=round(x.rv,2),level=line,
            reason=' + '.join(setups),opening=x.openRule,prior=prior,
            setupTime=prev.Index.strftime('%H:%M'),setupEMA=round(prev.fast15,4),
            benchmark='15m',setupRS=round(prev.rs,2),setupRV=round(prev.rv,2))

def exit_reason(e,b,prev):
    d=1 if e['status']=='BUY' else -1
    if d*(b['Close']-e['sl'])<=0:return 'Stop on close'
    if b['end']>='15:15':return 'Time exit'
    if prev and all(d*(x['Close']-x['vw'])<0 and d*(x['Close']-x['e9'])<0 for x in (b,prev)):
        return 'Two closes through VWAP and EMA9'
    return ''

def compute(frames,rows,day,total,cutoff,fresh,folder):
    # Each historical decision uses its own observed universe and rank.
    from quality import rank
    z=rank([f.loc[day:day] for f in frames.values()],total)
    contexts={}
    for sym,group in z.groupby('symbol'):
        mother=previous=None
        for x in group.sort_index().itertuples():
            contexts[sym,x.Index]=(x,previous,mother)
            mother,previous=previous,x
    counts=defaultdict(int)
    daily={r['symbol']:r for r in rows}
    series={}
    for sym,f in frames.items():
        if 'intraday' not in f.attrs:continue
        bars=read(f,day)
        series[sym]=bars
        for b in bars:counts[b['stamp']]+=1
    path=folder/(day+'-intraday.json')
    book=json.loads(path.read_text()) if path.exists() else {}
    charts={}
    for sym,bars in series.items():
        charts[sym]=[[day+' '+b['end']]+[b[k] for k in ('Open','High','Low','Close','Volume','vw','e9','e23','rv')] for b in bars]
        e=book.get(sym)
        prev=None
        for b in bars:
            t=b['stamp']
            if t>cutoff:break
            if e:
                if b['end']>e['changed'] and not e.get('closed'):
                    why=exit_reason(e,b,prev)
                    if why:e.update(closed=b['end'],exitPrice=round(b['Close'],2),exitReason=why)
            elif prev and t.minute%15==0 and counts[t]>=total*.8:
                context=contexts.get((sym,t))
                hit=entry(*context,b) if context else None
                trend=daily.get(sym,{})
                if hit and (hit['price']-trend.get('dEMA5',hit['price']))*(1 if hit['status']=='BUY' else -1)<=0:hit=None
                if hit and trend.get('dGate')==('Long' if hit['status']=='BUY' else 'Short') and trend.get('dDate','')<day and trend.get('dDate'):
                    hit.update(dDate=trend['dDate'],dState=trend['dState'],dRS=trend['dRS'])
                    e=book[sym]=dict(**hit,symbol=sym,day=day,changed=b['end'],closed='',exitPrice=None,exitReason='',
                        source='Observed' if t==cutoff and fresh else 'Replay')
            prev=b
    paper.write(path,json.dumps(book,allow_nan=False,default=float))
    events=[]
    for sym,e in book.items():
        bars=series.get(sym,[])
        last=bars[-1] if bars else None
        state='Closed' if e['closed'] else 'Tracking' if last and last['stamp']==cutoff and fresh else 'Review'
        events.append(dict({'benchmark':'Legacy 5m'},**e,position=state,asof=last['end'] if last else '',mark=round(last['Close'],2) if last else None))
    events.sort(key=lambda e:e['changed'],reverse=True)
    if events:
        buf=io.StringIO()
        w=csv.DictWriter(buf,fieldnames=list(dict.fromkeys(k for row in events for k in row)))
        w.writeheader();w.writerows(events)
        paper.write(paper.DIR/(day+'-Intraday.csv'),'\ufeff'+buf.getvalue())
    return events,charts
