from pathlib import Path
import json,subprocess as sp,hashlib,os,sys,tempfile
from unittest.mock import patch
root=Path(__file__).resolve().parent;out={}
rows=[json.loads((root/(m+'-timings.json')).read_text()) for m in ('control','candidate')]
for k in range(3):
 hashes=[]
 for r in rows:
  f=r[k]['file'];hashes.append([hashlib.sha256(sp.check_output(['ffmpeg','-v','error','-i',f,*args,'-'])).hexdigest() for args in (['-map','0:v','-pix_fmt','gray','-f','rawvideo'],['-map','0:a','-ac','1','-ar','48000','-f','s16le'])])
 out[str(k)]=dict(equal=hashes[0]==hashes[1],hashes=hashes)
os.environ['REWIND_HOME']=str(root/'candidate-output');sys.path.insert(0,str(root/'engine'));import console as c
with tempfile.TemporaryDirectory() as tmp:
 def fake(*a,**kw):Path(tmp,'anchor0.crc').write_text('#tb 0: 1/90000\n0,0,N/A,1,1,0\n')
 with patch.object(c.subprocess,'check_output',return_value=b'{"streams":[{"codec_type":"audio","channels":2},{"codec_type":"video","start_time":"nan"}]}'),patch.object(c.subprocess,'run',side_effect=fake):
  try:c.audio_anchors([Path('dummy')],Path(tmp));out['invalid']='FAIL'
  except ValueError:out['invalid']='rejected'
 with patch.object(c.time,'monotonic',side_effect=[0,4]):
  try:c.audio_anchors([Path('dummy')],Path(tmp));out['deadline']='FAIL'
  except ValueError:out['deadline']='rejected'
(root/'verification.json').write_text(json.dumps(out,indent=2));print(out)
