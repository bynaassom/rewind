from pathlib import Path
import tempfile,shutil,os,sys,json,subprocess as sp,array
with tempfile.TemporaryDirectory() as tmp:
 r=Path(tmp)
 shutil.copytree('/tmp/rewind-qa72/engine',r/'engine')
 (r/'runtime').mkdir()
 helper=next((Path.home()/'Applications').glob('REWIND 0.7.0 RC1.app/Contents/Resources/runtime/rwnd'))
 (r/'runtime/rwnd').symlink_to(helper)
 for script in ('check.py','verify_nonnetwork.py'):
  exec(Path(script).read_text().replace('/tmp/rewind-qa72',tmp))
 assert c.ROOT.parent/'runtime/rwnd'==r.resolve()/'runtime/rwnd'
 print('Six cases passed with installed planner')
 run=copy.deepcopy(original)
 run['seconds']=0
 c.buffer.runs[key]=run
 (dest/'fight.json').write_text(json.dumps(run))
 sp.run(['ffmpeg','-y','-v','error','-f','lavfi','-i','color=size=160x96:rate=30:duration=17','-f','lavfi','-i','sine=sample_rate=48000:duration=17','-c:v','libx264','-preset','ultrafast','-threads','1','-g','30','-bf','0','-c:a','aac','-f','segment','-segment_time','1','-reset_timestamps','1',str(dest/'%08d.ts')],check=True)
 db=c.Catalog(c.DATA/'catalog.db')
 actual=[]
 capture=c.capture
 def traced(*args,**kw):
  actual.append(kw['previous'].name)
  return capture(*args,**kw)
 c.capture=traced
 result=c.action(db,'mark',dict(key=key,end=16,size=15))
 p=db.db.execute('SELECT file.path FROM clip JOIN file ON file.id=clip.file_id WHERE clip.id=?',(result['id'],)).fetchone()[0]
 assert actual==['00000000.ts']
 meta=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,duration,nb_frames','-of','json',p]))['streams']
 a=array.array('h',dec(['-map','0:a','-ac','1','-ar','48000','-f','s16le']))
 assert int(meta[0]['nb_frames'])==450 and len(a)==720000
 assert all(max(a[i:i+4800])>500 for i in range(0,len(a),4800))
 print(meta,len(a),'tone in every 100 ms, previous',actual)
 db.close()
