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

def shortlist(s):
    """Watch observations are never converted into trade events."""
    t=s['bar']
    rows={r['symbol']:r for r in s.get('rows',[]) if r.get('bar')==t and r.get('day')==s['day']}
    if 'lists' in s and t!='15:15':
        selected={r['symbol'] for r in s['lists']['swing'] if r['opening']=='O=L'}
        rows={sym:r for sym,r in rows.items() if sym in selected}
    rank=lambda r:(-r['rs'],-r['rv'],r['symbol'])
    if '11:15'<=t<'15:00':
        valid=[r for r in rows.values() if r.get('dGate')=='Long' and r['price']>r['dEMA5'] and r.get('strength')=='Strong' and r.get('confirmed')
               and r.get('check') and r['check']<=t and r['openRule']=='O=L' and r['rs']>=90
               and r['rv']>=1.5 and r['distance']<=1.5 and r['price']>r['base']]
        return 'Strong 15m watch',sorted(valid,key=rank)[:3]
    if t in ('15:00','15:15'):
        side='BUY' if t=='15:00' else 'SELL'
        hits=[dict(rows[e['symbol']],price=e['price']) for e in s.get('events',[])
              if e['day']==s['day'] and e['changed']==t and e['status']==side and e['symbol'] in rows]
        return 'BTST '+side,sorted(hits,key=rank)[:3] if side=='BUY' else hits
    return 'Watch',[]

def messages(s,now,sent=()):
    day=str(now.date())
    if now.weekday()>4 or s.get('day')!=day or not '11:15'<=now.strftime('%H:%M')<'15:30':return
    if not s.get('total') or min(s['coverage'],s['fastCoverage'])<.8*s['total']:return
    t=s['bar']
    if t!=s.get('fastTime') or t!=now.floor('5min').strftime('%H:%M') or t!=now.floor('15min').strftime('%H:%M'):return
    kind,rows=shortlist(s)
    if kind=='BTST SELL':
        rows=[r for r in rows if 'BTST BUY/'+r['symbol'] in sent]
    if not rows or any(k.startswith(kind+'/') for k in sent):return
    for r in rows:
        name=r['symbol']
        desc=f"{name} ₹{r['price']:.2f} | RS {r['rs']:.1f} | 15m vol {r['rv']:.2f}x"
        yield kind+'/'+name,desc

def send(url,s,clock,folder):
    file=folder/(s['day']+'-alerts.json')
    sent=set(json.loads(file.read_text())) if file.exists() else set()
    todo=list(messages(s,clock(),sent))
    if not todo:return 'Selective alerts only'
    header=f"{todo[0][0].split('/')[0]} | {s['day']} {s['bar']} IST | Paper only"
    try:
        r=requests.post(url+'?wait=true',json={'content':'\n'.join([header]+[m for k,m in todo]),
                 'allowed_mentions':{'parse':[]}},timeout=7,allow_redirects=False)
        if r.status_code not in (200,204):return 'HTTP '+str(r.status_code)
    except requests.RequestException:return 'Network failure'
    sent.update(k for k,m in todo)
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(sorted(sent)))
    tmp.replace(file)
    return 'Delivered '+s['bar']
