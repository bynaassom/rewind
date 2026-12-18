"""Check exact quick marks using one small, local synthetic buffer."""
import os,sys,json,tempfile,subprocess as sp
from pathlib import Path
sys.path.insert(0,'engine')
from fightbuffer import Buffer
with tempfile.TemporaryDirectory() as tmp:
    home=Path(tmp)
    session=home/'sessao'
    session.mkdir()
    buf=Buffer(session/'fight-buffer')
    pattern=buf.begin(1,1,30)
    sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=blue:size=320x180:rate=30','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t','16','-c:v','libx264','-threads','1','-bf','0','-g','30','-c:a','aac','-f','segment','-segment_time','1',pattern],timeout=10,check=True)
    with sp.Popen([sys.executable,'-B','engine/main.py'],env=dict(os.environ,REWIND_HOME=tmp),stdin=-1,stdout=-1,text=True) as proc:
        def send(op,**args):
            proc.stdin.write(json.dumps(dict(op=op,**args))+'\n')
            proc.stdin.flush()
            result=json.loads(proc.stdout.readline())
            assert 'error' not in result,result
            return result
        assert send('status')['runs'][0]['seconds']==15
        for n in [5,10,15]:
            reply=send('mark',key=buf.current,end=15,size=n)
            clip=next(c for c in reply['clips'] if c['id']==reply['id'])
            assert clip['frames']==30*n and not reply['queue']
            print(n,clip['frames'])
        assert len(send('state')['clips'])==3
