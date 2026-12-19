import SwiftUI
import AVKit

struct Angle:Decodable,Identifiable {
 let id:Int,group:Int,offset:Int,label:String
 func convert(_ i:Int,from c:Clip,to target:Angle,clip:Clip)->Int {
  Int((Double(i*(60/c.fps)+offset-target.offset)*Double(clip.fps)/60).rounded())
 }
}
struct Cut:Codable,Equatable {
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
    let x=(Double(i)+0.5)*Double(v.count-1)/Double(n),k=Int(x)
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
// Scoped to one composition build. Never retain media across edits or imports.
final class PlanSources {
 struct Metadata {
  let trackID:CMPersistentTrackID
  let naturalSize:CGSize
  let preferredTransform:CGAffineTransform
 }
 private var sources=[URL:Metadata]()
 func video(_ url:URL)throws ->Metadata{
  if let cached=sources[url] {return cached}
  let asset=AVURLAsset(url:url)
  guard let track=asset.tracks(withMediaType:.video).first else {throw CocoaError(.fileReadCorruptFile)}
  let info=Metadata(trackID:track.trackID,naturalSize:track.naturalSize,preferredTransform:track.preferredTransform)
  sources[url]=info
  return info
 }
}
func movie(_ items:[Cut],_ clips:[Clip],sources:PlanSources=PlanSources()) throws -> (AVMutableComposition,[CMTime]){
 let movie=AVMutableComposition()
 guard let track=movie.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid) else {throw CocoaError(.fileReadUnknown)}
 var points=[CMTime](),segments=[AVCompositionTrackSegment](),cursor=CMTime.zero
 for item in items {
  guard let c=clips.first(where:{$0.id==item.id}) else {throw CocoaError(.fileReadNoSuchFile)}
  let id=try sources.video(c.file).trackID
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
  keyMonitor=NSEvent.addLocalMonitorForEvents(matching:[.keyDown,.leftMouseDown]){[weak self] event in
   if event.type == .leftMouseDown {
    guard event.window?.title=="REWIND",event.window?.attachedSheet==nil,
          !event.modifierFlags.intersection([.control,.command]).isEmpty else{return event}
    for view in SelectionArea.Area.visible.allObjects where view.window === event.window && !view.isHiddenOrHasHiddenAncestor {
     if view.bounds.intersection(view.visibleRect).contains(view.convert(event.locationInWindow,from:nil)){
      view.action?();return nil
     }
    }
    return event
   }
   guard let self,event.window?.title=="REWIND",!(event.window?.firstResponder is NSTextView),let key=event.charactersIgnoringModifiers?.lowercased() else{return event}
   guard event.window?.attachedSheet == nil else {return event}
   let mods=event.modifierFlags.intersection([.command,.control,.option])
   if mods == .command && key=="z" {
    return self.handleHistoryKey(redo:event.modifierFlags.contains(.shift),repeating:event.isARepeat) ? nil:event
   }
   guard mods.isEmpty else{return event}
   return self.handleOperatorKey(key,repeating:event.isARepeat,code:event.keyCode,backward:event.modifierFlags.contains(.shift)) ? nil:event
  }
 }
 var operatorKeysEnabled:Bool {
  !showInputs && !showKeys && !showLayout && !showOutput && !renaming && !deleting && !openingVideo && laneIndex==nil
 }
 func handleHistoryKey(redo:Bool,repeating:Bool)->Bool {
  guard operatorKeysEnabled else{return false}
  if !repeating {restoreTimeline(redo:redo)}
  return true
 }
 func handleOperatorKey(_ key:String,repeating:Bool=false,code:UInt16=0,backward:Bool=false)->Bool{
   guard operatorKeysEnabled else{return false}
   if code==51 || code==117 || key=="\u{7f}" || key=="\u{f728}" {
    guard !chosenCuts.isEmpty else{return false}
    if !repeating && !busy {removeChosen()}
    return true
   }
   if ["+","=","-"].contains(key) {
    let defaults=UserDefaults.standard
    let old=defaults.object(forKey:"layout.zoom") as? Double ?? 52
    defaults.set(max(10,min(300,old*(key=="-" ? 0.8:1.25))),forKey:"layout.zoom")
    return true
   }
   let normalized=RWShortcuts.normalize(key)
   if let action=RWShortcuts.actions.first(where:{RWShortcuts.key($0,shuttle:self.shuttle)==normalized}) {
    if repeating && action != "left" && action != "right" {return true}
    switch action {
    case "preview":if preview.rate>0 {still()}else{if frame>=(selected?.frames ?? 1)-1 {seek(0)};playPreview(speed)}
    case "queue":if !busy {if editingCut==nil {add()}else{replaceSelected()}}
    case "toIn":seek(a)
    case "toOut":seek(b-1)
    case "in":self.markIn()
    case "out":self.markOut()
    case "poi":self.poi()
    case "program":self.toggleProgram()
    case "left":self.still();self.seek(self.frame-1)
    case "right":self.still();self.seek(self.frame+1)
    default:break
    }
    return true
   }
   guard self.shuttle else {return false}
   let row:[UInt16:Int]=[18:1,19:2,20:3,21:4,23:5,22:6,26:7]
   if let digit=row[code] ?? Int(key),digit>=1,digit<=7 {
    self.still();self.seek(self.frame+[1,2,3,5,10,15,30][digit-1]*(backward ? -1:1));return true
   }
   guard ["u","p","b","0","d","n"].contains(key) else{return false}
   if repeating{return true}
   switch key {
   case "n","d":self.playPreview(key=="d" ? 0.5:1)
   case "u","p":
    let sorted=self.clips.sorted{$0.id<$1.id}
    if let j=sorted.firstIndex(where:{$0.id==self.selected?.id}){
     let next=j+(key=="u" ? -1:1)
     if sorted.indices.contains(next){self.pickSource(sorted[next],false)}
    }
   default:self.still()
   }
   return true
 }
}
extension Console {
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
       Color.black.frame(maxWidth:.infinity).frame(height:stripHeight)
        .overlay{Image(nsImage:entry.1).resizable().scaledToFill()}.clipped()
        .overlay(alignment:.bottomLeading){Text(" Q \(entry.0) ").font(.caption2).monospacedDigit().background(.black.opacity(0.78))}
        .opacity(entry.0>=d.a && entry.0<d.b ? 1:0.42)
      }.buttonStyle(.plain).accessibilityLabel("Quadro \(entry.0)")
     }
    }.frame(height:stripHeight)
   }
  }.padding(.horizontal,10).padding(.vertical,6).background(panel,in:RoundedRectangle(cornerRadius:3))
 }
}

