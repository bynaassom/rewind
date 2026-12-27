import AVFoundation

@main struct Trial {
 static func main() throws {
  let args = CommandLine.arguments
  let clip = Clip(id:1,name:"QA",fps:60,frames:180,url:args[1],fight:"1",round:"1")
  let player = AVPlayer()
  player.isMuted = true
  let feed = LocalFeed(fullHD:true)
  var failed = false
  feed.onFailure = { _ in failed = true }
  func wait(_ seconds:Double) { RunLoop.main.run(until:Date().addingTimeInterval(seconds)) }
  try feed.start(player,executable:URL(fileURLWithPath:args[2]))
  wait(1)
  precondition(feed.nativeActive && feed.primeDirectOBS && !feed.starting)
  let speed = Double(args[3])!
  let cut = Cut(id:1,start:0,end:180,speed:speed)
  let (asset,_,video) = try renderPlan([cut],[clip],blend:false,fullHD:true,directFPS:feed.fps)
  let item = AVPlayerItem(asset:asset)
  item.videoComposition = video
  let late = feed.lateIntervals, full = feed.queueFull, expired = feed.expiredSlots
  let replaced = feed.replaced, startup = feed.startupSkipped
  let request = CACurrentMediaTime()
  var clock = [[Double]]()
  feed.cue(player,item:item,failed:{failed=true}) { player.play() }
  while player.currentTime().seconds < 3/speed-0.0001 && CACurrentMediaTime()-request < 9 && !failed {
   wait(0.005)
   let t = player.currentTime().seconds
   if t>0 && t<3/speed { clock.append([t,CACurrentMediaTime()]) }
  }
  let duration = player.currentTime().seconds
  player.pause()
  wait(0.08) // allow the counters from the last timer callbacks to reach main
  let stats = ["startup":startup,"late":feed.lateIntervals-late,"full":feed.queueFull-full,
               "expired":feed.expiredSlots-expired,"replaced":feed.replaced-replaced,"peak":feed.peak]
  wait(0.35)
  feed.clearProgram()
  player.replaceCurrentItem(with:nil)
  wait(0.5)
  feed.stop()
  let done = DispatchSemaphore(value:0)
  feed.worker.async { done.signal() }
  wait(1.1)
  precondition(done.wait(timeout:.now()+1) == .success && !feed.process.isRunning && !failed)
  precondition(duration >= 3/speed-0.0001 && feed.deliveryStats.failed==0 && feed.deliveryStats.pending==0)
  let report:[String:Any] = ["request":request,"clock":clock,"sender":stats]
  try JSONSerialization.data(withJSONObject:report).write(to:URL(fileURLWithPath:args[4]))
 }
}
