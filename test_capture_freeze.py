import subprocess,tempfile,os,sys,time,threading,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'engine'))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['REWIND_HOME']=tmp
 import console as c
 line=c.Health.line
 freeze=False
 def inject(self,s,epochs=None):
  if freeze and epochs[0]==0 and 'showinfo@rw0 ' in s:
   s=re.sub(r'pts_time:[0-9.eE+-]+','pts_time:2',s)
  line(self,s,epochs)
 c.Health.line=inject
 try:
  c.start(30,1,1,second='')
  rec=c.proc
  a,b=rec.children
  threading.Thread(target=c.guard,daemon=True).start()
  time.sleep(2.5)
  assert all(r['pts'] is not None for r in c.health.rows)
  start=time.monotonic();freeze=True
  seen=False
  while time.monotonic()-start<12:
   time.sleep(.1)
   with c.lock:
    assert rec.children[1] is b and b.poll() is None
    if rec.children[0] is not a and c.health.rows[0]['pts'] is not None:
     if not seen:print('first new timestamp',time.monotonic()-start);seen=True
     if not rec.pending:
      index=c.buffer.runs[c.buffer.current]["breaks"]["0"][-1][1]
      elapsed=time.monotonic()-start
      assert rec.attempts==[1,0]
      folder=c.buffer.root/c.buffer.current
      for name in [f'{index:08}.ts','B00000002.ts']:
       result=subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=nb_read_frames','-of','csv=p=0',str(folder/name)])
       assert int(result.splitlines()[0])==30,result
      print('segment confirmed',elapsed,rec.attempts);break
  else:raise AssertionError('did not recover')
 finally:
  with c.lock:c.stop()
