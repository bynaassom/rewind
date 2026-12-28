import AVFoundation
import SwiftUI
import CoreImage

import VideoToolbox

// The serial writer owns the session. Only compressed Annex B crosses the socket.
private final class ProgramEncoder {
 private let session:VTCompressionSession
 private let fps:Int32
 private var index:Int64=0
 let black:CVPixelBuffer
 init?(width:Int,height:Int,fps:Int){
  self.fps=Int32(fps)
  var pixel:CVPixelBuffer?
  guard CVPixelBufferCreate(nil,width,height,kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,
    [kCVPixelBufferIOSurfacePropertiesKey:[:] as NSDictionary] as CFDictionary,&pixel)==0,
    let pixel,CVPixelBufferLockBaseAddress(pixel,[])==0 else{return nil}
  for i in 0..<2 {
   memset(CVPixelBufferGetBaseAddressOfPlane(pixel,i)!,i==0 ? 16:128,
          CVPixelBufferGetBytesPerRowOfPlane(pixel,i)*CVPixelBufferGetHeightOfPlane(pixel,i))
  }
  CVPixelBufferUnlockBaseAddress(pixel,[])
  black=pixel
  var instance:VTCompressionSession?
  let spec=[kVTVideoEncoderSpecification_RequireHardwareAcceleratedVideoEncoder:true] as CFDictionary
  guard VTCompressionSessionCreate(allocator:nil,width:Int32(width),height:Int32(height),
   codecType:kCMVideoCodecType_H264,encoderSpecification:spec,imageBufferAttributes:nil,
   compressedDataAllocator:nil,outputCallback:nil,refcon:nil,compressionSessionOut:&instance)==0,
   let instance else{return nil}
  session=instance
  let properties:[CFString:Any]=[kVTCompressionPropertyKey_RealTime:true,
   kVTCompressionPropertyKey_AllowFrameReordering:false,kVTCompressionPropertyKey_ExpectedFrameRate:fps,
   kVTCompressionPropertyKey_MaxKeyFrameInterval:fps/2,kVTCompressionPropertyKey_AverageBitRate:fps==60 ? 14000000:6000000,
   kVTCompressionPropertyKey_MaxFrameDelayCount:0]
  guard VTSessionSetProperties(instance,propertyDictionary:properties as CFDictionary)==0,
        VTCompressionSessionPrepareToEncodeFrames(instance)==0 else{return nil}
 }
 deinit {VTCompressionSessionInvalidate(session)}
 private final class Result {
  let done=DispatchSemaphore(value:0)
  var sample:CMSampleBuffer?
 }
 func encode(_ image:CVPixelBuffer?)throws->Data {
  try submit(image,key:false)()
 }
 // The serial worker consumes these completions in submission order.
 func submit(_ image:CVPixelBuffer?,key:Bool)throws->() throws ->Data {
  let result=Result(),failure=CocoaError(.fileWriteUnknown)
  let status=VTCompressionSessionEncodeFrame(session,imageBuffer:image ?? black,
   presentationTimeStamp:CMTime(value:index,timescale:fps),duration:CMTime(value:1,timescale:fps),
   frameProperties:key ? [kVTEncodeFrameOptionKey_ForceKeyFrame:true] as CFDictionary:nil,infoFlagsOut:nil){status,_,sample in
    if status==0 {result.sample=sample}
    result.done.signal()
  }
  index+=1
  guard status==0 else{throw failure}
  return {try Self.packet(result)}
 }
 private static func packet(_ result:Result)throws->Data {
  let failure=CocoaError(.fileWriteUnknown)
  guard result.done.wait(timeout:.now()+1) == .success,
        let sample=result.sample,let desc=sample.formatDescription,let block=sample.dataBuffer else{throw failure}
  var bytes=Data(),count=0,header:Int32=0
  let prefix:[UInt8]=[0,0,0,1]
  guard CMVideoFormatDescriptionGetH264ParameterSetAtIndex(desc,parameterSetIndex:0,
   parameterSetPointerOut:nil,parameterSetSizeOut:nil,parameterSetCountOut:&count,nalUnitHeaderLengthOut:&header)==0,
   header==4 else{throw failure}
  let attachments=CMSampleBufferGetSampleAttachmentsArray(sample,createIfNecessary:false) as? [[CFString:Any]]
  if attachments?.first?[kCMSampleAttachmentKey_NotSync] as? Bool != true {
   for i in 0..<count {
    var ptr:UnsafePointer<UInt8>?,size=0
    guard CMVideoFormatDescriptionGetH264ParameterSetAtIndex(desc,parameterSetIndex:i,
     parameterSetPointerOut:&ptr,parameterSetSizeOut:&size,parameterSetCountOut:nil,nalUnitHeaderLengthOut:nil)==0,
     let ptr else{throw failure}
    bytes.append(contentsOf:prefix);bytes.append(ptr,count:size)
   }
  }
  let size=CMBlockBufferGetDataLength(block)
  var offset=0
  while offset<size {
   var length:UInt32=0
   guard size-offset>=4,CMBlockBufferCopyDataBytes(block,atOffset:offset,dataLength:4,destination:&length)==0 else{throw failure}
   offset+=4
   let n=Int(length.bigEndian)
   guard n>0,n<=size-offset else{throw failure}
   bytes.append(contentsOf:prefix)
   let start=bytes.count
   bytes.count+=n
   let copied=bytes.withUnsafeMutableBytes { (dst:UnsafeMutableRawBufferPointer) in
    CMBlockBufferCopyDataBytes(block,atOffset:offset,dataLength:n,destination:dst.baseAddress!.advanced(by:start))
   }
   guard copied==0 else{throw failure}
   offset+=n
  }
  return bytes
 }
}

