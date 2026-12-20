import AVFoundation

@main struct ProgramCheck {
 static func main()throws{
  let args=CommandLine.arguments
  let clip=Clip(id:1,name:"PGM",fps:60,frames:180,url:args[1],fight:"1",round:"1")
  let player=AVPlayer()
  player.isMuted=true
  let feed=LocalFeed(fullHD:ProcessInfo.processInfo.environment["RW_TEST_LIGHT"] != "1")
  feed.onFailure={print($0)}
  try feed.start(player,executable:URL(fileURLWithPath:args[2]),route:ProgramRoute(rawValue:args[3])!,port:Int(args[4])!)
  defer {feed.stop();feed.stop();RunLoop.main.run(until:Date().addingTimeInterval(1.1));precondition(!feed.process.isRunning)}
  RunLoop.main.run(until:Date().addingTimeInterval(0.5))
  let readyLimit=Date().addingTimeInterval(3)
  while feed.starting && Date()<readyLimit {RunLoop.main.run(until:Date().addingTimeInterval(0.01))}
  precondition(!feed.starting)
  let start=Date()
  let warmup=feed.skipped,initialLate=feed.lateIntervals,initialFull=feed.queueFull
  print("native",feed.nativeActive)
  if ProcessInfo.processInfo.environment["RW_REQUIRE_NATIVE"]=="1" && args[3] != "NDI" {precondition(feed.nativeActive)}
  let inject=args[3]=="OBS" && ProcessInfo.processInfo.environment["RW_PROGRAM_STALL"]=="1"
  var injected=false
  print("PLAN_AT",Date().timeIntervalSince1970)
  let (asset,_,video)=try renderPlan([Cut(id:1,start:0,end:180,speed:0.5)],[clip],blend:true,motion:true,shared:true,fullHD:true,directFPS:feed.primeDirectOBS ? feed.fps:nil)
  let item=AVPlayerItem(asset:asset)
  item.videoComposition=video
  if asset.tracks(withMediaType:.video).count>1 {item.seek(to:.zero,toleranceBefore:.zero,toleranceAfter:.zero,completionHandler:nil)}
  precondition(feed.needsCue)
  if ProcessInfo.processInfo.environment["STAGE"]=="1" {
   feed.stage(player,item)
   RunLoop.main.run(until:Date().addingTimeInterval(1))
  }
  print("PLAY_AT",Date().timeIntervalSince1970)
  feed.cue(player,item:item,failed:{fatalError("cue")}){ print("RESUME_AT",Date().timeIntervalSince1970);player.play() }
  while player.currentTime().seconds<5.96 && Date().timeIntervalSince(start)<9 && feed.process.isRunning {
   RunLoop.main.run(until:Date().addingTimeInterval(0.01))
   if inject && !injected && player.currentTime().seconds>=2 {
    injected=true
    feed.worker.async {Thread.sleep(forTimeInterval:0.25)}
   }
  }
  precondition(!inject || (injected && feed.queueFull>initialFull))
  print(args[3],"playback",player.currentTime().seconds,"wall",Date().timeIntervalSince(start),"missed ticks",feed.skipped,"late",feed.lateIntervals,"queue full",feed.queueFull,"replaced",feed.replaced,"startup",feed.startupSkipped,"before play",warmup,"during play",feed.skipped-warmup)
  precondition(feed.process.isRunning && player.currentTime().seconds>5.9)
  print("play late",feed.lateIntervals-initialLate,"play full",feed.queueFull-initialFull,"peak backlog",feed.peak,"peak sample to write ms",feed.peakAgeMS)
  precondition(feed.peak <= (feed.fps==60 ? 4:2))
  player.pause()
  RunLoop.main.run(until:Date().addingTimeInterval(1.0))
  player.replaceCurrentItem(with:nil)
  RunLoop.main.run(until:Date().addingTimeInterval(1.0))
  precondition(feed.process.isRunning)
 }
}
