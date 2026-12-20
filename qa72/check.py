from pathlib import Path
import shutil,os,sys,json,subprocess as sp,array,hashlib,copy,time
r=Path('/tmp/rewind-qa72');src=next(Path('/tmp/rewind-qa69/session/sessao/fight-buffer').iterdir());dest=r/'sessao/fight-buffer'/src.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(src,dest,dirs_exist_ok=True)
os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
from initdb import init
init();db=c.Catalog(c.DATA/'catalog.db');key=src.name;original=copy.deepcopy(c.buffer.runs[key]);results={}
for label in ('valid','break','round','invalid_manifest','nonnetwork','noaudio'):
 run=copy.deepcopy(original);c.buffer.runs[key]=run
 if label=='break':run['breaks']={'0':[[3,4]]}
 if label=='round':run['rounds']=[[0,1],[4,1]]
 if label=='nonnetwork':run['networkAudio']=[False]
 (dest/'fight.json').write_text('[]' if label=='invalid_manifest' else json.dumps(run))
 if label=='noaudio':
  for i in (4,5,6):
   p=dest/f'{i:08}.ts';temp=dest/'stripped.ts';sp.run(['ffmpeg','-v','error','-i',str(p),'-map','0:v','-c','copy',str(temp)],check=True);temp.replace(p)
 t=time.monotonic();result=c.action(db,'mark',dict(key=key,end=7,size=3));elapsed=time.monotonic()-t
 row=db.db.execute('SELECT file.path FROM clip JOIN file ON file.id=clip.file_id WHERE clip.id=?',(result['id'],)).fetchone();p=row[0]
 def dec(args):return sp.check_output(['ffmpeg','-v','error','-i',p,*args,'-'])
 raw=dec(['-map','0:v','-vf','crop=iw:ih*2/9:0:ih*7/9,scale=16:1:flags=neighbor','-pix_fmt','gray','-f','rawvideo']);ids=[sum((v>128)<<i for i,v in enumerate(raw[j:j+16])) for j in range(0,len(raw),16)]
 a=array.array('h',dec(['-map','0:a:0','-ac','1','-ar','48000','-f','s16le']));active=[i for i,v in enumerate(a[:3000]) if abs(v)>500]
 encoded=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_packets','-show_data_hash','sha256','-show_entries','packet=data_hash','-of','json',p]))
 results[label]=dict(file=p,seconds=elapsed,ids=ids,samples=len(a),peak=max(map(abs,a)),first_burst=[min(active),max(active)] if active else None,packet_hash=hashlib.sha256(json.dumps(encoded,sort_keys=True).encode()).hexdigest())
(r/'results.json').write_text(json.dumps(results,indent=2));print({k:{a:b for a,b in v.items() if a!='ids'} for k,v in results.items()});db.close()
