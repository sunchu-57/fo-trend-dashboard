"""Loopback-only launcher and browser presence tracking."""
import time,threading,requests,webbrowser,os,socket
from http.server import ThreadingHTTPServer
URL='http://127.0.0.1:5017'
class Server(ThreadingHTTPServer):
    allow_reuse_address=os.name!='nt'
    def server_bind(self):
        if os.name=='nt':
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

lock=threading.Lock()
tabs=0
opening=0
request=(0,False)
def presence(h):
    global tabs,opening
    h.send_response(200)
    h.send_header('Content-Type','text/event-stream')
    h.send_header('Cache-Control','no-store')
    h.end_headers()
    with lock:
        tabs+=1
        seen=request
        opening=0
    try:
        while True:
            current=request
            if current!=seen:
                seen=current
                h.wfile.write(b'event: navigate\ndata: '+(b'chart' if current[1] else b'scanner')+b'\n\n')
            h.wfile.write(b'retry: 1000\n: connected\n\n')
            h.wfile.flush()
            time.sleep(1)
    except OSError:pass
    finally:
        with lock:tabs-=1

def show(chart=False):
    global opening,request
    with lock:
        if tabs:
            request=(request[0]+1,chart)
            return
        if time.monotonic()<opening:return
        opening=time.monotonic()+30
    if not webbrowser.open(URL+("/chart" if chart else "/"),new=0,autoraise=False):
        print('Open the dashboard at',URL,flush=True)

def local():
    s=requests.Session()
    s.trust_env=False
    return s

def ready(chart):
    with local() as s:
        res=s.get(URL+'/health',timeout=3,allow_redirects=False)
        res.raise_for_status()
        if res.text!='SwingScanner-5017-Unified':raise RuntimeError('Unexpected service on port 5017')
    # Existing dashboards reconnect by EventSource when the server restarts.
    time.sleep(2)
    show(chart)

def reuse(chart):
    with local() as s:
        for attempt in range(5):
            try:
                r=s.get(URL+'/health',timeout=1,allow_redirects=False)
                if r.text!='SwingScanner-5017-Unified':break
                r=s.post(URL+'/show',headers={'Origin':URL,'X-Local':'1','X-Mode':'chart' if chart else 'scanner'},timeout=4,allow_redirects=False)
                if r.status_code==200:return
            except requests.RequestException:time.sleep(.5)
    raise RuntimeError('Port 5017 is occupied. Close the previous 5017 scanner before upgrading.')

def upgrade():
    """On explicit installation only, release a recognized local SwingScanner."""
    with local() as s:
        try:
            r=s.get(URL+'/health',timeout=2,allow_redirects=False)
        except requests.ConnectionError:
            return
        if r.text not in {'SwingScanner-5017','SwingScanner-5017-PaperReview','SwingScanner-5017-Unified'}:
            raise RuntimeError('Port 5017 is occupied by another application.')
        r=s.post(URL+'/stop',headers={'Origin':URL,'X-Local':'1'},timeout=4,allow_redirects=False)
        r.raise_for_status()
        for _ in range(40):
            time.sleep(.25)
            with socket.socket() as sock:
                sock.settimeout(.3)
                if sock.connect_ex(('127.0.0.1',5017))!=0:return
        raise RuntimeError('Previous scanner still running on 5017')

def bind_dashboard(handler,chart,install=False):
    """A closed listener can still be temporarily unavailable on Windows."""
    deadline=time.monotonic()+135
    attempts=0
    while True:
        try:
            return Server(('127.0.0.1',5017),handler)
        except OSError as exc:
            import errno
            if exc.errno not in (errno.EADDRINUSE,errno.EACCES,10013,10048):raise
            with local() as s:
                try:
                    r=s.get(URL+'/health',timeout=2,allow_redirects=False)
                except requests.RequestException:
                    r=None
                if r is not None:
                    if r.text!='SwingScanner-5017-Unified':
                        raise RuntimeError('Port 5017 is occupied by another service. Left it running.') from exc
                    if install:
                        info=s.get(URL+'/automation',timeout=3,allow_redirects=False)
                        if not info.ok or info.json().get('version')!=VERSION:
                            raise RuntimeError('Previous scanner is still listening on 5017.') from exc
                    reuse(chart)
                    return None
            if time.monotonic()>=deadline:raise
            if attempts%10==0:print('Waiting for port 5017:',exc,flush=True)
            attempts+=1
            time.sleep(1)

VERSION='swing-4.8.3'
