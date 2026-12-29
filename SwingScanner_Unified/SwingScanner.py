import uds, ledger as strategy_ledger
import market, sys, notify
import intraday,dailytrend,stocklists
import speed,opening,openfeed,nifty as index_signal
import single, standby, session_view
link=standby.Link()
import feed
import calls
import paper
"""Local-only SwingScanner server and single background scan worker."""
import json, os, time, threading, webbrowser, re
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

from chartdata import pack, daily
import requests
import pandas as pd
import yfinance as yf
from quality import features, screen, ZONE
from universe import build_nse_fno_watchlist

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
DATA.mkdir(exist_ok=True)
import signal_log
signal_log.folder=DATA
URL='http://127.0.0.1:5017'
def clock():
    return pd.Timestamp.now(tz=ZONE)

def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,allow_nan=False,default=float),encoding='utf8')
    tmp.replace(path)

def read(path,default):
    return json.loads(path.read_text(encoding='utf8')) if path.exists() else default

def desktop_hook():
    if not notify.local_sender(ROOT):return ''
    return notify.hook()
HOOK=desktop_hook()
ledger={}
enabled=False
saved=session_view.restore(DATA,clock())
state=saved if saved.get('day')==str(clock().date()) else {'rows':[],'events':[]}

def display():
    return session_view.visible(state,clock())

status='Starting • waiting for current data'
attempt={}
worker_thread=None

def selected(now):
    local=session_view.visible(state,now)
    view,role=link.select(local,now)
    if view is not local and ('Review only' in role or not session_view.eligible(view,now)):
        return local,'Desktop unavailable or stale • local scan'
    return view,role

def diagnostics(now):
    return dict(version=single.VERSION,serverIST=str(now)[:19],workerAlive=bool(worker_thread and worker_thread.is_alive()),
                lastSuccessfulScan=saved.get('updated'),lastAttempt=attempt,
                expected5=session_view.expected(now,5) if now.weekday()<5 and now.strftime('%H:%M')>='09:20' else None,
                expected15=session_view.expected(now,15) if now.weekday()<5 and now.strftime('%H:%M')>='09:30' else None,
                localStatus=status,role=link.role,peerVersion=(link.peer[0] or {}).get('scannerVersion') if link.role=='laptop' else None)
delivery='Cloud selected' if (ROOT/'cloud-alerts.flag').exists() else ('Ready' if HOOK else 'Off')
wake=threading.Event()
busy=False

def batch_download(watch,now):
    global status
    results={}
    errors={}
    # Process open signals first. Keep the scan single-flight.
    pairs=sorted(watch.items(), key=lambda p: ledger.get(str(now.date())+'-'+p[0])!='BUY')
    for i in range(0,len(pairs),35):
        batch=pairs[i:i+35]
        status=f'Yahoo • scanning {i+1}–{i+len(batch)} of {len(pairs)}'
        try:
            data=yf.download([v for _,v in batch],period='5d',interval='5m',group_by='ticker',
                             threads=5,progress=False,auto_adjust=False,timeout=8,ignore_tz=False)
        except Exception as err:
            errors.update({s:type(err).__name__ for s,_ in batch})
            continue
        for s,ticker in batch:
            try:
                if not isinstance(data.columns,pd.MultiIndex) and len(batch)>1:
                    raise ValueError('Unexpected Yahoo format')
                sub=data[ticker] if isinstance(data.columns,pd.MultiIndex) else data
                bars=features(s,sub,now)
                results[s]=bars
            except ValueError as e:
                errors[s]=str(e)[:80]
            except Exception as e:
                errors[s]=type(e).__name__
    return results,errors

def download(watch,now):
    global status
    status='Yahoo chart • scanning 5m and 15m'
    results,errors=feed.download(watch,now)
    if len(results)<len(watch)*.8:
        extra,failed=batch_download({s:watch[s] for s in errors},now)
        results.update(extra)
        errors={k:v for k,v in errors.items() if k not in extra}
    feed.recover(watch,results,errors,now)
    return results,errors

import vcpdesk

