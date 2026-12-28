"""Open the private web editor. The server runs independently of the browser."""
import os, webbrowser, subprocess, sys, time
from pathlib import Path
from urllib.request import urlopen
from ctypes import windll
root=Path(__file__).resolve().parent
os.chdir(root)
url='http://127.0.0.1:17945'
def running():
    try:
        with urlopen(url+'/',timeout=1) as r:return b'<title>Parentology Studio</title>' in r.read(1500)
    except Exception:return False
if not running():
    with open(root/'data/server.log','a') as log:
        p=subprocess.Popen([root/'runtime/python.exe','server.py'],cwd=root,creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log)
    (root/'data/app.pid').write_text(str(p.pid))
    for _ in range(50):
        if running() or p.poll() is not None:break
        time.sleep(.2)
if running():webbrowser.open(url)
else:windll.user32.MessageBoxW(0,'Could not start the editor. Check data/server.log and local port 17945.','Parentology Studio',16)
