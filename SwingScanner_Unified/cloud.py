"""Standalone GitHub runner. Only the filtered market summary may leave the job."""
import os,time,subprocess,re
from pathlib import Path
import pandas as pd
from quality import ZONE,screen
from universe import build_nse_fno_watchlist
import feed,notify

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
    kind,items=notify.shortlist(s)
    out=['# SwingScanner | NSE',f"{s['day']} · {s['bar']} IST · {s['coverage']}/{s['total']} covered · Paper research",
         '', 'Completed Yahoo candles. Check the timestamp for delayed data.', '', '## '+kind,'',
         '| Stock | Reference ₹ | RS | Volume × | VWAP | EMA23 |','|---|---:|---:|---:|---:|---:|']
    for r in items[:3]:
        name=re.sub(r'[^A-Z0-9&.-]','',r['symbol'])
        out.append(f"| {name} | {r['price']:.2f} | {r['rs']:.1f} | {r['rv']:.2f} | {r['vwap']:.2f} | {r['ema23']:.2f} |")
    if not items:out=['# SwingScanner | NSE',out[1],'','No qualifying candidates for this candle.']
    leaders=sorted((r for r in s['rows'] if r.get('swingRank')),key=lambda r:r['swingRank'])
    if leaders:
        out.extend(['','## Swing watch at '+leaders[0]['swingAt']+' IST (observations only)','',
                    '| Stock | Watch ₹ | RS | Session vol × | Strict BTST |','|---|---:|---:|---:|---|'])
        for r in leaders:
            name=re.sub(r'[^A-Z0-9&.-]','',r['symbol'])
            out.append(f"| {name} | {r['swingPrice']:.2f} | {r['swingRS']:.1f} | {r['sessionVolume']:.2f} | {r['status']} |")
    for prefix,label in [('late','15:15 watch'),('final','15:30 review')]:
        if s['bar']<label[:5]:continue
        hits=[r for r in s['rows'] if r.get(prefix+'Pass') and r.get(prefix+'Opening')=='O=L']
        out.extend(['','## '+label+' IST · O=L · observations only','Volume relative to same interval. Buyer identity unknown.'])
        if not hits:out.append('No matches.')
        for r in sorted(hits,key=lambda r:-r[prefix+'RS']):
            out.append(f"- {r['symbol']} · ₹{r[prefix+'Price']:.2f} · RS {r[prefix+'RS']:.1f} · {r[prefix+'Vol']:.2f}×")
    return '\n'.join(out)+'\n'

def run():
    watch,_=build_nse_fno_watchlist()
    folder=Path('data')
    folder.mkdir(exist_ok=True)
    hook=os.environ.get('SCANNER_DISCORD','')
    if not re.fullmatch(r'https://discord\.com/api/webhooks/\d+/[\w.-]+',hook):hook=''
    day=clock().normalize()
    done=set()
    while True:
        n=clock()
        if n.normalize()!=day or n.weekday()>4 or n.strftime('%H:%M')>='15:20':break
        cutoff=n.floor('15min')
        age=(n-cutoff).total_seconds()
        if cutoff.hour*60+cutoff.minute<675 or cutoff in done or not 18<=age<260:
            time.sleep(10)
            continue
        try:
            frames,_=feed.download(watch,cutoff)
            s=current(frames,len(watch),cutoff)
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
