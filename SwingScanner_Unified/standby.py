"""Read-only pairing. Only the dashboard selects a peer. Each worker stays local."""
import base64,datetime as dt,ipaddress,json,os,re,socket,subprocess,threading,time,zlib
from cryptography.fernet import Fernet,InvalidToken

PORT=15017
LIMIT=48*1024*1024
FIELDS='scannerVersion day bar updated source coverage total fastTime fastCoverage nifty niftyCall rows lists dailyRows dailyDate dailyTotal dailyCoverage dailyFor charts dayCharts events breadth'.split()
def public(s):
    out={k:s[k] for k in FIELDS if k in s}
    out['dayEvents']=[{k:v for k,v in e.items() if k in
        'symbol day status changed price opening rs vol15 position closed source reason'.split()}
        for e in s.get('dayEvents',[])]
    out['errors']={k:'Unavailable' for k in s.get('errors',{})}
    return out

def complete(s,now):
    try:
        t=dt.datetime.strptime(s['day']+' '+s['fastTime'],'%Y-%m-%d %H:%M')
        bar=dt.datetime.strptime(s['day']+' '+s['bar'],'%Y-%m-%d %H:%M')
        n=s['total']
        return (t.date()==now.date() and t<=now.replace(tzinfo=None) and
            bar==t.replace(minute=t.minute//15*15) and n>0 and
            min(len(s['rows']),s['coverage'],s['fastCoverage'],s['lists']['coverage'])>=.8*n)
    except (KeyError,ValueError,TypeError):return False

def current(s,now):
    if not complete(s,now):return False
    close=now.replace(hour=15,minute=30,second=0,microsecond=0,tzinfo=None)
    end=min(now.replace(tzinfo=None),close)
    return (end-dt.datetime.strptime(s['day']+' '+s['fastTime'],'%Y-%m-%d %H:%M')).total_seconds()<300

def receive(sock,n):
    data=bytearray()
    while len(data)<n:
        part=sock.recv(min(65536,n-len(data)))
        if not part:raise EOFError
        data.extend(part)
    return bytes(data)

def serve(sock,box,provider):
    sock.settimeout(5)
    challenge=os.urandom(24)
    sock.sendall(challenge)
    token=receive(sock,int.from_bytes(receive(sock,2),'big'))
    request=box.decrypt(token,ttl=60)
    if not request.startswith(b'get:'+challenge) or len(request)!=71:raise ValueError
    s=provider()
    stamp=request[28:47].decode('ascii')
    unchanged=stamp==s.get('updated') and bool(stamp.strip())
    payload=zlib.compress(b'null' if unchanged else json.dumps(public(s),default=float,allow_nan=False).encode(),2)
    response=box.encrypt(b'data:'+request[-24:]+payload)
    sock.sendall(len(response).to_bytes(4,'big')+response)

def pull(address,box,previous=None):
    with socket.create_connection(address,timeout=5) as sock:
        nonce=os.urandom(24)
        stamp=(previous or {}).get('updated','')[:19].ljust(19).encode('ascii')
        req=box.encrypt(b'get:'+receive(sock,24)+stamp+nonce)
        sock.sendall(len(req).to_bytes(2,'big')+req)
        size=int.from_bytes(receive(sock,4),'big')
        if not 0<size<=LIMIT:raise ValueError
        raw=box.decrypt(receive(sock,size),ttl=60)
        if not raw.startswith(b'data:'+nonce):raise ValueError
        stream=zlib.decompressobj()
        data=stream.decompress(raw[29:],LIMIT)
        if not stream.eof:raise ValueError
        result=json.loads(data)
        return previous if result is None else result

def private(ip):
    return any(ipaddress.ip_address(ip) in ipaddress.ip_network(n) for n in
               ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))

def read_pair():
    script=r"""$ErrorActionPreference='Stop'
    $f=Join-Path $env:LOCALAPPDATA 'SwingScanner\pair.dpapi'
    $s=ConvertTo-SecureString ((Get-Content -LiteralPath $f -Raw).Trim())
    [Net.NetworkCredential]::new('local',$s).Password"""
    code=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
        creationflags=subprocess.CREATE_NO_WINDOW,stderr=subprocess.DEVNULL,timeout=12,text=True).strip()
    name,ip,key=code.split('/')
    if not re.fullmatch('[A-Za-z0-9_-]{1,63}',name) or not private(ip):raise ValueError
    return name,ip,Fernet(base64.urlsafe_b64encode(bytes.fromhex(key)))

class Link:
    def __init__(self):
        self.role='local'
        self.peer=({},0)
        self.note='Independent scanner'
        self.last_client=0
        self.started=False

    def start(self,root,provider):
        if self.started or not (root/'paired.flag').exists():return
        self.started=True
        self.role='laptop' if (root/'laptop.flag').exists() else 'desktop'
        self.note='Connecting'
        def run():
            try:
                name,ip,box=read_pair()
                if self.role=='desktop':self.listen(box,provider)
                else:self.follow(name,ip,box)
            except Exception as e:self.note='Pair unavailable • '+type(e).__name__
        threading.Thread(target=run,daemon=True).start()

    def listen(self,box,provider):
        with socket.socket() as server:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
                server.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            server.bind(('',PORT))
            server.listen(4)
            self.note='Waiting for laptop'
            while True:
                client,addr=server.accept()
                with client:
                    if not private(addr[0]):continue
                    try:
                        serve(client,box,provider)
                        self.last_client=time.monotonic()
                    except Exception:pass

    def follow(self,name,ip,box):
        while True:
            hosts=[ip]
            try:
                found=socket.gethostbyname(name)
                if private(found) and found!=ip:hosts.append(found)
            except OSError:pass
            for h in hosts:
                try:
                    snapshot=pull((h,PORT),box,self.peer[0])
                    self.peer=(snapshot,time.monotonic())
                    ip=h
                    self.note='Desktop connected'
                    break
                except (InvalidToken,EOFError):self.note='Check pairing code and clocks'
                except Exception:self.note='Desktop unavailable'
            time.sleep(15)

    def select(self,local,now):
        if self.role=='local':return local,self.note
        if self.role=='desktop':
            connected=self.last_client and time.monotonic()-self.last_client<40
            return local,'Desktop primary • '+('Laptop connected' if connected else self.note)
        peer,seen=self.peer
        connected=seen and time.monotonic()-seen<40
        if connected and peer.get('day','')<str(now.date()) and local.get('day','')<str(now.date()):
            from session_view import stamp,valid
            if valid(peer,now) and stamp(peer)>=stamp(local):
                return peer,'Desktop synced • Saved session'
            if valid(local,now):return local,'Laptop • Saved session'
        if connected and current(peer,now) and (not current(local,now) or
            (peer['fastTime'],peer.get('dailyDate',''))>=(local['fastTime'],local.get('dailyDate',''))):
            return peer,'Desktop synced • Laptop scanning in reserve'
        if current(local,now):
            return local,'Laptop active • '+('Desktop catching up' if connected else self.note)
        if peer.get('day')==str(now.date()) and complete(peer,now) and (not complete(local,now) or peer['fastTime']>local['fastTime']):
            return peer,'Saved desktop results • Review only'
        return local,'Laptop • Waiting for current data • '+self.note
