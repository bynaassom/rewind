import AVFoundation
import SwiftUI
import Metal
struct Crop:Codable,Equatable {
 var zoom=1.0,x=0.5,y=0.5
 func transform(_ source:CGSize,_ output:CGSize)->CGAffineTransform{
  let s=max(output.width/source.width,output.height/source.height)*zoom
  return CGAffineTransform(a:s,b:0,c:0,d:s,tx:(output.width-source.width*s)*x,ty:(output.height-source.height*s)*y)
 }
}
func renderPlan(_ cuts:[Cut],_ clips:[Clip],blend:Bool,motion:Bool=false,wide:Bool=false,shared:Bool=false,fullHD:Bool=false,dipFrames:Int=0,directFPS:Int?=nil,sources:PlanSources=PlanSources())throws ->(AVMutableComposition,[CMTime],AVMutableVideoComposition){
 // Resolve only the IDs used by this plan, preserving first-match semantics.
 var needed=Set(cuts.map(\.id)),selected=[Int:Clip]()
 for clip in clips where needed.remove(clip.id) != nil {
  selected[clip.id]=clip
  if needed.isEmpty {break}
 }
 guard needed.isEmpty else {throw CocoaError(.fileReadNoSuchFile)}
 // A native-rate straight cut has no intermediate samples on the OBS clock.
 let native = directFPS != nil && !motion && dipFrames==0 && cuts.allSatisfy {
  $0.speed==1 && $0.curve==nil && selected[$0.id]?.fps==directFPS
 }
 return try resolvedPlan(cuts,selected,blend:blend && !native,motion:motion,wide:wide,shared:shared,fullHD:fullHD,dipFrames:dipFrames,sources:sources)
}
private func resolvedPlan(_ cuts:[Cut],_ clips:[Int:Clip],blend:Bool,motion:Bool,wide:Bool,shared:Bool,fullHD:Bool,dipFrames:Int,sources:PlanSources)throws ->(AVMutableComposition,[CMTime],AVMutableVideoComposition){
 // Negative values request a source-over cross dissolve. Use the standard
 // compositor: the motion compositor interprets layer two as a temporal pair.
 if dipFrames<0 && cuts.count>1 {
  let (asset,points,video)=try resolvedPlan(cuts,clips,blend:blend,motion:false,wide:wide,shared:shared,fullHD:fullHD,dipFrames:0,sources:sources)
  var result=[AVMutableVideoCompositionInstruction]()
  let original=video.instructions as! [AVMutableVideoCompositionInstruction]
  for j in cuts.indices {
   let ins=original[j]
   guard j>0 else {result.append(ins);continue}
   let duration=CMTimeMinimum(CMTime(value:Int64(dipFrames == Int.min ? Int.max : -dipFrames),timescale:60),CMTimeMinimum(ins.timeRange.duration,original[j-1].timeRange.duration))
   let previous=cuts[j-1],clip=clips[previous.id]!
   let (prior,_)=try movie([previous],clips,sources:sources)
   let source=prior.tracks(withMediaType:.video)[0]
   let track=asset.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid)!
   // Hold the final rendered frame; never replay the outgoing tail.
   let frame=CMTimeMinimum(CMTime(value:1,timescale:60),prior.duration)
   try track.insertTimeRange(CMTimeRange(start:prior.duration-frame,duration:frame),of:source,at:points[j])
   track.scaleTimeRange(CMTimeRange(start:points[j],duration:frame),toDuration:duration)
   let src=try sources.video(clip.file)
   let bounds=CGRect(origin:.zero,size:src.naturalSize).applying(src.preferredTransform)
   let matrix=src.preferredTransform.concatenating(CGAffineTransform(translationX:-bounds.minX,y:-bounds.minY)).concatenating((previous.crop ?? Crop()).transform(bounds.size,video.renderSize))
   let outgoing=AVMutableVideoCompositionLayerInstruction(assetTrack:track)
   outgoing.setTransform(matrix,at:points[j])
   outgoing.setOpacityRamp(fromStartOpacity:1,toEndOpacity:0,timeRange:CMTimeRange(start:points[j],duration:duration))
   let dissolve=AVMutableVideoCompositionInstruction()
   dissolve.timeRange=CMTimeRange(start:points[j],duration:duration)
   dissolve.layerInstructions=[outgoing]+ins.layerInstructions
   result.append(dissolve)
   if duration<ins.timeRange.duration {
    let rest=AVMutableVideoCompositionInstruction()
    rest.timeRange=CMTimeRange(start:points[j]+duration,end:ins.timeRange.end)
    rest.layerInstructions=ins.layerInstructions
    result.append(rest)
   }
  }
  video.instructions=result
  return (asset,points,video)
 }
 let (asset,points)=try movie(cuts,clips,sources:sources)
 let base=asset.tracks(withMediaType:.video)[0]
 let video=AVMutableVideoComposition()
 video.frameDuration=CMTime(value:1,timescale:60)
 video.renderSize=fullHD ? CGSize(width:1920,height:1080):CGSize(width:1280,height:720)
 let next=blend ? asset.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid):nil
 var shifted=[AVCompositionTrackSegment](),instructions=[AVMutableVideoCompositionInstruction]()
 for (j,cut) in cuts.enumerated(){
  let clip=clips[cut.id]!
  let src=try sources.video(clip.file)
  let orientation=src.preferredTransform
  let bounds=CGRect(origin:.zero,size:src.naturalSize).applying(orientation)
  let upright=orientation.concatenating(CGAffineTransform(translationX:-bounds.minX,y:-bounds.minY))
  let matrix=upright.concatenating((cut.crop ?? Crop()).transform(bounds.size,video.renderSize))
  let main=AVMutableVideoCompositionLayerInstruction(assetTrack:base)
  main.setTransform(matrix,at:points[j])
  let ins=AVMutableVideoCompositionInstruction()
  ins.timeRange=CMTimeRange(start:points[j],end:j+1<points.count ? points[j+1]:asset.duration)
  // Fit each half of a dip inside its cut. Preserve all source timestamps.
  let span=ins.timeRange
  let frames=min(max(0,dipFrames),Int((span.duration.seconds*60).rounded())/2)
  let fade=CMTime(value:Int64(frames),timescale:60)
  let entering=frames>0 && j>0,leaving=frames>0 && j+1<cuts.count
  let alphaDip=blend && !motion && (entering || leaving)
  if entering && !alphaDip {main.setOpacityRamp(fromStartOpacity:0,toEndOpacity:1,timeRange:CMTimeRange(start:span.start,duration:fade))}
  if leaving && !alphaDip {main.setOpacityRamp(fromStartOpacity:1,toEndOpacity:0,timeRange:CMTimeRange(start:span.end-fade,duration:fade))}
  func intensity(_ time:CMTime)->Float {
   if entering && time<span.start+fade {return Float((time-span.start).seconds/fade.seconds)}
   if leaving && time>span.end-fade {return Float((span.end-time).seconds/fade.seconds)}
   return 1
  }
  ins.layerInstructions=[main]
  if let next {
   let top=AVMutableVideoCompositionLayerInstruction(assetTrack:next)
   top.setTransform(matrix,at:points[j])
   // Source-over: top + (1-top)*base. Solve for the two opacities
   // at each 60 Hz output sample, including the held last source frame.
   func overlay(_ start:CMTime,_ end:CMTime,hold:Bool=false) {
    if alphaDip && ((entering && start<span.start+fade) || (leaving && end>span.end-fade)) {
     var time=span.start+CMTimeConvertScale(start-span.start,timescale:60,method:.roundTowardPositiveInfinity)
     while time<end {
      let gain=intensity(time)
      let mix:Float=hold ? 0:Float((time-start).seconds/(end-start).seconds)
      let alpha=gain*mix
      top.setOpacity(alpha,at:time)
      main.setOpacity(alpha<1 ? (gain-alpha)/(1-alpha):1,at:time)
      time=time+video.frameDuration
     }
     if entering && start<span.start+fade && end>=span.start+fade && end<span.end && !(leaving && end>=span.end-fade) {main.setOpacity(1,at:end)}
    } else if hold {
     top.setOpacity(0,at:start)
    } else {
     top.setOpacityRamp(fromStartOpacity:0,toEndOpacity:1,timeRange:CMTimeRange(start:start,end:end))
    }
   }
   let one=CMTime(value:1,timescale:Int32(clip.fps))
   var left=cut.end-cut.start,cursor=points[j]
   for (range,ticks) in cut.ranges(clip.fps){
    let target=CMTimeRange(start:cursor,duration:CMTime(value:ticks,timescale:60000))
    cursor=target.end
    let count=Int((range.duration.seconds*Double(clip.fps)).rounded())
    // The overlay is one source frame ahead. Never read beyond the out point.
    let n=min(count,left-1)
    func at(_ k:Int)->CMTime{target.start+CMTime(value:ticks*Int64(k),timescale:60000*Int32(count))}
    if n>0 {
     shifted.append(AVCompositionTrackSegment(url:clip.file,trackID:src.trackID,sourceTimeRange:CMTimeRange(start:range.start+one,duration:CMTimeMultiply(one,multiplier:Int32(n))),targetTimeRange:CMTimeRange(start:at(0),end:at(n))))
     for k in 0..<n {
      overlay(at(k),at(k+1))
     }
    }
    if n<count {
     shifted.append(AVCompositionTrackSegment(url:clip.file,trackID:src.trackID,sourceTimeRange:CMTimeRange(start:range.end-one,duration:one),targetTimeRange:CMTimeRange(start:at(n),end:target.end)))
     overlay(at(n),target.end,hold:true)
    }
    left-=count
   }
   ins.layerInstructions=[top,main]
  }
  instructions.append(ins)
 }
 if let next {try next.validateSegments(shifted);next.segments=shifted}
 if motion && blend {video.customVideoCompositorClass=shared ? SharedMotionRenderer.self:(wide ? MotionRenderer.self:FastMotionRenderer.self)}
 video.instructions=instructions
 return (asset,points,video)
}
extension Desk {
 func exportProgram(){
  do {
   let (asset,_,video)=try renderPlan(cuts,clips,blend:blend,motion:quality>=2,wide:quality==3,shared:quality==4,fullHD:fullHD,dipFrames:dipFrames)
   guard let job=AVAssetExportSession(asset:asset,presetName:AVAssetExportPresetHighestQuality) else{throw CocoaError(.fileWriteUnknown)}
   let url=media.appendingPathComponent(UUID().uuidString+".mp4")
   job.outputURL=url;job.outputFileType = .mp4;job.videoComposition=video
   exporting=true;note="Exportando programa sem áudio…"
   job.exportAsynchronously {
    DispatchQueue.main.async {
     self.exporting=false
     if job.status == .completed {self.note="Programa exportado";NSWorkspace.shared.activateFileViewerSelecting([url])}
     else {self.note=job.error?.localizedDescription ?? "Exportação interrompida"}
    }
   }
  }catch{note=error.localizedDescription}
 }
}
extension Console {
 var framing:some View{
  VStack(alignment:.leading,spacing:12){
   Text(String(format:"Zoom   %.2f×",d.crop.zoom)).bold()
   Slider(value:$d.crop.zoom,in:1...4,step:0.05)
   Text("Esquerda                              Direita")
   Slider(value:$d.crop.x,in:0...1)
   Text("Topo                                       Base")
   Slider(value:$d.crop.y,in:0...1)
   Button("Restaurar quadro"){d.crop=Crop()}
   Text("Use + Fila para guardar este corte.").foregroundStyle(.secondary)
  }.padding().frame(width:260)
 }
}
