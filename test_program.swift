import AVFoundation

@main struct ProgramCheck {
 static func main()throws{
  let args=CommandLine.arguments
  let clip=Clip(id:1,name:"PGM",fps:60,frames:180,url:args[1],fight:"1",round:"1")
  let (asset,_,video)=try renderPlan([Cut(id:1,start:0,end:180,speed:0.5)],[clip],blend:true,motion:true,shared:true,fullHD:true)
  let item=AVPlayerItem(asset:asset)
  item.videoComposition=video
  let player=AVPlayer(playerItem:item)
  player.isMuted=true
  let feed=LocalFeed(fullHD:true)
  feed.onFailure={print($0)}
  try feed.start(player,executable:URL(fileURLWithPath:args[2]),route:ProgramRoute(rawValue:args[3])!,port:Int(args[4])!)
  defer {feed.stop();RunLoop.main.run(until:Date().addingTimeInterval(1.1));precondition(!feed.process.isRunning)}
  RunLoop.main.run(until:Date().addingTimeInterval(0.5))
  let start=Date()
  player.play()
  while player.currentTime().seconds<5.96 && Date().timeIntervalSince(start)<9 && feed.process.isRunning {
   RunLoop.main.run(until:Date().addingTimeInterval(0.01))
  }
  print(args[3],"playback",player.currentTime().seconds,"wall",Date().timeIntervalSince(start),"missed ticks",feed.skipped)
  precondition(feed.process.isRunning && player.currentTime().seconds>5.9)
 }
}
