"""User-scoped media credentials. Windows DPAPI or a separately provisioned Linux key."""
import ctypes as c, os, json, sys, tempfile
from pathlib import Path
vault=(Path(os.environ['LOCALAPPDATA'])/'ParentologyStudio'/'auth' if os.name=='nt'
       else Path.home()/'.local/share/parentology/auth')
KEY_PATH=Path('/etc/parentology/media.key')
NAMES={provider+'.'+kind for provider in ('heygen','magnific') for kind in ('client','tokens')}

def _file(name):
    if name not in NAMES:raise ValueError('Unknown credential.')
    return vault/name

def _linux(data,protect):
    from cryptography.fernet import Fernet, InvalidToken
    if KEY_PATH.is_symlink() or KEY_PATH.stat().st_mode & 0o037:
        raise ValueError('Check media encryption key permissions.')
    key=Fernet(KEY_PATH.read_bytes().strip())
    try:return key.encrypt(data) if protect else key.decrypt(data)
    except InvalidToken:raise ValueError('Cannot open the saved session. Sign in again.') from None

class Blob(c.Structure):
    _fields_=[('size',c.c_ulong),('data',c.c_void_p)]
def crypt(data,protect):
    if os.name!='nt':return _linux(data,protect)
    buf=c.create_string_buffer(data)
    inp=Blob(len(data),c.addressof(buf))
    out=Blob()
    fn=c.windll.crypt32.CryptProtectData if protect else c.windll.crypt32.CryptUnprotectData
    if not fn(c.byref(inp),None,None,None,None,1,c.byref(out)):raise c.WinError()
    try:return c.string_at(out.data,out.size)
    finally:c.windll.kernel32.LocalFree(c.c_void_p(out.data))
def save(name,d):
    target=_file(name)
    payload=crypt(json.dumps(d).encode(),True)
    vault.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=vault,delete=False) as file:
        temp=Path(file.name)
        try:file.write(payload)
        except Exception:
            file.close()
            temp.unlink(missing_ok=True)
            raise
    try:temp.replace(target)
    finally:temp.unlink(missing_ok=True)
def load(name):return json.loads(crypt(_file(name).read_bytes(),False))
if __name__=='__main__':
    for p in ['heygen','magnific']:
        for k in ['tokens','client']:
            name=p+'.'+k
            src=Path(sys.argv[1])/(name+'.json')
            value=json.loads(src.read_text(encoding='utf-8-sig'))
            save(name,value)
            assert value==load(name)
