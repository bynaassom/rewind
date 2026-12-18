import AVFoundation
@main struct Bench{
 static func main()throws{
 let hd=ProcessInfo.processInfo.environment["RW_HD"]=="1"
 let shared=ProcessInfo.processInfo.environment["RW_SHARED"]=="1"
 let path=CommandLine.arguments[1]
 let c=Clip(id:1,name:"test",fps:60,frames:300,url:path,fight:"1",round:"1")
 let other=Clip(id:2,name:"test2",fps:30,frames:150,url:path,fight:"1",round:"1")
 let a=Angle(id:1,group:1,offset:0,label:"A"),b=Angle(id:2,group:1,offset:-10,label:"B")
 precondition(a.convert(60,from:c,to:b,clip:other)==35 && b.convert(35,from:other,to:a,clip:c)==60)
 for rate in [[100,25,100],[100,50,25],[25,25,25],[100,100,100],[75,27,88]] {
 let items=[Cut(id:1,start:12,end:132,speed:1,curve:rate),Cut(id:1,start:4,end:34,speed:0.5)]
 let (comp,p,_)=try renderPlan(items,[c],blend:true,motion:shared || ProcessInfo.processInfo.environment["RW_METAL"]=="1",shared:shared,fullHD:hd)
 let read=try AVAssetReader(asset:comp)
 let out=AVAssetReaderTrackOutput(track:comp.tracks(withMediaType:.video)[0],outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
 read.add(out);precondition(read.startReading())
 var n=0,prev = -1.0
 while let sample=out.copyNextSampleBuffer(){
 let time=sample.presentationTimeStamp.seconds
 precondition(time>=prev);prev=time;n+=1
 }
 print(rate,comp.duration.seconds,p[1].seconds,n,prev,read.status.rawValue,read.error as Any)
 precondition(read.status == .completed && n>=149 && abs(comp.duration.seconds-p[1].seconds-1)<0.0001)
 }

 let items=[Cut(id:1,start:0,end:12,speed:0.25),Cut(id:1,start:30,end:150,speed:1,curve:[100,25,100],crop:Crop(zoom:2,x:0,y:1)),Cut(id:1,start:3,end:4,speed:1)]
 let (asset,_,video)=try renderPlan(items,[c],blend:true,motion:shared || ProcessInfo.processInfo.environment["RW_METAL"]=="1",shared:shared,fullHD:hd)
 let item=AVPlayerItem(asset:asset)
 item.videoComposition=video
 let player=AVPlayer(playerItem:item)
 let output=AVPlayerItemVideoOutput(pixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
 item.add(output)
 let feed=LocalFeed(fullHD:hd)
 if !shared || hd {try feed.start(player,executable:URL(fileURLWithPath:FileManager.default.currentDirectoryPath+"/REWIND.app/Contents/Resources/runtime/ffmpeg"))}
 let start=Date()
 var n=0
 player.play()
 while Date().timeIntervalSince(start)<9 && player.currentTime().seconds<4.79 {
  RunLoop.main.run(until:Date().addingTimeInterval(0.003))
  let t=player.currentTime()
  if output.hasNewPixelBuffer(forItemTime:t),output.copyPixelBuffer(forItemTime:t,itemTimeForDisplay:nil) != nil {n+=1}
 }
 if !shared || hd {print("Skipped",feed.skipped);precondition(feed.process.isRunning);feed.stop()}
 print("Player",n,player.currentTime().seconds,item.error as Any)
 precondition(n>100 && player.currentTime().seconds>4.75)
 let job=AVAssetExportSession(asset:asset,presetName:AVAssetExportPresetHighestQuality)!
 job.videoComposition=video;job.outputFileType = .mp4;job.outputURL=media.appendingPathComponent("check.mp4")
 let sem=DispatchSemaphore(value:0)
 job.exportAsynchronously{sem.signal()}
 _=sem.wait(timeout:.now()+30)
 print("EXPORT",asset.duration.seconds,job.status.rawValue,job.error as Any,media.path)
 precondition(job.status == .completed)
 }
}
