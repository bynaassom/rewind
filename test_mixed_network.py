"""Run against a Mac build with both network helpers. Synthetic sources only."""
import json, os, socket, subprocess as sp, tempfile, time
from pathlib import Path

runtime = Path('REWIND.app/Contents/Resources/runtime').resolve()
with tempfile.TemporaryDirectory() as tmp:
    sender = tmp + '/ndi-test'
    sp.run(['clang','-O2','-DRW_TEST','-I'+os.getenv('NDI_INCLUDE','/usr/local/include'),
            'ndi.c','-L/usr/local/lib','-lndi','-Wl,-rpath,/usr/local/lib','-o',sender],check=True)
    env = dict(os.environ,RW_NDI_GROUP='rwbench'+str(os.getpid()))
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    p = sp.Popen([runtime/'python3','-S','-B',runtime.parent/'engine/main.py'],
                 env=dict(env,PATH=str(runtime),PYTHONHOME=str(runtime),REWIND_HOME=tmp),
                 stdin=-1,stdout=-1,text=True)
    def call(op,**args):
        print(json.dumps(dict(op=op,**args)),file=p.stdin,flush=True)
        r=json.loads(p.stdout.readline())
        assert 'error' not in r,r
        return r
    children=[]
    try:
        ndi=sp.Popen([sender,'send'],env=env)
        children.append(ndi)
        time.sleep(.7)
        name=next(n for n in call('ndi')['ndi'] if 'REWIND TEST' in n)
        call('start',device=f'srt:{port}',second='ndi:'+name,fps=30,fight=1,round=1)
        time.sleep(.7)
        video=sp.Popen([runtime/'ffmpeg','-v','error','-re','-f','lavfi','-i',
            'testsrc2=size=640x360:rate=30','-t','45','-c:v','libx264','-g','15',
            '-preset','ultrafast','-f','mpegts','-'],stdout=-1)
        children.append(video)
        children.append(sp.Popen([runtime/'srt-live-transmit','-c:1316','file://con',
            f'srt://127.0.0.1:{port}?mode=caller'],stdin=video.stdout,stdout=sp.DEVNULL))
        video.stdout.close()
        time.sleep(8)
        first=call('mark',size=3)
        assert len(first['clips'])==2 and all(c['frames']==90 for c in first['clips']),first
        print('PASS SRT + NDI',first['runs'][0]['seconds'],flush=True)
        ndi.terminate()
        ndi.wait(timeout=3)
        for _ in range(15):
            time.sleep(1)
            r=call('status')['runs'][0]
            if r.get('lost')==[1] and r['seconds']>=first['runs'][0]['seconds']+6:
                break
        assert r.get('lost')==[1],r
        second=call('mark',size=3)
        new=[c for c in second['clips'] if c['id'] not in {v['id'] for v in first['clips']}]
        assert len(new)==1 and new[0]['frames']==90 and new[0]['name'].endswith(' A'),new
        print('PASS surviving SRT',new[0]['name'])
        children.append(sp.Popen([sender,'send'],env=env))
        for _ in range(18):
            time.sleep(1)
            r=call('status')['runs'][0]
            spans=r.get('breaks',{}).get('1',[])
            if spans and not r.get('lost') and r['seconds']>=spans[-1][1]+4:
                break
        assert spans and not r.get('lost'),r
        recovered=call('mark',size=3)
        ids={v['id'] for v in second['clips']}
        fresh=[v for v in recovered['clips'] if v['id'] not in ids]
        assert len(fresh)==2 and all(v['frames']==90 for v in fresh),fresh
        print('PASS recovered NDI + SRT',r['seconds'])
        call('stop')
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.kill()
            child.wait()
        p.stdin.close()
        p.wait(timeout=10)
