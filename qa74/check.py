from pathlib import Path
import os,sys,subprocess as sp,json,array,math,time
r=Path('/tmp/rewind-qa74');os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
results={}
def run(cmd):return sp.check_output(cmd,stderr=sp.DEVNULL)
def measure(p,freq):
 a=array.array('h',run(['ffmpeg','-v','error','-i',str(p),'-map','0:a','-ac','1','-ar','48000','-f','s16le','-']))
 levels=[];tones=[]
 for s in range(len(a)//48000):
  v=a[s*48000:(s+1)*48000];levels.append(round(math.sqrt(sum(x*x for x in v)/len(v)),1))
  tones.append({str(f):round(abs(sum(v[i]*complex(math.cos(2*math.pi*f*i/48000),math.sin(2*math.pi*f*i/48000)) for i in range(0,len(v),8)))/6000,1) for f in (440,660,880,1100)})
 return dict(samples=len(a),rms=levels,tones=tones)
for camera,freq in zip('ABCD',(440,660,880,1100)):
 d=r/camera;d.mkdir(exist_ok=True);files=[]
 for i in range(15):
  p=d/f'{i:08}.ts';files.append(p)
  # A starts without audio, B loses it in the middle, C/D uninterrupted.
  present=not(camera=='A' and i<2 or camera=='B' and 5<=i<8)
  cmd=['ffmpeg','-v','error','-f','lavfi','-i',f'color=black:s=96x64:r=30,drawbox=c=white:t=fill:enable=lt(mod(t\\,1)\\,0.1)']
  if present:cmd+=['-f','lavfi','-i',f'sine=frequency={freq}:sample_rate=48000,volume=0:enable=gte(mod(t\\,1)\\,0.1)']
  cmd+=['-t','1','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-output_ts_offset',str(i),'-f','mpegts',str(p)]
  run(cmd)
 t=time.monotonic()
 try:
  p=c.capture(files,30,network_audio=True);m=measure(p,freq);m.update(file=str(p),elapsed=time.monotonic()-t);results[camera]=m
 except Exception as e:results[camera]={'error':str(e)}
 (r/'results.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results))
