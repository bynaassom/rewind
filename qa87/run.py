"""macOS only. Read a pinned tree and use disposable files for the full run."""
import bisect, json, os, shutil, socket, subprocess as sp, sys, tempfile, time
from pathlib import Path

BASE = 'fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
qa = Path(__file__).resolve().parent
rt = Path(sys.argv[1]).resolve(strict=True)
assert sys.platform == 'darwin' and __debug__
os.environ.update(PATH=str(rt)+':'+os.environ['PATH'], RW_PLAYOUT_FRAMES='0', RW_RAW_OUTPUT='0')

def ff(*args):
    return sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror',*args],timeout=15)

def decode(path):
    raw = ff('-threads','2','-i',path,'-vf','crop=1920:8:0:536,scale=16:1:flags=neighbor',
             '-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-')
    assert len(raw)%16==0 and all(x<60 or x>195 for x in raw)
    return [sum((x>127)<<i for i,x in enumerate(raw[j:j+16])) for j in range(0,len(raw),16)]

def receive(src,speed):
    ts,meta = root/'recv.ts',root/'report.json'
    offsets,times = [],[]
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock, ts.open('wb') as f:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,4194304)
        sock.bind(('127.0.0.1',19736))
        sock.settimeout(.15)
        with sp.Popen([root/'trial',src.name,rt/'ffmpeg',str(speed),meta]) as p:
            try:
                deadline=time.monotonic()+16
                while time.monotonic()<deadline:
                    try:
                        data=sock.recv(65536)
                    except socket.timeout:
                        if p.poll() is not None: break
                        continue
                    times.append(time.monotonic())
                    offsets.append(f.tell())
                    f.write(data)
                assert p.poll()==0
            finally:
                if p.poll() is None: p.kill()
    return ts,json.loads(meta.read_text()),offsets,times

def analyze(ts,meta,offsets,times,speed):
    probe=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_frames','-show_entries','stream=width,height,r_frame_rate:frame=pkt_pos','-of','json',ts],timeout=15))
    assert probe['streams']==[dict(width=1920,height=1080,r_frame_rate='60/1')],probe['streams']
    ids=decode(ts)
    assert len(ids)==len(probe['frames'])
    arrival=[]
    for frame in probe['frames']:
        k=bisect.bisect_right(offsets,int(frame['pkt_pos']))-1
        assert k>=0
        arrival.append(times[k])
    delays=[]
    seen=set()
    for n,stamp in zip(ids,arrival):
        if n and n not in seen:
            seen.add(n)
            target=(n-1)/(60*speed)
            media,host=min(meta['clock'],key=lambda pair:abs(pair[0]-target))
            delays.append(round(1000*(stamp-host+media-target),2))
    return dict(sender=meta['sender'],ids=ids,arrival_ms=[round((t-meta['request'])*1000,2) for t in arrival],
                first_packet_delays_ms=delays)

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    paths=['Extras.swift','Effects.swift','Motion.swift','Inputs.swift','Output.swift']
    tree=sp.check_output(['git','archive',BASE,'engine','Rewind.swift',*paths])
    sp.run(['tar','-xf','-','-C',root],input=tree,check=True)
    (root/'runtime').symlink_to(rt)
    core=(root/'Rewind.swift').read_text().split('@main struct Rewind')[0]
    assert core.count('let home =')==1
    (root/'Core.swift').write_text('\n'.join('let home = URL(fileURLWithPath:ProcessInfo.processInfo.environment["REWIND_HOME"]!)'
        if line.startswith('let home =') else line for line in core.splitlines()))
    sp.run(['swiftc','-suppress-warnings','Core.swift',*paths,qa/'Trial.swift','-o','trial'],cwd=root,check=True,timeout=75)
    os.environ['REWIND_HOME']=tmp
    sys.path.insert(0,str(root/'engine'))
    import console as c
    assert c.DATA.resolve()==root.resolve()/'sessao'
    a,b,d,e=files=[root/name for name in ('A.mp4','B.mkv','C.mp4','D.mkv')]
    bars='testsrc2=s=1920x1080:r=60:d=3,drawbox=y=500:h=80:c=black:t=fill'
    bars+=''.join(f",drawbox=x={120*i}:y=500:w=120:h=80:c=white:t=fill:enable='bitand(n+1,{1<<i})'" for i in range(8))
    ff('-f','lavfi','-i',bars,'-c:v','libx264','-threads','2','-preset','ultrafast','-g','30','-bf','0',a)
    ff('-i',a,'-c','copy',b)
    shutil.copyfile(a,d)
    shutil.copyfile(b,e)
    c.DEVICE,s2,s3,s4=['training:'+str(f) for f in files]
    for trial,option in enumerate(sys.argv[2:]):
        speed=float(option)
        assert speed in (1,.5)
        try:
            c.start(60,1,1,second=s2,third=s3,fourth=s4,config=dict(fullHD=True,profile='direct'))
            key=c.buffer.current
            children=list(c.proc.children)
            assert len(children)==4 and c.buffer.runs[key]['profiles']==['direct']*4
            folder=c.buffer.root/key
            deadline=time.monotonic()+8
            while c.buffer.length(key)<3:
                assert time.monotonic()<deadline
                time.sleep(.05)
            clips=[c.capture([folder/f'{prefix}{i:08d}.ts' for i in range(3)],60) for prefix in ('','B','C','D')]
            start=c.buffer.length(key)
            loaded=receive(clips[0],speed)
            end=c.buffer.length(key)
            health=c.health.snapshot()
            assert end-start>=3/speed and all(p.poll() is None for p in children)
            assert len(health)==4 and not any(r['waiting'] or r['gaps'] or r['stale'] for r in health)
        finally:
            c.stop()
        assert all(p.poll() is not None for p in children)
        assert all(decode(path)==list(range(1,181)) for path in clips)
        report=dict(base=BASE,trial=trial,speed=speed,recorded_seconds=[start,end],health=health,
                    capture_ids_checked=4*180,recording=analyze(*loaded,speed))
        report['idle']=analyze(*receive(clips[0],speed),speed)
        print(json.dumps(report,separators=(',',':')),flush=True)