def scan(watch,source):
    global status,state,saved,attempt
    now=clock()-pd.Timedelta(seconds=10)
    attempt=dict(started=str(clock())[:19],total=len(watch))
    if now.weekday()>=5 and saved and now.date().isoformat()>saved.get('day',''):
        status='Weekend • check saved review'
        return
    status='Daily swing • checking completed sessions'
    daily_history=vcpdesk.load(watch,now)
    if now.strftime('%H:%M')<'09:20':
        vcpdesk.publish(watch,daily_history,{},now)
        status='Daily plan prepared · awaiting 5m bars'
        return
    now=clock()-pd.Timedelta(seconds=10)
    results,errors=download(watch,now)
    wanted=now.strftime('%Y-%m-%d ')+session_view.expected(now,5)
    actual={s:pd.Timestamp(f.attrs['last5']['stamp']).strftime('%Y-%m-%d %H:%M')
            for s,f in results.items() if f.attrs.get('last5')}
    attempt=dict(attempt,received=len(results),latest5=max(actual.values(),default=None),
                 latest15=max((str(f.index[-1])[:16] for f in results.values() if len(f)),default=None),
                 current5=sum(v==wanted for v in actual.values()),errors=len(errors))
    base_plan=vcpdesk.publish(watch,daily_history,results,now)
    if not results:
        status='Yahoo unavailable or incomplete • alerts suspended'
        return
    try:
        latest=max(f.index[-1] for f in results.values() if len(f)).normalize()
        if str(latest.date())!=str(now.date()):
            if now.strftime('%H:%M')<'09:30' and latest<now.normalize() and (now.normalize()-latest).days<=5:
                board=dailytrend.screen_daily(daily_history,latest,len(watch))
                state=dict(day=str(now.date()),rows=[],events=[],dailyDate=str(latest.date()),dailyFor='Pre-open review',dailyTotal=len(watch),dailyCoverage=len(board),dailyRows=[dict(symbol=s,day=r['dDate'],**r) for s,r in board.items()])
            status='Waiting for today’s completed NSE candles'
            return
        t,rows,events,live=screen([f.loc[f.index.normalize()==latest] for f in results.values()],len(watch))
    except ValueError as exc:
        status=str(exc)+' • check saved review • no alerts'
        return
    if t.strftime('%H:%M')!=session_view.expected(now,15):
        status='Delayed 15m candles • retry pending'
        return
    for sym in set(results)-set(live.symbol):
        errors[sym]='Missing, stale or incomplete bars'
    day,bar=str(t.date()),t.strftime('%H:%M')
    cutoff=min(now.floor('5min'),t.normalize()+pd.Timedelta('15h30min'))
    prior,board=dailytrend.prepare(daily_history,results,t,len(watch),now.strftime('%H:%M')>='15:40')
    dailytrend.attach(rows,prior)
    try:
        import vcp
        board['vcp']=base_plan
        json.dumps(board['vcp'],allow_nan=False,default=float)
    except Exception as err:
        board['vcp']={'pause':'Base scan unavailable - '+type(err).__name__}
        print('Base scan failed',err,flush=True)
    board['lists']=stocklists.scan(daily_history,results,prior,board,t,len(watch),review=True)
    short=speed.combine(rows,results,t,cutoff)
    ready=len(short)>=len(watch)*.8
    fast=dict(day=day,bar=cutoff.strftime('%H:%M'),rows=short)
    indexbars={}
    nifty,call=index_signal.read(feed.fetch,cutoff,indexbars)
    end=clock()
    asof=pd.Timestamp(day+' '+bar,tz=ZONE)
    lag=(end-cutoff).total_seconds()
    coverage=len(live)
    order=['BUY','Held close','SELL','Shortlist','Held','Watching','Weak','Filtered','Monitor']
    rows.sort(key=lambda r:(order.index(r['status']),not bool(r.get('check')),-r['rs']))
    charts={r['symbol']:pack(results[r['symbol']].loc[:t]) for r in rows}
    snapshot=dict(**board,nifty=nifty,niftyCall=call,charts=charts,breadth=round(float(live.breadth.iloc[0]),1),day=day,bar=bar,updated=end.strftime('%Y-%m-%d %H:%M:%S'),source=source,
                  rows=rows,events=events,total=len(watch),coverage=coverage,errors=errors)
    path=DATA/(day+'-5m.json')
    attempt=dict(attempt,coverage=coverage,fastCoverage=len(short))
    if not ready or coverage<.8*len(watch) or day!=str(end.date()) or cutoff.strftime('%H:%M')!=session_view.expected(end,5):
        status='Insufficient current candles • retry pending'
        return
    snapshot['scannerVersion']=single.VERSION
    fresh=ready and day==str(end.date()) and '09:30'<=end.strftime('%H:%M')<'15:30' and 0<=lag<300
    dayEvents,dayCharts=intraday.compute(results,rows,day,len(watch),cutoff,fresh,DATA)
    snapshot.update(dayEvents=dayEvents,dayCharts=dayCharts)
    if fresh:
        fastEvents=speed.signals(fast,DATA)
    else:
        fastEvents=read(path,[])
    for row in short:
        ev=next((e for e in reversed(fastEvents) if e['symbol']==row['symbol']),None)
        if ev:row['blockers']=ev['status']+' '+ev['changed']+' • '+ev['reason']
        elif not fresh:row['blockers']='Paused • '+row['blockers']
    snapshot.update(fastRows=[{k:v for k,v in r.items() if k!='history'} for r in short],
                    fastTime=fast['bar'] if ready else None,fastCoverage=len(short),fastEvents=fastEvents)
    if fresh:
        try:signal_log.record(snapshot,end)
        except Exception:signal_log.error='History update failed'
    simulated=[]
    try:
        simulated=strategy_ledger.record(snapshot)
        lookup={(e['strategy'],e['stock']):e for e in simulated if e['signal'][:10]==day}
        for strat,items in [('Intraday',dayEvents),('Swing',fastEvents)]:
            for item in items:
                e=lookup.get((strat,item['symbol']))
                if e:item.update(paperState=e['state'],quantity=e['qty'],fill=e['entry'],outFill=e['exit'],paperNet=e['net'])
    except Exception as err:
        snapshot['paper_error']=True
        print('Ledger failed',type(err).__name__,err,flush=True)
    save(DATA/'last.json',snapshot)
    save(DATA/(day+'.json'),snapshot)
    state=snapshot
    saved=snapshot
    try:
        paper.record(snapshot)
        paper.evidence(snapshot)
        uds.record(snapshot,results,simulated,indexbars)
    except Exception as exc:
        print('Paper report update failed',exc,flush=True)
        state['paper_error']=True
    if day!=str(end.date()) or end.strftime('%H:%M')>='15:30':
        status='Session review • no live alerts'
    elif not ready:
        status='5m coverage below 80% • signals paused'
    elif not fresh:
        status='Delayed Yahoo data • alerts suspended'
    else:
        status='Completed candles • partial coverage' if errors else 'Completed candles'
        current={r['symbol']:r['status'] for r in rows}
        live=[e for e in events if e['status']==current[e['symbol']]]


