"""Mac only. Instrument a temporary copy at the VideoToolbox callback boundary."""
import os, subprocess as sp, tempfile
from pathlib import Path
rt=Path("REWIND.app/Contents/Resources/runtime").resolve()
source=Path("Output.swift").read_text().split("extension Desk {")[0]
def patch(marker,replacement):
    global source
    assert source.count(marker)==1,marker
    source=source.replace(marker,replacement)
patch('private final class ProgramEncoder {','''
final class Probe {
 static let shared=Probe()
 let mode=CommandLine.arguments[1]
 let lock=NSLock()
 var active=0,peak=0,issued=0,started=0.0
 func begin(_ key:Bool)->Int {
  lock.lock();defer{lock.unlock()}
  if key {started=CACurrentMediaTime()}
  guard started>0 else{return 0}
  issued+=1;active+=1;peak=max(active,peak)
  return issued
 }
 func end(_ id:Int){
  if id==0{return}
  lock.lock();active-=1;lock.unlock()
 }
 func read()->(Int,Int,Int,Double){
  lock.lock();defer{lock.unlock()}
  return (active,peak,issued,started)
 }
}
private final class ProgramEncoder {''')
patch('  let status=VTCompressionSessionEncodeFrame','''  let probe=Probe.shared,id=probe.begin(key)
  let status=VTCompressionSessionEncodeFrame''')
patch('    if status==0 {result.sample=sample}\n    result.done.signal()', '''    if status==0 && !(id==1 && probe.mode=="error") {result.sample=sample}
    let delay:Double = id==1 && probe.mode=="timeout" ? 1.2 :
      (id>0 && id<=3 && ["stop","black"].contains(probe.mode) ? 0.12:0)
    if delay>0 {
     DispatchQueue.global().asyncAfter(deadline:.now()+delay){
      probe.end(id);result.done.signal()
     }
    } else {probe.end(id);result.done.signal()}''')
patch('  guard status==0 else{throw failure}', '''  if id==2 && probe.mode=="reject" {throw failure}
  guard status==0 else{throw failure}''')
patch('         try writer.write(contentsOf:packet)',"""         try writer.write(contentsOf:packet)
         if Probe.shared.mode=="black" {Probe.shared.stream.append(packet)}""")
patch(" static let shared=Probe()", " static let shared=Probe()\n var stream=Data()")
main="""
import AVFoundation
let probe=Probe.shared,mode=probe.mode
let player=mode=="black" ? AVPlayer(url:URL(fileURLWithPath:"test.mp4")):AVPlayer()
let feed=LocalFeed(fullHD:true)
var errors=0,ready=0,elapsed=0.0
feed.onFailure={msg in
 precondition(msg.contains("Falha ao enviar"))
 errors+=1;elapsed=CACurrentMediaTime()-probe.read().3
}
func wait(_ t:Double){RunLoop.main.run(until:Date().addingTimeInterval(t))}
try feed.start(player,executable:URL(fileURLWithPath:CommandLine.arguments[2]))
wait(1)
precondition(!feed.starting && feed.nativeActive && feed.playoutDepth==16)
feed.cue(player,item:AVPlayerItem(url:URL(fileURLWithPath:"test.mp4"))){ready+=1}
let deadline=Date().addingTimeInterval(2)
while Date()<deadline && !feed.stopped {
 if mode=="black" && probe.read().0==3 {
  player.pause();player.replaceCurrentItem(with:nil)
  wait(0.65)
  precondition(ready==0 && feed.process.isRunning && feed.deliveryStats.pending>=12)
  feed.stop()
  break
 }
 if mode=="stop" && probe.read().0==3 {
  let t=CACurrentMediaTime()
  feed.stop();feed.stop()
  elapsed=CACurrentMediaTime()-t
  break
 }
 if mode=="normal" && ready==1 {feed.stop();break}
 wait(0.002)
}
precondition(feed.stopped)
let drained=DispatchSemaphore(value:0)
feed.worker.async {drained.signal()}
wait(1.15)
let (active,peak,issued,start)=probe.read()
let stats=feed.deliveryStats
print(mode,"peak",peak,"issued",issued,"active",active,"errors",errors,"ready",ready,"elapsed ms",Int(elapsed*1000),"pending",stats.pending,"failed",stats.failed)
precondition(start>0 && active==0 && peak<=3 && stats.pending==0 && !feed.process.isRunning)
precondition(drained.wait(timeout:.now()+0.2) == .success)
if mode=="stop" {precondition(issued==3)}
if mode=="timeout" {precondition(issued==3)}
if mode=="black" {
 precondition(ready==0 && issued>20)
 try probe.stream.write(to:URL(fileURLWithPath:"out.h264"))
}
if ["normal","stop","black"].contains(mode) {
 precondition(errors==0 && peak==3 && stats.failed==0 && elapsed<0.1)
} else {precondition(errors==1 && (mode != "timeout" || elapsed>=1 && elapsed<1.2))}
"""
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    (root/'Feed.swift').write_text(source)
    (root/'main.swift').write_text(main)
    sp.run([rt/'ffmpeg','-v','error','-f','lavfi','-i','color=white:s=1920x1080:r=60','-frames:v','12','-c:v','libx264','-preset','ultrafast','test.mp4'],cwd=d,check=True)
    sp.run(['swiftc','-suppress-warnings','Feed.swift','main.swift','-o','run'],cwd=d,check=True)
    for mode in ["black","stop","normal","reject","error","timeout"]:
        sp.run(['./run',mode,rt/'ffmpeg'],cwd=d,check=True,env=dict(os.environ,RW_PLAYOUT_FRAMES='16'),timeout=7)

        if mode=="black":
            raw=sp.check_output([rt/'ffmpeg','-v','error','-xerror','-i','out.h264','-vf','scale=1:1','-pix_fmt','gray','-f','rawvideo','-'],cwd=d)
            assert max(raw)>200 and max(raw[-12:])<25 and len(raw)>24
            print("white to black OK",flush=True)
