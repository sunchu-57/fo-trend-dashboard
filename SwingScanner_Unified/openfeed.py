"""Optional Upstox opening candles. Keep sources separate for the entire session."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
import os,time,threading,collections,requests
import opening
from opening_ids import KEYS

TOKEN=os.environ.get('UPSTOX_ACCESS_TOKEN','').strip()
def series(candles):
    rows=sorted((int(datetime.fromisoformat(r[0]).timestamp()),*r[1:6]) for r in candles)
    ticks=[r[0] for r in rows]
    if not rows or len(ticks)!=len(set(ticks)):raise ValueError('Missing or duplicate bars')
    return dict(timestamp=ticks,indicators=dict(quote=[{k:[r[i] for r in rows] for i,k in enumerate(('open','high','low','close','volume'),1)}]))

class Limit:
    def __init__(self):
        self.times=collections.deque()
        self.lock=threading.Lock()
        self.pause=0
    def allow(self,now):
        with self.lock:
            while self.times and self.times[0]<=now-1801:self.times.popleft()
            if now<self.pause or len(self.times)>=1850 or (len(self.times)>=420 and self.times[-420]>now-61):return False
            if len(self.times)>=25 and self.times[-25]>now-1.1:return False
            self.times.append(now)
            return True
limit=Limit()
def fetch(sym,end,prior):
    if end.date()!=datetime.now(opening.IST).date():raise TimeoutError()
    if sym not in KEYS:raise ValueError('Unknown equity')
    key='NSE_EQ%7C'+KEYS[sym]+'/minutes/1'
    if prior:key+=f'/{end.date()-timedelta(days=1)}/{end.date()-timedelta(days=12)}'
    else:key='intraday/'+key
    if not prior and (datetime.now(opening.IST)-end).total_seconds()>49:raise TimeoutError()
    while not limit.allow(time.monotonic()):
        if not prior and (datetime.now(opening.IST)-end).total_seconds()>49:raise TimeoutError()
        if prior and (datetime.now(opening.IST)-end).total_seconds()>300:raise TimeoutError()
        time.sleep(.1)
    res=requests.get('https://api.upstox.com/v3/historical-candle/'+key,
        headers={'Authorization':'Bearer '+TOKEN,'Accept':'application/json'},timeout=6,allow_redirects=False)
    if res.status_code in (429,401,403):
        limit.pause=time.monotonic()+60
        opening.feed_note='Upstox HTTP '+str(res.status_code)
    res.raise_for_status()
    return series(res.json()['data']['candles'])

def monitor(watch):
    day=None;last=None;excluded=set();jobs={}
    def read(s,end,prior):
        try:
            data=fetch(s,end,prior)
            if prior:
                p=opening.baseline(data,end)
                if len(p)>=3:
                    with opening.lock:opening.history[s]=(end.date(),p)
            else:
                opening.observe(s,data,end)
                with opening.lock:
                    item=opening.observed.get(s)
                    if item and item[0]==end and item[1]=={}:excluded.add(s)
        except Exception:
            if not opening.feed_note:opening.feed_note='Some Upstox requests failed'
    with ThreadPoolExecutor(6) as warm, ThreadPoolExecutor(12) as pool:
        while True:
            time.sleep(1)
            now=datetime.now(opening.IST)
            if now.weekday()>=5 or not '09:00'<=now.strftime('%H:%M')<='10:30':continue
            if day!=now.date():
                day=now.date();excluded.clear();jobs={};opening.feed_note=''
                for s in watch:warm.submit(read,s,now,True)
            end=(now-timedelta(seconds=10)).replace(second=0,microsecond=0)
            if end==last or end.strftime('%H:%M')<'09:16':continue
            last=end
            with opening.lock:skip=excluded.copy()
            for s in watch:
                if s in skip:
                    with opening.lock:opening.observed[s]=(end,{})
                elif s not in jobs or jobs[s].done():jobs[s]=pool.submit(read,s,end,False)
