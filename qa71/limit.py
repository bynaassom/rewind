from pathlib import Path
import tempfile,subprocess as sp,sys,os,json,hashlib,array
sys.path.insert(0,'/tmp/rewind-qa71/engine')
with tempfile.TemporaryDirectory() as tmp:
 os.environ['REWIND_HOME']=tmp
 import console as c
 d=Path(tmp)
 (d/'fight.json').write_text('{"gaps":[],"breaks":{}}')
 sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=size=160x96:rate=30:duration=31','-f','lavfi','-i','sine=sample_rate=48000:duration=31','-c:v','libx264','-preset','ultrafast','-threads','1','-g','30','-bf','0','-c:a','aac','-f','segment','-segment_time','1','-reset_timestamps','1',str(d/'%08d.ts')],check=True)
 files=sorted(d.glob('*.ts'))
 assert len(files)==31
 hashes=[]
 for previous in (None,files[0]):
  p=c.capture(files[1:],30,network_audio=True,previous=previous)
  meta=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,duration,nb_frames','-of','json',p]))['streams']
  print(bool(previous),meta)
  assert int(meta[0]['nb_frames'])==900 and all(abs(float(s['duration'])-30)<.001 for s in meta)
  hashes.append(sp.check_output(['ffmpeg','-v','error','-i',p,'-map','0:v','-c','copy','-f','hash','-']))
  a=array.array('h',sp.check_output(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','48000','-f','s16le','-']))
  assert all(max(a[i:i+4800])>500 for i in range(0,1440000,4800))
 assert hashes[0]==hashes[1]
 print('Identical encoded video, tone present in every 100 ms window')
