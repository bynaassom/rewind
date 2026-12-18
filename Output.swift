import AVFoundation
import SwiftUI
import CoreImage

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
 var stopped=false
 var onFailure:((String)->Void)?
 private let context=CIContext(options:[.cacheIntermediates:false])
 func start(_ player:AVPlayer,executable:URL)throws{
  guard !stopped, timer == nil else {throw CocoaError(.executableLoad)}
  process.executableURL=executable
  process.arguments=["-nostdin","-v","error","-f","rawvideo","-pix_fmt","bgra","-s","1280x720","-r","30","-i","pipe:0","-an","-c:v","libx264","-preset","ultrafast","-tune","zerolatency","-pix_fmt","yuv420p","-crf","18","-g","15","-f","mpegts","udp://127.0.0.1:19736?pkt_size=1316"]
  process.standardInput=pipe
  _ = fcntl(pipe.fileHandleForWriting.fileDescriptor,F_SETNOSIGPIPE,1)
  process.terminationHandler={ [weak self] task in
   DispatchQueue.main.async {
    guard let self,!self.stopped else{return}
    self.stop()
    self.onFailure?("Saída OBS interrompida · FFmpeg encerrou (\(task.terminationStatus))")
   }
  }
  try process.run()
  timer=Timer.scheduledTimer(withTimeInterval:1/30.0,repeats:true){[weak self] _ in self?.tick(player)}
 }
 func tick(_ player:AVPlayer){
  guard !stopped,!writing,process.isRunning else{return}
  if attached !== player.currentItem || player.currentItem==nil {
   if let tap {attached?.remove(tap)}
   last=nil;tap=nil;attached=player.currentItem
   if let attached {
    let output=AVPlayerItemVideoOutput(pixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
    attached.add(output);tap=output
   }
  }
  let time=player.currentTime()
  if let tap,tap.hasNewPixelBuffer(forItemTime:time),let buffer=tap.copyPixelBuffer(forItemTime:time,itemTimeForDisplay:nil) {
   // Normalize every source size to the fixed rawvideo contract, with letterboxing.
   let source=CIImage(cvPixelBuffer:buffer)
   let size=source.extent
   if size.width>0 && size.height>0 {
    let scale=min(1280/size.width,720/size.height)
    let normalized=source.transformed(by:CGAffineTransform(translationX:-size.minX,y:-size.minY))
     .transformed(by:CGAffineTransform(scaleX:scale,y:scale))
     .transformed(by:CGAffineTransform(translationX:(1280-size.width*scale)/2,y:(720-size.height*scale)/2))
    let bounds=CGRect(x:0,y:0,width:1280,height:720)
    let image=normalized.composited(over:CIImage(color:.black).cropped(to:bounds))
    var frame=Data(count:black.count)
    frame.withUnsafeMutableBytes { bytes in
     if let base=bytes.baseAddress {
      context.render(image,toBitmap:base,rowBytes:5120,bounds:bounds,format:.BGRA8,colorSpace:CGColorSpaceCreateDeviceRGB())
     }
    }
    last=frame
   }
  }
  writing=true
  let data=last ?? black
  worker.async { [self] in
   do {try pipe.fileHandleForWriting.write(contentsOf:data)}
   catch {
    DispatchQueue.main.async {
     guard !self.stopped else{return}
     self.stop();self.onFailure?("Falha ao enviar imagem para OBS: "+error.localizedDescription)
    }
   }
   DispatchQueue.main.async { self.writing=false }
  }
 }
 func stop(){
  guard !stopped else{return}
  stopped=true;timer?.invalidate();timer=nil
  if let tap {attached?.remove(tap)}
  tap=nil;attached=nil;last=nil
  // Terminate before waiting for the writer: a full pipe must not block cleanup.
  if process.isRunning {process.terminate()}
  worker.async{[self] in try? pipe.fileHandleForWriting.close()}
 }
}
extension Desk {
 func toggleFeed(){
  if let feed {feed.stop();self.feed=nil;note="Saída OBS desligada";return}
  let link=LocalFeed()
  link.onFailure={ [weak self,weak link] message in
   guard let self,let link,self.feed === link else{return}
   self.feed=nil;self.note=message
  }
  do{
   try link.start(program,executable:Bundle.main.resourceURL!.appendingPathComponent("runtime/ffmpeg"))
   feed=link;note="OBS · Fonte de mídia · udp://127.0.0.1:19736 · mpegts · sem áudio"
  }catch{note=error.localizedDescription}
 }
}
