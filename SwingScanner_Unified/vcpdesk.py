"""Daily plan and five-minute observations, isolated from the 15-minute signal gate."""
import os, json, time, math, threading, hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
import pandas as pd
import numpy as np
import dailytrend, vcp
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parent/'data'/'base-history'
CURRENT={}
ISSUES={}
RETRY={}
TARGET={}
VERSION='bases-4.8'
PROGRESS={}
def file_for(ticker):
    return ROOT/(hashlib.sha256(ticker.encode()).hexdigest()+'.json')

def valid(f):
    return ((f>0).all(axis=1)&(f.high>=f[['open','close','low']].max(axis=1))&(f.low<=f[['open','close']].min(axis=1))&np.isfinite(f).all(axis=1))

def clean(f,cut):
    if f is None or f.empty:return None
    f=f.loc[(f.index<=cut)&(f.volume>0),['open','high','low','close','volume']].sort_index()
    f=f[~f.index.duplicated(keep='last')]
    if f.empty or not valid(f.tail(60)).all():return None
    return f

def cache(ticker,cut):
    try:
        rec=json.loads(file_for(ticker).read_text(encoding='utf8'))
        if rec['ticker']!=ticker:return
        f=pd.DataFrame(rec['rows'],columns=['date','open','high','low','close','volume'])
        f.index=pd.to_datetime(f.pop('date')).dt.tz_localize('Asia/Kolkata')
        return clean(f,cut)
    except (ValueError,KeyError,OSError,TypeError,AttributeError):return None

def save(ticker,f):
    ROOT.mkdir(exist_ok=True,parents=True)
    path=file_for(ticker);tmp=path.with_suffix('.tmp')
    rows=[[str(t.date()),*values] for t,*values in f.itertuples(name=None)]
    tmp.write_text(json.dumps(dict(ticker=ticker,rows=rows),allow_nan=False),encoding='utf8')
    os.replace(tmp,path)

def prev(day):
    d=day-pd.Timedelta(days=1)
    while d.weekday()>=5:d-=pd.Timedelta(days=1)
    return d

def load(watch,n):
    global ISSUES,PROGRESS
    PROGRESS=dict(date=str(n.date()),text='Reading daily cache',total=len(watch))
    try:
        return _load(watch,n)
    except Exception as exc:
        PROGRESS=dict(date=str(n.date()),text='Daily load failed · '+type(exc).__name__+' · retry on next scan')
        raise

def _load(watch,n):
    global ISSUES,PROGRESS,CURRENT
    day=n.normalize();end=n.strftime('%H:%M')>='15:40'
    cut=day if end else day-pd.Timedelta(days=1)
    expected=day if end else TARGET.get(day,prev(day))
    key=(day,end)
    if RETRY.get('key')!=key:
        RETRY.clear();RETRY['key']=key;ISSUES={}
        for s,ticker in watch.items():
            try:f=cache(ticker,cut)
            except Exception:f=None
            if f is not None:RETRY[s]=f
    now=time.monotonic()
    jobs=[]
    for s,ticker in watch.items():
        f=RETRY.get(s)
        if (f is None or f.index[-1]<expected or len(f)<220 or s in ISSUES) and now>=RETRY.get(('next',s),0):
            jobs.append((s,ticker))
    def retrieve(pair):
        try:
            s=pair[0]
            alt=bool(RETRY.get(('alternate',s),False))
            RETRY['alternate',s]=not alt
            return clean(dailytrend.fetch(pair,alternate=True)[1] if alt else dailytrend.fetch(pair)[1],cut)
        except Exception:return None
    def available():
        return {s:RETRY[s] for s in watch if s in RETRY}
    def show(message,preview=False,force=False):
        global PROGRESS,CURRENT
        validframes=available()
        size=sum(f.index[-1]>=TARGET.get(day,prev(day)) for f in validframes.values())
        PROGRESS=dict(date=str(day.date()),text=message+' · daily files through prior session '+str(size)+'/'+str(len(watch)),total=len(watch))
        if preview and size and (force or CURRENT.get('session')!=str(day.date()) or not CURRENT.get('dailyCount')):
            try:
                plan=build(watch,validframes,{},n)
                plan.update(pause='Provisional daily list · awaiting intraday checks',preview=True,issues={k:v for k,v in plan['issues'].items() if k in ISSUES})
                json.dumps(plan,allow_nan=False,default=float)
                CURRENT=plan
            except Exception as exc:
                print('Daily preview failed',repr(exc),flush=True)
    show('Checking daily history',True)
    if jobs:
        with ThreadPoolExecutor(8) as pool:
            futures={pool.submit(retrieve,pair):pair for pair in jobs}
            for done,future in enumerate(as_completed(futures),1):
                s,ticker=futures[future]
                f=future.result()
                if done%10==0 or done==1:
                    show('Daily downloads '+str(done)+'/'+str(len(jobs)),done>=min(50,len(jobs)))
                RETRY['next',s]=now+90
                old=RETRY.get(s)
                if f is None or len(f)<220 or (old is not None and f.index[-1]<old.index[-1]):
                    continue
                if old is not None and len(f)<len(old)-5 and f.index[-1]==old.index[-1]:continue
                RETRY[s]=f
                try:save(ticker,f)
                except (OSError,ValueError):pass
    show('Checking intraday bars',True, bool(jobs and CURRENT.get('preview')))
    return available()

