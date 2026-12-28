import Foundation
import SwiftUI
import AVFoundation
import CoreVideo

final class Desk: ObservableObject {
 var feed:LocalFeed?;var fullHD=false;var note="";var program=AVPlayer()
 var programRoute:ProgramRoute = .obs;var srtHost="127.0.0.1";var srtPort="9000"
}

private final class MockWarmWriter:WarmWriter {
 enum Mode {case blocked,failDuringWait,lateFinish}
 private let lock=NSLock()
 private var state:AVAssetWriter.Status = .writing
 private var cancelled=0
 private var reads=0
 private var completion:(()->Void)?
 let mode:Mode
 let waiting=DispatchSemaphore(value:0)
 let url:URL
 init(_ mode:Mode,url:URL){self.mode=mode;self.url=url}
 var status:AVAssetWriter.Status {lock.lock();defer{lock.unlock()};return state}
 var isReadyForMoreMediaData:Bool {
  lock.lock();defer{lock.unlock()};reads+=1
  if mode == .failDuringWait && reads==1 {state = .failed}
  if mode == .blocked || mode == .failDuringWait {waiting.signal();return false}
  return true
 }
 var cancelCount:Int {lock.lock();defer{lock.unlock()};return cancelled}
 func appendFrame(_ frame:Int)->Bool {true}
 func markAsFinished(){}
 func finishWriting(_ callback:@escaping ()->Void){lock.lock();completion=callback;lock.unlock()}
 func cancelWriting(){lock.lock();cancelled+=1;lock.unlock()}
 func completeLate(){
  lock.lock();let callback=completion;completion=nil;lock.unlock()
  FileManager.default.createFile(atPath:url.path,contents:Data([1,2,3]))
  callback?()
 }
}

