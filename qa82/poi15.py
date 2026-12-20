from pathlib import Path
import tempfile,shutil,os,sys,json,subprocess as sp,array,math
src=Path('/tmp/rewind-qa74')
exec('def run'+Path('/Users/naassom/Documents/rewind/qa74/check.py').read_text().split('def run',1)[1].split('for camera,freq',1)[0])
with tempfile.TemporaryDirectory() as tmp:
 r=Path(tmp);os.environ['REWIND_HOME']=tmp
 shutil.copytree(Path('/tmp/rewind-qa82/engine'),r/'engine')
 (r/'runtime').mkdir()
 (r/'runtime/rwnd').symlink_to(next((Path.home()/'Applications').glob('REWIND 0.7.0 RC1.app/Contents/Resources/runtime/rwnd')))
 key='a'*32;d=r/'sessao/fight-buffer'/key;d.mkdir(parents=True)
 (d/'fight.json').write_text(json.dumps(dict(fight=1,fps=30,started=1,expires=None,rounds=[[0,1]],marks=[],networkAudio=[True]*4,profiles=['balanced']*4,cameras=4,dual=True,simulated=False)))
 for cam in 'ABCD':
  for i in range(16):shutil.copyfile(src/cam/f'{i%15:08}.ts',d/f"{'' if cam=='A' else cam}{i:08}.ts")
 sys.path.insert(0,str(r/'engine'));import console as c
 from initdb import init
 init();db=c.Catalog(c.DATA/'catalog.db')
 import time
 original=c.capture; timings=[]
 def timed(*args,**kwargs):
  t=time.monotonic();out=original(*args,**kwargs);timings.append(time.monotonic()-t);return out
 c.capture=timed
 result=c.action(db,'mark',dict(key=key,end=15,size=15))
 Path('/tmp/rewind-qa82/capture-times15.json').write_text(json.dumps(timings))
 rows=db.db.execute("SELECT clip.name,file.path FROM clip JOIN file ON file.id=clip.file_id WHERE clip.name LIKE 'POI 00:15 %'").fetchall()
 assert len(rows)==4
 report={}
 for name,p in rows:
  cam=name[-1];m=measure(p,None)
  v=run(['ffmpeg','-v','error','-i',p,'-vf','scale=1:1','-pix_fmt','gray','-f','rawvideo','-'])
  a=array.array('h',run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','48000','-f','s16le','-']))
  flash=[i for i,x in enumerate(v) if x>128 and (not i or v[i-1]<=128)]
  edges=[i for i in range(0,len(a),48) if max(map(abs,a[i:i+48]))>500]
  onset=[x//48 for j,x in enumerate(edges) if not j or x-edges[j-1]>4800]
  assert len(v)==450 and len(a)==720000
  m.update(frames=len(v),flash_frames=flash,tone_ms=onset)
  report[cam]=m;print(cam,flash,onset)
 Path('/tmp/rewind-qa82/poi15.json').write_text(json.dumps(report,indent=2))
 db.close()