// Programme-only feed. Keep the last frame while frozen, black on Stop.
protocol WarmWriter:AnyObject {
 var status:AVAssetWriter.Status {get}
 var isReadyForMoreMediaData:Bool {get}
 func appendFrame(_ frame:Int)->Bool
 func markAsFinished()
 func finishWriting(_ completion:@escaping ()->Void)
 func cancelWriting()
}
private final class AVWarmWriter:WarmWriter {
 private let writer:AVAssetWriter
 private let input:AVAssetWriterInput
 private let adaptor:AVAssetWriterInputPixelBufferAdaptor
 private let pool:CVPixelBufferPool
 var status:AVAssetWriter.Status {writer.status}
 var isReadyForMoreMediaData:Bool {input.isReadyForMoreMediaData}
 init?(at url:URL) {
  guard let writer=try? AVAssetWriter(outputURL:url,fileType:.mp4) else{return nil}
  let input=AVAssetWriterInput(mediaType:.video,outputSettings:[AVVideoCodecKey:AVVideoCodecType.h264,AVVideoWidthKey:32,AVVideoHeightKey:32])
  guard writer.canAdd(input) else{return nil}
  let attrs:[String:Any]=[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,kCVPixelBufferWidthKey as String:32,kCVPixelBufferHeightKey as String:32,kCVPixelBufferCGImageCompatibilityKey as String:true,kCVPixelBufferCGBitmapContextCompatibilityKey as String:true]
  let adaptor=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:input,sourcePixelBufferAttributes:attrs)
  writer.add(input)
  guard writer.startWriting(),let pool=adaptor.pixelBufferPool else{writer.cancelWriting();return nil}
  writer.startSession(atSourceTime:.zero)
  self.writer=writer;self.input=input;self.adaptor=adaptor;self.pool=pool
 }
 func appendFrame(_ frame:Int)->Bool {
  var buffer:CVPixelBuffer?
  guard CVPixelBufferPoolCreatePixelBuffer(nil,pool,&buffer)==kCVReturnSuccess,let buffer else{return false}
  CVPixelBufferLockBaseAddress(buffer,[])
  if let base=CVPixelBufferGetBaseAddress(buffer) {memset(base,0,CVPixelBufferGetBytesPerRow(buffer)*32)}
  CVPixelBufferUnlockBaseAddress(buffer,[])
  return adaptor.append(buffer,withPresentationTime:CMTime(value:Int64(frame),timescale:30))
 }
 func markAsFinished(){input.markAsFinished()}
 func finishWriting(_ completion:@escaping ()->Void){writer.finishWriting(completionHandler:completion)}
 func cancelWriting(){writer.cancelWriting()}
}
final class WarmupToken {
 private let lock=NSLock()
 private var value=false
 var cancelled:Bool {lock.lock();defer{lock.unlock()};return value}
 func cancel(){lock.lock();value=true;lock.unlock()}
 let finishGroup=DispatchGroup()
}
enum ProgramRoute:String,CaseIterable {
 case obs="OBS",srt="SRT",ndi="NDI"
}
// Called on the pacing queue under the feed lock. Only the last five
// losses can affect the two thresholds, even after a long stall.
struct OutputPressure {
 private var recent=[TimeInterval]()
 private(set) var warning:TimeInterval=0,critical:TimeInterval=0
 mutating func record(_ count:Int,at now:TimeInterval) {
  guard count>0 else{return}
  recent.removeAll {now-$0>=1}
  recent.append(contentsOf:repeatElement(now,count:min(count,5)))
  if recent.count>5 {recent.removeFirst(recent.count-5)}
  if recent.count>=2 {warning=now+5}
  if recent.count>=5 {critical=now+5}
 }
}

