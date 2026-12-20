import array
from pathlib import Path
import sys,os,json,time,hashlib,subprocess as sp,runpy
r=Path('/tmp/rewind-qa80');os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
# Reuse only measurement definitions, never execute the fixture generator.
s=Path('/tmp/rewind-qa77/check.py').read_text();exec(s[s.index('def run('):s.index('res={}')])
def video(p):return hashlib.sha256(run(['ffmpeg','-v','error','-i',str(p),'-map','0:v','-c','copy','-f','data','-'])).hexdigest()
def run(a):return sp.check_output(a,stderr=sp.DEVNULL)
res={};old=json.loads(Path('/tmp/rewind-qa77/results.json').read_text())
for name,folder in [('continuous','/tmp/rewind-qa77/continuous'),('restarted','/tmp/rewind-qa77/restarted'),('QA74_C','/tmp/rewind-qa74/C'),('QA74_D','/tmp/rewind-qa74/D'),('return','/tmp/rewind-qa76/fixture')]:
 files=sorted(Path(folder).glob('*.ts'));t=time.monotonic();p=c.capture(files,30,network_audio=True)
 res[name]={'events_ms':events(p),'seconds':time.monotonic()-t,'output':str(p),'pts':pts(p)}
 if name in old:res[name]['video_encoded_equal']=video(p)==video(old[name]['output'])
(r/'results.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2))
