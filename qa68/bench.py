import sys,os,time,json
from pathlib import Path
root=Path.cwd();mode=sys.argv[1];home=root/mode/'numbered'
os.environ['REWIND_HOME']=str(home);sys.path.insert(0,str(root/mode/'engine'))
import console as c
folder=next((root/'base/numbered/sessao/fight-buffer').iterdir());rows=[]
for n in (2,30):
 t=time.monotonic();dst=c.capture([folder/'00000004.ts',folder/'00000005.ts']*(n//2),30,network_audio=True);rows.append(dict(segments=n,seconds=time.monotonic()-t,file=str(dst)))
print(json.dumps(rows))