def previous_stamp(frames,day):
    dates=Counter()
    for b in frames.values():
        ix=b.index[b.index<day]
        if len(ix):dates[ix[-1].normalize()]+=1
    return dates.most_common(1)[0] if dates else (None,0)

def build(watch,hist,frames,n):
    global ISSUES
    day=n.normalize();total=len(watch);required=math.ceil(.8*total)
    cut=min(n.floor('5min'),day+pd.Timedelta('15h30min'))
    stamp=cut.floor('15min')
    prior,count=previous_stamp(frames,day)
    if prior is not None and count>=required:TARGET[day]=prior
    else:prior=TARGET.get(day,prev(day))
    live=stamp>=day+pd.Timedelta('9h30min')
    out=dict(engine=VERSION,session=str(day.date()),prior=str(prior.date()),asof=cut.strftime('%Y-%m-%d %H:%M'),total=total,required=required,
             watch=[],confirmed=[],other=[],review=[],plan=[],excluded={},issues={},covered=0,dailyCount=0,
             candle=stamp.strftime('%H:%M') if live else 'pending',ready=False)
    daily={};bad={};bars={};issues=out['issues']
    for s in watch:
        f=hist.get(s)
        if f is None:bad[s]='No usable daily download or cache';continue
        a=f.loc[f.index<=prior]
        if not len(a) or a.index[-1]!=prior:
            bad[s]='Daily ends '+(str(a.index[-1].date()) if len(a) else 'before history')+' · need '+str(prior.date());continue
        if len(a)<220:bad[s]='Fewer than 220 daily bars';continue
        daily[s]=a
    common=Counter(tuple(a.index[-21:]) for a in daily.values())
    wanted=common.most_common(1)[0][0] if common else ()
    metrics={}
    for s,a in daily.items():
        if tuple(a.index[-21:])!=wanted:bad[s]='Daily calendar mismatch';continue
        r=vcp.measures(a).iloc[-1]
        if not r.ok or not np.isfinite(r.high52):bad[s]='Invalid OHLCV or short 52-week history';continue
        metrics[s]=r
    ISSUES=bad.copy()
    issues.update(bad)
    out['dailyCount']=len(metrics)
    if not metrics:
        out['pause']='Waiting for prior daily history · automatic retry';return out
    z=pd.DataFrame(metrics).T
    z['rs']=z.ret.rank(pct=True)*100
    out['dailyRanks']={s:round(float(r),1) for s,r in z.rs.items() if np.isfinite(r)}
    expected=pd.date_range(day+pd.Timedelta('9h30min'),stamp,freq='15min')
    for s,r in z.iterrows():
        b=frames.get(s)
        if not live and cut.strftime('%H:%M')>='09:20':
            q=b.attrs.get('last5') if b is not None else None
            if not q or pd.Timestamp(q['stamp'])!=cut:issues[s]='5m close delayed or missing'
        if live:
            if b is None:issues[s]='No intraday data'
            else:
                a=b.loc[day:stamp]
                if not a.index.equals(expected):issues[s]='Missing 15m bar or delayed feed'
                elif not a.valid.all():issues[s]='Incomplete 5m bars or invalid volume'
                elif not a.warm.all() or a.norm.isna().any():issues[s]='Insufficient intraday warm-up'
                else:bars[s]=a
        why=vcp.checks(r)
        if why:out['excluded'][s]=why;continue
        found=False
        for base in vcp.bases(daily[s]):
            found=True
            pivot=round(base['pivot'],2)
            row=dict(symbol=s,window=base['window'],pattern=base['pattern'],pivot=pivot,floor=round(base['floor'],2),
                     daily=round(r.rs,1),widths=' / '.join('%.1f'%base[k] for k in 'abc'),dry=round(base['dry'],2),
                     priorPrice=round(r.prior,2),why='Daily observation only',gap=round(100*(pivot/r.prior-1),2))
            quote=b.attrs.get('last5') if b is not None else None
            if cut.strftime('%H:%M')>='09:20':
                if quote and pd.Timestamp(quote['stamp'])==cut and quote['price']>0 and math.isfinite(quote['rv5']):
                    p=quote['price']
                    row.update(last=round(p,2),at5=cut.strftime('%H:%M'),vol5=round(quote['rv5'],2),
                               opening=quote['openRule'],gap=round(100*(pivot/p-1),2),
                               why='5m above pivot · observation only' if p>pivot else '5m at or below pivot')
                else:row['why']='5m missing or delayed'
            out['plan'].append(row)
        if not found:out['excluded'][s]='No tight base near pivot with falling volume'
    out['plan'].sort(key=lambda r:(-r['daily'],r['symbol']))
    out['covered']=len(bars)
    if not live:out['pause']='Daily watch only · first 15m check at 09:30 IST'
    elif len(bars)<required:out['pause']='Matched coverage below 80% · confirmations paused'
    elif count<required:out['pause']='Prior session not verified · confirmations paused'
    elif (day-prior).days>7:out['pause']='Prior session too old · confirmations paused'
    else:
        result=vcp.scan(hist,frames,stamp,total)
        for k in ('confirmed','other','review','watch','pause','eligible','covered'):
            if k in result:out[k]=result[k]
        out['ready']=not bool(out.get('pause'))
    if not out['ready']:
        for row in out['plan']:row['why']='Provisional · '+row['why']
    return out

