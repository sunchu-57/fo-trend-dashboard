"""One local history for the trading date. Never used for order or alert generation."""
import threading,json
from pathlib import Path
import nifty
folder=None
lock=threading.Lock()
error=''

def update(day,groups=None):
    global error
    if not folder:return []
    with lock:
        path=Path(folder)/'signal-history.json'
        try:
            doc=json.loads(path.read_text()) if path.exists() else {}
            if doc.get('day','')>day:return []
            rows=doc.get('rows',[]) if doc.get('day')==day else []
            if groups:
                for group,stamp,items in groups:
                    active={(r['symbol'],r['side']):r for r in rows if r['group']==group and not r.get('end')}
                    for item in items:
                        key=(item['symbol'],item['side'])
                        if key in active:active.pop(key)['seen']=stamp
                        elif not any(r['group']==group and r['symbol']==key[0] and r['side']==key[1] and r['at']==item['at'] for r in rows):
                            rows.append(dict(group=group,seen=stamp,symbol=key[0],side=key[1],at=item['at'],price=item['price']))
                    if group=='Opening':continue
                    for row in active.values():
                        if row['at']<stamp:row['end']=stamp
                tmp=path.with_suffix('.tmp')
                tmp.write_text(json.dumps(dict(day=day,rows=rows),allow_nan=False))
                tmp.replace(path)
                error=''
            return rows
        except Exception:
            error='Signal history unavailable'
            return []

def record(s,now):
    day=s['day']
    if day!=str(now.date()) or s.get('fastTime')!=now.floor('5min').strftime('%H:%M'):return
    n=s['niftyCall']
    groups=[]
    if nifty.current(s,now) and 'vwap' in n:
        groups.append(('NIFTY',n['at'],[dict(n,symbol='NIFTY 50')] if n.get('side') else []))
    elif nifty.current(s,now) and n.get('reason')=='Trends not aligned':
        groups.append(('NIFTY',n['at'],[]))
    t=s['bar']
    v=s.get('vcp') or {}
    if v.get('ready') and v.get('session')==day and v.get('candle')==t and not v.get('pause'):
        groups.append(('Swing',t,[dict(symbol=r['symbol'],at=t,side='BUY',price=r['last']) for r in v.get('confirmed',[]) if r.get('why')=='Held beyond first candle']))
    l=s.get('lists') or {}
    if l.get('asof')==day+' '+t and l.get('coverage',0)>=.8*s['total']:
        groups.append(('Intraday',t,[dict(r,side=r['direction']) for k in ('long','short') for r in l.get(k,[]) if r.get('direction') in ('BUY','SELL')]))
    update(day,groups)
