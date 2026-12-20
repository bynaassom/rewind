from pathlib import Path
import tempfile,os,sys,subprocess as sp,json,shutil,array,time
load=lambda name:json.loads(Path(name+'.json').read_text())
ok=load('success')
assert ok['A']['tone_ms']==list(range(2000,15000,1000))
assert load('results')['fixture']['ids']==list(range(120))
for mode in ('success','expired','timeout','read_error','conversion_error'):
 data=load(mode)
 assert all(data[k]['frames']==450 and data[k]['samples']==720000 for k in 'ABCD')
 assert all(data[k]==ok[k] for k in 'BCD')
 if mode!='success':assert max(data['A']['rms'])==0
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)
 sp.run(['tar','-xf','-','-C',tmp],input=sp.check_output(['git','-C','..','archive','b0b2885','engine']),check=True)
 sp.run(['git','apply',str(Path('candidate.patch').resolve())],cwd=tmp,check=True)
 assert (root/'engine/console.py').read_bytes()==Path('/tmp/rewind-qa76/engine/console.py').read_bytes()
 os.environ['REWIND_HOME']=tmp
 sys.path.insert(0,str(root/'engine'));import console as c
 c.DATA.mkdir(exist_ok=True,parents=True)
 files=[]
 for i in range(30):
  p=root/f'{i:08}.ts'
  shutil.copyfile(Path('/tmp/rewind-qa74/A')/f'{i%15:08}.ts',p);files.append(p)
 start=time.monotonic();p=c.capture(files,30,network_audio=True);elapsed=time.monotonic()-start
 frames=int(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=nb_frames','-of','csv=p=0',p]))
 a=array.array('h',sp.check_output(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','48000','-f','s16le','-']))
 active=[i for i in range(30) if max(a[i*48000:(i+1)*48000])>500]
 print(frames,len(a),active,round(elapsed,3))
 assert frames==900 and len(a)==1440000 and active==[i for i in range(30) if i%15>=2]
 stereo=array.array('h',sp.check_output(['ffmpeg','-v','error','-i',p,'-map','0:a','-f','s16le','-']))
 assert len(stereo)==2880000
 diff=max(abs(l-r) for l,r in zip(stereo[::2],stereo[1::2]))
 print('Maximum L/R delta after encoding:',diff)
