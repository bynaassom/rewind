import AVFoundation
@main struct DissolveCheck {
 static func main() throws {
 let clip=Clip(id:1,name:"white",fps:60,frames:24,url:"white.mov",fight:"1",round:"1")
 for blend in [false,true] {
 let cut=Cut(id:1,start:0,end:24,speed:1)
 let (asset,_,video)=try renderPlan([cut,cut],[clip],blend:blend,motion:true,dipFrames:-12)
 precondition(abs(asset.duration.seconds-0.8)<0.001)
 let reader=try AVAssetReader(asset:asset)
 let out=AVAssetReaderVideoCompositionOutput(videoTracks:asset.tracks(withMediaType:.video),videoSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
 out.videoComposition=video;reader.add(out);precondition(reader.startReading())
 var count=0
 while let sample=out.copyNextSampleBuffer() {
 let p=CMSampleBufferGetImageBuffer(sample)!
 CVPixelBufferLockBaseAddress(p,.readOnly)
 let b=CVPixelBufferGetBaseAddress(p)!.assumingMemoryBound(to:UInt8.self)
 precondition(b[360*CVPixelBufferGetBytesPerRow(p)+640*4]>245,"black dip")
 CVPixelBufferUnlockBaseAddress(p,.readOnly);count+=1
 }
 precondition(reader.status == .completed && count==48)
 print("dissolve white continuity",blend,count)
 }
 }
}
