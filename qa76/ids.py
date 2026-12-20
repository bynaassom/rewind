from pathlib import Path
import os,sys,subprocess as sp,json,array,hashlib,ast,time
r=Path('/tmp/rewind-qa76');os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
base=Path('/tmp/rewind-qa74/engine/console.py').read_text();scope=dict(c.__dict__);n=next(n for n in ast.parse(base).body if isinstance(n,ast.FunctionDef) and n.name=='capture');exec(compile(ast.Module(body=[n],type_ignores=[]),'base','exec'),scope)
def raw(p,kind):return sp.check_output(['ffmpeg','-v','error','-i',str(p),*(['-map','0:a','-ac','1','-ar','48000','-f','s16le'] if kind=='a' else ['-map','0:v','-pix_fmt','gray','-f','rawvideo']),'-'],stderr=sp.DEVNULL)
res={};files=sorted(Path('/tmp/rewind-qa74/A').glob('*.ts'));t=time.monotonic();p=c.capture(files,30,network_audio=True);a=array.array('h',raw(p,'a'));res['qa74_A']={'seconds':time.monotonic()-t,'rms':[round((sum(v*v for v in a[i:i+48000])/48000)**.5,1) for i in range(0,len(a),48000)]}
nf=sorted(Path('/tmp/rewind-qa74/C').glob('*.ts'));res['nonnetwork_pcm_equal']=raw(c.capture(nf,30),'a')==raw(scope['capture'](nf,30),'a')
d=r/'fixture';d.mkdir(exist_ok=True);files=[]
for i in range(4):
 p=d/f'{i:08}.ts';files.append(p);video='color=black:s=96x64:r=30'+''.join(f",drawbox=x={b*8}:y=40:w=8:h=24:c=white:t=fill:enable='bitand(n+{i*30},{1<<b})'" for b in range(8))+",drawbox=x=0:y=0:w=96:h=20:c=white:t=fill:enable='between(n,6,8)'"
 cmd=['ffmpeg','-y','-v','error','-f','lavfi','-i',video]
 if i in (1,3):cmd+=['-f','lavfi','-i','sine=frequency=880:sample_rate=48000,volume=0:enable=not(between(t\\,0.2\\,0.3))']
 sp.run(cmd+['-t','1','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-output_ts_offset',str(i),'-f','mpegts',str(p)],check=True,stderr=sp.DEVNULL)
p=c.capture(files,30,network_audio=True);v=raw(p,'v');ids=[];flashes=[]
for j in range(len(v)//6144):
 frame=v[j*6144:(j+1)*6144];ids.append(sum((frame[50*96+b*8+4]>128)<<b for b in range(8)))
 if frame[5*96+40]>128:flashes.append(j)
a=array.array('h',raw(p,'a'));events=[]
for k in range(0,len(a),480):
 if max(map(abs,a[k:k+480]),default=0)>500 and (not events or k-events[-1][-1]>960):events.append([k,k])
 elif max(map(abs,a[k:k+480]),default=0)>500:events[-1][-1]=k
res['fixture']=dict(ids=ids,flashes=flashes,audio_events_samples=events,samples=len(a));assert ids==list(range(120));assert len(a)==192000;assert len(events)==2;assert abs(events[0][0]/48000-1.2)<.04;assert abs(events[1][0]/48000-3.2)<.04;assert res['nonnetwork_pcm_equal'];(r/'results.json').write_text(json.dumps(res,indent=2));print(res)
