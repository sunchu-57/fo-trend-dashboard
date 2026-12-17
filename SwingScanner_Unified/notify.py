"""Only new, current-session scanner observations are eligible for delivery."""
import json,os,re,subprocess
from pathlib import Path
import requests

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

def messages(s,now):
    day=str(now.date())
    if now.weekday()>4 or s.get('day')!=day or not '09:30'<=now.strftime('%H:%M')<'15:30':return
    if not s.get('total') or min(s['coverage'],s['fastCoverage'])<.8*s['total']:return
    t=s.get('fastTime')
    if not t or t!=now.floor('5min').strftime('%H:%M') or s['bar']!=now.floor('15min').strftime('%H:%M'):return
    yield 'online',f"SwingScanner online | {day} {t} IST | {s['coverage']}/{s['total']} | Paper only"
    for key,kind in [('dayEvents','Intraday'),('fastEvents','Swing 5m'),('events','BTST')]:
        for e in s.get(key,[]):
            if e['day']!=day or e['changed']!=t or e['status'] not in ('BUY','SELL'):continue
            if key=='dayEvents' and (e.get('source')!='Observed' or e.get('closed')):continue
            if key=='events' and t<'15:00':continue
            identity='/'.join([key,e['symbol'],t,e['status']])
            yield identity,(f"{kind} | {e['symbol']} {e['status']} | {day} {t} IST | "
                            f"Reference ₹{e['price']:.2f} | Paper only")

def send(url,s,clock,folder):
    file=folder/(s['day']+'-alerts.json')
    sent=set(json.loads(file.read_text())) if file.exists() else set()
    todo=[(k,msg) for k,msg in messages(s,clock()) if k not in sent]
    for i in range(0,len(todo),12):
        batch=todo[i:i+12]
        if not list(messages(s,clock())):return 'Expired'
        try:
            r=requests.post(url+'?wait=true',json={'content':'\n'.join(m for k,m in batch),
                 'allowed_mentions':{'parse':[]}},timeout=7,allow_redirects=False)
            if r.status_code not in (200,204):return 'HTTP '+str(r.status_code)
        except requests.RequestException:return 'Network failure'
        sent.update(k for k,m in batch)
        tmp=file.with_suffix('.tmp')
        tmp.write_text(json.dumps(sorted(sent)))
        tmp.replace(file)
    return 'Sent '+str(len(sent)) if sent else 'Waiting for fresh scan'
