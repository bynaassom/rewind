import AVFoundation
import SwiftUI

// Programme-only feed. Keep the last frame while frozen, black on Stop.
final class LocalFeed {
 let worker=DispatchQueue(label:"rewind.localfeed")
 let process=Process(),pipe=Pipe()
 var timer:Timer?
 var tap:AVPlayerItemVideoOutput?
 weak var attached:AVPlayerItem?
 let black=Data(count:1280*720*4)
 var last:Data?
 var writing=false
 func start(_ player:AVPlayer,executable:URL)throws{
  process.executableURL=executable
  process.arguments=["-nostdin","-v","error","-f","rawvideo","-pix_fmt","bgra","-s","1280x720","-r","30","-i","pipe:0","-an","-c:v","libx264","-preset","ultrafast","-tune","zerolatency","-pix_fmt","yuv420p","-crf","18","-g","15","-f","mpegts","udp://127.0.0.1:19736?pkt_size=1316"]
  process.standardInput=pipe
  try process.run()
  timer=Timer.scheduledTimer(withTimeInterval:1/30.0,repeats:true){[weak self] _ in self?.tick(player)}
 }
 func tick(_ player:AVPlayer){
  guard !writing,process.isRunning else{return}
  if attached !== player.currentItem || player.currentItem==nil {
   if let tap {attached?.remove(tap)}
   last=nil;tap=nil;attached=player.currentItem
   if let attached {
    let output=AVPlayerItemVideoOutput(pixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
    attached.add(output);tap=output
   }
  }
  let time=player.currentTime()
  if let tap,tap.hasNewPixelBuffer(forItemTime:time),let b=tap.copyPixelBuffer(forItemTime:time,itemTimeForDisplay:nil),CVPixelBufferGetWidth(b)==1280,CVPixelBufferGetHeight(b)==720,CVPixelBufferLockBaseAddress(b,.readOnly)==kCVReturnSuccess {
   defer{CVPixelBufferUnlockBaseAddress(b,.readOnly)}
   if let base=CVPixelBufferGetBaseAddress(b){
    var frame=Data(capacity:black.count)
    for y in 0..<720 {frame.append(base.advanced(by:y*CVPixelBufferGetBytesPerRow(b)).assumingMemoryBound(to:UInt8.self),count:5120)}
    last=frame
   }
  }
  writing=true
  let data=last ?? black
  worker.async { [self] in
   try? pipe.fileHandleForWriting.write(contentsOf:data)
   DispatchQueue.main.async { self.writing=false }
  }
 }
 func stop(){
  timer?.invalidate()
  if let tap {attached?.remove(tap)}
  worker.async{[self] in try? pipe.fileHandleForWriting.close()}
 }
}
extension Desk {
 func toggleFeed(){
  if let feed {feed.stop();self.feed=nil;note="Saída OBS desligada";return}
  let link=LocalFeed()
  do{
   try link.start(program,executable:Bundle.main.resourceURL!.appendingPathComponent("runtime/ffmpeg"))
   feed=link;note="OBS · Fonte de mídia · udp://127.0.0.1:19736 · mpegts · sem áudio"
  }catch{note=error.localizedDescription}
 }
}
