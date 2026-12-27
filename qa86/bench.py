"""Linux: 4x1080p60 direct rehearsal and timed replay decode. No physical output."""
import os, shutil, subprocess as sp, sys, time, tempfile, json
from pathlib import Path
from statistics import median

def ff(*args):
    return ['ffmpeg','-nostdin','-v','error','-xerror',*map(str,args)]

def hashes(path, live=False):
    cmd=ff(*(['-re'] if live else []),'-threads','2','-i',path,
           '-map','0:v:0','-fps_mode','passthrough','-f','framemd5','-')
    out, times=[], []
    with sp.Popen(cmd,stdout=sp.PIPE) as p:
        for line in p.stdout:
            if not line.startswith(b'#'):
                times.append(time.monotonic())
                out.append(line.split(b',')[-1])
        assert p.wait()==0
    return out,times

def usage(children):
    stats=[dict(line.split(':',1) for line in Path(f'/proc/{p.pid}/status').read_text().splitlines()) for p in children]
    return [sum(int(s[k].split()[0]) for s in stats) for k in ('VmRSS','Threads')]

with tempfile.TemporaryDirectory() as tmp:
    os.environ['REWIND_HOME']=tmp
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
    import console as c
    files=[Path(tmp)/name for name in ('A.mp4','B.mkv','C.mp4','D.mkv')]
    a,b,d,e=files
    sp.run(ff('-f','lavfi','-i','testsrc2=s=1920x1080:r=60:d=2','-c:v','libx264',
              '-threads','2','-preset','ultrafast','-g','30','-bf','0',a),check=True)
    sp.run(ff('-i',a,'-c','copy',b),check=True)
    shutil.copyfile(a,d)
    shutil.copyfile(b,e)
    ref=hashes(a)[0]
    assert len(ref)==120
    c.DEVICE,s2,s3,s4=['training:'+str(f) for f in files]
    for trial in range(int(sys.argv[1])):
        try:
            c.start(60,1,1,second=s2,third=s3,fourth=s4,config=dict(fullHD=True,profile='direct'))
            t=time.monotonic()
            children=c.proc.children
            key=c.buffer.current
            folder=c.buffer.root/key
            assert c.buffer.runs[key]['profiles']==['direct']*4
            while not all((folder/f'input{i}.jpg').exists() for i in range(4)):
                assert time.monotonic()-t<5
                time.sleep(.005)
            preview=round(1000*(time.monotonic()-t))
            samples=[]
            while c.buffer.length(key)<3:
                assert time.monotonic()-t<9
                samples.append(usage(children))
                time.sleep(.05)
            ready=round(1000*(time.monotonic()-t))
            clips=[c.capture([folder/f'{prefix}{i:08d}.ts' for i in range(3)],60,False)
                   for prefix in ('','B','C','D')]
            begin=time.monotonic()
            out,times=hashes(clips[0],True)
            end=time.monotonic()
            samples.append(usage(children))
            health=c.health.snapshot()
            assert not any(r['waiting'] or r['gaps'] or r['stale'] for r in health),health
            assert all(p.poll() is None for p in children)
            assert all(end-(folder/f'input{i}.jpg').stat().st_mtime+time.time()-time.monotonic()<1 for i in range(4))
        finally:
            start_stop=time.monotonic()
            c.stop()
            stop=round(1000*(time.monotonic()-start_stop))
        assert all(p.poll() is not None for p in children)
        assert out==ref+ref[:60]
        for clip in clips[1:]:
            assert hashes(clip)[0]==out
        print(json.dumps(dict(trial=trial,preview_ms=preview,ready_ms=ready,
              median_rss_mib=round(median(r for r,_ in samples)/1024,1),
              max_threads=max(n for _,n in samples),stop_ms=stop,
              decode_first_ms=round((times[0]-begin)*1000),
              decode_max_gap_ms=round(max(y-x for x,y in zip(times,times[1:]))*1000),
              frames=len(out),clips=len(clips),max_skew_ms=max(abs(r['ms']) for r in health))),flush=True)