def publish(watch,hist,frames,n):
    global CURRENT,PROGRESS
    PROGRESS={}
    try:
        obj=build(watch,hist,frames,n)
        json.dumps(obj,default=float,allow_nan=False)
    except Exception as err:
        print('Daily plan error',repr(err),flush=True)
        obj=dict(engine=VERSION,session=str(n.date()),pause='Plan unavailable · '+type(err).__name__)
    if not obj.get('dailyCount') and CURRENT.get('session')==str(n.date()) and CURRENT.get('dailyCount'):
        obj=dict(CURRENT,confirmed=[],other=[],review=[],watch=[],ready=False,preview=True,pause='Prior snapshot only · '+obj.get('pause','retry pending'))
    CURRENT=obj
    return obj

def view(snapshot,now):
    b=_view(snapshot,now)
    if PROGRESS.get('date')==str(now.date()):
        return dict(b,progress=PROGRESS['text'])
    return b

def _view(snapshot,now):
    local=CURRENT
    remote=snapshot.get('vcp') or {}
    candidates=[a for a in (local,remote) if a.get('engine')==VERSION and a.get('session')==str(now.date())]
    if not candidates:return dict(engine=VERSION,pause='Preparing daily history')
    b=max(candidates,key=lambda a:(a.get('asof',''),a.get('covered',0)))
    if b.get('asof') and b.get('ready'):
        cutoff=pd.Timestamp(b['asof'],tz='Asia/Kolkata')
        if now.strftime('%H:%M')<'15:30' and (now-cutoff).total_seconds()>420 or now.strftime('%H:%M')>='15:30' and cutoff.strftime('%H:%M')<'15:30':
            return dict(b,confirmed=[],watch=[],other=[],review=[],ready=False,pause='Stale snapshot · confirmations paused')
    return b
