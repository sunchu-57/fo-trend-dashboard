"""Only new, current-session scanner observations are eligible for delivery."""
import json,os,re,subprocess
from pathlib import Path
import requests

def local_sender(root):
    if (root/'cloud-alerts.flag').exists():return False
    return not (root/'laptop.flag').exists() or (root/'local-discord.flag').exists()

def hook():
    if os.name!='nt':return ''
    command="""$ErrorActionPreference='Stop'
    $v=Get-Content -LiteralPath (Join-Path $env:LOCALAPPDATA 'SwingScanner\\hook.dpapi') -Raw
    $s=ConvertTo-SecureString ($v.Trim())
    [Net.NetworkCredential]::new('local',$s).Password"""
    try:
        url=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
            creationflags=subprocess.CREATE_NO_WINDOW,stderr=subprocess.DEVNULL,timeout=12,text=True).strip()
        if re.fullmatch(r'https://discord\.com/api/webhooks/\d+/[\w.-]+',url):return url
    except Exception:pass
    return ''

from urllib.parse import quote
import math
from datetime import timedelta

def link(sym):
    return '<https://www.tradingview.com/chart/?symbol=NSE%3A'+quote(sym,safe='')+'>'

def messages(s,now,sent=()):
    day=str(now.date())
    if now.weekday()>4 or s.get('day')!=day or s.get('reviewOnly'):return
    total=s.get('total',0)
    if not total or min(s.get('coverage',0),s.get('fastCoverage',0))<total*.8:return
    import nifty as rule
    call=s.get('niftyCall') or {}
    side=call.get('side')
    if side in ('BUY','SELL') and 'Batch/'+call['at'] not in sent and rule.current(s,now) and 'NIFTY/'+side not in sent:
        yield 'NIFTY/'+side,f"NIFTY {side} · {call['at']} IST · spot {call['price']:,.2f} · EMA9 {call['ema']} · NIFTYBEES VWAP {call['vwap']} "+link('NIFTY')
    t=s.get('bar')
    if not t or not '09:30'<=t<'15:30' or t!=s.get('fastTime') or t!=now.floor('5min').strftime('%H:%M') or t!=now.floor('15min').strftime('%H:%M'):return
    if 'Batch/'+t in sent:return
    nifty=s.get('nifty') or ''
    for bias in ('Bullish','Bearish'):
        if not side and f'5m {bias}  •  15m {bias}' in nifty and 'NIFTY/'+bias not in sent:
            yield 'NIFTY/'+bias,'NIFTY '+bias.upper()+' · '+nifty.split('  •')[0]+' · 5m + 15m · trend only '+link('NIFTY')
    lists=s.get('lists') or {}
    current=lists.get('asof')==day+' '+t and lists.get('coverage',0)>=total*.8
    candidates={}
    def add(kind,r,price,rs,volume,level,label,extra=''):
        sym=r['symbol']
        key=kind+'/'+sym
        if key in sent or key in candidates:return
        if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in (price,rs,volume,level)):return
        if min(price,level,volume)<=0:return
        candidates[key]=f'{kind} · {sym} ₹{price:.2f} · {label} ₹{level:.2f} · {extra}RS {rs:.1f} · 15m vol {volume:.2f}× {link(sym)}'
    v=s.get('vcp') or {}
    if v.get('ready') and not v.get('pause') and not v.get('preview') and v.get('session')==day and v.get('candle')==t and v.get('covered',0)>=total*.8:
        prev=(now.floor('15min')-timedelta(minutes=15)).strftime('%H:%M')
        for r in v.get('confirmed',[]):
            if r.get('why')=='Held beyond first candle' and r.get('at')==prev:
                add('SWING BUY',r,r['last'],r['rs'],r['rv'],r['pivot'],'Pivot',f'Break {prev} ₹{r["ref"]:.2f} · break ')
    if current and t=='15:00':
        valid={r['symbol'] for r in lists.get('swing',[]) if r['direction']=='Swing / BTST'}
        rows={r['symbol']:r for r in s.get('rows',[]) if r['day']==day and r['bar']==t}
        for e in s.get('events',[]):
            sym=e['symbol']
            if e['day']==day and e['changed']==t and e['status']=='BUY' and sym in valid and sym in rows:
                r=rows[sym]
                add('BTST BUY',r,e['price'],r['rs'],r['rv'],e.get('sl'),'SL')
    if current and '10:00'<=t<='14:45':
        for group,side in [('long','BUY'),('short','SELL')]:
            for r in lists.get(group,[]):
                if r['day']==day and r['at']==t and r['direction']==side:
                    add('INTRADAY '+side,r,r['price'],r['rs'],r['volume'],r.get('sl'),'SL')
    # Highest priority first. One stock per line, maximum three per close.
    seen=set()
    for key,msg in candidates.items():
        sym=key.split('/')[1]
        if sym in seen:continue
        seen.add(sym)
        yield key,msg
        if len(seen)==3:break

def send(url,s,clock,folder,focused=False):
    file=folder/(s['day']+'-alerts.json')
    sent=set(json.loads(file.read_text())) if file.exists() else set()
    todo=list(messages(s,clock(),sent))
    if focused:
        todo=[(k,m) for k,m in todo if k.startswith(('NIFTY/','SWING BUY/','INTRADAY BUY/','INTRADAY SELL/'))]
    if not todo:return 'Ready'
    header=f"SwingScanner | {s['day']} {s['fastTime']} IST | Reference prices"
    try:
        r=requests.post(url+'?wait=true',json={'content':'\n'.join([header]+[m for k,m in todo]),
                 'allowed_mentions':{'parse':[]}},timeout=7,allow_redirects=False)
        if r.status_code not in (200,204):return 'HTTP '+str(r.status_code)
    except requests.RequestException:return 'Network failure'
    sent.add('Batch/'+s['fastTime'])
    for k,_ in todo:
        if k in ('NIFTY/BUY','NIFTY/SELL'):
            sent.difference_update({'NIFTY/BUY','NIFTY/SELL','NIFTY/Bullish','NIFTY/Bearish'})
            sent.add('NIFTY/Bullish' if k.endswith('BUY') else 'NIFTY/Bearish')
        elif k.startswith('NIFTY/'):
            sent.difference_update({'NIFTY/Bullish','NIFTY/Bearish','NIFTY/SELL' if k.endswith('Bullish') else 'NIFTY/BUY'})
        sent.add(k)
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(sorted(sent)))
    tmp.replace(file)
    return 'Delivered '+s['bar']
