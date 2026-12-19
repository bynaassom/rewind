// Use a temporary home with sessao/motion.mov (60 frames, 60 fps, moving test pattern).
// Also create sessao/white.mov (320x180, 30 frames, 30 fps).
import AVFoundation
import CryptoKit
@main struct PlanLatency {
 static func main() throws {
  let c=Clip(id:1,name:"motion",fps:60,frames:60,url:"motion.mov",fight:"1",round:"1")
  let a=Cut(id:1,start:0,end:12,speed:0.5)
  let b=Cut(id:1,start:24,end:36,speed:1,curve:[100,25,100],crop:Crop(zoom:1.2))
  let catalog=(2...2001).map { Clip(id:$0,name:"other",fps:60,frames:60,url:"motion.mov",fight:"1",round:"1") }+[c]
  let duplicate=Clip(id:1,name:"duplicate",fps:60,frames:60,url:"absent.mov",fight:"1",round:"1")
  _=try renderPlan([a], [c,duplicate],blend:true)
  do {
   _=try renderPlan([a], [],blend:true)
   preconditionFailure("Missing clip was accepted")
  } catch CocoaError.fileReadNoSuchFile {}
  let motion=ProcessInfo.processInfo.environment["RW_METAL"]=="1"
  for hd in (motion ? [false]:[false,true]) {
   for dip in (motion ? [0]:[0,-12]) {
    let cuts=Array(repeating:[a,b],count:4).flatMap{$0}
    var samples=[Double]()
    for i in 0...7 {
     try autoreleasepool {
      let start=DispatchTime.now().uptimeNanoseconds
      let (_,points,_)=try renderPlan(cuts,catalog,blend:true,motion:motion,fullHD:hd,dipFrames:dip)
      let elapsed=Double(DispatchTime.now().uptimeNanoseconds-start)/1e6
      precondition(points.count==cuts.count)
      if i>0 {samples.append(elapsed)}
     }
    }
    print(hd ? "1080":"720",dip,"median ms",samples.sorted()[3],samples)
    let (asset,_,video)=try renderPlan([a,b],[c],blend:true,motion:motion,fullHD:hd,dipFrames:dip)
    let reader=try AVAssetReader(asset:asset)
    let output=AVAssetReaderVideoCompositionOutput(videoTracks:asset.tracks(withMediaType:.video),videoSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
    output.videoComposition=video;reader.add(output);precondition(reader.startReading())
    var n=0,hash=SHA256()
    while let sample=output.copyNextSampleBuffer(){
     precondition(abs(CMSampleBufferGetPresentationTimeStamp(sample).seconds-Double(n)/60)<0.00001)
     let p=CMSampleBufferGetImageBuffer(sample)!
     CVPixelBufferLockBaseAddress(p,.readOnly)
     defer {CVPixelBufferUnlockBaseAddress(p,.readOnly)}
     let stride=CVPixelBufferGetBytesPerRow(p),width=CVPixelBufferGetWidth(p)*4
     let base=CVPixelBufferGetBaseAddress(p)!
     if width==stride {hash.update(bufferPointer:UnsafeRawBufferPointer(start:base,count:stride*CVPixelBufferGetHeight(p)))}
     else {for y in 0..<CVPixelBufferGetHeight(p){hash.update(bufferPointer:UnsafeRawBufferPointer(start:base+y*stride,count:width))}}
     n+=1
    }
    precondition(reader.status == .completed && n==Int((asset.duration.seconds*60).rounded()))
    print("frames",n,hash.finalize())
   }
  }

  if motion {return}
  let other=Clip(id:2,name:"white",fps:30,frames:30,url:"white.mov",fight:"1",round:"1")
  let white=Cut(id:2,start:0,end:12,speed:1)
  let normal=Cut(id:1,start:0,end:12,speed:1)
  for (cut,rate,metal,dip,tracks) in [(normal,60,false,0,1),(white,30,false,0,1),
      (white,60,false,0,2),(a,60,false,0,2),(b,60,false,0,2),
      (normal,60,true,0,2),(normal,60,false,6,2)] {
   let (plan,_,_)=try renderPlan([cut],[c,other],blend:true,motion:metal,dipFrames:dip,directFPS:rate)
   precondition(plan.tracks(withMediaType:.video).count==tracks)
  }
  print("PASS native rate and interpolation guards")
  let (mix,starts,composition)=try renderPlan([a,white,b],[c,other],blend:true,dipFrames:-12)
  precondition(starts.count==3 && abs(starts[2].seconds-0.8)<0.001)
  let reader=try AVAssetReader(asset:mix)
  let output=AVAssetReaderVideoCompositionOutput(videoTracks:mix.tracks(withMediaType:.video),videoSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
  output.videoComposition=composition; reader.add(output);precondition(reader.startReading())
  var count=0
  while let sample=output.copyNextSampleBuffer(){
   let p=CMSampleBufferGetImageBuffer(sample)!
   CVPixelBufferLockBaseAddress(p,.readOnly)
   defer {CVPixelBufferUnlockBaseAddress(p,.readOnly)}
   let pixel=CVPixelBufferGetBaseAddress(p)!.advanced(by:360*CVPixelBufferGetBytesPerRow(p)+640*4).assumingMemoryBound(to:UInt8.self)
   let bright=(0..<3).allSatisfy{pixel[$0]>245}
   if (37...47).contains(count){precondition(bright)}
   if count==5 || count==66 {precondition(!bright)}
   count+=1
  }
  precondition(count==72 && reader.status == .completed)
  print("PASS mixed sources",count)
 }
}