@main struct WarmupTest {
 static func require(_ condition:@autoclosure ()->Bool,_ message:String) {if !condition(){fatalError(message)}}
 static func pump(_ duration:TimeInterval) {let until=Date().addingTimeInterval(duration);while Date()<until {RunLoop.current.run(until:Date().addingTimeInterval(0.002))}}
 static func wait(_ predicate:()->Bool,_ timeout:TimeInterval=1)->Bool {let end=Date().addingTimeInterval(timeout);while Date()<end {if predicate(){return true};RunLoop.current.run(until:Date().addingTimeInterval(0.002))};return predicate()}
 static func movie()->URL {
  let url=FileManager.default.temporaryDirectory.appendingPathComponent("rewind-test-\(UUID().uuidString).mp4")
  let writer=try! AVAssetWriter(outputURL:url,fileType:.mp4)
  let input=AVAssetWriterInput(mediaType:.video,outputSettings:[AVVideoCodecKey:AVVideoCodecType.h264,AVVideoWidthKey:32,AVVideoHeightKey:32])
  let adaptor=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:input,sourcePixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,kCVPixelBufferWidthKey as String:32,kCVPixelBufferHeightKey as String:32])
  writer.add(input);require(writer.startWriting(),"test clip writer failed");writer.startSession(atSourceTime:.zero)
  let pool=adaptor.pixelBufferPool!
  for n in 0..<30 {
   while !input.isReadyForMoreMediaData {Thread.sleep(forTimeInterval:0.001)}
   var buffer:CVPixelBuffer?;CVPixelBufferPoolCreatePixelBuffer(nil,pool,&buffer)
   let p=buffer!;CVPixelBufferLockBaseAddress(p,[]);memset(CVPixelBufferGetBaseAddress(p),0,CVPixelBufferGetBytesPerRow(p)*32);CVPixelBufferUnlockBaseAddress(p,[])
   require(adaptor.append(p,withPresentationTime:CMTime(value:Int64(n),timescale:30)),"test frame append failed")
  }
  input.markAsFinished();let done=DispatchSemaphore(value:0);writer.finishWriting{done.signal()}
  require(done.wait(timeout: .now() + 3) == .success && writer.status == .completed,"test clip finalize failed");return url
 }
 static func feed(_ player:AVPlayer)throws->LocalFeed {let f=LocalFeed();f.process.standardError=FileHandle.nullDevice;try f.start(player,executable:URL(fileURLWithPath:"/opt/homebrew/bin/ffmpeg"));return f}
 static func drained(_ f:LocalFeed){require(f.waitForWarmupForTesting(timeout:2),"warm-up/cleanup background work did not drain")}
 static func warmFeed(_ muted:Bool=false)throws->(AVPlayer,LocalFeed) {
  let player=AVPlayer();player.isMuted=muted;let f=try feed(player)
  require(wait({player.currentItem != nil},1.0),"warm item did not attach")
  return(player,f)
 }
 static func main() throws {
  let prefix="rewind-warm-"
  let before=Set((try FileManager.default.contentsOfDirectory(atPath:NSTemporaryDirectory())).filter{$0.hasPrefix(prefix)})
  let clip=movie();defer{try? FileManager.default.removeItem(at:clip)}

  // Case 1: every main-run-loop sample while the warm item is attached is silent to the feed.
  do {
   let player=AVPlayer();player.isMuted=false;let f=try feed(player)
   var status=AVPlayerItem.Status.unknown,writtenDuring=0
   let t=ProcessInfo.processInfo.systemUptime
   require(wait({player.currentItem != nil},1.0),"case 1 warm item did not attach")
   let warm=player.currentItem!
   let observation=warm.observe(\.status,options:[.initial,.new]){item,_ in status=item.status}
   func sampleWarmState(){
    if player.currentItem === warm {
     require(f.attached == nil && f.tap == nil,"case 1 warm-up leaked into program output")
     require(player.rate == 0 && player.isMuted,"case 1 warm-up was not paused/muted")
     writtenDuring=max(writtenDuring,f.written)
    }
   }
   let ready=wait({sampleWarmState();return status == .readyToPlay},1.0)
   let removed=wait({sampleWarmState();return player.currentItem == nil},0.5)
   require(ready && removed && !player.isMuted,"case 1 warm-up readiness/isolation/cleanup failed")
   require(writtenDuring>0,"case 1 output did not progress during warm-up")
   require(wait({!f.starting && f.written>0},1.5),"case 1 feed startup/written froze during warm-up")
   print("CASE 1 status=\(status.rawValue) ready=true continuous_isolation=true written_during=\(writtenDuring) feed_starting=\(f.starting) written=\(f.written) elapsed_ms=\(Int((ProcessInfo.processInfo.systemUptime-t)*1000)) muted_restored=true")
   withExtendedLifetime(observation){}
   f.stop();drained(f)
  }

  // Case 2A: cue wins while the MP4 is still being generated and no item is installed.
  do {
   let player=AVPlayer();player.isMuted=true;let f=try feed(player)
   require(player.currentItem == nil,"case 2A warm item attached before immediate cue")
   let real=AVPlayerItem(url:clip);var ready=false;let t=ProcessInfo.processInfo.systemUptime
   f.cue(player,item:real,ready:{ready=true})
   let ms=Int((ProcessInfo.processInfo.systemUptime-t)*1000)
   require(ms<20 && player.currentItem === real && f.attached === real && f.tap != nil,"case 2A immediate pending cancellation failed")
   require(wait({ready},1.5),"case 2A onPrimed did not call ready")
   drained(f);pump(0.6)
   require(player.currentItem === real && f.attached === real,"case 2A late generation replaced real item")
   print("CASE 2A replace_ms=\(ms) current=real attached=real tap=present ready=true late_result_safe=true")
   f.stop();drained(f)
  }

  // Case 2B: cue wins while a synthetic AVPlayerItem is already installed.
  do {
   let (player,f)=try warmFeed(true)
   let real=AVPlayerItem(url:clip);var ready=false;let t=ProcessInfo.processInfo.systemUptime
   f.cue(player,item:real,ready:{ready=true})
   let ms=Int((ProcessInfo.processInfo.systemUptime-t)*1000)
   require(ms<20 && player.currentItem === real && f.attached === real && f.tap != nil && player.isMuted,"case 2B immediate item cancellation/mute restore failed")
   require(wait({ready},1.5),"case 2B onPrimed did not call ready")
   pump(0.6)
   require(player.currentItem === real && f.attached === real,"case 2B timeout/KVO replaced real item")
   print("CASE 2B replace_ms=\(ms) current=real attached=real tap=present ready=true late_timeout_safe=true")
   f.stop();drained(f)
  }

  // Case 3: clear and stop each cancel both pending generation and installed warm items.
  do {
   let pendingPlayer=AVPlayer();pendingPlayer.isMuted=false;let pendingClear=try feed(pendingPlayer)
   pendingClear.clearProgram();drained(pendingClear)
   require(pendingPlayer.currentItem == nil && !pendingPlayer.isMuted,"case 3 clear-pending failed")
   pendingClear.stop();drained(pendingClear)

   let (itemClearPlayer,itemClear)=try warmFeed(false)
   itemClear.clearProgram();drained(itemClear)
   require(itemClearPlayer.currentItem == nil && !itemClearPlayer.isMuted,"case 3 clear-item failed")

   let pendingStopPlayer=AVPlayer();pendingStopPlayer.isMuted=false;let pendingStop=try feed(pendingStopPlayer)
   pendingStop.stop();drained(pendingStop)
   require(pendingStopPlayer.currentItem == nil && !pendingStopPlayer.isMuted,"case 3 stop-pending failed")

   let (itemStopPlayer,itemStop)=try warmFeed(false)
   itemStop.stop();drained(itemStop)
   require(itemStopPlayer.currentItem == nil && !itemStopPlayer.isMuted,"case 3 stop-item failed")
   itemClear.stop()
   print("CASE 3 clear_pending=true clear_item=true stop_pending=true stop_item=true mute_restored=true files_drained=true")
  }

  // Case 4: never replace an item that existed before start.
  do {
   let player=AVPlayer();let existing=AVPlayerItem(url:clip);player.replaceCurrentItem(with:existing)
   let f=try feed(player);pump(0.05)
   require(player.currentItem === existing,"case 4 replaced existing item")
   print("CASE 4 preserved_existing=true")
   f.stop();drained(f)
  }

  // Case 5: a direct replacement (no cue) is discovered and bound by tick.
  do {
   let (player,f)=try warmFeed(false);let real=AVPlayerItem(url:clip)
   player.replaceCurrentItem(with:real)
   require(wait({f.attached === real && f.tap != nil},0.5),"case 5 tick did not bind direct replacement")
   require(!player.isMuted && wait({!f.starting && f.written>0},1.5),"case 5 mute restoration/startup failed")
   print("CASE 5 current=real attached=real tap=present muted_restored=true feed_starting=\(f.starting) written=\(f.written)")
   f.stop();drained(f)
  }

  // Case 6: early rejection, cancellation/deadline/failure while blocked, and late finish cleanup.
  do {
   for (label,token,deadline) in [("cancelled",{let t=WarmupToken();t.cancel();return t}(),ProcessInfo.processInfo.systemUptime+1),("expired",WarmupToken(),ProcessInfo.processInfo.systemUptime-1)] {
    let url=FileManager.default.temporaryDirectory.appendingPathComponent("rewind-warm-test-\(UUID().uuidString).mp4")
    let t=ProcessInfo.processInfo.systemUptime
    let result=LocalFeed.makeWarmMovie(at:url,token:token,deadline:deadline)
    let ms=Int((ProcessInfo.processInfo.systemUptime-t)*1000)
    require(!result && ms<50 && !FileManager.default.fileExists(atPath:url.path),"case 6 \(label) token/deadline was not rejected promptly")
    print("CASE 6 early_\(label)=false elapsed_ms=\(ms) file_absent=true")
   }

   func blockedCase(_ label:String,mode:MockWarmWriter.Mode,deadlineOffset:TimeInterval,cancel:Bool,expectedMinMS:Int=0){
    let url=FileManager.default.temporaryDirectory.appendingPathComponent("rewind-warm-test-\(UUID().uuidString).mp4")
    FileManager.default.createFile(atPath:url.path,contents:Data([0]))
    let token=WarmupToken(),writer=MockWarmWriter(mode,url:url),done=DispatchSemaphore(value:0)
    let deadline=ProcessInfo.processInfo.systemUptime+deadlineOffset
    var result=true
    let start=ProcessInfo.processInfo.systemUptime
    DispatchQueue.global(qos:.userInitiated).async {result=LocalFeed.writeWarmMovie(at:url,token:token,deadline:deadline,writer:writer);done.signal()}
    if mode != .lateFinish {
     require(writer.waiting.wait(timeout:.now()+1) == .success,"case 6 \(label) did not enter readiness wait")
     if cancel {token.cancel()}
    }
    require(done.wait(timeout:.now()+0.5) == .success,"case 6 \(label) writer did not return promptly")
    let ms=Int((ProcessInfo.processInfo.systemUptime-start)*1000)
    require(!result && writer.cancelCount>0 && ms>=expectedMinMS && !FileManager.default.fileExists(atPath:url.path),"case 6 \(label) cancellation/deadline failed")
    if mode == .lateFinish {
     writer.completeLate()
     require(token.finishGroup.wait(timeout:.now()+0.5) == .success && !FileManager.default.fileExists(atPath:url.path),"case 6 late finish left a file")
    }
    print("CASE 6 \(label)=false elapsed_ms=\(ms) cancel_called=true file_absent=true")
   }
   blockedCase("cancel_during_ready_wait",mode:.blocked,deadlineOffset:1,cancel:true)
   blockedCase("deadline_during_ready_wait",mode:.blocked,deadlineOffset:0.03,cancel:false,expectedMinMS:20)
   blockedCase("failed_during_ready_wait",mode:.failDuringWait,deadlineOffset:1,cancel:false)
   blockedCase("late_finish_after_timeout",mode:.lateFinish,deadlineOffset:0.03,cancel:false,expectedMinMS:20)
  }

  let after=Set((try FileManager.default.contentsOfDirectory(atPath:NSTemporaryDirectory())).filter{$0.hasPrefix(prefix)})
  require(after==before,"warm-up temporary file leaked: \\(after.subtracting(before))")
  print("TEMP leftovers=0")
 }
}
