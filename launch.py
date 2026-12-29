"""Open the private web editor. The server runs independently of the browser."""
import os, webbrowser, subprocess, sys, time
from pathlib import Path
from urllib.request import urlopen
from ctypes import windll
root=Path(__file__).resolve().parent
os.chdir(root)
(root/'data').mkdir(exist_ok=True)
python=root/'runtime/python.exe'
if not python.is_file():python=root/'runtime/Scripts/python.exe'
url='http://127.0.0.1:17951'
def running(url):
    try:
        with urlopen(url+'/',timeout=2) as r:
            return r.headers.get('X-Parentology-Composer')=='1' and b'<title>Parentology Studio</title>' in r.read(1500)
    except OSError:return False
if not running(url):
    with open(root/'data/server.log','a') as log:
        p=subprocess.Popen([python,'server.py','--studio-port'],cwd=root,creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log)
    (root/'data/studio.pid').write_text(str(p.pid))
    for _ in range(50):
        if running(url) or p.poll() is not None:break
        time.sleep(.2)
if running(url):webbrowser.open(url)
else:windll.user32.MessageBoxW(0,'Could not start the editor. Check data/server.log and '+url+'.','Parentology Studio',16)
