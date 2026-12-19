"""Local UDP loopback. IDs encoded in synthetic input only. No camera or OBS needed."""
import os,bisect,json,socket,statistics,subprocess as sp,tempfile,time
from pathlib import Path
# RW_LIGHT=1 exercises the direct native 720p30 opening cue.
light=os.getenv("RW_LIGHT")=="1"
fps=30 if light else 60
total=4*fps
rt=Path("REWIND.app/Contents/Resources/runtime").resolve()
with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
    sock.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,4194304)
    sock.bind(('127.0.0.1',19736))
    sock.settimeout(.1)
    root=Path(tmp)
    src=root/'ids.mp4'
    ts=root/'loop.ts'
    raw=b''.join(bytes(255 if i>>n&1 else 0 for n in range(16))*9 for i in range(1,total+1))
    sp.run([rt/'ffmpeg','-v','error','-f','rawvideo','-pix_fmt','gray','-s','16x9','-framerate',str(fps),'-i','-','-vf',('scale=1280:720:flags=neighbor' if light else 'scale=1920:1080:flags=neighbor'),'-pix_fmt','yuv420p','-c:v','libx264','-preset','ultrafast',src],input=raw,check=True)
    feed_source=Path('Output.swift').read_text().split('extension Desk {')[0]
    inject=os.getenv("RW_DELAY_TEST")=="1"
    if inject:
        # Stall only the test copy, three times after startup, before reading timer data.
        marker="let ticks=max(1,Int(source.data))"
        assert feed_source.count(marker)==1
        assert feed_source.count("var slot=0")==1
        feed_source=feed_source.replace("var slot=0","var slot=0, nextDelay=100")
        feed_source=feed_source.replace(marker, """
   if slot>=nextDelay && nextDelay<=220 {
    nextDelay+=60
    Thread.sleep(forTimeInterval:0.039)
    FileHandle.standardError.write(Data("injected stall 39 ms\\n".utf8))
   }
   """+marker)
    (root/'Feed.swift').write_text(feed_source)
    (root/'main.swift').write_text("""
import AVFoundation
let light=ProcessInfo.processInfo.environment["RW_LIGHT"]=="1"
let player=light || ProcessInfo.processInfo.environment["RW_REPLACE_TEST"]=="live" ? AVPlayer():AVPlayer(url:URL(fileURLWithPath:CommandLine.arguments[1]))
let feed=LocalFeed(fullHD:!light)
try feed.start(player,executable:URL(fileURLWithPath:CommandLine.arguments[2]))
RunLoop.main.run(until:Date().addingTimeInterval(1))
precondition(!feed.starting && feed.nativeActive)
if ProcessInfo.processInfo.environment["RW_REPLACE_TEST"]=="1" {
 player.replaceCurrentItem(with:AVPlayerItem(url:URL(fileURLWithPath:CommandLine.arguments[1])))
 RunLoop.main.run(until:Date().addingTimeInterval(0.55))
 precondition(feed.deliveryStats.pending>=12)
}
let baseline=feed.skipped, initialFull=feed.queueFull, initialLate=feed.lateIntervals
// Block only the test writer. The pacing timer and receiver keep running.
let stall=Int(ProcessInfo.processInfo.environment["RW_QUEUE_STALL_MS"] ?? "0") ?? -1
precondition([0,115,250].contains(stall))
var injected=false
if light || ProcessInfo.processInfo.environment["RW_REPLACE_TEST"]=="live" {
 if light {precondition(feed.needsCue)}
 print(-1,CACurrentMediaTime())
 feed.cue(player,item:AVPlayerItem(url:URL(fileURLWithPath:CommandLine.arguments[1]))){player.play()}
} else {player.play()}
let deadline=Date().addingTimeInterval(7)
while player.currentTime().seconds<3.99 && Date()<deadline {
 RunLoop.main.run(until:Date().addingTimeInterval(0.01))
 let t=player.currentTime().seconds
 if stall>0 && !injected && t>=1.5 {
  injected=true
  feed.worker.async {Thread.sleep(forTimeInterval:Double(stall)/1000)}
 }
 if t>0 && t<3.99 {print(t,CACurrentMediaTime())}
}
precondition(player.currentTime().seconds>3.98)
FileHandle.standardError.write(Data("sender timing/queue events during playback: \\(feed.skipped-baseline), late: \\(feed.lateIntervals-initialLate), queue full: \\(feed.queueFull-initialFull), startup: \\(feed.startupSkipped), expired total: \\(feed.expiredSlots), replaced: \\(feed.replaced)\\n".utf8))
RunLoop.main.run(until:Date().addingTimeInterval(0.25))
if stall>0 {
 FileHandle.standardError.write(Data("writer stall \\(stall) ms, peak backlog \\(feed.peak), final backlog \\(feed.backlog)\\n".utf8))
 precondition(injected && feed.queueFull>initialFull && feed.peak==4 && feed.backlog==0)
}
if light {
 player.pause()
 RunLoop.main.run(until:Date().addingTimeInterval(0.2))
 player.replaceCurrentItem(with:nil)
 RunLoop.main.run(until:Date().addingTimeInterval(0.6))
}
let before=feed.deliveryStats
feed.stop()
let drained=DispatchSemaphore(value:0)
feed.worker.async {drained.signal()}
RunLoop.main.run(until:Date().addingTimeInterval(1.1))
precondition(drained.wait(timeout:.now()+1) == .success)
let after=feed.deliveryStats
FileHandle.standardError.write(Data("delivery before stop \\(before.pending), peak \\(after.peak), after stop \\(after.pending), failures \\(after.failed)\\n".utf8))
let buffered = !light && (Int(ProcessInfo.processInfo.environment["RW_PLAYOUT_FRAMES"] ?? "0") ?? 0)>0
precondition(buffered ? (1...20).contains(after.peak) : after.peak==0)
precondition(after.pending==0 && after.failed==0 && !feed.process.isRunning)
""")
    sp.run(['swiftc','-suppress-warnings',root/'Feed.swift',root/'main.swift','-o',root/'run'],check=True)
    offsets=[];arrival=[]
    with (root/'clock').open('w') as out,ts.open('wb') as dst,(root/'sender.log').open('w') as err,sp.Popen([root/'run',src,rt/'ffmpeg'],stdout=out,stderr=err) as p:
        deadline=time.monotonic()+15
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
        status=p.wait()
    log=(root/'sender.log').read_text()
    print(log,end='')
    assert status==0
    if inject:assert log.count('injected stall 39 ms')==3
    samples=[tuple(map(float,l.split())) for l in (root/'clock').read_text().splitlines()]
    request=samples.pop(0)[1] if samples[0][0]==-1 else None
    frames=json.loads(sp.check_output([rt/'ffprobe','-v','error','-select_streams','v','-show_frames','-show_entries','frame=pkt_pos','-of','json',ts]))['frames']
    raw=sp.check_output([rt/'ffmpeg','-v','error','-xerror','-i',ts,'-vf','scale=16:1:flags=neighbor','-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-'])
    assert len(raw)==16*len(frames)
    ids=[];delays=[];positions=[];first=[]
    for j,f in enumerate(frames):
        i=sum((x>127)<<n for n,x in enumerate(raw[j*16:j*16+16]))
        if i==0:continue
        assert 1<=i<=240
        if i not in ids:
            t=(i-1)/fps
            media,host=min(samples,key=lambda pair:abs(pair[0]-t))
            first.append(arrival[bisect.bisect_right(offsets,int(f["pkt_pos"]))-1])
            delays.append(1000*(arrival[bisect.bisect_right(offsets,int(f['pkt_pos']))-1]-host+media-t))
        ids.append(i);positions.append(j)
    if len(set(ids))<2:raise AssertionError("No motion")
    if request is not None and ids[0]==1 and 2 in ids:print("command to ID 2 ms",round((first[1]-request)*1000,1))
    leading=next(k for k,v in enumerate(ids) if v!=ids[0])-1
    end=len(ids)
    while end>1 and ids[end-2]==ids[-1]:end-=1
    if light:
        tail=len(frames)-positions[-1]-1
        print("final hold",len(ids)-end,"black tail",tail)
        assert len(ids)-end>=3 and tail>=3
    black=positions[-1]-positions[0]+1-len(ids)
    print('internal black frames',black)
    print('unique',len(set(ids)),'missing',total-len(set(ids)),'repeated excluding initial and final holds',end-leading-len(set(ids)),
          'estimated ms media clock to first UDP packet p50/p95',round(statistics.median(delays),1),round(sorted(delays)[int(.95*len(delays))],1))
    print('peak ms to first packet',round(max(delays),1),'peak packet gap ms',round(1000*max(b-a for a,b in zip(arrival,arrival[1:])),1))
    print('max gap between first packets of consecutive IDs excluding edges ms',round(1000*max(b-a for a,b in zip(first[1:-2],first[2:-1])),1),
          'estimated ID 2 latency ms',round(delays[1],1))
    print('missing IDs',sorted(set(range(1,total+1))-set(ids))[:20])
    if os.getenv('RW_QUEUE_STALL_MS','0')!='0':
        # Verify recovery independently of the full-sequence assertion below.
        tail=ids[leading:end][-60:]
        print('final 60 IDs in order',tail==list(range(total-59,total+1)))
        assert tail==list(range(total-59,total+1))
    if black or ids[leading:end]!=list(range(1,total+1)):
        raise AssertionError("Expected every ID once in order, excluding edge holds")
