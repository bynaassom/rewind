from pathlib import Path
import tempfile,subprocess as sp,os,sys,array,time,json
sys.path.insert(0,'/tmp/rewind-qa82/engine')
with tempfile.TemporaryDirectory() as tmp:
 os.environ['REWIND_HOME']=tmp
 import console as c
 files=[]
 (Path(tmp)/"fight.json").write_text("{}")
 orig=c.restarted_aac
 def checked(files,*args):
  assert len(files)==31
  return orig(files,*args)
 c.restarted_aac=checked
 for i in range(31):
  p=Path(tmp)/f'{i:08}.ts';files.append(p)
  sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=black:s=96x64:r=30','-f','lavfi','-i',r'sine=frequency=660:sample_rate=48000,volume=0:enable=gte(t\,0.1)','-t','1','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-output_ts_offset',str(i),'-f','mpegts',str(p)],check=True)
 for j in range(4):
  t=time.monotonic()
  p=c.capture(files[1:],30,network_audio=True,previous=files[0])
  dt=time.monotonic()-t
  a=array.array('h',sp.check_output(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','48000','-f','s16le','-']))
  v=sp.check_output(['ffmpeg','-v','error','-i',p,'-vf','scale=1:1','-pix_fmt','gray','-f','rawvideo','-'])
  edges=[i//48 for i in range(0,len(a),48) if max(map(abs,a[i:i+48]))>500]
  starts=[x for k,x in enumerate(edges) if not k or x-edges[k-1]>100]
  print(dt,len(v),len(a),starts,flush=True)
  assert len(v)==900 and len(a)==1440000 and starts==list(range(0,30000,1000))
