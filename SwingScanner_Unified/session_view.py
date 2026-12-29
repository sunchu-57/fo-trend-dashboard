"""Display-only snapshot selection. Never pass older results to the live worker."""
import datetime as dt
import json

def stamp(s):
    return s.get('day',''),s.get('bar',''),s.get('updated','')

def valid(s,now):
    try:
        day,bar,_=stamp(s)
        t=dt.datetime.strptime(day+' '+bar,'%Y-%m-%d %H:%M')
        return (t<=now.replace(tzinfo=None) and '09:30'<=bar<='15:30' and t.minute%15==0
                and s['total']>0 and min(s['coverage'],len(s['rows']))>=s['total']*.8
                and all(r['day']==day and r['bar']==bar for r in s['rows']))
    except (ValueError,TypeError,KeyError,AttributeError):return False

def restore(folder,now):
    best={}
    paths=[folder/'last.json',*sorted(folder.glob('????-??-??.json'),reverse=True)]
    for path in paths:
        if path.name!='last.json' and path.stem<best.get('day',''):break
        try:s=json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError,ValueError):continue
        if valid(s,now) and stamp(s)>stamp(best):best=s
    return best

def choose(live,saved,now):
    if valid(live,now):return live
    return saved if valid(saved,now) else live

def label(snapshot,now):
    if not snapshot.get('bar'):
        snapshot.update(status='Weekend • No saved scan available' if now.weekday()>=5 else snapshot['status'],prices={})
        return
    if snapshot['day']==str(now.date()):return
    snapshot.update(reviewOnly=True,prices={},status='Saved session • '+snapshot['day']+' '+snapshot['bar']+' IST • Review only')
    snapshot['dayEvents']=[dict(e,position='Review') if e.get('position')=='Tracking' else e for e in snapshot.get('dayEvents',[])]

def expected(now,minutes):
    t=min(now,now.replace(hour=15,minute=30,second=0,microsecond=0))
    return t.replace(minute=t.minute//minutes*minutes).strftime('%H:%M')

def eligible(s,now):
    return (now.weekday()<5 and now.strftime('%H:%M')>='09:30'
            and s.get('day')==str(now.date()) and valid(s,now)
            and s.get('bar')==expected(now,15) and s.get('fastTime')==expected(now,5)
            and s.get('fastCoverage',0)>=.8*s['total'])

def visible(s,now):
    if eligible(s,now):return s
    return dict(day=str(now.date()),rows=[],events=[],total=s.get('total',0))
