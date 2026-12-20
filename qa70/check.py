from pathlib import Path
import subprocess as sp,json,os,sys,re
root=Path('/tmp/rewind-qa70');source=Path('/tmp/rewind-qa69/session');folder=next((source/'sessao/fight-buffer').iterdir())
os.environ['REWIND_HOME']=str(root);sys.path.insert(0,str(root/'engine'));import console as c

def probe(p):
 return json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_packets','-show_data_hash','sha256','-of','json',str(p)]))
def peaks(p,label):
 meta=root/(label+'.txt')
 sp.run(['ffmpeg','-v','error','-copyts','-i',str(p),'-map','0:a:0','-af',f'astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.Peak_level:file={meta}','-f','null','-'],check=True)
 text=meta.read_text();return [(float(t),float(v)) for t,v in re.findall(r'pts_time:([^\s]+)\nlavfi.astats.Overall.Peak_level=([^\s]+)',text) if float(v)>-36]
results={}
for label,p in [('origin',source/'origin.ts'),('delivered',source/'delivered.ts')]+[(f'seg{i}',folder/f'{i:08}.ts') for i in range(3,7)]:
 info=probe(p);(root/(label+'-packets.json')).write_text(json.dumps(info,indent=2));results[label]=dict(streams=[{k:s.get(k) for k in ('codec_type','start_time','time_base')} for s in info['streams']],peaks=peaks(p,label))
for label,indices in [('cut',[4,5]),('margin',[3,4,5,6])]:
 clip=c.capture([folder/f'{i:08}.ts' for i in indices],30,network_audio=True)
 results[label]=dict(file=str(clip),peaks=peaks(clip,label))
# Compare exact audio packet hashes across relay, retaining original PTS.
a=json.loads((root/'origin-packets.json').read_text());b=json.loads((root/'delivered-packets.json').read_text())
def audio(info):
 idx=next(s['index'] for s in info['streams'] if s['codec_type']=='audio')
 return [p for p in info['packets'] if p['stream_index']==idx]
hashes={p['data_hash'] for p in audio(b)}
missing=[float(p['pts_time']) for p in audio(a) if p['data_hash'] not in hashes]
results['missing_aac_pts']=missing
results['codecs']={}
for codec in ('libx264','libx265'):
 d=root/(codec+'-two');d.mkdir(exist_ok=True)
 cmd=['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=160x96:r=30:d=3','-f','lavfi','-i','sine=r=48000:d=3','-c:v',codec,'-threads','1','-g','30','-bf','2']
 cmd+=['-force_key_frames','expr:gte(t,n_forced*1)']
 cmd+=['-x265-params','pools=1:frame-threads=1:log-level=error:keyint=30:min-keyint=30:scenecut=0'] if codec=='libx265' else ['-sc_threshold','0']
 sp.run(cmd+['-c:a','aac','-f','segment','-segment_time','1','-reset_timestamps','1',str(d/'%03d.ts')],check=True)
 files=sorted(d.glob('*.ts'))[:2];assert len(files)==2,files;batch=c.audio_anchors(files,d)
 serial=[]
 for p in files:
  streams=probe(p)['streams'];serial.append(float(next(s['start_time'] for s in streams if s['codec_type']=='video')))
 actual=[float(next(s['start_time'] for s in tracks if s['codec_type']=='video')) for tracks in batch]
 results['codecs'][codec]=dict(serial=serial,batch=actual,difference=[x-y for x,y in zip(actual,serial)])
(root/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
