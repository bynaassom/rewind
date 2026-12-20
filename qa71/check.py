from pathlib import Path
import sys,os,time,json,subprocess as sp,hashlib,array,shutil
r=Path('/tmp/rewind-qa71');os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
folder=next(Path('/tmp/rewind-qa69/session/sessao/fight-buffer').iterdir());files=[folder/f'{i:08}.ts' for i in (4,5)]
results={}
def decoded(p,audio=False):return sp.check_output(['ffmpeg','-v','error','-i',str(p),*(['-map','0:a:0','-ac','1','-ar','48000','-f','s16le'] if audio else ['-map','0:v:0','-pix_fmt','gray','-f','rawvideo']),'-'])
for label,previous in [('none',None),('margin',folder/'00000003.ts'),('missing',folder/'99999999.ts'),('wrong_camera',folder/'B00000003.ts')]:
 t=time.monotonic();p=c.capture(files,30,network_audio=True,previous=previous);elapsed=time.monotonic()-t
 video=decoded(p);raw=decoded(p,True);a=array.array('h',raw);active=[i for i,v in enumerate(a) if abs(v)>500]
 groups=[]
 for i in active:
  if not groups or i-groups[-1][-1]>1000:groups.append([i])
  else:groups[-1].append(i)
 results[label]=dict(file=str(p),seconds=elapsed,video_sha=hashlib.sha256(video).hexdigest(),audio_sha=hashlib.sha256(raw).hexdigest(),samples=len(a),bursts=[[g[0],g[-1]] for g in groups])
# Identical first video path, verify exact IDs.
p=results['margin']['file'];raw=sp.check_output(['ffmpeg','-v','error','-i',p,'-vf','crop=iw:ih*2/9:0:ih*7/9,scale=16:1:flags=neighbor','-pix_fmt','gray','-f','rawvideo','-'])
results['ids']=[sum((v>128)<<i for i,v in enumerate(raw[j:j+16])) for j in range(0,len(raw),16)]
try:c.capture(files*16,30,network_audio=True);results['limit']='FAIL'
except ValueError:results['limit']='rejected'
(r/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
