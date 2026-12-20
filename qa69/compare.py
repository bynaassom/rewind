import os,sys,time,json
from pathlib import Path
root=Path(__file__).resolve().parent;mode=sys.argv[1];home=root/(mode+'-output');home.mkdir(exist_ok=True)
os.environ['REWIND_HOME']=str(home);sys.path.insert(0,str(root/('control/engine' if mode=='control' else 'engine')))
import console as c
folder=next((root/'session/sessao/fight-buffer').iterdir());rows=[]
for paths in ([folder/f'{i:08}.ts' for i in (4,5)],*[sorted((root/'segments').glob('*.ts'))[:n] for n in (2,30)]):
 t=time.monotonic();out=c.capture(paths,30,network_audio=True);rows.append(dict(count=len(paths),seconds=time.monotonic()-t,file=str(out),inputs=list(map(str,paths))))
(root/(mode+'-timings.json')).write_text(json.dumps(rows,indent=2))