def worker():
    global status,busy,state,HOOK,delivery
    while True:
        try:
            watch,source=build_nse_fno_watchlist()
            if watch:break
            raise ValueError()
        except Exception as exc:
            status='Watchlist unavailable • retry in 60s • '+type(exc).__name__
            time.sleep(60)
    with opening.lock:opening.symbols.update(watch)
    if openfeed.TOKEN:
        opening.source='Upstox'
        threading.Thread(target=openfeed.monitor,args=(watch,),daemon=True).start()
    opening.delivery='Opening alerts disabled'
    threading.Thread(target=speed.monitor,args=(watch,lambda:state),daemon=True).start()
    retry=0
    last=''
    while True:
        n=clock()
        if state.get('day') and state['day']!=str(n.date()):
            state={'rows':[],'events':[]}
            status='Waiting for today’s NSE session'
        slot=(n-pd.Timedelta(seconds=12)).floor('5min')
        active=n.weekday()<5 and ('08:45'<=slot.strftime('%H:%M')<='15:30' or slot.strftime('%H:%M')=='15:40')
        overdue=active and '09:30'<=slot.strftime('%H:%M')<='15:30' and not session_view.eligible(state,slot)
        if not last or wake.is_set() or (active and last!=str(slot)) or (overdue and time.monotonic()>=retry):
            wake.clear()
            busy=True
            last=str(slot)
            try:
                key=desktop_hook()
                if key!=HOOK:
                    HOOK=key
                    delivery='Ready' if HOOK else 'Off'
                scan(watch,source)
                if HOOK and status.startswith('Completed candles'):
                    try:delivery=notify.send(HOOK,state,clock,DATA,focused=True)
                    except Exception:delivery='Delivery error'
            except Exception as err:
                status='Scan failed • check saved review • '+type(err).__name__
                print(status,flush=True)
            finally:
                retry=time.monotonic()+60
                busy=False
        wake.wait(3)

