import SwiftUI
import AVKit

struct Angle:Decodable,Identifiable {
 let id:Int,group:Int,offset:Int,label:String
 func convert(_ i:Int,from c:Clip,to target:Angle,clip:Clip)->Int {
  Int((Double(i*(60/c.fps)+offset-target.offset)*Double(clip.fps)/60).rounded())
 }
}
struct Cut:Codable {
 let id:Int,start:Int,end:Int,speed:Double
 var curve:[Int]?=nil
 var crop:Crop?=nil
 var description:String {
  if let curve {return curve.map(String.init).joined(separator:"→")+"%"}
  return String(format:"%g×",speed)
 }
 // Integrate inverse speed at source-frame centres, then map short runs of frames.
 func ranges(_ fps:Int)->[(CMTimeRange,Int64)] {
  let n=end-start
  var result=[(CMTimeRange,Int64)](),total=0.0,last:Int64=0,first=0
  for i in 0..<n {
   var rate=speed
   if let v=curve {
    let x=(Double(i)+0.5)*2/Double(n),k=Int(x)
    let u=x-Double(k)
    rate=(Double(v[k])+Double(v[k+1]-v[k])*u*u*(3-2*u))/100
   }
   total += 60/Double(fps)/rate
   if i+1==n || (curve != nil && i-first>=2) {
    let next=Int64(i+1==n ? ceil(total)*1000 : (total*1000).rounded())
    let t=CMTime(value:Int64(start+first),timescale:Int32(fps))
    let len=CMTime(value:Int64(i+1-first),timescale:Int32(fps))
    result.append((CMTimeRange(start:t,duration:len),next-last))
    last=next;first=i+1
   }
  }
  return result
 }
}
func movie(_ items:[Cut],_ clips:[Clip]) throws -> (AVMutableComposition,[CMTime]){
 let movie=AVMutableComposition()
 guard let track=movie.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid) else {throw CocoaError(.fileReadUnknown)}
 var points=[CMTime](),segments=[AVCompositionTrackSegment](),cursor=CMTime.zero
 var ids=[Int:CMPersistentTrackID]()
 for item in items {
  guard let c=clips.first(where:{$0.id==item.id}) else {throw CocoaError(.fileReadNoSuchFile)}
  if ids[c.id]==nil {
   let asset=AVURLAsset(url:c.file)
   ids[c.id]=asset.tracks(withMediaType:.video).first?.trackID
  }
  guard let id=ids[c.id] else {throw CocoaError(.fileReadCorruptFile)}
  points.append(cursor)
  for (source,ticks) in item.ranges(c.fps){
   let length=CMTime(value:ticks,timescale:60000)
   segments.append(AVCompositionTrackSegment(url:c.file,trackID:id,sourceTimeRange:source,targetTimeRange:CMTimeRange(start:cursor,duration:length)))
   cursor=CMTimeAdd(cursor,length)
  }
 }
 try track.validateSegments(segments)
 track.segments=segments
 return (movie,points)
}
extension Desk {
 func still(){
  guard let c=selected else{return}
  let seconds=preview.currentTime().seconds*previewSpeed
  if preview.rate>0 && seconds.isFinite {frame=min(c.frames-1,max(0,Int(seconds*Double(c.fps))))}
  preview.pause()
 }
 func anchor(){
  still()
  if let (base,q)=reference,let other=selected,other.id != base.id {
   send("angles",["base":base.id,"other":other.id,"anchor":q,"match":frame,"label":"Câm. \(other.id)"],"Ângulos sincronizados")
  } else if let c=selected {reference=(c,frame);note="Escolha outro lance e marque o mesmo instante"}
 }
 var group:[Angle]{
  guard let a=angles.first(where:{$0.id==selected?.id}) else{return []}
  return angles.filter{$0.group==a.group}
 }
 func switchTo(_ target:Angle){
  guard let c=selected,let from=group.first(where:{$0.id==c.id}),let dest=clips.first(where:{$0.id==target.id}) else{return}
  still()
  func map(_ n:Int)->Int{from.convert(n,from:c,to:target,clip:dest)}
  let pos=map(frame),lo=max(0,map(a)),hi=min(dest.frames,map(b))
  guard pos>=0,pos<dest.frames,lo<hi else {note="Sem imagem correspondente neste ângulo";return}
  choose(dest,Cut(id:dest.id,start:lo,end:hi,speed:speed,curve:curve));seek(pos)
  note="\(target.label) · quadro \(pos)"
 }
 func thumbs(_ c:Clip){
  strip=[];generator?.cancelAllCGImageGeneration()
  let g=AVAssetImageGenerator(asset:AVURLAsset(url:c.file))
  g.appliesPreferredTrackTransform=true
  g.maximumSize=CGSize(width:192,height:108)
  g.requestedTimeToleranceBefore = .zero;g.requestedTimeToleranceAfter = .zero
  generator=g
  DispatchQueue.global(qos:.utility).async { [weak self] in
   var list=[(Int,NSImage)]()
   for i in 0..<min(10,c.frames) {
    let n=i*(c.frames-1)/max(1,min(10,c.frames)-1)
    if let cg=try? g.copyCGImage(at:CMTime(value:Int64(n),timescale:Int32(c.fps)),actualTime:nil) {
     list.append((n,NSImage(cgImage:cg,size:.zero)))
    }
   }
   let result=list
   DispatchQueue.main.async { [weak self] in if self?.generator===g {self?.strip=result} }
  }
 }
 func add(){
  if let c=selected {save(cuts+[Cut(id:c.id,start:a,end:b,speed:curve==nil ? speed:1,curve:curve,crop:crop.zoom>1 ? crop:nil)])}
 }
 func watchKeys(){
  keyMonitor=NSEvent.addLocalMonitorForEvents(matching:.keyDown){[weak self] event in
   guard let self,self.shuttle,event.window?.title=="REWIND",event.modifierFlags.intersection([.command,.control,.option]).isEmpty,!(event.window?.firstResponder is NSTextView),let key=event.charactersIgnoringModifiers?.lowercased() else{return event}
   let row:[UInt16:Int]=[18:1,19:2,20:3,21:4,23:5,22:6,26:7]
   if let digit=row[event.keyCode] ?? Int(key),digit>=1,digit<=7 {
    self.still();self.seek(self.frame+[1,2,3,5,10,15,30][digit-1]*(event.modifierFlags.contains(.shift) ? -1:1));return nil
   }
   guard ["m","i","o","k","a","u","p","h","l","b","0","d","n"].contains(key) else{return event}
   if event.isARepeat{return nil}
   switch key {
   case "m":self.poi()
   case "k":if self.preview.rate>0 {self.still()}else{self.playPreview(1)}
   case "i":self.still();self.a=self.frame;self.b=max(self.b,self.frame+1)
   case "o":self.still();self.b=self.frame+1;self.a=min(self.a,self.frame)
   case "a":self.add()
   case "h":self.seek(self.a)
   case "l":self.seek(self.b-1)
   case "n","d":self.playPreview(key=="d" ? 0.5:1)
   case "u","p":
    let sorted=self.clips.sorted{$0.id<$1.id}
    if let j=sorted.firstIndex(where:{$0.id==self.selected?.id}){
     let next=j+(key=="u" ? -1:1)
     if sorted.indices.contains(next){self.choose(sorted[next])}
    }
   default:self.still()
   }
   return nil
  }
 }
}
extension Console {
 var rampControls:some View{
  VStack(alignment:.leading,spacing:14){
   Text("Curva de velocidade").font(.headline)
   HStack{
    Button("Impacto"){d.curve=[100,25,100]}
    Button("Final"){d.curve=[100,50,25]}
    Button("Constante"){d.curve=nil;d.showCurve=false}
   }
   if let values=d.curve {
    ForEach(0..<3,id:\.self){i in
     HStack{
      Text(["Início","Meio","Fim"][i]).frame(width:42)
      Slider(value:Binding(get:{Double(d.curve?[i] ?? 100)},set:{v in d.curve?[i]=Int(v)}),in:25...100,step:1)
      Text("\(values[i])%").monospacedDigit().frame(width:46)
     }
    }
    Text("A curva será aplicada na fila e no MP4 do programa.").foregroundStyle(.secondary)
   }
   Button("Concluir"){d.showCurve=false}.buttonStyle(.borderedProminent)
  }.padding().frame(width:320)
 }
 var timeline:some View{
  VStack(spacing:6){
   HStack(spacing:10){
    Text("FONTE").labelStyleRW()
    Text(d.selected?.name ?? "Sem lance").lineLimit(1).frame(maxWidth:220,alignment:.leading)
    Spacer()
    if let (base,q)=d.reference {
     Text("Base #\(base.id) · Q \(q)").monospacedDigit()
     Button("Sincronizar aqui"){d.anchor()}.disabled(d.selected?.id==base.id || d.busy)
     Button("Cancelar"){d.reference=nil}
    }else{
     ForEach(d.group){angle in
      Button(angle.label){d.switchTo(angle)}.disabled(angle.id==d.selected?.id)
     }
     Button("Marcar referência"){d.anchor()}.disabled(d.selected==nil)
    }
   }
   if !d.strip.isEmpty {
    HStack(spacing:3){
     ForEach(d.strip.indices,id:\.self){i in
      let entry=d.strip[i]
      Button{d.seek(entry.0)}label:{
       Image(nsImage:entry.1).resizable().scaledToFill().frame(maxWidth:.infinity).frame(height:45).clipped()
        .overlay(alignment:.bottomLeading){Text(" Q \(entry.0) ").font(.caption2).monospacedDigit().background(.black.opacity(0.78))}
        .opacity(entry.0>=d.a && entry.0<d.b ? 1:0.42)
      }.buttonStyle(.plain).accessibilityLabel("Quadro \(entry.0)")
     }
    }.frame(height:45)
   }
  }.padding(.horizontal,10).padding(.vertical,6).background(panel,in:RoundedRectangle(cornerRadius:9))
 }
}
