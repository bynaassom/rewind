from pathlib import Path
import subprocess,tempfile,json,os
import time
root=Path("REWIND.app/Contents/Resources").resolve()
rt=str(root/"runtime")
with tempfile.TemporaryDirectory() as tmp:
 def launch():
  return subprocess.Popen([rt+'/python3','-S','-B',str(root/'engine/main.py')],env=dict(PATH=rt,PYTHONHOME=rt,REWIND_HOME=tmp,HOME=tmp),stdin=-1,stdout=-1,text=True)
 def do(op,**kw):
  p.stdin.write(json.dumps(dict(op=op,**kw))+'\n');p.stdin.flush()
  r=json.loads(p.stdout.readline())
  assert 'error' not in r,r
  return r
 def quit():
  p.stdin.close()
  assert p.wait()==0
 p=launch()
 do('start',device='',second='',fps=60,fight=1,round=1)
 time.sleep(4.5)
 r=do('mark',size=3)
 assert len(r['clips'])==2 and all(x['frames']==180 for x in r['clips']) and len(r['angles'])==2,r
 key=r['current']
 do('stop')
 r=do('mark',key=key,end=3,size=3)
 assert len(r['clips'])==4 and len(r['angles'])==4
 quit()
 print('Dual OK')
 p=launch()
 f=tmp+'/source.mp4'
 subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=640x360:r=60','-t','3','-c:v','libx264','-preset','ultrafast',f],check=True)
 for i in range(2):do('import',path=f,fight=1,round=1)
 r=do('angles',base=5,other=6,anchor=30,match=45,label='B')
 assert r['angles'][-1]['offset']==-15
 items=[dict(id=1,start=0,end=90, crop=dict(zoom=2,x=0.2,y=1),curve=[100,25,100],speed=1),dict(id=2,start=10,end=45,speed=.25)]
 do('save',clips=[],queue=items);quit()
 p=launch();state=do('state');quit()
 assert state['queue']==items and state['angles']==r['angles']
 print('OK',state['queue'],state['angles'])