started=threading.Event()
start_lock=threading.Lock()
def ensure_scan():
    global worker_thread
    with start_lock:
        if not started.is_set():
            link.start(ROOT,display)
            started.set()
        if not worker_thread or not worker_thread.is_alive():
            worker_thread=threading.Thread(target=worker,daemon=True)
            worker_thread.start()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,data,mime):
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path=='/automation':
            return self.reply(json.dumps(dict(diagnostics(clock()),discord=bool(HOOK),started=started.is_set(),pid=os.getpid(),busy=busy)).encode(),'application/json')
        if self.path=='/health':
            self.reply(b'SwingScanner-5017-Unified','text/plain')
        elif self.path=='/presence':
            single.presence(self)
        elif self.path.startswith('/scalp/'):
            from urllib.parse import unquote
            import scalp
            try:
                result=scalp.run(unquote(self.path.split('/')[-1]),clock(),self.path.startswith('/scalp/anchored/'))
                self.reply(json.dumps(result,allow_nan=False).encode(),'application/json')
            except Exception as err:
                print('Replay unavailable',type(err).__name__,flush=True)
                self.send_error(503)
        elif self.path.startswith('/market/'):
            from urllib.parse import unquote
            try:
                _,_,tf,sym=self.path.split('/')
                rows=market.fetch(unquote(sym),tf)
                self.reply(json.dumps(dict(candles=rows)).encode(),'application/json')
            except Exception:
                self.send_error(503)
        elif self.path=='/symbols':
            from universe import FALLBACK_FNO_SYMBOLS
            self.reply(json.dumps(sorted(set(FALLBACK_FNO_SYMBOLS))).encode(),'application/json')
        elif self.path in ('/','/chart'):
            self.reply((ROOT/'dashboard.html').read_bytes(),'text/html')
        elif self.path.startswith('/candles/'):
            from urllib.parse import unquote
            now=clock()
            view,role=selected(now)
            parts=self.path.split('/')
            sym=unquote(parts[-1])
            daily_row=next((r for r in view.get('dailyRows',[]) if r['symbol']==sym),None)
            if len(parts)!=4 or (sym not in view.get('charts',{}) and not (parts[2]=='1d' and daily_row)) or parts[2] not in ('5m','15m','1d'):
                return self.send_error(404)
            try:
                if parts[2]=='1d' and daily_row and sym in dailytrend._cache.get('frames',{}):
                    candles=dailytrend._cache['frames'][sym].loc[:daily_row['dDate']].copy()
                    candles.index=candles.index+pd.Timedelta(hours=15,minutes=30)
                    candles.columns=['o','h','l','price','vol']
                    series=pack(candles)
                else:series=view['dayCharts'][sym] if parts[2]=='5m' else view['charts'][sym] if parts[2]=='15m' else daily(sym,view['day'],view['bar'])
                self.reply(json.dumps(dict(candles=series,updated=view.get('updated'))).encode(),'application/json')
            except Exception:
                self.send_error(503)
        elif self.path=='/Calls.html':
            self.reply(calls.PAGE.read_bytes() if calls.PAGE.exists() else b'Waiting for first successful scan. Refresh shortly.', 'text/html')
        elif self.path in ('/StrategyTrades.html','/StrategyTrades.csv','/UDS.html','/UDS.csv'):
            file=paper.DIR/self.path[1:]
            if not file.exists():
                self.reply(b'<body style="color:white">No report yet. Check scan coverage and paper status.</body>', 'text/html')
                return
            self.reply(file.read_bytes(),'text/html' if file.suffix=='.html' else 'text/csv')
        elif self.path in ('/PaperReport.html','/PaperTrades.csv'):
            file=paper.DIR/self.path[1:]
            self.reply(file.read_bytes() if file.exists() else b'<body style="color:white">Waiting for the first complete scan.</body>','text/html' if file.suffix=='.html' else 'text/csv')
        elif self.path=='/opening':
            now=clock()
            op=opening.snapshot(now)
            op['day']=str(now.date())
            plan=vcpdesk.CURRENT
            ranks=plan.get('dailyRanks',{}) if plan.get('session')==str(now.date()) else {}
            op['rows']=[dict(x,rs=ranks.get(x['symbol'])) for x in op.get('rows',[])]
            return self.reply(json.dumps(op,allow_nan=False).encode(),'application/json')
        elif self.path=='/api':
            now=clock()
            view,role=selected(now)
            snapshot=dict({k:v for k,v in view.items() if k not in ('charts','dayCharts')},scannerVersion=single.VERSION,linkStatus=role,prices=speed.quotes(),status=status if view is state or not view.get('bar') else ('Review only' if 'Review only' in role else 'Desktop readings • 1m quotes local'),busy=busy,discord=bool(HOOK),hook=bool(HOOK),delivery=("NIFTY + Swing + Intraday · "+delivery if HOOK else delivery))
            snapshot.update(diagnostics(now))
            snapshot['live']=bool(view.get('bar') and now.strftime('%H:%M')<'15:30')
            if not view.get('bar'):
                snapshot['status']='Waiting for current session • '+status
            elif not snapshot['live']:
                snapshot.update(reviewOnly=True,prices={},status='Session closed • review only')
            if snapshot.get('fastTime') and snapshot['live']:
                age=(clock()-pd.Timestamp(snapshot['day']+' '+snapshot['fastTime'],tz=ZONE)).total_seconds()
                if age>=300:
                    snapshot['dayEvents']=[dict(e,position='Review') if e.get('position')=='Tracking' else e for e in snapshot.get('dayEvents',[])]
                    snapshot['status']='Awaiting next completed scan • last readings only' if busy else 'Previous readings • review only'
            session_view.label(snapshot,clock())
            snapshot['callLive']=snapshot['live'] and index_signal.current(snapshot,now)
            snapshot['signalLog']=signal_log.update(str(now.date()))
            snapshot['logError']=signal_log.error
            snapshot['vcp']=vcpdesk.view(snapshot,now)
            snapshot['morning']=speed.morning(snapshot['vcp'],now)
            if not snapshot['live'] and not snapshot.get('reviewOnly'):
                snapshot['vcp']=dict(snapshot['vcp'],confirmed=[],watch=[],other=[],review=[],ready=False)
            self.reply(json.dumps(snapshot,default=float).encode(),'application/json')
        elif self.path=='/review':
            old=saved
            self.reply(json.dumps(dict(day=old.get('day'),bar=old.get('bar'),updated=old.get('updated'),
                events=old.get('dayEvents',[]),lists=old.get('lists',{})),default=float).encode(),'application/json')
        else:
            self.send_error(404)
    def do_POST(self):
        global enabled
        if self.headers.get('Origin')!=URL or self.headers.get('X-Local')!='1':
            return self.send_error(403)
        if self.path=='/show':
            chart=self.headers.get('X-Mode')=='chart'
            if not chart:
                ensure_scan()
                if clock().strftime('%H:%M')>='09:00':self.server.shown=str(clock().date())
            single.show(chart)
        elif self.path=='/ensure':
            ensure_scan()
            if getattr(self.server,'shown',None)!=str(clock().date()):
                single.show(False)
                self.server.shown=str(clock().date())
        elif self.path=='/stop':
            self.reply(b'{}','application/json')
            self.server.shutdown()
            return
        elif self.path=='/scan':
            if not started.is_set():ensure_scan()
            elif not busy: wake.set()
        elif self.path=='/discord':
            return self.send_error(403)

        else:
            return self.send_error(404)
        self.reply(b'{}','application/json')

if __name__=='__main__':
    chart='--chart' in sys.argv
    if '--install' in sys.argv:single.upgrade()
    server=single.bind_dashboard(Handler,chart,'--install' in sys.argv)
    if server is not None:
        with server:
            print('SwingScanner ready',URL,flush=True)
            if not chart:
                ensure_scan()
                if clock().strftime('%H:%M')>='09:00':server.shown=str(clock().date())
            threading.Thread(target=single.ready,args=(chart,),daemon=True).start()
            server.serve_forever()
