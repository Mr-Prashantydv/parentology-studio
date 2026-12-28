"""User-scoped Windows credential storage for the two media services."""
import ctypes as c, os, json, sys
from pathlib import Path
vault=Path(os.environ['LOCALAPPDATA'])/'ParentologyStudio'/'auth'
vault.mkdir(parents=True,exist_ok=True)
class Blob(c.Structure):
    _fields_=[('size',c.c_ulong),('data',c.c_void_p)]
def crypt(data,protect):
    buf=c.create_string_buffer(data)
    inp=Blob(len(data),c.addressof(buf))
    out=Blob()
    fn=c.windll.crypt32.CryptProtectData if protect else c.windll.crypt32.CryptUnprotectData
    if not fn(c.byref(inp),None,None,None,None,1,c.byref(out)):raise c.WinError()
    try:return c.string_at(out.data,out.size)
    finally:c.windll.kernel32.LocalFree(c.c_void_p(out.data))
def save(name,d):
    temp=vault/(name+'.tmp')
    temp.write_bytes(crypt(json.dumps(d).encode(),True))
    temp.replace(vault/name)
def load(name):return json.loads(crypt((vault/name).read_bytes(),False))
if __name__=='__main__':
    for p in ['heygen','magnific']:
        for k in ['tokens','client']:
            name=p+'.'+k
            src=Path(sys.argv[1])/(name+'.json')
            value=json.loads(src.read_text(encoding='utf-8-sig'))
            save(name,value)
            assert value==load(name)
