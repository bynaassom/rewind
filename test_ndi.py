import os,subprocess as sp,time,tempfile,json
from pathlib import Path
runtime=Path('REWIND.app/Contents/Resources/runtime').resolve()
with tempfile.TemporaryDirectory() as tmp:
 sender=tmp+'/sender'
 sp.run(['clang','-O2','-DRW_TEST','-I'+os.getenv('NDI_INCLUDE','/usr/local/include'),'ndi.c','-L/usr/local/lib','-lndi','-Wl,-rpath,/usr/local/lib','-o',sender],check=True)
 env=dict(os.environ,RW_NDI_GROUP='rewindbench038')
 tx=sp.Popen([sender,'send'],env=env)
 p=sp.Popen([runtime/'python3','-S','-B',runtime.parent/'engine/main.py'],env=dict(env,PATH=str(runtime),PYTHONHOME=str(runtime),REWIND_HOME=tmp),stdin=-1,stdout=-1,text=True)
 def call(op,**args):
  print(json.dumps(dict(op=op,**args)),file=p.stdin,flush=True)
  r=json.loads(p.stdout.readline());assert 'error' not in r,r
  return r
 try:
  time.sleep(.6)
  name=next(n for n in call('ndi')['ndi'] if 'REWIND TEST' in n)
  call('start',device='ndi:'+name,fps=30,rate0='30',fight=1,round=1)
  time.sleep(8)
  r=call('status');print(r['health'],r['runs'][0]['seconds'],flush=True)
  r=call('mark',size=3);assert r['clips'][0]['frames']==90
  path=Path(tmp)/'sessao'/Path(r['clips'][0]['url']).name
  video=sp.check_output(['ffmpeg','-v','error','-i',path,'-vf','scale=16:9','-pix_fmt','rgb24','-f','rawvideo','-'])
  assert len(video)==90*432 and video[:432]!=video[-432:]
  print('NDI OK 90 frames')
 finally:
  p.stdin.close();p.wait(timeout=10);tx.terminate();tx.wait()
