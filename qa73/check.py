from pathlib import Path
import os,sys,ast,subprocess as sp,hashlib,json,time
r=Path('/tmp/rewind-qa73');os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
c.DATA.mkdir(parents=True,exist_ok=True)
src=next(Path('/tmp/rewind-qa69/session/sessao/fight-buffer').iterdir());files=[src/f'{i:08}.ts' for i in (4,5,6)]
def digest(p,kind):
 args=['-map','0:a','-f','s16le'] if kind=='pcm' else ['-map','0:v','-f','rawvideo','-pix_fmt','gray']
 return hashlib.sha256(sp.check_output(['ffmpeg','-v','error','-i',str(p),*args,'-'])).hexdigest()
control=c.capture(files,30,network_audio=True);real=c.audio_anchors;calls=[]
def timeout(fs,folder,deadline=None,audio_index=0):
 calls.append([p.name for p in fs])
 if len(fs)==1:
  # Consume the complete optional deadline without waiting in real time.
  mono=c.time.monotonic;c.time.monotonic=lambda:deadline+1
  try:raise sp.TimeoutExpired('ffmpeg',3)
  finally:c.time.monotonic=mono
 return real(fs,folder,deadline,audio_index)
c.audio_anchors=timeout
candidate=c.capture(files,30,network_audio=True,previous=src/'00000003.ts');c.audio_anchors=real
scope=dict(c.__dict__);tree=ast.parse(Path('/tmp/qa73-main.py').read_text());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='capture');exec(compile(ast.Module(body=[node],type_ignores=[]),'main','exec'),scope)
main=scope['capture'](files,30);nonnet=c.capture(files,30)
result=dict(calls=calls,timeout_pcm_equal=digest(control,'pcm')==digest(candidate,'pcm'),timeout_video_equal=digest(control,'video')==digest(candidate,'video'),nonnetwork_pcm_main_equal=digest(main,'pcm')==digest(nonnet,'pcm'))
assert len(calls)==2 and all(result[k] for k in result if k!='calls'),result
(r/'results.json').write_text(json.dumps(result,indent=2));print(result)
