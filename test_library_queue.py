"""Run with a built REWIND.app in the working directory. Synthetic files only."""
from pathlib import Path
import json, subprocess, tempfile

runtime = Path("REWIND.app/Contents/Resources/runtime").resolve()
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    def launch():
        return subprocess.Popen([runtime/'python3','-S','-B',runtime.parent/'engine/main.py'],
            env=dict(PATH=str(runtime), PYTHONHOME=str(runtime), REWIND_HOME=tmp, HOME=tmp),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def call(op, **args):
        print(json.dumps(dict(op=op, **args)), file=process.stdin, flush=True)
        reply = json.loads(process.stdout.readline())
        assert 'error' not in reply, reply
        return reply
    original = home/'test.mp4'
    subprocess.run([runtime/'ffmpeg','-v','error','-f','lavfi','-i','color=blue:s=320x180:r=30:d=1',original],check=True)
    before = original.read_bytes()
    with launch() as process:
        source = call('import',path=str(original),fight=1,round=1)['id']
        for end in (18,27):
            state = call('preview_poi',source=source,end=end,size=3)
        a,b,c = [clip['id'] for clip in state['clips']]
        state = call('label_clips',ids=[b,c],tint=4)
        assert [(x['marker'],x['tint']) for x in state['clips']]==[(None,0),(17,4),(26,4)]
        call('rename',id=b,title='Detalhe')
        queue = [dict(id=i,speed=1,start=0,end=12) for i in (b,c,b,a)]
        queue[2].update(curve=[100,70,25,45,100],start=3,end=29)
        saved = call('save',clips=[],queue=queue)['queue']
        assert [item['id'] for item in saved] == [b,c,b,a]
        files = {p:p.read_bytes() for p in (home/'sessao').glob('*.mp4')}
        assert files
        result = call('delete_clips',ids=[a,c])
        assert result['queue']==saved[::2]
    with launch() as process:
        state = call('state')
        clip=state['clips'][0]
        assert (clip['name'],clip['tint'],clip['marker'])==('Detalhe',4,17)
        assert state['queue']==saved[::2] and [x['id'] for x in state['clips']]==[b]
        state = call('delete_clips',ids=[b])
        assert not state['clips'] and not state['queue']
        assert original.read_bytes()==before and all(p.read_bytes()==v for p,v in files.items())
        assert call('import',path=str(original),fight=1,round=1)['id']>c
    print('OK: persisted order, duplicate trims, curve, shared POI, batch, single, media, ID')
