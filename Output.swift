import AVFoundation
import SwiftUI
import CoreImage

// Programme-only feed. Keep the last frame while frozen, black on Stop.
enum ProgramRoute:String,CaseIterable {
 case obs="OBS",srt="SRT",ndi="NDI"
}
final class LocalFeed {
 private var bridge:Process?
 private let encoderDone=DispatchSemaphore(value:0)
 private var destination="OBS"
 let worker=DispatchQueue(label:"rewind.localfeed",qos:.userInitiated)
 let process=Process()
 private var writer:FileHandle?
 // Bound the local transport below one raw frame. No network listener.
 private func connectInput()throws->FileHandle {
  var fds=[Int32](repeating:-1,count:2)
  guard socketpair(AF_UNIX,SOCK_STREAM,0,&fds)==0 else {throw CocoaError(.fileWriteUnknown)}
  let reader=FileHandle(fileDescriptor:fds[0],closeOnDealloc:true)
  let sender=FileHandle(fileDescriptor:fds[1],closeOnDealloc:true)
  var bytes:Int32=1024*1024
  let size=socklen_t(MemoryLayout<Int32>.size)
  guard fcntl(fds[1],F_SETNOSIGPIPE,1)==0 else {throw CocoaError(.fileWriteUnknown)}
  _=setsockopt(fds[0],SOL_SOCKET,SO_RCVBUF,&bytes,size)
  _=setsockopt(fds[1],SOL_SOCKET,SO_SNDBUF,&bytes,size)
  writer=sender
  return reader
 }
 var timer:Timer?
 var tap:AVPlayerItemVideoOutput?
 weak var attached:AVPlayerItem?
 let width:Int,height:Int,fps:Int
 private var black:Data
 private var nv12=false
 private var termination:NSObjectProtocol?
 private(set) var lateIntervals=0
 private(set) var queueFull=0
 var skipped:Int {lateIntervals+queueFull}
 private let lock=NSLock()
 private var latest:CVPixelBuffer?
 private var resetFrame=false
 private var discarded=0
 private var completed=0
 private var startupLoss=0
 private(set) var starting=true
 private(set) var startupSkipped=0
 private var late=0
 private var full=0
 private var clock:DispatchSourceTimer?
 private var closing=false
 private let capacity:DispatchSemaphore
 private(set) var replaced=0
 init(fullHD:Bool=false){
  // Limit the backlog to 33 ms of nominal video behind the active write.
  capacity=DispatchSemaphore(value:fullHD ? 3:2)
  width=fullHD ? 1920:1280; height=fullHD ? 1080:720; fps=fullHD ? 60:30
  black=Data(count:width*height*4)
 }
 private var last:CVPixelBuffer?
 private var packed=Data()
 var stopped=false
 var onFailure:((String)->Void)?
 private let context=CIContext(options:[.cacheIntermediates:false])
 func start(_ player:AVPlayer,executable:URL,route:ProgramRoute = .obs,host:String="127.0.0.1",port:Int=9000)throws{
  guard !stopped, timer == nil else {throw CocoaError(.executableLoad)}
  process.executableURL=executable
  nv12 = route != .ndi && fps==60
  if nv12 {
   black=Data(repeating:16,count:width*height)
   black.append(Data(repeating:128,count:width*height/2))
  }
  let encoder = fps==60 ? ["h264_videotoolbox","-realtime","1","-allow_sw","1","-bf","0","-b:v","14M"]:["libx264","-preset","ultrafast","-tune","zerolatency","-crf","18"]
  process.arguments=["-nostdin","-v","error","-probesize","32","-analyzeduration","1","-f","rawvideo","-pix_fmt",nv12 ? "nv12":"bgra","-s","\(width)x\(height)","-framerate","\(fps)","-use_wallclock_as_timestamps","1","-i","pipe:0","-fps_mode","cfr","-r","\(fps)","-an","-c:v"]+encoder+["-pix_fmt",nv12 ? "nv12":"yuv420p","-g","\(fps/2)","-flush_packets","1","-f","mpegts","udp://127.0.0.1:19736?pkt_size=1316"]
  destination=route.rawValue
  let folder=executable.deletingLastPathComponent()
  var transport:(Pipe,Pipe)?
  switch route {
  case .obs:break
  case .ndi:
   process.executableURL=folder.appendingPathComponent("rw-ndi")
   process.arguments=["--program",fps==60 ? "1080p60":"720p30"]
  case .srt:
   var address=in_addr()
   guard inet_pton(AF_INET,host,&address)==1, !host.utf8.contains(0),
         let first=host.split(separator:".").first.flatMap({Int($0)}),
         (1...223).contains(first),(1024...65535).contains(port) else {throw CocoaError(.fileReadInvalidFileName)}
   let relay=Process(),stream=Pipe()
   relay.executableURL=folder.appendingPathComponent("srt-live-transmit")
   relay.arguments=["-q","-c:1024","-buffering:256","file://con","srt://"+host+":"+String(port)+"?mode=caller&latency=400"]
   relay.standardInput=stream
   relay.standardOutput=FileHandle.nullDevice
   let encoded=Pipe()
   process.standardOutput=encoded
   transport=(encoded,stream)
   _ = fcntl(stream.fileHandleForWriting.fileDescriptor,F_SETNOSIGPIPE,1)
   process.arguments=Array(process.arguments!.dropLast())+["pipe:1"]
   relay.terminationHandler={ [weak self] _ in
    DispatchQueue.main.async {
     guard let self,!self.stopped else{return}
     self.stop();self.onFailure?("Saída SRT interrompida")
    }
   }
   bridge=relay
  }
  let reader=try connectInput()
  defer {try? reader.close()}
  process.standardInput=reader
  process.terminationHandler={ [weak self,encoderDone] task in
   encoderDone.signal()
   DispatchQueue.main.async {
    guard let self,!self.stopped else{return}
    self.stop()
    self.onFailure?("Saída \(self.destination) interrompida · processo encerrou (\(task.terminationStatus))")
   }
  }
  do {try bridge?.run();try process.run()}catch{stop();throw error}
  if let (encoded,stream)=transport {
   DispatchQueue.global(qos:.userInitiated).async {
    // file://con zero-pads short reads. Use blocks that divide the pipe
    // buffer size, then complete the final block with whole TS null packets.
    let input=encoded.fileHandleForReading,output=stream.fileHandleForWriting
    defer {try? input.close();try? output.close()}
    do {
     var block=Data(),total=0
     while let data=try input.read(upToCount:1024-block.count),!data.isEmpty {
      block.append(data);total+=data.count
      if block.count==1024 {
       try output.write(contentsOf:block)
       block.removeAll(keepingCapacity:true)
      }
     }
     if total%188==0 {
      while block.count%1024 != 0 {
       block.append(contentsOf:[0x47,0x1f,0xff,0x10]);block.append(Data(repeating:255,count:184))
      }
      for i in stride(from:0,to:block.count,by:1024) {
       try output.write(contentsOf:block[i..<i+1024])
      }
     }
    } catch {return}
   }
  }
  termination=NotificationCenter.default.addObserver(forName:NSApplication.willTerminateNotification,object:nil,queue:.main){[weak self] _ in self?.stop(quitting:true)}

  let interval=1/Double(fps)
  // Keep the UI responsible only for AVPlayer access. The sender samples
  // the newest buffer at its own cadence, with a bounded number of writes in flight.
  tick(player)
  let source=DispatchSource.makeTimerSource(flags:.strict,queue:DispatchQueue(label:"rewind.pacing",qos:.userInteractive))
  source.setEventHandler { [weak self] in
   guard let self,let source=self.clock else{return}
   self.sendFrame(missed:max(0,Int(source.data)-1))
  }
  clock=source
  source.schedule(deadline:.now()+interval,repeating:interval,leeway:.microseconds(250))
  source.resume()
  timer=Timer(fire:Date(timeIntervalSinceNow:interval),interval:interval,repeats:true){[weak self] _ in self?.tick(player)}
  if let timer {RunLoop.main.add(timer,forMode:.common)}
 }
 func tick(_ player:AVPlayer){
  guard !stopped,process.isRunning else{return}
  lock.lock()
  starting=completed<3;startupSkipped=startupLoss
  lateIntervals=late;queueFull=full;replaced=discarded
  lock.unlock()
  if attached !== player.currentItem || (tap != nil && player.currentItem==nil) {
   if let tap {attached?.remove(tap)}
   lock.lock();latest=nil;resetFrame=true;lock.unlock()
   tap=nil;attached=player.currentItem
   if let attached {
    let output=AVPlayerItemVideoOutput(pixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:nv12 ? kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange:kCVPixelFormatType_32BGRA])
    attached.add(output);tap=output
   }
  }
  let time=player.currentTime()
  if let tap,tap.hasNewPixelBuffer(forItemTime:time),let buffer=tap.copyPixelBuffer(forItemTime:time,itemTimeForDisplay:nil) {
   lock.lock()
   if latest != nil {discarded+=1}
   latest=buffer
   lock.unlock()
  }
 }
 private func sendFrame(missed:Int){
  lock.lock()
  guard !closing else {lock.unlock();return}
  late+=missed
  if completed<3 {startupLoss+=missed}
  guard capacity.wait(timeout:.now()) == .success else {
   full+=1;if completed<3 {startupLoss+=1}
   lock.unlock();return
  }
  let buffer=latest,clear=resetFrame
  latest=nil;resetFrame=false
  worker.async { [self] in
   defer {capacity.signal()}
   if clear {last=nil}
   if let buffer,let normalized=normalize(buffer){last=normalized}
   do {
    guard let writer else {throw CocoaError(.fileWriteUnknown)}
    let sent=try last.map {try writeFrame($0,to:writer)} ?? false
    if !sent {try writer.write(contentsOf:black)}
    lock.lock();completed+=1;lock.unlock()
   }
   catch {
    DispatchQueue.main.async {
     guard !self.stopped else{return}
     self.stop();self.onFailure?("Falha ao enviar imagem para \(self.destination): "+error.localizedDescription)
    }
   }
  }
  lock.unlock()
 }
 private func normalize(_ source:CVPixelBuffer)->CVPixelBuffer? {
  let format=nv12 ? kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange:kCVPixelFormatType_32BGRA
  var buffer=source
  if CVPixelBufferGetWidth(source) != width || CVPixelBufferGetHeight(source) != height || CVPixelBufferGetPixelFormatType(source) != format {
   let image=CIImage(cvPixelBuffer:source),bounds=CGRect(x:0,y:0,width:width,height:height)
   let scale=min(bounds.width/image.extent.width,bounds.height/image.extent.height)
   let scaled=image.transformed(by:CGAffineTransform(scaleX:scale,y:scale))
   let centered=scaled.transformed(by:CGAffineTransform(translationX:bounds.midX-scaled.extent.midX,y:bounds.midY-scaled.extent.midY))
   var dst:CVPixelBuffer?
   guard CVPixelBufferCreate(nil,width,height,format,[kCVPixelBufferIOSurfacePropertiesKey:[:] as NSDictionary] as CFDictionary,&dst)==0,let dst else{return nil}
   context.render(centered.composited(over:CIImage(color:.black).cropped(to:bounds)),to:dst)
   buffer=dst
  }
  return buffer
 }
 private func writeFrame(_ buffer:CVPixelBuffer,to handle:FileHandle)throws->Bool {
  guard CVPixelBufferLockBaseAddress(buffer,.readOnly)==0 else{return false}
  defer {CVPixelBufferUnlockBaseAddress(buffer,.readOnly)}
  let planes=nv12 ? 2:1
  let row=nv12 ? width:width*4
  // Validate every plane before writing any bytes of the raw frame.
  for i in 0..<planes {
   let pitch=nv12 ? CVPixelBufferGetBytesPerRowOfPlane(buffer,i):CVPixelBufferGetBytesPerRow(buffer)
   let start=nv12 ? CVPixelBufferGetBaseAddressOfPlane(buffer,i):CVPixelBufferGetBaseAddress(buffer)
   guard pitch>=row,start != nil else{return false}
  }
  for i in 0..<planes {
   let pitch=nv12 ? CVPixelBufferGetBytesPerRowOfPlane(buffer,i):CVPixelBufferGetBytesPerRow(buffer)
   let start=(nv12 ? CVPixelBufferGetBaseAddressOfPlane(buffer,i):CVPixelBufferGetBaseAddress(buffer))!
   let lines=i==0 ? height:height/2
   if pitch==row {
    // FileHandle writes synchronously while the pixel buffer stays locked.
    try handle.write(contentsOf:UnsafeRawBufferPointer(start:start,count:row*lines))
   } else {
    if packed.count<row*lines {packed=Data(count:row*lines)}
    try packed.withUnsafeMutableBytes { (dst:UnsafeMutableRawBufferPointer) in
     for y in 0..<lines {memcpy(dst.baseAddress!.advanced(by:y*row),start.advanced(by:y*pitch),row)}
     try handle.write(contentsOf:UnsafeRawBufferPointer(start:dst.baseAddress,count:row*lines))
    }
   }
  }
  return true
 }
 func stop(quitting:Bool=false){
  guard !stopped else{return}
  stopped=true;timer?.invalidate();timer=nil
  if let termination {NotificationCenter.default.removeObserver(termination);self.termination=nil}
  if let tap {attached?.remove(tap)}
  tap=nil;attached=nil
  clock?.cancel()
  lock.lock();closing=true;latest=nil;lock.unlock()
  // Drain pending writes and the encoder before disconnecting the receiver.
  worker.async{[self] in try? writer?.close()}
  if quitting {
   if process.isRunning {process.terminate()}
   if let bridge,bridge.isRunning {bridge.terminate()}
   return
  }
  DispatchQueue.global(qos:.userInitiated).async{[self] in
   if process.isRunning && encoderDone.wait(timeout:.now()+0.5) == .timedOut {
    if process.isRunning {process.terminate()}
    _=encoderDone.wait(timeout:.now()+0.3)
   }
   if let bridge,bridge.isRunning {
    usleep(500000)
    if bridge.isRunning {bridge.terminate()}
   }
  }
 }
}
extension Desk {
 func toggleFeed(){
  if let feed {feed.stop();self.feed=nil;note="Saída desligada";return}
  let link=LocalFeed(fullHD:fullHD)
  link.onFailure={ [weak self,weak link] message in
   guard let self,let link,self.feed === link else{return}
   self.feed=nil;self.note=message
  }
  do{
   try link.start(program,executable:Bundle.main.resourceURL!.appendingPathComponent("runtime/ffmpeg"),route:programRoute,host:srtHost,port:Int(srtPort) ?? 0)
   feed=link;note=programRoute == .ndi ? "NDI · REWIND PGM":programRoute == .srt ? "SRT · caller · "+srtHost+":"+srtPort:"OBS · Fonte de mídia · udp://127.0.0.1:19736 · mpegts · sem áudio"
  }catch{note=error.localizedDescription}
 }
}
