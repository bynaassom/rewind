"""Uma pasta privada por tomada. Só expiram segmentos de tomadas encerradas."""
import json, re, uuid, time, shutil
from pathlib import Path
try:
    from .diagnostics import disk_autonomy
except ImportError:
    from diagnostics import disk_autonomy

def _load_counter(name="rwnd_seconds"):
    lib = Path(__file__).resolve().parent.parent/'runtime'/'librwnd.dylib'
    if not lib.is_file():
        return None
    import ctypes
    counter = getattr(ctypes.CDLL(str(lib)),name,None)
    if counter is None: return None
    counter.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32)
    if name=="rwnd_restart_index":
        counter.argtypes = (ctypes.c_char_p, ctypes.c_uint32)
    counter.restype = ctypes.c_int64
    return counter

_counter = _load_counter()
_restart = _load_counter("rwnd_restart_index")

def restart_index(folder,current):
    if not 0 <= current <= 99999996:
        raise OSError("Índice de gravação esgotado")
    if _restart is not None:
        index = _restart(str(folder).encode(),current)
    else:
        last = max((int(p.stem[-8:]) for p in folder.iterdir()
                    if re.fullmatch(r'[BCD]?[0-9]{8}\.ts',p.name)), default=0)
        index = max(current,last)+2
    if not current < index < 99999999:
        raise OSError("Não foi possível reservar um segmento para reconexão")
    return index

class Buffer:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(exist_ok=True)
        self.runs = {}
        self.current = None
        self.warning = ''
        for folder in self.root.iterdir():
            if folder.is_symlink() or not re.fullmatch('[0-9a-f]{32}',folder.name):
                continue
            meta = folder/'fight.json'
            if meta.is_file():
                self.runs[folder.name] = json.loads(meta.read_text())

    def save(self,key):
        folder = self.root/key
        tmp = folder/'fight.tmp'
        tmp.write_text(json.dumps(self.runs[key]))
        tmp.replace(folder/'fight.json')

    def begin(self,fight,number,fps):
        if self.current or type(fight) is not int or fight < 1 or type(number) is not int or number < 1:
            raise ValueError('Verifique a sessão ativa')
        key = uuid.uuid4().hex
        (self.root/key).mkdir()
        self.runs[key] = dict(fight=fight,fps=fps,started=time.time(),expires=None,
                              rounds=[[0,number]],marks=[])
        self.save(key)
        self.current = key
        self.warning = ''
        return self.root/key/'%08d.ts'

    def length(self,key):
        # A abertura do arquivo seguinte comprova que o anterior foi fechado.
        folder = self.root/key
        n = self.runs[key].get('seconds',0)
        r=self.runs[key]
        if _counter is not None:
            state = {k:r[k] for k in ('cameras','dual','lost','gaps','breaks','rounds') if k in r}
            seconds = _counter(str(folder).encode(), json.dumps(state).encode(), n)
            if seconds >= 0:
                r['seconds'] = seconds
                return seconds
        labels=[x for i,x in enumerate(['','B','C','D'][:r.get('cameras',2 if r.get('dual') else 1)]) if i not in r.get('lost',[])]
        for hi in sorted({hi for spans in r.get("breaks",{}).values() for _,hi in spans}):
            if n<hi and labels and all((folder/f"{prefix}{hi:08}.ts").is_file() for prefix in labels):n=hi
        for lo,hi in r.get("gaps",[]):
            if lo<=n<hi and labels and all((folder/f"{prefix}{hi:08}.ts").is_file() for prefix in labels): n=hi-1
        while labels and all((folder/f'{prefix}{n+1:08}.ts').is_file() for prefix in labels):
            n += 1
        self.runs[key]['seconds'] = n
        return n

    def change(self,key,number):
        if key!=self.current or type(number) is not int or number < 1:
            raise ValueError('Sessão inválida')
        self.runs[key]['rounds'].append([self.length(key)+1,number])
        self.save(key)

    def finish(self,key,minutes):
        if key==self.current or type(minutes)!=int or not 1<=minutes<=1440:
            raise ValueError('Pare a captura e escolha de 1 a 1440 minutos')
        run = self.runs[key]
        if run['expires'] is None:
            run['expires'] = time.time()+60*minutes
            self.save(key)

    def clean(self,now):
        for key,r in list(self.runs.items()):
            if key==self.current or r['expires'] is None or now<r['expires']:
                continue
            folder = self.root/key
            if folder.is_symlink(): continue
            for p in folder.glob('*.ts'):
                if re.fullmatch(r'[BCD]?[0-9]{8}\.ts',p.name): p.unlink()
            for i in range(4): (folder/f'input{i}.jpg').unlink(missing_ok=True)
            (folder/'fight.json').unlink(missing_ok=True)
            del self.runs[key]
            if not any(folder.iterdir()): folder.rmdir()

    def describe(self):
        runs = [dict(r,key=k,seconds=self.length(k)) for k,r in self.runs.items()]
        seconds_by_key = {run['key']: run['seconds'] for run in runs}
        free_bytes = shutil.disk_usage(self.root).free
        return dict(current=self.current,warning=self.warning,free=round(free_bytes/1e9,2),
            runs=sorted(runs, key=lambda r:r['started'],reverse=True),
            disk=disk_autonomy(self.root,self.runs,self.current,seconds_by_key,free_bytes=free_bytes))

    def window(self,key,end,size):
        r = self.runs[key]
        n = self.length(key)
        if end is None: end = n
        if type(end)!=int or size not in (3,5,10,15) or not size<=end<=n:
            raise ValueError('Aguarde o fechamento dos segmentos ou reduza a janela.')
        if any(end-size<hi and end>lo for lo,hi in r.get("gaps",[])):
            raise ValueError("Janela cruza lacuna de reconexão")
        number = next(num for at,num in reversed(r['rounds']) if at<end)
        return r,number,end,[self.root/key/f'{i:08}.ts' for i in range(end-size,end)]
