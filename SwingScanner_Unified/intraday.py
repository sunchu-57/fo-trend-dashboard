"""Closed five-minute breakout references, with previous completed 15m context."""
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

def entry(b,prev,context):
    p=b['Close']; a=b['atr']
    try:
        op,lo,hi=(round(float(b[k]),2) for k in ('opening','lo','hi'))
    except (KeyError,TypeError,ValueError):return
    if not (0<lo<hi and lo<=op<=hi):return
    if not a or a<=0 or b['rv']<1.25 or context['vol']<1 or abs(p-b['e9'])>2*a:return
    if not '09:35'<=b['end']<='14:45':return
    for d,label in ((1,'BUY'),(-1,'SELL')):
        if op!=(lo if d==1 else hi):continue
        line=b['top'] if d==1 else b['bottom']
        if (context['bias']!=('Bullish' if d==1 else 'Bearish') or
            (context['rs']<80 if d==1 else context['rs']>20)):continue
        if not (d*(p-line)>0 and d*(p-b['opening'])>0 and d*(p-b['vw'])>0 and
                d*(p-b['e5'])>0 and d*(b['e5']-b['e9'])>0 and d*(b['e9']-prev['e9'])>0):continue
        stop=round(p-d*a,2)
        if d*(p-stop)<=0:continue
        return dict(status=label,price=round(p,2),sl=stop,rs=round(context['rs'],2),
            volume=round(b['rv'],2),vol15=round(context['vol'],2),level=round(line,2),
            reason='Above prior 3 highs' if d==1 else 'Below prior 3 lows',
            opening='O=L' if round(b['opening'],2)==round(b['lo'],2) else 'O=H' if round(b['opening'],2)==round(b['hi'],2) else 'Neither')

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
    contexts={(x.symbol,x.Index):dict(vol=x.rv,bias=x.bias15,rs=x.rs)
              for x in z[z.ready].itertuples()}
    counts=defaultdict(int)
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
            elif prev and counts[t]>=total*.8 and counts[t.floor('15min')]>=total*.8:
                context=contexts.get((sym,t.floor('15min')),{})
                hit=entry(b,prev,context) if 'rs' in context else None
                if hit:
                    e=book[sym]=dict(**hit,symbol=sym,day=day,changed=b['end'],closed='',exitPrice=None,exitReason='',
                        source='Observed' if t==cutoff and fresh else 'Replay')
            prev=b
    paper.write(path,json.dumps(book,allow_nan=False,default=float))
    events=[]
    for sym,e in book.items():
        bars=series.get(sym,[])
        last=bars[-1] if bars else None
        state='Closed' if e['closed'] else 'Tracking' if last and last['stamp']==cutoff and fresh else 'Review'
        events.append(dict(e,position=state,asof=last['end'] if last else '',mark=round(last['Close'],2) if last else None))
    events.sort(key=lambda e:e['changed'],reverse=True)
    if events:
        buf=io.StringIO()
        w=csv.DictWriter(buf,fieldnames=events[0].keys())
        w.writeheader();w.writerows(events)
        paper.write(paper.DIR/(day+'-Intraday.csv'),'\ufeff'+buf.getvalue())
    return events,charts
