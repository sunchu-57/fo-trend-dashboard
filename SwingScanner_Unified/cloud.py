"""Standalone GitHub runner. Only the filtered market summary may leave the job."""
import os,time,subprocess,re
from pathlib import Path
import pandas as pd
from quality import ZONE,screen
from universe import build_nse_fno_watchlist
import feed,notify,dailytrend,stocklists

def clock():
    return pd.Timestamp.now(tz=ZONE)

def current(frames,total,cutoff):
    today=[f.loc[f.index.normalize()==cutoff.normalize()] for f in frames.values() if len(f)]
    if not today:raise ValueError('Unavailable')
    t,rows,events,live=screen(today,total)
    if t!=cutoff:raise ValueError('Missing last candle')
    # Every valid row has all three 5m components at this same closing time.
    return dict(bar=t.strftime('%H:%M'),fastTime=t.strftime('%H:%M'),day=str(t.date()),
                coverage=len(live),fastCoverage=len(live),total=total,rows=rows,events=events)

def report(s):
    lists=s.get('lists',{})
    out=['# SwingScanner',s['day']+' · '+s['bar']+' IST · '+str(lists.get('coverage',0))+'/'+str(s['total'])+' covered','High volume is a proxy. Buyer identity unknown.']
    for key,label in [('swing','Swing / BTST'),('long','Intraday BUY'),('short','Intraday SELL')]:
        out.extend(['','## '+label])
        if not lists.get(key):out.append('No qualifying stocks.')
        for r in lists.get(key,[]):
            out.append(f"- {r['symbol']} · {r['direction']} · {r['at']} IST · ₹{r['price']} · {r['opening']} · {r['volume']}× · 52W high ₹{r['high52']}")
    return '\n'.join(out)+'\n'

def run():
    watch,_=build_nse_fno_watchlist()
    folder=Path('data')
    folder.mkdir(exist_ok=True)
    hook=os.environ.get('SCANNER_DISCORD','')
    if not re.fullmatch(r'https://discord\.com/api/webhooks/\d+/[\w.-]+',hook):hook=''
    day=clock().normalize()
    history=dailytrend.load(watch,clock())
    done=set()
    while True:
        n=clock()
        if n.normalize()!=day or n.weekday()>4 or n.strftime('%H:%M')>='15:20':break
        cutoff=n.floor('15min')
        age=(n-cutoff).total_seconds()
        if cutoff.hour*60+cutoff.minute<570 or cutoff in done or not 18<=age<260:
            time.sleep(10)
            continue
        try:
            frames,_=feed.download(watch,cutoff)
            s=current(frames,len(watch),cutoff)
            prior,board=dailytrend.prepare(history,frames,cutoff,len(watch))
            dailytrend.attach(s['rows'],prior)
            s.update(board)
            import vcpdesk
            import nifty
            s['nifty'],s['niftyCall']=nifty.read(feed.fetch,cutoff)
            s['vcp']=vcpdesk.build(watch,history,frames,cutoff)
            s['lists']=stocklists.scan(history,frames,prior,board,cutoff,len(watch))
            if (clock()-cutoff).total_seconds()>=300:continue
            if hook:print(notify.send(hook,s,clock,folder),flush=True)
            print(s['bar'],s['coverage'],flush=True)
            if os.environ.get('PUBLIC_SHORTLIST')=='yes':
                target=Path('../results')
                (target/'README.md').write_text(report(s),encoding='utf8')
                for args in [('add','README.md'),('commit','-m','Update completed candle'),('push','origin','HEAD:swingscanner-results')]:
                    subprocess.run(['git',*args],cwd=target,check=True,env={k:v for k,v in os.environ.items() if k!='SCANNER_DISCORD'})
            done.add(cutoff)
        except Exception as e:
            print(cutoff.strftime('%H:%M'),type(e).__name__,flush=True)
            time.sleep(45)

if __name__=='__main__':run()