// Shared preferences are read on each key event, so edits apply immediately.
enum RWShortcuts {
 static let actions=["in","out","poi","program","left","right","preview","queue","toIn","toOut"]
 static let labels=["Entrada","Saída","POI","Reproduzir PGM","Quadro anterior","Quadro seguinte","Reproduzir PVW","Adicionar / aplicar","Ir à entrada","Ir à saída"]
 static let defaults=["i","o","p","space","left","right","k","a","h","l"]
 static func normalize(_ value:String)->String {
  switch value {
  case " ":return "space"
  case "\u{f702}":return "left"
  case "\u{f703}":return "right"
  default:return value.lowercased().trimmingCharacters(in:.whitespacesAndNewlines)
  }
 }
 static func key(_ action:String,shuttle:Bool)->String {
  let index=actions.firstIndex(of:action)!
  return UserDefaults.standard.string(forKey:"rw.shortcut."+action) ?? (action=="poi" && shuttle ? "m":defaults[index])
 }
}
private typealias ShortcutValue<T> = SwiftUI.State<T>
private struct RWShortcutEditor:View {
 @Environment(\.dismiss) private var dismiss
 @ShortcutValue private var values=RWShortcuts.actions.map{RWShortcuts.key($0,shuttle:false)}
 @ShortcutValue private var message=""
 private var valid:Bool {
  let keys=values.map{RWShortcuts.normalize($0)}
  let reserved=["u","b","0","d","n","1","2","3","4","5","6","7"]
  return Set(keys).count==keys.count && keys.enumerated().allSatisfy{ index,key in
   !reserved.contains(key) && (!( ["p","m"].contains(key)) || index==2) && (key.count==1 && key.unicodeScalars.allSatisfy{CharacterSet.letters.contains($0)} || ["space","left","right"].contains(key))
  }
 }
 var body:some View {
  VStack(alignment:.leading,spacing:12){
   Text("Atalhos do operador").font(.headline)
   Text("Use uma letra, space, left ou right. Sem modificadores. U, B, D e N ficam reservados ao Shuttle.").font(.caption).foregroundStyle(.secondary)
   ForEach(RWShortcuts.actions.indices,id:\.self){i in
    HStack {Text(RWShortcuts.labels[i]).frame(width:140,alignment:.leading);TextField("Tecla",text:$values[i])}
   }
   if !valid {Text("Conflito ou tecla reservada/inválida. Escolha teclas únicas.").foregroundStyle(.red)}
   Text("No padrão, POI usa P; com Shuttle ativo, M. Uma personalização substitui ambos.").font(.caption)
   Text(message).font(.caption).foregroundStyle(.secondary)
   HStack {
    Button("Restaurar padrão"){
     for action in RWShortcuts.actions {UserDefaults.standard.removeObject(forKey:"rw.shortcut."+action)}
     values=RWShortcuts.defaults;message="Padrões restaurados."
    }
    Spacer()
    Button("Salvar"){
     for (i,action) in RWShortcuts.actions.enumerated(){UserDefaults.standard.set(RWShortcuts.normalize(values[i]),forKey:"rw.shortcut."+action)}
     message="Atalhos salvos."
    }.disabled(!valid)
    Button("Fechar"){dismiss()}
   }
  }.padding(20).frame(width:480)
 }
}
extension Console {
 var shortcutEditor:some View {RWShortcutEditor()}
}

// Catch modified clicks before AppKit translates Control-click into a menu.
// Only visible source rows and timeline clips participate.
struct SelectionArea:NSViewRepresentable {
 let pick:()->Void
 final class Area:NSView {
  static let visible=NSHashTable<Area>.weakObjects()
  var action:(()->Void)?
  override func viewDidMoveToWindow(){
   super.viewDidMoveToWindow()
   if window != nil {Self.visible.add(self)}else{Self.visible.remove(self)}
  }
  override func hitTest(_ point:NSPoint)->NSView? {nil}
 }
 func makeNSView(context:Context)->Area {Area()}
 func updateNSView(_ view:Area,context:Context){view.action=pick}
}
