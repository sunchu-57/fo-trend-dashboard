"""Windows task entry. Runs once per tick, with no console or broker access."""
import os,sys,subprocess,datetime as dt
from pathlib import Path
import single
ROOT=Path(__file__).resolve().parent

def due(n):
    return n.weekday()<5 and '08:45'<=n.strftime('%H:%M')<='15:30'

def tick():
    n=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30)))
    if not due(n) or not (ROOT/'scheduled.flag').exists():return
    with single.local() as s:
        try:
            r=s.get(single.URL+'/health',allow_redirects=False,timeout=4)
            if r.text!='SwingScanner-5017-Unified':raise RuntimeError('Port conflict')
            r=s.post(single.URL+'/ensure',headers={'Origin':single.URL,'X-Local':'1'},timeout=5,allow_redirects=False)
            if r.status_code!=200:raise RuntimeError('Scanner requires update')
        except single.requests.ConnectionError:
            with open(ROOT/'startup.log','ab') as log:
                subprocess.Popen([str(Path(sys.executable).with_name('python.exe')),'-u','SwingScanner.py','--scheduled'],
                    cwd=ROOT,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)

if __name__=='__main__':
    try:tick()
    except Exception as err:
        with open(ROOT/'schedule.log','a') as f:print(dt.datetime.now(),type(err).__name__,file=f)
        sys.exit(1)
