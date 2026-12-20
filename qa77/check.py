from pathlib import Path
import os,sys,subprocess as s,json,array
r=Path('/tmp/rewind-qa77');os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
def run(a):return s.check_output(a,stderr=s.DEVNULL)
def events(p):
 a=array.array('h',run(['ffmpeg','-v','error','-i',str(p),'-map','0:a:0','-ac','1','-ar','48000','-f','s16le','-']));out=[];active=False
 for i in range(0,len(a),48):
  on=max(map(abs,a[i:i+48]),default=0)>500
  if on and not active:out.append(i/48)
  active=on
 return out
def pts(p):return json.loads(run(['ffprobe','-v','error','-show_entries','stream=codec_type,start_time,duration','-of','json',str(p)]))
res={}
for mode in ['continuous','restarted']:
 d=r/mode;d.mkdir(exist_ok=True)
 args=['ffmpeg','-y','-v','error','-f','lavfi','-i','color=black:s=96x64:r=30,drawbox=c=white:t=fill:enable=lt(mod(t\\,1)\\,0.1)','-f','lavfi','-i','sine=frequency=880:sample_rate=48000,volume=0:enable=gte(mod(t\\,1)\\,0.1)']
 if mode=='continuous':run(args+['-t','5','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-f','segment','-segment_time','1',str(d/'%08d.ts')])
 else:
  for i in range(5):run(args+['-t','1','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-output_ts_offset',str(i),'-f','mpegts',str(d/f'{i:08}.ts')])
 files=sorted(d.glob('*.ts'));p=c.capture(files,30,network_audio=True)
 res[mode]={'segments':[{'events_ms':events(f),'pts':pts(f)} for f in files],'output_events_ms':events(p),'output':str(p),'output_pts':pts(p)}
for cam in 'CD':
 files=sorted((Path('/tmp/rewind-qa74')/cam).glob('*.ts'));p=c.capture(files,30,network_audio=True);res['QA74_'+cam]={'segments':[{'events_ms':events(f),'pts':pts(f)} for f in files],'output_events_ms':events(p),'output':str(p)}
(r/'results.json').write_text(json.dumps(res,indent=2));print(json.dumps({k:v['output_events_ms'] for k,v in res.items()}))
