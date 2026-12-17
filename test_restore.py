import sys,threading,tempfile,time,os
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path('engine').resolve()))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['REWIND_HOME']=tmp
 import console as c
 from initdb import init
 init();db=c.Catalog(c.DATA/'catalog.db')
 c.start(30,1,1,second='',config={'intra':True})
 threading.Thread(target=c.guard,daemon=True).start()
 try:
  time.sleep(5)
  key=c.buffer.current
  path=c.buffer.root/key/'B00000000.ts'
  saved=path.read_bytes()
  old=c.proc.children[1]
  old.kill();old.wait()
  time.sleep(9)
  with c.lock:
   r=c.buffer.runs[key];n=c.buffer.length(key)
   print(r,n,c.health.snapshot())
   assert not r.get('lost') and old!=c.proc.children[1] and c.proc.children[1].poll()==None
   assert saved==path.read_bytes() and n>=r['breaks']['1'][0][1]+3
   for label in ('','B'):
    assert all((path.parent/f'{label}{i:08}.ts').stat().st_size>0 for i in range(n-3,n))
   c.action(db,'mark',dict(key=key,end=n,size=3))
   assert len(c.action(db,'state',{})['clips'])==2
   c.action(db,'mark',dict(key=key,end=r['breaks']['1'][0][1],size=3))
   assert len(c.action(db,'state',{})['clips'])==3
   db.close()
 finally:
  with c.lock:c.stop()
