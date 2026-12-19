"""Short isolated 1080p60 rehearsal. Compare the same four files across profiles."""
import os, sys, subprocess as sp, tempfile, time, resource, shutil
from pathlib import Path

def run(*args):
    return sp.check_output(['ffmpeg','-v','error','-xerror','-nostdin',*map(str,args)])

def frames(path):
    return [line.split(b',')[-1] for line in run('-threads',2,'-i',path,'-map','0:v:0',
            '-fps_mode','passthrough','-f','framemd5','-').splitlines() if not line.startswith(b'#')]

def cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime

with tempfile.TemporaryDirectory() as tmp:
    os.environ['REWIND_HOME']=tmp
    sys.path.insert(0,str(Path(__file__).resolve().parent/'engine'))
    import console as c, profiles
    a,b,d,e=[Path(tmp)/name for name in ('A.mp4','B.mkv','C.mp4','D.mkv')]
    run('-f','lavfi','-i','testsrc2=s=1920x1080:r=60:d=2','-c:v','libx264',
        '-threads',2,'-preset','ultrafast','-g',30,'-bf',0,a)
    run('-i',a,'-c','copy',b)
    shutil.copyfile(a,d)
    run('-i',a,'-f','lavfi','-i','sine=frequency=880:sample_rate=48000:d=2',
        '-map','0:v','-map','1:a','-c:v','copy','-c:a','pcm_s16le',e)
    assert any(run('-i',e,'-map','0:a','-f','s16le','-'))
    broken=Path(tmp)/'broken.mkv'
    broken.write_bytes(b.read_bytes()[:b.stat().st_size//2])
    for mode in ('auto','direct','balanced','intra','economy'):
        try: profiles.resolve({'profile':mode},[broken],1,1920,1080,60)
        except EOFError: pass
        else: raise AssertionError('truncated MKV accepted by '+mode)
    assert profiles.resolve({'profile':'direct'},[e],1,1920,1080,60)==['direct']
    print('5 rejection checks and audiovisual MKV selection OK',flush=True)
    assert profiles.resolve({'profile':'auto'},[a,b],2,1280,720,60)==['balanced']*2
    for mode in ('direct','economy','invalid'):
        try: profiles.resolve({'profile':mode},[],4,1920,1080,60)
        except ValueError: pass
        else: raise AssertionError(mode)
    original=frames(a)
    assert len(original)==120 and original==frames(b)
    c.DEVICE='training:'+str(a)
    for mode in sys.argv[1:] or ['auto']:
        single=mode in ('economy','intra')
        extra={} if single else dict(second='training:'+str(b),third='training:'+str(d),fourth='training:'+str(e))
        labels=[''] if single else ['','B','C','D']
        t=time.monotonic()
        before=cpu()
        try:
            c.start(60,1,1,config=dict(fullHD=True,profile=mode),**extra)
            plans=c.buffer.runs[c.buffer.current]['profiles']
            assert plans==['direct' if mode=='auto' else mode]*len(labels),plans
            folder=Path(tmp)/'sessao'/'fight-buffer'/c.buffer.current
            while not all((folder/(prefix+'00000003.ts')).exists() for prefix in labels):
                assert time.monotonic()-t<9, list(folder.iterdir())
                time.sleep(.05)
        finally:
            c.stop()
        print(mode,plans,'CPU s',round(cpu()-before,3),'wall s',round(time.monotonic()-t,3),flush=True)
        for prefix in labels:
            clip=c.capture([folder/f'{prefix}{i:08d}.ts' for i in (1,2)],60,mode=='economy')
            decoded=frames(clip)
            assert len(decoded)==120
            if prefix=='D':
                pcm=run('-i',clip,'-map','0:a','-ac',1,'-ar',48000,'-f','s16le','-')
                assert len(pcm)>=192000 and not any(pcm), 'Training must stay silent'
            if mode in ('auto','direct'):assert decoded==original[60:]+original[:60],prefix
            print(prefix or 'A',len(decoded),'OK',flush=True)
