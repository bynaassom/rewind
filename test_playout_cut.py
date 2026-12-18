"""Measure paused A -> B -> black at the UDP receiver with a full playout queue."""
import statistics,bisect,json,os,socket,subprocess as sp,tempfile,time
from pathlib import Path
rt=Path("REWIND.app/Contents/Resources/runtime").resolve()
with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
    sock.bind(('127.0.0.1',19736))
    sock.settimeout(.1)
    root=Path(tmp)
    for color in ('white','gray'):
        sp.run([rt/'ffmpeg','-v','error','-f','lavfi','-i',f'color={color}:s=1920x1080:r=60','-frames:v','60','-c:v','libx264','-preset','ultrafast',root/(color+'.mp4')],check=True)
    source=Path('Output.swift').read_text().split('extension Desk {')[0]
    marker="let extra=cut ? depth:0"
    assert source.count(marker)==1
    source=source.replace(marker,marker+"""
      let begin=CACurrentMediaTime()
      defer {if cut {print("prime",1000*(CACurrentMediaTime()-begin))}}
    """)
    (root/'Feed.swift').write_text(source)
    (root/'main.swift').write_text("""
import AVFoundation
let player=AVPlayer(url:URL(fileURLWithPath:"white.mp4"))
let feed=LocalFeed(fullHD:true)
try feed.start(player,executable:URL(fileURLWithPath:CommandLine.arguments[1]))
func wait(_ t:Double){RunLoop.main.run(until:Date().addingTimeInterval(t))}
wait(1)
precondition(!feed.starting && feed.nativeActive && feed.deliveryStats.pending>=12)
let live=ProcessInfo.processInfo.environment["RW_LIVE_CUT"]=="1"
if live {player.play();wait(0.2)}
for name in ["gray","white","gray",""] {
 let item=name.isEmpty ? nil:AVPlayerItem(url:URL(fileURLWithPath:name+".mp4"))
 let start=CACurrentMediaTime()
 print(start,feed.deliveryStats.pending)
 if live,let item {feed.cue(player,item:item){print("ready",1000*(CACurrentMediaTime()-start));player.play()}}
 else {player.replaceCurrentItem(with:item)}
 wait(0.7)
}
feed.stop()
wait(1.1)
precondition(feed.deliveryStats.pending==0 && feed.deliveryStats.failed==0 && !feed.process.isRunning)
""")
    sp.run(['swiftc','-suppress-warnings','Feed.swift','main.swift','-o','run'],cwd=root,check=True)
    ts=root/'loop.ts'
    offsets=[];arrival=[]
    with ts.open('wb') as dst,sp.Popen(['./run',rt/'ffmpeg'],cwd=root,env=dict(os.environ,RW_PLAYOUT_FRAMES='16'),stdout=sp.PIPE) as p:
        deadline=time.monotonic()+10
        while True:
            if time.monotonic()>deadline:
                p.kill()
                raise TimeoutError
            try:data=sock.recv(65536)
            except socket.timeout:
                if p.poll() is not None:break
                continue
            arrival.append(time.monotonic())
            offsets.append(dst.tell());dst.write(data)
        assert p.wait()==0
        lines=p.stdout.read().decode().splitlines()
        for tag in ("prime","ready"):
            times=[round(float(l.split()[1]),2) for l in lines if l.startswith(tag)]
            if times:print(tag,"ms",times,"median",round(statistics.median(times),2))
            assert len(times)==(4 if tag=="prime" else 3 if os.getenv("RW_LIVE_CUT")=="1" else 0)
        cuts=[tuple(map(float,l.split())) for l in lines if not l.startswith(("prime","ready"))]
    frames=json.loads(sp.check_output([rt/'ffprobe','-v','error','-show_frames','-show_entries','frame=pkt_pos,key_frame','-of','json',ts]))['frames']
    raw=sp.check_output([rt/'ffmpeg','-v','error','-xerror','-i',ts,'-vf','scale=1:1','-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-'])
    assert len(raw)==len(frames)
    states=[];starts=[]
    for v,f in zip(raw,frames):
        state='W' if v>200 else 'G' if v>60 else 'B'
        if not states or states[-1]!=state:
            if "W" in states:assert f["key_frame"]==1
            states.append(state)
            starts.append(arrival[bisect.bisect_right(offsets,int(f['pkt_pos']))-1])
    delays=[round((a-c)*1000,1) for a,(c,_) in zip([t for s,t in zip(states,starts) if s!='B'][1:]+starts[-1:],cuts)]
    print('states',states,'pending',[n for _,n in cuts],'switch ms',delays,'max packet gap ms',round(max(b-a for a,b in zip(arrival,arrival[1:]))*1000,1))
    assert max(b-a for a,b in zip(arrival,arrival[1:]))<0.15
    assert ''.join(states).lstrip('B')=='WGWGB' and len(delays)==4 and min(delays)>=0 and max(delays)<150
    assert all(n>=12 for _,n in cuts)
