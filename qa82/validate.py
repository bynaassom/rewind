from pathlib import Path
import json,subprocess,sys,tempfile
for k,v in json.load(open('extra.json')).items():
 assert v['pcm_equal'] and v['video_equal'],k
for mode in ['timeout','normal']:
 s=Path('poi15.py').read_text().replace("Path('/tmp/rewind-qa82/capture-times15.json')",f"Path('{mode}-times.json')").replace("Path('/tmp/rewind-qa82/poi15.json')",f"Path('{mode}.json')")
 if mode=='timeout':
  s=s.replace(' c.capture=timed',""" c.capture=timed
 probe=sp.check_output
 hits=[]
 def slow(cmd,*args,**kwargs):
  if 'stream=codec_type,start_time,channels,codec_name,sample_rate:packet=codec_type,pts_time,duration_time' in cmd:
   hits.append(1)
   return probe([sys.executable,"-c","import time; time.sleep(1)"],timeout=0.05)
  return probe(cmd,*args,**kwargs)
 sp.check_output=slow""").replace(' db.close()', ' assert len(hits)==3\n db.close()')
 else:
  s=s.replace('size=10','size=15').replace('==300','==450').replace('==480000','==720000')
 subprocess.run([sys.executable,'-c',s],check=True)
 if mode=='normal':
  for cam,v in json.load(open('normal.json')).items():
   assert v['flash_frames']==list(range(0,450,30))
   assert v['tone_ms']==[i*1000 for i in range(15) if not (cam=='A' and i<2 or cam=='B' and 5<=i<8)],cam