final class LocalFeed {
 private(set) var bridge:Process?
 private let bridgeDone=DispatchSemaphore(value:0)
 private let shutdownGroup=DispatchGroup()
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
 // Encoded packets only. The serial delivery queue never waits on the encoder.
 private let delivery=DispatchQueue(label:"rewind.playout",qos:.userInitiated)
 private let space=DispatchSemaphore(value:20)
 private var queuedPackets=0,peakPackets=0,failedPackets=0
 var deliveryStats:(pending:Int,peak:Int,failed:Int) {
  lock.lock();defer {lock.unlock()}
  return (queuedPackets,peakPackets,failedPackets)
 }
 private let sampling=NSLock()
 private var refreshPending=false
 private var preparedAt:TimeInterval=0
 // Only accessed under sampling. At most four future slots plus up to sixteen overdue during writer stalls.
 private var reserve:[(slot:Int,time:CMTime,buffer:CVPixelBuffer,stamp:Double)]=[]
 private var maxAge:TimeInterval=0
 private(set) var peakAgeMS=0
 private var lastCompletion:TimeInterval=0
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
 // Lock protects cut requests and generation.
 private var cutPending=false,cutToBlack=false
 private var generation=0
 private var resetFrame=false
 private var discarded=0
 private var completed=0
 private var startupLoss=0
 private(set) var starting=true
 private(set) var startupSkipped=0
 private(set) var written=0
 // Sender-side only. Excludes warm-up and writes still in flight.
 var lossSummary:String {
  guard written>=fps/4 else{return "Aguardando saída"}
  let events=max(0,skipped-startupSkipped)
  return "Emissor após partida: \(events) ocorrências de atraso ou fila cheia · recepção não medida"
 }
 private var expired=0
 private(set) var expiredSlots=0
 private var late=0
 private var full=0
 private var clock:DispatchSourceTimer?
 private var warmItem:AVPlayerItem?
 private var warmStatus:NSKeyValueObservation?
 private var warmTimeout:DispatchWorkItem?
 private var warmMuted:Bool?
 private var warmPending=false
 private var warmGeneration=0
 private var warmURL:URL?
 private var warmToken:WarmupToken?
 private let warmWork=DispatchGroup()
 private let warmCleanup=DispatchGroup()
 private var closing=false
 private var native:ProgramEncoder?
 var nativeActive:Bool {native != nil}
 private var pending=0,limit=2,stable=0
 private(set) var backlog=0,peak=0
 private var highWater=0
 private var pressureUntil:TimeInterval=0
 var overloaded:Bool {ProcessInfo.processInfo.systemUptime < pressureUntil}
 private var pressure=OutputPressure()
 private var warmDeadline:TimeInterval=0
 private(set) var criticalUntil:TimeInterval=0
 var critical:Bool {ProcessInfo.processInfo.systemUptime < criticalUntil}
 var status:String {
  let state=starting ? "Aquecendo":critical ? "Crítico":overloaded ? "Sobrecarga":"Normal"
  let mode=nativeActive ? "VT":destination=="NDI" ? "NDI":"FFmpeg"
  let packets=deliveryStats
  let detail=packets.peak>0 ? " · entrega \(packets.pending)":""
  return "\(mode) · \(state) · fila \(backlog)"+detail
 }
 private(set) var replaced=0
 deinit {
  warmToken?.cancel()
  if let warmURL {DispatchQueue.global(qos:.utility).async {try? FileManager.default.removeItem(at:warmURL)}}
 }
 func waitForWarmupForTesting(timeout:TimeInterval=2)->Bool {
  let end=ProcessInfo.processInfo.systemUptime+timeout
  while ProcessInfo.processInfo.systemUptime<end {
   let workDone=warmWork.wait(timeout:.now()) == .success
   let cleanupDone=warmCleanup.wait(timeout:.now()) == .success
   let writerDone=warmToken?.finishGroup.wait(timeout:.now()) != .timedOut
   if workDone && cleanupDone && writerDone {return true}
   RunLoop.current.run(until:Date().addingTimeInterval(0.002))
  }
  return false
 }
 init(fullHD:Bool=false){
  limit=fullHD ? 3:2
  width=fullHD ? 1920:1280; height=fullHD ? 1080:720; fps=fullHD ? 60:30
  black=Data(count:width*height*4)
 }
 private var last:CVPixelBuffer?
 private var packed=Data()
 var stopped=false
 var onFailure:((String)->Void)?
 private let context=CIContext(options:[.cacheIntermediates:false])
 func start(_ player:AVPlayer,executable:URL,route:ProgramRoute = .obs,host:String="127.0.0.1",port:Int=9000)throws{
  guard !stopped, clock == nil else {throw CocoaError(.executableLoad)}
  process.executableURL=executable
  nv12 = route != .ndi && fps==60
  if nv12 {
   black=Data(repeating:16,count:width*height)
   black.append(Data(repeating:128,count:width*height/2))
  }
  let encoder = fps==60 ? ["h264_videotoolbox","-realtime","1","-allow_sw","1","-bf","0","-b:v","14M"]:["libx264","-preset","ultrafast","-tune","zerolatency","-crf","18"]
  process.arguments=["-nostdin","-v","error","-probesize","32","-analyzeduration","1","-f","rawvideo","-pix_fmt",nv12 ? "nv12":"bgra","-s","\(width)x\(height)","-framerate","\(fps)","-use_wallclock_as_timestamps","1","-i","pipe:0","-fps_mode","cfr","-r","\(fps)","-an","-c:v"]+encoder+["-pix_fmt",nv12 ? "nv12":"yuv420p","-g","\(fps/2)","-flush_packets","1","-f","mpegts","udp://127.0.0.1:19736?pkt_size=1316"]
  if route != .ndi && executable.lastPathComponent=="ffmpeg" && ProcessInfo.processInfo.environment["RW_RAW_OUTPUT"] != "1" {
   native=ProgramEncoder(width:width,height:height,fps:fps)
   if native != nil {
    nv12=true
    process.arguments=["-nostdin","-v","error","-probesize","32768","-analyzeduration","1","-f","h264","-framerate","\(fps)","-i","pipe:0","-an","-c:v","copy","-bsf:v","setts=ts=N/(\(fps)*TB):duration=1/(\(fps)*TB)","-flush_packets","1","-f","mpegts","udp://127.0.0.1:19736?pkt_size=1316"]
   }
  }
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
   relay.terminationHandler={ [weak self,bridgeDone] _ in
    bridgeDone.signal()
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
  if player.currentItem == nil {
   if Thread.isMainThread {beginWarmup(player)} else {DispatchQueue.main.async { [weak self,weak player] in
    guard let self,let player,!self.stopped,player.currentItem == nil else{return};self.beginWarmup(player)
   }}
  }

  let interval=1/Double(fps)
  // One media clock. Main only binds player items and publishes counters.
  warmDeadline=ProcessInfo.processInfo.systemUptime+4
  tick(player)
  let source=DispatchSource.makeTimerSource(flags:.strict,queue:DispatchQueue(label:"rewind.pacing",qos:.userInteractive))
  let origin=CACurrentMediaTime()
  let buffered = fps==60 && ((route == .obs && nativeActive) || (route == .ndi && ndiCue))
  let requested=Int(ProcessInfo.processInfo.environment["RW_PLAYOUT_FRAMES"] ?? "0") ?? 0
  let depth=buffered && route == .obs ? min(16,max(0,requested)):0
  playoutDepth=depth
  var recoveryStart:Int?
  var sentSlot=0
  var slot=0
  source.setEventHandler { [weak self] in
   guard let self,let source=self.clock else{return}
   let ticks=max(1,Int(source.data))
   slot+=ticks
   if buffered {
    // A stalled writer leaves sampling active. Retain up to 267 ms of
    // overdue slots only until the backlog drains. Timer stalls alone
    // cannot recover beyond the four samples collected in advance.
    // Fall back to the normal bound after half a second even if the
    // writer stays busy. Rearm only once the sender catches up.
    let recovering=recoveryStart.map {slot-$0<=self.fps/2} ?? false
    let oldest=slot-1-(recovering ? max(12,depth):4)
    self.lock.lock()
    if sentSlot<oldest {
     self.expired+=oldest-sentSlot
     sentSlot=oldest
    }
    let count=min(slot-sentSlot,self.pending==0 ? 2:1)
    self.lock.unlock()
    for index in 0..<count {
     self.selectSample(slot:sentSlot+1,origin:origin,interval:interval)
     let due=depth==0 ? nil:origin+Double(sentSlot+1+depth)*interval
     if !self.sendFrame(missed:index==0 ? ticks-1:0,due:due,depth:depth) {
      if recoveryStart==nil {recoveryStart=slot}
      break
     }
     sentSlot+=1
    }
    if sentSlot==slot {recoveryStart=nil}
    self.prefetch(slot:slot,origin:origin,interval:interval)
   } else {
    self.sendFrame(missed:ticks-1)
    self.prepareNext(deadline:origin+Double(slot+1)*interval)
   }
   self.lock.lock()
   let request = !self.refreshPending && !self.closing
   self.refreshPending=true
   self.lock.unlock()
   if request {DispatchQueue.main.async { [weak self] in self?.tick(player) }}
  }
  clock=source
  source.schedule(deadline:.now()+interval,repeating:interval,leeway:.microseconds(250))
  source.resume()
 }
 // Worker only. A failed H.264 chain cannot accept more submissions.
 private var encoderFailed=false,needsKey=false
 private var cutNumber=0
 // Experimental NDI timing stays opt-in while blocked-writer cuts are tested.
 private let ndiCue=ProcessInfo.processInfo.environment["RW_NDI_CUE"]=="1"
 private var onPrimed:((Int,Bool)->Void)?
 private(set) var playoutDepth=0
 // Both direct OBS rates look ahead. Prime while paused before advancing.
 var primeDirectOBS:Bool {playoutDepth==0 && nativeActive && destination==ProgramRoute.obs.rawValue}
 var needsCue:Bool {playoutDepth>0 || primeDirectOBS || (ndiCue && fps==60 && destination==ProgramRoute.ndi.rawValue)}
 // Main queue only. Bind the new tap while paused and allow the worker
 // to prime the opening picture before advancing the media clock.
 func cue(_ player:AVPlayer,item:AVPlayerItem,failed:@escaping ()->Void = {},ready:@escaping ()->Void = {}){
  cancelWarmup(player)
  player.pause()
  player.replaceCurrentItem(with:item)
  tick(player)
  // Wait for this cut only. Unrelated queued frames do not gate play.
  lock.lock();let number=cutNumber;lock.unlock()
  onPrimed={ [weak self,weak player,weak item] completed,success in
   guard let self,completed==number else{return}
   self.onPrimed=nil
   guard let item,player?.currentItem === item else{return}
   if success {ready()} else {failed()}
  }
  // Only a completed write can release the media clock.
  DispatchQueue.main.asyncAfter(deadline:.now()+2.0){[weak self] in
   self?.onPrimed?(number,false)
  }
 }
 private func tick(_ player:AVPlayer){
  guard !stopped,process.isRunning else{return}
  lock.lock()
  refreshPending=false
  peakAgeMS=Int(maxAge*1000)
  let lastWrite=lastCompletion
  starting=completed<fps/4;startupSkipped=startupLoss;written=completed
  backlog=max(0,pending-1);peak=highWater
  pressureUntil=pressure.warning;criticalUntil=pressure.critical
  expiredSlots=expired;lateIntervals=late;queueFull=full;replaced=discarded
  lock.unlock()
  let now=ProcessInfo.processInfo.systemUptime
  if starting && now>warmDeadline {
   stop();onFailure?("Tempo esgotado ao preparar a saída");return
  }
  if !starting && lastWrite>0 && now-lastWrite>4 {
   stop();onFailure?("Saída bloqueada por mais de 4 s");return
  }
  if warmPending && player.currentItem != nil {cancelWarmup(player)}
  if let warm=warmItem,player.currentItem !== warm {cancelWarmup(player)}
  if warmItem == nil && !warmPending && (attached !== player.currentItem || (tap != nil && player.currentItem==nil)) {
   bindItem(player.currentItem)
  }
 }
 // Stop sampling before AVPlayer invalidates the outgoing item's clock.
 func clearProgram(){
  cancelWarmup(bridgePlayer)
  if tap != nil || attached != nil {bindItem(nil)}
 }
 private weak var bridgePlayer:AVPlayer?
 private func beginWarmup(_ player:AVPlayer){
  guard warmItem == nil,!warmPending,player.currentItem == nil else{return}
  bridgePlayer=player;warmPending=true;warmGeneration &+= 1
  let generation=warmGeneration
  let url=FileManager.default.temporaryDirectory.appendingPathComponent("rewind-warm-\(UUID().uuidString).mp4")
  warmURL=url
  let token=WarmupToken();warmToken=token
  let deadline=ProcessInfo.processInfo.systemUptime+0.5
  warmWork.enter()
  DispatchQueue.global(qos:.utility).async { [weak self,weak player] in
   let result=Self.makeWarmMovie(at:url,token:token,deadline:deadline)
   DispatchQueue.main.async {
    defer{self?.warmWork.leave()}
    guard let self,let player,self.warmPending,self.warmGeneration==generation else {self?.removeWarmFile(url);return}
    self.warmPending=false
    guard result,player.currentItem == nil else {self.removeWarmFile(url);if self.warmURL==url {self.warmURL=nil};return}
    let item=AVPlayerItem(url:url)
    self.warmItem=item;self.warmMuted=player.isMuted;player.isMuted=true
    player.replaceCurrentItem(with:item);player.pause()
    self.warmStatus=item.observe(\.status,options:[.initial,.new]){[weak self,weak player,weak item] observed,_ in
     guard observed.status == .readyToPlay || observed.status == .failed else{return}
     DispatchQueue.main.async { guard let self,let player,let item,self.warmItem === item else{return};self.finishWarmup(player,item:item) }
    }
    let timeout=DispatchWorkItem{[weak self,weak player,weak item] in
     guard let self,let player,let item,self.warmItem === item else{return};self.finishWarmup(player,item:item)
    }
    self.warmTimeout=timeout;DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(500),execute:timeout)
   }
  }
 }
 static func makeWarmMovie(at url:URL,token:WarmupToken,deadline:TimeInterval)->Bool {
  guard !token.cancelled,ProcessInfo.processInfo.systemUptime<deadline else{try? FileManager.default.removeItem(at:url);return false}
  guard let writer=AVWarmWriter(at:url) else{try? FileManager.default.removeItem(at:url);return false}
  return writeWarmMovie(at:url,token:token,deadline:deadline,writer:writer)
 }
 static func writeWarmMovie(at url:URL,token:WarmupToken,deadline:TimeInterval,writer:WarmWriter)->Bool {
  func abort()->Bool {writer.cancelWriting();try? FileManager.default.removeItem(at:url);return false}
  guard !token.cancelled,ProcessInfo.processInfo.systemUptime<deadline else{return abort()}
  for frame in 0..<30 {
   while !writer.isReadyForMoreMediaData {
    if token.cancelled || writer.status != .writing || ProcessInfo.processInfo.systemUptime>=deadline {return abort()}
    Thread.sleep(forTimeInterval:0.001)
   }
   if token.cancelled || writer.status != .writing || ProcessInfo.processInfo.systemUptime>=deadline {return abort()}
   guard writer.appendFrame(frame) else{return abort()}
  }
  writer.markAsFinished();let done=DispatchSemaphore(value:0)
  token.finishGroup.enter()
  writer.finishWriting {
   if token.cancelled || ProcessInfo.processInfo.systemUptime>=deadline {try? FileManager.default.removeItem(at:url)}
   done.signal();token.finishGroup.leave()
  }
  while done.wait(timeout: .now() + .milliseconds(10)) == .timedOut {
   if token.cancelled || ProcessInfo.processInfo.systemUptime>=deadline {return abort()}
  }
  guard !token.cancelled,ProcessInfo.processInfo.systemUptime<deadline,writer.status == .completed else{return abort()}
  return true
 }
 private func removeWarmFile(_ url:URL){
  warmCleanup.enter()
  DispatchQueue.global(qos:.utility).async {try? FileManager.default.removeItem(at:url);self.warmCleanup.leave()}
 }
 private func finishWarmup(_ player:AVPlayer,item:AVPlayerItem){
  guard warmItem === item else{return}
  warmStatus?.invalidate();warmStatus=nil;warmTimeout?.cancel();warmTimeout=nil
  warmItem=nil
  if let muted=warmMuted {player.isMuted=muted};warmMuted=nil
  if player.currentItem === item {player.pause();player.replaceCurrentItem(with:nil)}
  if let url=warmURL {removeWarmFile(url);warmURL=nil}
 }
 private func cancelWarmup(_ player:AVPlayer?){
  guard warmItem != nil || warmPending else{return}
  warmToken?.cancel();warmGeneration &+= 1;warmPending=false
  warmStatus?.invalidate();warmStatus=nil;warmTimeout?.cancel();warmTimeout=nil
  if let player,let muted=warmMuted {player.isMuted=muted}
  if let player,let item=warmItem,player.currentItem === item {player.pause();player.replaceCurrentItem(with:nil)}
  warmItem=nil;warmMuted=nil
  if let url=warmURL {removeWarmFile(url);warmURL=nil}
 }
 private func bindItem(_ item:AVPlayerItem?){
   sampling.lock();defer {sampling.unlock()}
   if let tap {attached?.remove(tap)}
   lock.lock()
   latest=nil;resetFrame=true
   cutNumber &+= 1
   cutPending=clock != nil
   cutToBlack=item==nil
   lock.unlock()
   reserve.removeAll();tap=nil;attached=item
   if let attached {
    let output=AVPlayerItemVideoOutput(pixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:nv12 ? kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange:kCVPixelFormatType_32BGRA])
    attached.add(output);tap=output
   }
 }
 private func selectSample(slot:Int,origin:Double,interval:Double){
  sampling.lock();defer {sampling.unlock()}
  guard let index=reserve.lastIndex(where:{$0.slot<=slot}) else{return}
  let sample=reserve[index]
  if let tap {
   let expected=tap.itemTime(forHostTime:origin+Double(sample.slot)*interval)
   // A seek, pause or speed change can invalidate predictions.
   if !expected.isNumeric || abs(expected.seconds-sample.time.seconds)>0.001 {
    // At natural end the player clock clamps to duration. A predicted
    // sample inside the final output interval is still valid there.
    let duration=attached?.duration.seconds ?? .nan
    let finalSample=expected.isNumeric && duration.isFinite &&
     abs(expected.seconds-duration)<0.001 && sample.time.seconds<duration &&
     sample.time.seconds>=duration-interval
    if !finalSample {
     reserve.removeAll()
     lock.lock();latest=nil;lock.unlock()
     return
    }
   }
  }
  reserve.removeFirst(index+1)
  lock.lock()
  discarded+=index+(latest == nil ? 0:1)
  latest=sample.buffer;preparedAt=sample.stamp
  lock.unlock()
 }
 private func prefetch(slot:Int,origin:Double,interval:Double){
  guard sampling.try() else{return}
  defer {sampling.unlock()}
  guard let tap else{return}
  for target in (slot+1)...(slot+4) {
   if let last=reserve.last,last.slot>=target {continue}
   let time=tap.itemTime(forHostTime:origin+Double(target)*interval)
   guard time.isNumeric,tap.hasNewPixelBuffer(forItemTime:time) else{continue}
   guard let buffer=tap.copyPixelBuffer(forItemTime:time,itemTimeForDisplay:nil) else{continue}
   reserve.append((target,time,buffer,CACurrentMediaTime()))
  }
 }
 // Fetch for the next deadline, keeping only the freshest sample if backed up.
 private func prepareNext(deadline:Double){
  guard sampling.try() else{return}
  defer {sampling.unlock()}
  guard let tap else{return}
  let now=CACurrentMediaTime()
  let time=tap.itemTime(forHostTime:deadline)
  guard time.isNumeric,tap.hasNewPixelBuffer(forItemTime:time),
        let buffer=tap.copyPixelBuffer(forItemTime:time,itemTimeForDisplay:nil) else{return}
  lock.lock()
  if latest != nil {discarded+=1}
  latest=buffer;preparedAt=now
  lock.unlock()
 }
 @discardableResult private func sendFrame(missed:Int,due:Double?=nil,depth:Int=0)->Bool{
  lock.lock()
  guard !closing else {lock.unlock();return false}
  late+=missed
  if completed<fps/4 {startupLoss+=missed}
  // Increase only on pressure, shrink after two quiet seconds.
  let ceiling=fps==60 ? 5:3
  if pending>=limit && limit<ceiling {limit+=1;stable=0}
  if completed>=fps/4 && (missed>0 || pending>=limit) {
   pressure.record(missed+(pending>=limit ? 1:0),at:ProcessInfo.processInfo.systemUptime)
  }
  guard pending<limit else {
   stable=0
   full+=1;if completed<fps/4 {startupLoss+=1}
   lock.unlock();return false
  }
  pending+=1
  highWater=max(highWater,pending-1)
  if pending==1 && missed==0 {
   stable+=1
   if stable>=fps*2 {limit=max(2,limit-1);stable=0}
  } else {stable=0}
  // Hold the last picture until the new item actually has a sample.
  let cut=depth>0 && cutPending && (cutToBlack || latest != nil)
  let buffer=latest,clear=resetFrame && (depth==0 || !cutPending || cut)
  let number=cutNumber
  let firstDirect = depth==0 && cutPending && buffer != nil && needsCue
  if cut || firstDirect {cutPending=false}
  let stamp=preparedAt
  latest=nil;if clear {resetFrame=false}
  worker.async { [self] in
   defer {lock.lock();pending-=1;lock.unlock()}
   if encoderFailed || (needsKey && !cut) {return}
   if cut {needsKey=false}
   if firstDirect {
    lock.lock();let obsolete=closing || cutNumber != number;lock.unlock()
    if obsolete {return}
   }
   if clear {last=nil}
   if let buffer,let normalized=normalize(buffer){last=normalized}
   else if firstDirect || (cut && buffer != nil) {
    DispatchQueue.main.async { [weak self] in self?.onPrimed?(number,false) }
    return
   }
   do {
    guard let writer else {throw CocoaError(.fileWriteUnknown)}
    if let native {
     if let due {
      // Prime the new H.264 chain with the opening still only.
      let extra=cut ? depth:0
      var waiting:[() throws ->Data]=[]
      func cancelCut()throws->Bool {
       lock.lock()
       let shutdown=closing,obsolete=number != cutNumber
       lock.unlock()
       if shutdown {needsKey=true;return true}
       guard obsolete else{return false}
       // Retire outstanding submissions before starting another chain.
       needsKey=true
       for finish in waiting {_ = try finish()}
       return true
      }
      for index in 0...extra {
       let restart=cut && index==0
       // Limit hardware lookahead to three pictures of the same still.
       while cut && waiting.count<3 && index+waiting.count<=extra {
        if try cancelCut() {return}
        waiting.append(try native.submit(last,key:restart && waiting.isEmpty))
       }
       let packet:Data
       if cut {
        let finish=waiting.removeFirst()
        packet=try finish()
        if try cancelCut() {return}
       } else {packet=try native.encode(last)}
       let deadline=due-Double(extra-index)/Double(fps)
       guard space.wait(timeout:.now()+0.5) == .success else{throw CocoaError(.fileWriteUnknown)}
       let sampled=buffer == nil ? nil:stamp
       lock.lock()
       if restart {generation &+= 1}
       let token=generation
       queuedPackets+=1
       peakPackets=max(peakPackets,queuedPackets)
       lock.unlock()
       delivery.async { [self] in
        defer {
         lock.lock();queuedPackets-=1;lock.unlock()
         space.signal()
        }
        lock.lock()
        let stale=token != generation
        lock.unlock()
        if stale {return}
        let delay=deadline-CACurrentMediaTime()
        if delay>0 {Thread.sleep(forTimeInterval:delay)}
        lock.lock()
        let valid=token==generation
        lock.unlock()
        guard valid else{return}
        do {
         try writer.write(contentsOf:packet)
         recordWrite(sampled)
         if restart && sampled != nil {
          DispatchQueue.main.async { [weak self] in self?.onPrimed?(number,true) }
         }
        } catch {
         lock.lock();failedPackets+=1;lock.unlock()
         writeFailed(error)
        }
       }
      }
      return
     }
     let packet=try native.encode(last)
     try writer.write(contentsOf:packet)
    } else {
     // Commit one whole NDI frame at a time. Never truncate a write in flight.
     if destination==ProgramRoute.ndi.rawValue {
      lock.lock();let discard=closing || cutNumber != number;lock.unlock()
      if discard {return}
     }
     let sent=try last.map {try writeFrame($0,to:writer)} ?? false
     if !sent {try writer.write(contentsOf:black)}
    }
    recordWrite(buffer == nil ? nil:stamp)
    if firstDirect {DispatchQueue.main.async { [weak self] in self?.onPrimed?(number,true) }}
   } catch {encoderFailed=true;writeFailed(error)}
  }
  lock.unlock();return true
 }
 private func recordWrite(_ stamp:Double?){
  lock.lock();defer {lock.unlock()}
  completed+=1
  lastCompletion=ProcessInfo.processInfo.systemUptime
  if let stamp {maxAge=max(maxAge,CACurrentMediaTime()-stamp)}
 }
 private func writeFailed(_ error:Error){
  DispatchQueue.main.async {
   guard !self.stopped else{return}
   self.stop();self.onFailure?("Falha ao enviar imagem para "+self.destination+": "+error.localizedDescription)
  }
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
 private func finishChild(_ child:Process,done:DispatchSemaphore,drain:Double){
  guard child.isRunning else{return}
  if drain>0 && done.wait(timeout:.now()+drain) == .success {return}
  guard child.isRunning else{return}
  child.terminate()
  guard done.wait(timeout:.now()+0.3) == .timedOut,child.isRunning else{return}
  let pid=child.processIdentifier
  guard pid>1 else{return}
  if Darwin.kill(pid,SIGKILL) != 0 {
   if errno != ESRCH {NSLog("REWIND: falha ao encerrar processo de saída %d",pid)}
   return
  }
  if done.wait(timeout:.now()+0.2) == .timedOut && child.isRunning {
   NSLog("REWIND: encerramento não confirmado para %d",pid)
  }
 }
 func stop(quitting:Bool=false){
  // Main thread. Keep the quit observer until an earlier Stop has finished.
  if !stopped {
   cancelWarmup(bridgePlayer)
   stopped=true;clock?.cancel()
   if !quitting {onPrimed?(cutNumber,false)}
   onPrimed=nil
   sampling.lock()
   if let tap {attached?.remove(tap)}
   reserve.removeAll();tap=nil;attached=nil
   sampling.unlock()
   lock.lock();closing=true;latest=nil;lock.unlock()
   worker.async{[self] in delivery.sync {try? writer?.close()}}
   DispatchQueue.global(qos:.userInitiated).async(group:shutdownGroup){[self] in
    let drain=quitting ? 0.0:0.5
    finishChild(process,done:encoderDone,drain:drain)
    if let bridge {finishChild(bridge,done:bridgeDone,drain:drain)}
    DispatchQueue.main.async { [self] in
     if let termination {NotificationCenter.default.removeObserver(termination);self.termination=nil}
    }
   }
  }
  // AppKit may exit immediately after the termination notification returns.
  if quitting && shutdownGroup.wait(timeout:.now()+2.3) == .timedOut {
   NSLog("REWIND: tempo esgotado ao fechar a saída")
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
