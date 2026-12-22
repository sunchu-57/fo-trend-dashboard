"""Opt-in Windows updates for one Unified installation."""
import hashlib, datetime, os, re, sys, tempfile, subprocess, shutil, zipfile
from pathlib import Path
import requests
ROOT=Path(__file__).resolve().parent
REPO='sunchu-57/fo-trend-dashboard'
BRANCH='swingscanner-unified-automation'
MAN='Release.sha256'
IST=datetime.timezone(datetime.timedelta(hours=5,minutes=30))
def now():return datetime.datetime.now(IST)
def allowed(t):return t.weekday()>=5 or t.hour<8 or t.hour>=17
def verify(folder):
    names=[]
    for line in (folder/MAN).read_text(encoding='ascii').splitlines():
        digest,name=line.split('  ',1)
        if not re.fullmatch(r'[a-zA-Z0-9_-][a-zA-Z0-9_.-]*\.(?:py|cmd|ps1|html|txt|vbs|yml)|\.gitignore',name):
            raise ValueError('Unexpected file name')
        if name.lower() in names or hashlib.sha256((folder/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('File changed or damaged: '+name)
        names.append(name.lower())
    if not {'dashboard.html','swingscanner.py','auto_update.py','update.ps1','setup.ps1','vcpdesk.py'}<=set(names):
        raise ValueError('Incomplete package')
def get(url):
    r=requests.get(url,timeout=(6,25))
    r.raise_for_status()
    return r
def stage(archive,folder,sha):
    prefix='fo-trend-dashboard-'+sha+'/SwingScanner_Unified/'
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            if not item.filename.startswith(prefix) or item.is_dir():continue
            name=item.filename[len(prefix):]
            if not re.fullmatch('[a-zA-Z0-9_.-]+',name) or name in ('.','..') or item.file_size>3000000:raise ValueError('Invalid archive entry')
            with (folder/name).open('xb') as dst:dst.write(z.read(item))
    verify(folder)
def run():
    if not allowed(now()):return 'Deferred during scanner hours'
    sha=get('https://api.github.com/repos/'+REPO+'/commits/'+BRANCH).json()['sha']
    if not re.fullmatch('[a-f0-9]{40}',sha):raise ValueError('Invalid revision')
    remote=get(f'https://raw.githubusercontent.com/{REPO}/{sha}/SwingScanner_Unified/{MAN}').content
    if remote==(ROOT/MAN).read_bytes():return 'Up to date '+sha
    verify(ROOT)
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        archive=folder/'source.zip'
        archive.write_bytes(get(f'https://codeload.github.com/{REPO}/zip/{sha}').content)
        stage(archive,folder,sha)
        if (folder/MAN).read_bytes()!=remote:raise ValueError('Release changed')
        if not allowed(now()):return 'Deferred until next check'
        env=dict(os.environ,SWING_DEST=str(ROOT))
        command="""$ErrorActionPreference='Stop'; & ([scriptblock]::Create((Get-Content -LiteralPath '.\\Update.ps1' -Raw))) -Source (Get-Location).Path -Destination $env:SWING_DEST"""
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],cwd=folder,env=env,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    return 'Installed '+sha
if __name__=='__main__':
    with (ROOT/'update.log').open('a',encoding='utf8') as log:
        try:print(now(),run(),file=log)
        except Exception as e:
            print(now(),'Update failed',type(e).__name__,str(e)[:250],file=log)
            sys.exit(1)
