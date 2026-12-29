import SwiftUI
import AVKit
import UniformTypeIdentifiers

let home = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/REWIND")
let media = home.appendingPathComponent("sessao")
let violet = Color(red:0.33,green:0.60,blue:0.78)
let panel = Color(red:0.105,green:0.115,blue:0.13)
func stamp(_ s:Int)->String {String(format:"%02d:%02d",s/60,s%60)}
struct Clip:Decodable,Identifiable {
 let id:Int,name:String,fps:Int,frames:Int,url:String,fight:String,round:String
 var start:Int?,end:Int?,tint:Int?,marker:Int?,athlete:String?,highlight:Bool?
 var file:URL {media.appendingPathComponent((url as NSString).lastPathComponent)}
}

struct FightCard: Identifiable, Equatable, Decodable { let id:Int; let title:String; let rounds:[Int] }
struct Run:Equatable,Decodable {var profiles:[String]?;let key:String,seconds:Int,fight:Int,started:Double,expires:Double?;var sync:[Int]?,candidate:[Int]?}
struct FeedHealth:Equatable,Decodable {
 let gaps:Int,ms:Int?,stale:Bool,waiting:Bool
 var alarm:Bool {stale || (!waiting && ms==nil) || gaps>0 || abs(ms ?? 0)>150}
 var label:String {
  if stale {return "SEM QUADROS"}
  if waiting {return "AGUARDANDO"}
  guard let ms else{return "SEM REFERÊNCIA"}
  return String(format:"%+d ms",ms)+" · "+String(gaps)+" lacunas"
 }
}
struct Reply:Decodable {
 var disk:DiskAutonomy?,queue_recovery:QueueRecoveryInfo?,snapshot_id:Int?,restored:Int?,skipped_missing:Int?
 var health:[FeedHealth]?
 var sync_diagnosis:SyncDiagnosisSummary?
 var fights:[FightCard]?
 var athletes:[String]?
 var count:Int?,total_queue:Int?,fight_id:Int?,round_number:Int?,athlete:String?
 var group_id:Int?,clip_id:Int?,skipped:[Int]?
 var ndi:[String]?
 var devices:[String:String]?
 var angles:[Angle]?
 var clips:[Clip]?,queue:[Cut]?,id:Int?,error:String?,live:Bool?,current:String?,runs:[Run]?,free:Double?,warning:String?,url:String?
}
final class Engine {
 let process=Process(),input=Pipe(),output=Pipe()
 let worker=DispatchQueue(label:"rewind.engine")
 func start() throws {
  try FileManager.default.createDirectory(at:home,withIntermediateDirectories:true)
  let runtime=Bundle.main.resourceURL!.appendingPathComponent("runtime")
  process.executableURL=runtime.appendingPathComponent("python3")
  process.arguments=["-S","-B","-u",Bundle.main.resourceURL!.appendingPathComponent("engine/main.py").path]
  process.environment=["PYTHONHOME":runtime.path,"PATH":runtime.path,"REWIND_HOME":home.path,"HOME":NSHomeDirectory(),"LANG":"en_US.UTF-8"]
  process.standardInput=input;process.standardOutput=output
  process.currentDirectoryURL=home
  try process.run()
 }
 func request(_ body:[String:Any],_ done:@escaping(Reply)->Void){
  worker.async { [self] in
   var result=Reply()
   do {
    guard process.isRunning else {throw NSError(domain:"Motor",code:1,userInfo:[NSLocalizedDescriptionKey:"Motor indisponível. Feche outras instâncias do REWIND e reabra o app."])}
    var data=try JSONSerialization.data(withJSONObject:body);data.append(10)
    try input.fileHandleForWriting.write(contentsOf:data)
    var line=Data()
    repeat {
     let chunk=output.fileHandleForReading.availableData
     if chunk.isEmpty {throw CocoaError(.fileReadUnknown)}
     line.append(chunk)
    } while line.last != 10
    result=try JSONDecoder().decode(Reply.self,from:line)
   } catch {result.error=error.localizedDescription}
   let value=result
   DispatchQueue.main.async {done(value)}
  }
 }
 func close(){try? input.fileHandleForWriting.close()}
}
class Delegate:NSObject,NSApplicationDelegate {
 static let engine=Engine()
 func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
 func applicationWillTerminate(_ notification:Notification){Self.engine.close()}
 func applicationDidFinishLaunching(_ notification:Notification){NSApp.activate(ignoringOtherApps:true)}
}
struct Monitor:NSViewRepresentable {
 let player:AVPlayer
 func makeNSView(context:Context)->AVPlayerView{
  let v=AVPlayerView();v.controlsStyle = .none;v.videoGravity = .resizeAspect;v.player=player;return v
 }
 func updateNSView(_ v:AVPlayerView,context:Context){}
}
final class Desk:ObservableObject {
 @Published var crop=Crop(); @Published var showCrop=false; @Published var quality=1; var blend:Bool {quality != 0}; @Published var exporting=false
 @Published var watched=[String](); @Published var fileLabels=[String]()
 var lastBytes=[Int64](),readingFiles=false,fileTicks=0
 @Published var openingVideo=false
 @Published var importError:String?
 @Published var trainingPaths=[String]()
 @Published var ndi=[String]()
 @Published var ndiNames=Array(repeating:"",count:4)
 @Published var networkAudio=Array(repeating:false,count:4)
 @Published var recordingProfile="balanced"
 @Published var ports=["15100","15101","15102","15103"]
 @Published var health=[FeedHealth]()
 func sourceID(_ i:Int)->String {
  let value=channels[i]
  if value == -6,trainingPaths.indices.contains(i) {return "training:"+trainingPaths[i]}
  if value == -5 {return "ndi:"+ndiNames[i]}
  if value == -4 {return "srt:"+ports[i]}
  return value == -3 ? "udp:"+ports[i] : (value<0 ? "":String(value))
 }
 @Published var extra=[-2,-2]
 var channels:[Int]{ [device,second]+extra }
 var countInputs:Int{channels.prefix(while:{$0 != -2}).count}
 func selectInput(_ i:Int,_ value:Int){
  guard !live else{return}
  if !trainingPaths.isEmpty {trainingPaths=[];device = -1;second = -2;extra=[-2,-2];route="Câmera";pgmInput=false}
  networkAudio[i]=false
  if i==0 {device=value} else if i==1 {second=value} else {extra[i-2]=value}
  if i==1 && value == -2 {route="Câmera";extra=[-2,-2]}
  if i==2 && value == -2 {extra[1] = -2}
 }
 func tails(){
  let p=NSOpenPanel();p.allowsMultipleSelection=true;p.canChooseDirectories=false
  p.message="Escolha até 4 vídeos locais ou em volume montado. Últimos "+String(size)+" s de cada arquivo. Sincronize pelos quadros após importar."
  if p.runModal() == .OK {
   guard p.urls.count<=4 else {note="Selecione até quatro vídeos";return}
   send("tails",["paths":p.urls.map{$0.path},"size":size,"fight":fight,"round":round],"Trechos salvos · confira a sincronização")
  }
 }
 @Published var inputs=[String:String]()
 @Published var route="Câmera"
 @Published var pgmInput=false
 @Published var programRoute=ProgramRoute.obs
 @Published var srtHost="127.0.0.1"; @Published var srtPort="9000"
 @Published var chosenCuts=Set<Int>()
 func removeChosen(){
  guard !busy,!chosenCuts.isEmpty else{return}
  save(cuts.enumerated().compactMap{chosenCuts.contains($0.offset) ? nil:$0.element})
 }
 func pickCut(_ i:Int,_ multi:Bool,expected snapshot:[Cut]){
  guard !busy,cuts==snapshot,cuts.indices.contains(i) else{return}
  var next=multi ? chosenCuts:Set<Int>()
  if next.contains(i){next.remove(i)}else{next.insert(i)}
  // A single remaining cut must use Apply, just like a direct click.
  if next.count==1,let remaining=next.first {selectCut(remaining)}
  else {editingCut=nil}
  chosenCuts=next;checked=[]
 }
 func pickSource(_ c:Clip,_ multi:Bool){
  guard !busy else{return}
  chosenCuts=[];editingCut=nil
  if multi {
   if checked.isEmpty,let id=selected?.id,id != c.id {checked.insert(id)}
   if checked.contains(c.id){checked.remove(c.id)}else{checked.insert(c.id)}
  }else{checked=[];choose(c)}
 }
 func trim(_ i:Int,expected x:Cut,left:Bool,value:Int){
  // A save or undo may have replaced this slot while the handle was down.
  guard !busy,cuts.indices.contains(i),cuts[i]==x,let c=clips.first(where:{$0.id==x.id}) else{return}
  var q=cuts
  let lo=left ? min(x.end-1,max(0,value)):x.start
  let hi=left ? x.end:max(lo+1,min(c.frames,value))
  guard lo != x.start || hi != x.end else{return}
  q[i]=Cut(id:x.id,start:lo,end:hi,speed:x.speed,curve:x.curve,crop:x.crop)
  save(q,trimFocus:(i,left))
 }
 @Published var checked=Set<Int>()
 @Published var deleting=false
 var pendingDeletion=Set<Int>()
 func askDelete(_ ids:Set<Int>){
  guard !busy,!ids.isEmpty else{return}
  pendingDeletion=ids;deleting=true
 }
 func deleteConfirmed(){
  guard !pendingDeletion.isEmpty,!busy,guardProgram(.deleteClips(pendingDeletion)) else{return}
  send("delete_clips",["ids":pendingDeletion.sorted()],"Biblioteca atualizada")
 }
 func removeCut(_ i:Int,expected snapshot:[Cut]){
  guard !busy,cuts==snapshot,cuts.indices.contains(i) else{return}
  let order=cuts.indices.filter{$0 != i}
  save(order.map{cuts[$0]},sourceOrder:order)
 }
 func duplicateCut(_ i:Int,expected snapshot:[Cut]){
  guard !busy,cuts==snapshot,cuts.indices.contains(i) else{return}
  var order=Array(cuts.indices)
  order.insert(i,at:i+1)
  save(order.map{cuts[$0]},sourceOrder:order)
 }
 func moveCut(_ from:Int,to target:Int,expected snapshot:[Cut]){
  // Both indices belong to the same rendered track, including the drop target.
  guard cuts==snapshot else{return}
  guard !busy,cuts.indices.contains(from),cuts.indices.contains(target),from != target else{return}
  // Track original positions even when a source occurs more than once.
  var order=Array(cuts.indices)
  let entry=order.remove(at:from)
  order.insert(entry,at:target)
  save(order.map{cuts[$0]},sourceOrder:order)
 }
 private var activeProgramOrigin=ProgramOrigin()
 @Published var diskAutonomy:DiskAutonomy?
 @Published var queueRecovery:QueueRecoveryInfo?
 @Published var queuePlayback=false
 @Published var programProtected=true
 @Published var activeProgramClipIDs=Set<Int>()
 var onAir:Bool {playing || pgm == "Preparando"}
 func programState()->ProgramState {ProgramState(playing:playing,preparing:pgm == "Preparando",queuePlayback:activeProgramOrigin.queuePlayback,protected:programProtected,activeClipIDs:activeProgramOrigin.clipIDs)}
 func guardProgram(_ action:ProgramAction)->Bool {
  if case .block(let msg)=ProgramGuard.evaluate(action,state:programState()){note=msg;return false}
  return true
 }
 @Published var captureHD=false
 @Published var fullHD=false
 @Published var outputStarting=false
 @Published var skippedOutput=0
 @Published var feed:LocalFeed? {
  didSet {
   outputStarting=feed?.starting ?? false
   skippedOutput=feed?.skipped ?? 0
  }
 }
 @Published var showLayout=false; @Published var showKeys=false; @Published var showOutput=false
 @Published var editID:Int?; @Published var title=""; @Published var renaming=false
 @Published var editingCut:Int?
 @Published var laneIndex:Int?; @Published var shape=[100,50,100]
 @Published var showInputs=false
 @Published var sizes=Array(repeating:"1280x720",count:4)
 @Published var rates=Array(repeating:"60",count:4)
 @Published var confirm=false
 @Published var curve:[Int]?
 @Published var angles=[Angle]()
 @Published var reference:(Clip,Int)?
 @Published var strip=[(Int,NSImage)]()
 @Published var shuttle=UserDefaults.standard.bool(forKey:"shuttle") {didSet{UserDefaults.standard.set(shuttle,forKey:"shuttle")}}
 @Published var soloMode=UserDefaults.standard.bool(forKey:SoloOperator.preferenceKey) {didSet{UserDefaults.standard.set(soloMode,forKey:SoloOperator.preferenceKey)}}
 var generator:AVAssetImageGenerator?,keyMonitor:Any?

 @Published var clips=[Clip](); @Published var cuts=[Cut](); @Published var runs=[Run]()
 @Published var athletes=[String]()
 @Published var highlightFilter=HighlightBuildFilter(fight:nil,round:nil,athlete:nil,onlyHighlights:true,speed:1,append:false)
 @Published var showHighlights=false
 @Published var showMulticam=false
 @Published var multicamOrder=[Int]()
 @Published var multicamSpeed=1.0
 @Published var multicamAppend=false
 @Published var multicamUseTrim=true
 @Published var showAthleteEditor=false
 @Published var athleteDraft=""
 @Published private var syncDiagnosisCache:SyncDiagnosisCache?
 var syncDiagnosis:SyncDiagnosisSummary? { syncDiagnosisCache?.visible(for:current,live:live) }
 @Published var live=false; @Published var busy=false; @Published var free=0.0; @Published var current=""; @Published var run=""; @Published var end=0; @Published var follow=true
 @Published var fights=[FightCard(id:1,title:"Luta 1",rounds:[1,2,3]),FightCard(id:2,title:"Luta 2",rounds:[1,2,3])]
 @Published var fight=1; @Published var round=1; @Published var showCards=false; @Published var cardTitle=""; @Published var cardRounds=3; @Published var editingFight:Int?
 @Published var size=5; @Published var fps=60; @Published var device = -1; @Published var second = -2
 @Published var selected:Clip?; @Published var a=0; @Published var b=1; @Published var frame=0; @Published var speed=1.0
 @Published var note="Abrindo biblioteca…"; @Published var pgm="Em espera"; @Published var remaining=0
 let preview=AVPlayer(),program=AVPlayer()
 var inputWindow:NSWindow?;var timer:Timer?,query=false,points=[CMTime](),clean:NSWindow?
 @Published var playing=false
 var active:Run? {runs.first{$0.key==run}}
 init(){
  watchKeys();preview.isMuted=true;program.isMuted=true
  do {try Delegate.engine.start()}catch{note=error.localizedDescription;return}
  send("state",[:],"Pronto")
  timer=Timer.scheduledTimer(withTimeInterval:0.5,repeats:true){[weak self] _ in
   guard let self else{return}
   self.tick()
  }
 }
 func clearSyncDiagnosis(){syncDiagnosisCache=nil}
 func reconcileCardSelection(){
  guard !fights.isEmpty else {return}
  if !fights.contains(where:{$0.id==fight}) {fight=fights[0].id}
  let card=fights.first{$0.id==fight}!
  if !card.rounds.contains(round) {round=card.rounds.first ?? 1}
 }
 func selectFight(_ id:Int){fight=id;reconcileCardSelection()}
 func tagSelected(athlete:String?=nil,highlight:Bool?=nil){
  let ids=checked.isEmpty ? [selected?.id].compactMap{$0}:Array(checked)
  guard let payload=HighlightTagPayload.make(ids:ids,athlete:athlete,highlight:highlight) else{return}
  send("tag_clips",payload,"Clipe(s) atualizado(s)",keepSelection:true)
 }
 func linkedAnglesForSelected()->[MulticamAngle]{
  guard let selected else{return []}
  return MulticamPlan.groupAngles(for:selected.id,from:angles.map{MulticamAngle(id:$0.id,group:$0.group,label:$0.label)},availableClipIDs:Set(clips.map(\.id)))
 }
 func prepareMulticam(){multicamOrder=MulticamPlan.reconcileSelection(multicamOrder,available:linkedAnglesForSelected())}
 func buildMulticam(){
  guard guardProgram(.mutateQueue),let selected else{return}
  let available=linkedAnglesForSelected()
  guard !available.isEmpty else{return}
  let validIDs=Set(available.map(\.id))
  let order=multicamOrder.filter{validIDs.contains($0)}
  let validTrim=multicamUseTrim && a>=0 && a<b && b<=selected.frames
  let request=MulticamSequenceRequest(clipID:selected.id,angles:order,start:validTrim ? a:nil,end:validTrim ? b:nil,speed:multicamSpeed,append:multicamAppend)
  guard let args=request.payload() else{return}
  send("build_multicam",args,"")
 }
 func buildHighlights(){
  guard guardProgram(.mutateQueue) else{return}
  let f=HighlightBuildFilter.reconcile(highlightFilter,fights:fights.map{HighlightFight(id:$0.id,rounds:$0.rounds)},athletes:athletes)
  highlightFilter=f
  send("build_highlights",f.payload(),"")
 }
 func selectRound(_ number:Int){
  if live && busy {return}
  round=number
  if live && !current.isEmpty {send("round",["key":current,"round":number],"Round atualizado")}
 }
 func saveFight(){
  let title=cardTitle.trimmingCharacters(in:.whitespacesAndNewlines)
  if let id=editingFight {
   send("update_fight",["id":id,"title":title.isEmpty ? (fights.first{$0.id==id}?.title ?? "Luta"):title,"rounds":cardRounds],"Card atualizado")
  } else {send("add_fight",["title":title.isEmpty ? NSNull():title as Any,"rounds":cardRounds],"Luta adicionada")}
  showCards=false
 }
 func removeFight(_ id:Int){send("remove_fight",["id":id],"Luta removida")}
 func tick(){
  fileTicks+=1;if fileTicks%4==0 {pollFiles()}
  let warming=feed?.starting ?? false
  if outputStarting != warming {outputStarting=warming}
  if skippedOutput != (feed?.skipped ?? 0) {skippedOutput=feed?.skipped ?? 0}
  if let feed,!feed.process.isRunning {feed.stop();self.feed=nil;note="Falha na saída de programa"}
  if let item=preview.currentItem,item.status == .failed {recoverPreview(item)}
  if let c=selected,preview.rate>0 || preview.currentTime().seconds*previewSpeed>=Double(c.frames)/Double(c.fps) {
   let pos=preview.currentTime().seconds*previewSpeed
   if pos.isFinite {frame=min(c.frames-1,Int(pos*Double(c.fps)))}
  }
  if playing,let item=program.currentItem {
   let seconds=item.duration.seconds-program.currentTime().seconds
   if item.status == .failed {pgm="Falha de reprodução";playing=false;activeProgramClipIDs=[];activeProgramOrigin.end()}
   else if seconds.isFinite {remaining=max(0,Int(ceil(seconds/programRate)));if seconds<0.005 && program.rate==0 {pgm="Fim da fila";playing=false}}
  }
  if !busy && !query && (live || feed != nil || fileTicks%20==0) {send("status")}
 }
 func restoreQueueSnapshot(){
  guard !busy else{return}
  guard (queueRecovery?.count ?? 0)>0 else{return}
  guard guardProgram(.mutateQueue) else{return}
  send("restore_queue",[:])
 }
 func send(_ op:String,_ args:[String:Any]=[:],_ ok:String="",training:[URL]=[],historyStep:HistoryStep = .edit,keepSelection:Bool=false,trimFocus:(index:Int,left:Bool)?=nil,sourceOrder:[Int]?=nil){
  if op=="status" {query=true} else {if busy{return};busy=true;note="Processando…"}
  if op=="import" {still();openingVideo=true;importError=nil;note=training.isEmpty ? "Preparando vídeo completo…":"Preparando prévia do treino…"}
  var body=args;body["op"]=op
  Delegate.engine.request(body){[self] r in
   if op=="status" {query=false} else {busy=false;note=ok}
   if op=="import" {
    openingVideo=false
    if let problem=r.error ?? (r.clips?.contains(where:{$0.id==r.id}) == true ? nil:"O lance não apareceu na biblioteca.") {
     importError=problem;note="Falha ao abrir · lance anterior preservado";return
    }
   }
   if let error=r.error {note=error;return}
   if op=="diagnose_sync" {
    let responseKey=args["key"] as? String ?? ""
    if let diagnosis=r.sync_diagnosis, let cache=SyncDiagnosisCache.accepting(diagnosis,responseKey:responseKey,currentKey:current,live:live) {syncDiagnosisCache=cache}
    return
   }
   if ["add_fight","update_fight","remove_fight"].contains(op) {send("state")}
   if let sources=r.ndi {ndi=sources;note=sources.isEmpty ? "Sem fontes NDI · confira a rede": "NDI · escolha a fonte e o formato"}
   if let devices=r.devices {inputs=devices;device = -1;selectInput(1,-2);pgmInput=false}
   if let cards=r.fights { fights=cards.isEmpty ? []:cards; reconcileCardSelection() }
   if let values=r.athletes { athletes=values; highlightFilter=HighlightBuildFilter.reconcile(highlightFilter,fights:fights.map{HighlightFight(id:$0.id,rounds:$0.rounds)},athletes:athletes) }
   if op=="build_highlights" {
    note=HighlightFeedback.message(count:r.count ?? 0,totalQueue:r.total_queue ?? 0,append:highlightFilter.append)
    showHighlights=false
   }
   if op=="build_multicam" {
    note=MulticamFeedback.message(count:r.count ?? 0,totalQueue:r.total_queue ?? 0,skipped:r.skipped?.count ?? 0,append:args["append"] as? Bool ?? false)
    showMulticam=false
    queuePlayback=false;chosenCuts=[];editingCut=nil;laneIndex=nil;future.removeAll()
   }
   let feeds=r.health ?? [], sessions=r.runs ?? []
   if health != feeds {health=feeds}
   if live != (r.live ?? false) {live=r.live ?? false}
   if free != (r.free ?? 0) {free=r.free ?? 0}
   if current != (r.current ?? "") {current=r.current ?? ""}
   if !live || syncDiagnosisCache?.visible(for:current,live:live) == nil {syncDiagnosisCache=nil}
   if runs != sessions {runs=sessions}
   if op=="start" || active==nil {
    let next=runs.first?.key ?? ""
    if run != next {run=next}
    if !follow {follow=true}
   }
   if op=="start",let modes=sessions.first(where:{$0.key==r.current})?.profiles {
    let labels=["balanced":"Equilibrado","direct":"Direto","intra":"Intra","economy":"Econômico"]
    note=modes.enumerated().map{String("ABCD".prefix($0.offset+1).suffix(1))+" · "+(labels[$0.element] ?? $0.element)}.joined(separator:"   ")
   }
   if follow && end != (active?.seconds ?? 0) {end=active?.seconds ?? 0}
   if let disk=r.disk {diskAutonomy=disk}
   if let recovery=r.queue_recovery {queueRecovery=recovery}
   if op=="restore_queue" {
    queuePlayback=false;chosenCuts=[];editingCut=nil;laneIndex=nil;future.removeAll()
    note=QueueRecoveryPresentation.restoreNote(restored:r.restored ?? 0,skippedMissing:r.skipped_missing ?? 0)
    let restoreMessage=note
    send("state",[:],restoreMessage)
   }
   if let warning=r.warning,!warning.isEmpty {note=warning}
   if let list=r.clips {
    if op=="delete_clips" {
     let remainingIDs=Set(list.map{$0.id})
     checked.formIntersection(remainingIDs)
     pendingDeletion=[];queuePlayback=false;reference=nil
     if cuts != (r.queue ?? []) {
      chosenCuts=[];editingCut=nil;laneIndex=nil
     } else {
      // Stop at the first unreachable edit in each direction.
      func reachable(_ stack:[[Cut]]) -> [[Cut]] {
       guard let i=stack.lastIndex(where:{$0.contains{!remainingIDs.contains($0.id)}}) else{return stack}
       return Array(stack.dropFirst(i+1))
      }
      past=reachable(past);future=reachable(future)
     }
     if let id=selected?.id,!remainingIDs.contains(id) {
      stopObservingPreview();preview.pause();preview.replaceCurrentItem(with:nil)
      generator?.cancelAllCGImageGeneration();generator=nil;strip=[]
      selected=nil;frame=0;a=0;b=1;curve=nil;crop=Crop();speed=1
     }
    }
    if (op=="rename" || op=="label_clips" || op=="tag_clips"),let id=selected?.id {selected=list.first{$0.id==id}}
    if op=="build_highlights" {queuePlayback=false;chosenCuts=[];editingCut=nil;laneIndex=nil;future.removeAll()}
    let nextCuts=r.queue ?? []
    let savedEdit = op=="save" && cuts != nextCuts
    var soleSurvivor:Int?
    // A curve popover targets a queue position, which can now hold another cut.
    if cuts != nextCuts,laneIndex != nil {laneIndex=nil}
    if savedEdit {
     if let order=sourceOrder,order.allSatisfy({cuts.indices.contains($0)}),order.map({cuts[$0]})==nextCuts {
      // A duplicate follows its original. Keep only the original selected.
      var remaining=chosenCuts
      chosenCuts=Set(order.indices.filter{remaining.remove(order[$0]) != nil})
      editingCut=editingCut.flatMap{order.firstIndex(of:$0)}
      if order.count<cuts.count,chosenCuts.count==1,editingCut==nil {
       soleSurvivor=chosenCuts.first
      }
     } else if !keepSelection {editingCut=nil;chosenCuts=[]}
     else if let i=editingCut,cuts.indices.contains(i),nextCuts.indices.contains(i),
             cuts[i].curve != nextCuts[i].curve {
      curve=nextCuts[i].curve;speed=nextCuts[i].speed
     }
     queuePlayback=false
     // Only move the history cursor after the catalog acknowledges the edit.
     switch historyStep {
     case .edit: future.removeAll()
     case .undo: past.removeLast();future.append(cuts)
     case .redo: future.removeLast()
     }
     if historyStep != .undo {
      past.append(cuts)
      if past.count>50 {past.removeFirst()}
     }
    } else if cuts != nextCuts {
     past=[];future=[]
    }
    clips=list;cuts=nextCuts;angles=r.angles ?? [];if op=="angles"{reference=nil}
    // Move preview and selection only after the catalog accepts the trim.
    if let i=soleSurvivor {selectCut(i)}
    else if savedEdit,let focus=trimFocus,cuts.indices.contains(focus.index) {
     let cut=cuts[focus.index]
     selectCut(focus.index)
     seek(focus.left ? cut.start:cut.end-1)
    } else if let clip=list.first(where:{$0.id==r.id}) ?? (selected==nil ? list.first:nil) {
     choose(clip)
     if op=="import" {
      if !training.isEmpty {configureTraining(training)}
      browsing=false
      playPreview(1)
     }
    }
   }
   if ["mark","tails","preview_poi"].contains(op),let id=r.id {
    let queueIDs=cuts.map{$0.id}
    let updatedIDs=SoloOperator.queueAfterMark(currentIDs:queueIDs,soloMode:soloMode,clipID:id,hasClip:clips.contains{$0.id==id},onAir:onAir,busy:busy)
    if updatedIDs != queueIDs,guardProgram(.mutateQueue),let clip=clips.first(where:{$0.id==id}) {
     let start=clip.start ?? 0, end=clip.end ?? clip.frames
     if end>start {save(cuts+[Cut(id:id,start:start,end:end,speed:1)])}
    }
   }
   if op=="export",let url=r.url {NSWorkspace.shared.activateFileViewerSelecting([media.appendingPathComponent((url as NSString).lastPathComponent)])}
  }
 }
 func scrub(_ index:Int,expected snapshot:[Cut],fraction:Double){
  guard !busy,laneIndex==nil,cuts==snapshot,cuts.indices.contains(index) else{return}
  if editingCut != index {selectCut(index)}
  guard editingCut==index,selected?.id==cuts[index].id else{return}
  seek(cuts[index].frameAt(fraction))
 }
 func selectCut(_ index:Int){
  guard !busy,cuts.indices.contains(index),let c=clips.first(where:{$0.id==cuts[index].id}) else{return}
  checked=[];choose(c,cuts[index]);editingCut=index;chosenCuts=[index]
 }
 func openCurve(_ index:Int,expected snapshot:[Cut]){
  guard !busy,laneIndex==nil,cuts==snapshot,cuts.indices.contains(index) else{return}
  let x=cuts[index]
  shape=x.curve ?? Array(repeating:Int(x.speed*100),count:3)
  laneIndex=index
 }
 func changeCurve(_ index:Int,_ values:[Int]?){
  guard laneIndex==index,cuts.indices.contains(index),!busy else{return}
  var q=cuts
  let x=q[index]
  q[index]=Cut(id:x.id,start:x.start,end:x.end,speed:values==nil ? x.speed:1,curve:values,crop:x.crop)
  guard q != cuts else {laneIndex=nil;return}
  save(q,keepSelection:true)
 }
 func replaceSelected(){
  guard let i=editingCut,cuts.indices.contains(i),let c=selected,cuts[i].id==c.id,!busy,a>=0,b>a,b<=c.frames else{return}
  var list=cuts
  list[i]=Cut(id:c.id,start:a,end:b,speed:curve==nil ? speed:1,curve:curve,crop:crop.zoom>1 ? crop:nil)
  save(list,keepSelection:true)
 }
 func choose(_ clip:Clip,_ cut:Cut?=nil){
  editingCut=nil;chosenCuts=[]
  crop=cut?.crop ?? Crop();thumbs(clip);curve=cut?.curve;selected=clip;a=cut?.start ?? clip.start ?? 0;b=cut?.end ?? clip.end ?? clip.frames;speed=cut?.speed ?? 1
  frame=a;refreshCutPreview()
 }
 private var previewFailure:NSObjectProtocol?
 private func stopObservingPreview(){
  if let token=previewFailure {NotificationCenter.default.removeObserver(token);previewFailure=nil}
 }
 deinit {if let keyMonitor {NSEvent.removeMonitor(keyMonitor)};stopObservingPreview()}
 private func recoverPreview(_ item:AVPlayerItem){
  guard item === preview.currentItem,previewFailure != nil,let clip=selected else{return}
  stopObservingPreview()
  let pos=preview.currentTime().seconds*previewSpeed
  let target=pos.isFinite && pos>0 && pos<Double(clip.frames)/Double(clip.fps) ? Int((pos*Double(clip.fps)).rounded()):frame
  preview.pause()
  previewSpeed=1
  preview.replaceCurrentItem(with:AVPlayerItem(url:clip.file))
  seek(target)
  note="Falha na prévia Rust GPU. Prévia pausada no vídeo original."
 }
 var previewSpeed=1.0
 func playPreview(_ rate:Double){
  if quality==4 && previewSpeed != rate {still();refreshCutPreview(rate)}
  preview.playImmediately(atRate:Float(rate/previewSpeed))
 }
 func refreshCutPreview(_ rate:Double=1){
  stopObservingPreview()
  guard let clip=selected else{return}
  let position=frame
  preview.pause()
  previewSpeed=1
  do {
   if quality==4 {
    // Stretch the timeline so a 60 fps source also gets intermediate frames.
    let whole=Cut(id:clip.id,start:0,end:clip.frames,speed:rate)
    let (asset,_,video)=try renderPlan([whole],[clip],blend:true,motion:true,shared:true,fullHD:fullHD)
    let item=AVPlayerItem(asset:asset);item.videoComposition=video
    previewFailure=NotificationCenter.default.addObserver(forName:AVPlayerItem.failedToPlayToEndTimeNotification,object:item,queue:.main){[weak self,weak item] _ in
     if let item {self?.recoverPreview(item)}
    }
    previewSpeed=rate
    preview.replaceCurrentItem(with:item)
   }else{preview.replaceCurrentItem(with:AVPlayerItem(url:clip.file))}
   seek(position)
  }catch{
   preview.replaceCurrentItem(with:AVPlayerItem(url:clip.file));seek(position)
   note="Prévia Rust GPU indisponível: "+error.localizedDescription
  }
 }
 func markIn(){still();a=frame;b=max(b,a+1)}
 func markOut(){still();b=frame+1;a=min(a,frame)}
 func seek(_ n:Int){
  guard let clip=selected else{return}
  preview.pause();frame=max(0,min(n,clip.frames-1))
  preview.seek(to:CMTime(value:Int64(frame)*Int64((1/previewSpeed).rounded()),timescale:Int32(clip.fps)),toleranceBefore:.zero,toleranceAfter:.zero)
 }
 enum HistoryStep {case edit,undo,redo}
 @Published private(set) var past=[[Cut]]()
 @Published private(set) var future=[[Cut]]()
 func restoreTimeline(redo:Bool){
  guard !busy,laneIndex==nil,let target=(redo ? future:past).last else{return}
  save(target,step:redo ? .redo:.undo)
 }
 func save(_ list:[Cut],step:HistoryStep = .edit,keepSelection:Bool=false,trimFocus:(index:Int,left:Bool)?=nil,sourceOrder:[Int]?=nil){
  guard guardProgram(.mutateQueue),!busy,list != cuts else{return}
  send("save",["clips":[],"queue":list.map{x -> [String:Any] in var v:[String:Any]=["id":x.id,"speed":x.speed,"start":x.start,"end":x.end];if let curve=x.curve{v["curve"]=curve};if let c=x.crop{v["crop"]=["zoom":c.zoom,"x":c.x,"y":c.y]};return v}],"Fila salva",historyStep:step,keepSelection:keepSelection,trimFocus:trimFocus,sourceOrder:sourceOrder)
 }
 @Published var programRate=1.0
 @Published var dipFrames=0; @Published var browsing=false
 func toggleCapture(){
  guard !busy,live || watched.isEmpty else{return}
    if live {send("stop",[:],trainingPaths.isEmpty ? "Captura parada":"Treino parado · fontes mantidas")}
    else {
     var args:[String:Any]=["fight":fight,"round":round,"fps":fps,"device":sourceID(0)]
     for i in 0..<4 {args["networkAudio"+String(i)]=networkAudio[i]}
     args["fullHD"]=captureHD;args["profile"]=recordingProfile;args["intra"]=recordingProfile=="intra";args["route"]=route;args["pgm"]=pgmInput;args["names"]=inputs
     for i in 0..<countInputs {args["size"+String(i)]=sizes[i];args["rate"+String(i)]=rates[i]}
     for i in 1..<countInputs {args[["second","third","fourth"][i-1]]=sourceID(i)}
     send("start",args,trainingPaths.isEmpty ? "Captura iniciada":"Treino em execução · confira as fontes em Monitores")
    }
 }
 func toggleProgram(){
  if pgm=="Preparando" {stop();return}
  if points.isEmpty {if !outputStarting {play()}}
  else if playing {program.pause();playing=false;pgm="Congelado"}
  else if pgm=="Fim da fila" {jump(.zero)} else {resume()}
 }
 func takePreview(){
  guard guardProgram(.startPlayback),let c=selected,a>=0,b>a,b<=c.frames,!playing,!busy else{return}
  play([Cut(id:c.id,start:a,end:b,speed:curve==nil ? speed:1,curve:curve,crop:crop.zoom>1 ? crop:nil)])
 }
 func play(_ selection:[Cut]?=nil){
  guard guardProgram(.startPlayback) else{return}
  let cuts=selection ?? self.cuts
  guard !cuts.isEmpty else{return}
  guard feed?.starting != true else {note="Aguarde o aquecimento da saída";return}
  do{
   let level=feed?.critical==true ? 0:feed?.overloaded==true ? min(quality,1):quality
   let (comp,times,video)=try renderPlan(cuts,clips,blend:level != 0,motion:level>=2,wide:level==3,shared:level==4,fullHD:fullHD,dipFrames:dipFrames,directFPS:feed?.primeDirectOBS == true ? feed?.fps:nil)
   if level != quality {note=level==0 ? "Proteção da saída · fila em Original":"Proteção da saída · fila em Fusão"}
   let item=AVPlayerItem(asset:comp);item.videoComposition=video;points=times
   activeProgramOrigin.begin(queuePlayback:selection==nil,clipIDs:Set(cuts.map(\.id)));activeProgramClipIDs=activeProgramOrigin.clipIDs;queuePlayback=selection==nil;programRate=1;remaining=Int(ceil(comp.duration.seconds))
   // The shifted blend track may otherwise start at the next keyframe.
   if comp.tracks(withMediaType:.video).count>1 {item.seek(to:.zero,toleranceBefore:.zero,toleranceAfter:.zero,completionHandler:nil)}
   if let feed,feed.needsCue {
    playing=true;pgm="Preparando"
    feed.cue(program,item:item,failed:{[weak self] in
     guard let self,self.pgm=="Preparando" else{return}
     self.stop()
     self.note="Primeiro quadro não confirmado · replay cancelado"
    }){[weak self] in
     guard let self,self.playing,self.pgm=="Preparando" else{return}
     self.resume()
    }
   } else {program.replaceCurrentItem(with:item);resume()}
  }catch{note="Não foi possível abrir um dos lances"}
 }
 func resume(){playing=true;pgm="Em reprodução";if programRate==1 {program.play()}else{program.rate=Float(programRate)}}
 func nextCut(){
  guard pgm != "Preparando",!points.isEmpty else{return}
  let now=program.currentTime().seconds
  guard now.isFinite else{return}
  if let t=points.first(where:{$0.seconds>now+0.001}) {jump(t)} else {stop()}
 }
 func jump(_ t:CMTime){guard pgm != "Preparando" else{return};program.seek(to:t,toleranceBefore:.zero,toleranceAfter:.zero);resume()}
 func stop(){feed?.clearProgram();program.pause();program.replaceCurrentItem(with:nil);points=[];activeProgramClipIDs=[];activeProgramOrigin.end();programRate=1;playing=false;remaining=0;pgm="Em espera"}
 func output(){
  if clean==nil {
   let w=NSWindow(contentRect:NSRect(x:0,y:0,width:960,height:540),styleMask:[.titled,.closable,.resizable],backing:.buffered,defer:false)
   w.isReleasedWhenClosed=false;w.title="REWIND • Programa";w.backgroundColor = .black
   w.contentView=NSHostingView(rootView:Monitor(player:program).background(Color.black));w.center();clean=w
  }
  clean?.makeKeyAndOrderFront(nil)
 }
 func rustReplay(take:Bool=false,gpu:Bool=false){
  let panel=NSOpenPanel()
  panel.allowedContentTypes=take ? [.json] : [.movie,.mpeg4Movie,.quickTimeMovie]
  panel.message=take ? "Escolha fight.json na pasta da tomada para extrair 5 s por câmera, sem áudio." : "Salvar os últimos 5 s a 50% ao lado do vídeo, sem áudio"
  if gpu {panel.message=(fullHD ? "1080p60 · para vídeos de 60 fps.":"720p30 · para vídeos de 30 fps.")+" Gera quadros sintéticos entre os originais. Use o modo original para analisar golpes."}
  guard panel.runModal() == .OK, let url=panel.url else{return}
  if take && url.lastPathComponent != "fight.json" {note="Escolha o arquivo fight.json";return}
  let job=Process()
  job.executableURL=Bundle.main.resourceURL!.appendingPathComponent("runtime/rwnd")
  job.arguments=gpu ? [fullHD ? "--gpu-hd":"--gpu",url.path] : [url.path]
  let pipe=Pipe()
  job.standardOutput=pipe
  busy=true
  note="Preparando replay…"
  job.terminationHandler={ [weak self] task in
   let message=String(decoding:pipe.fileHandleForReading.readDataToEndOfFile(),as:UTF8.self).trimmingCharacters(in:.whitespacesAndNewlines)
   DispatchQueue.main.async{
    self?.busy=false
    self?.note=message.isEmpty ? "Falha na exportação" : message
    if task.terminationStatus==0{
     let out=take ? String(message.dropFirst("Replay salvo em ".count)) : url.deletingPathExtension().path+"-RWND.mp4"
     NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath:out)])
    }
   }
  }
  do{try job.run()}catch{busy=false;note=error.localizedDescription}
 }
 func load(){
  guard !live else {note="Pare a captura antes de importar o vídeo completo";return}
  let p=NSOpenPanel();p.allowedContentTypes=[.movie,.mpeg4Movie,.quickTimeMovie]
  p.prompt="Abrir na prévia"
  p.message="Importa o vídeo completo em 720p. A saída de programa permanece como está."
  if p.runModal() == .OK,let url=p.url {openVideo(url)}
 }
 func openVideo(_ url:URL,training:[URL]=[]){
  guard !busy else{return}
  guard !live else {note="Pare a captura antes de importar o vídeo completo";return}
  let message=training.isEmpty ? "Vídeo na prévia · ⌘ Return envia ao programa" : "Prévia da câmera A · Iniciar treino grava os vídeos completos em repetição"
  send("import",["path":url.path,"fight":fight,"round":round],message,training:training)
 }
}
extension View {
 func card()->some View {padding(.vertical,3).padding(.horizontal,6).background(panel).overlay(Rectangle().strokeBorder(.white.opacity(0.06)).allowsHitTesting(false))}
 func labelStyleRW()->some View {font(.system(size:11,weight:.bold)).tracking(1.4).foregroundStyle(.secondary)}
}
private typealias EditorState<T> = SwiftUI.State<T>
private struct PanelDivider:View {
 @Binding var value:Double
 let range:ClosedRange<Double>
 let horizontal:Bool
 let factor:Double
 let reset:Double
 let label:String
 @EditorState private var origin:Double?
 @EditorState private var hover=false
 static func adjusted(_ initial:Double,_ delta:Double,_ factor:Double,_ range:ClosedRange<Double>)->Double{
  min(range.upperBound,max(range.lowerBound,initial+delta*factor))
 }
 var body:some View{
  Rectangle().fill(hover || origin != nil ? violet:Color(white:0.052))
   .frame(width:horizontal ? nil:7,height:horizontal ? 7:nil)
   .overlay{Capsule().fill(Color.white.opacity(0.42)).frame(width:horizontal ? 30:2,height:horizontal ? 2:30)}
   .contentShape(Rectangle())
   .onHover{hover=$0}
   .gesture(DragGesture(minimumDistance:1,coordinateSpace:.global).onChanged{drag in
    let start=origin ?? value
    origin=start
    let delta=horizontal ? drag.translation.height:drag.translation.width
    value=Self.adjusted(start,delta,factor,range)
   }.onEnded{_ in origin=nil})
   .onTapGesture(count:2){value=reset}
   .accessibilityLabel(label).help(label+" · arraste ou clique duas vezes para restaurar")
 }
}
extension Cut {
 func frameAt(_ fraction:Double)->Int{
  start+Int((min(1,max(0,fraction))*Double(max(0,end-start-1))).rounded())
 }
}
// Local files only. Two decoders, at most 24 admitted requests, 96 cached images.
final class LibraryThumbnailStore: @unchecked Sendable {
    static let shared = LibraryThumbnailStore()
    private let queue: OperationQueue = {
        let q = OperationQueue()
        q.name = "REWIND.LibraryThumbnail"
        q.maxConcurrentOperationCount = 2
        q.qualityOfService = .utility
        return q
    }()
    private let cache = NSCache<NSString, NSImage>()
    private let lock = NSLock()
    private var admitted = 0

    final class Request: @unchecked Sendable {
        private let lock = NSLock()
        private var cancelled = false
        private var generator: AVAssetImageGenerator?
        func cancel() {
            lock.lock(); cancelled = true; let g = generator; lock.unlock()
            g?.cancelAllCGImageGeneration()
        }
        func install(_ g: AVAssetImageGenerator) -> Bool {
            lock.lock(); defer { lock.unlock() }
            guard !cancelled else { return false }
            generator = g
            return true
        }
        var isCancelled: Bool {
            lock.lock(); defer { lock.unlock() }; return cancelled
        }
    }

    private init() {
        cache.countLimit = 96
        cache.totalCostLimit = 8 * 1024 * 1024
    }

    func image(url: URL, frame: Int, fps: Int,
               completion: @escaping @Sendable (NSImage?) -> Void) -> Request {
        let request = Request()
        enqueue(request, url, frame, fps, completion)
        return request
    }

    private func enqueue(_ request: Request, _ url: URL, _ frame: Int, _ fps: Int,
                         _ completion: @escaping @Sendable (NSImage?) -> Void) {
        guard !request.isCancelled else { return }
        lock.lock()
        guard admitted < 24 else {
            lock.unlock()
            // Defer visible rows when saturated. Cancelled rows stop on the next attempt.
            DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 0.12) { [self] in
                enqueue(request, url, frame, fps, completion)
            }
            return
        }
        admitted += 1
        lock.unlock()
        queue.addOperation { [self] in
            defer { lock.lock(); admitted -= 1; lock.unlock() }
            guard !request.isCancelled, url.isFileURL else { return }
            let values = try? url.resourceValues(forKeys: [.fileSizeKey, .contentModificationDateKey])
            let key = "\(url.path)|\(values?.fileSize ?? -1)|\(values?.contentModificationDate?.timeIntervalSince1970 ?? 0)|\(frame)|\(fps)" as NSString
            var result = cache.object(forKey: key)
            if result == nil {
                let generator = AVAssetImageGenerator(asset: AVURLAsset(url: url))
                generator.appliesPreferredTrackTransform = true
                generator.maximumSize = CGSize(width: 128, height: 72)
                guard request.install(generator) else { return }
                let time = CMTime(seconds: Double(max(0, frame)) / Double(max(1, fps)), preferredTimescale: 60000)
                generator.requestedTimeToleranceBefore = .zero
                generator.requestedTimeToleranceAfter = .zero
                if let cg = try? generator.copyCGImage(at: time, actualTime: nil), !request.isCancelled {
                    let image = NSImage(cgImage: cg, size: NSSize(width: cg.width, height: cg.height))
                    cache.setObject(image, forKey: key, cost: cg.bytesPerRow * cg.height)
                    result = image
                }
            }
            guard !request.isCancelled else { return }
            let delivered = result
            DispatchQueue.main.async { if !request.isCancelled { completion(delivered) } }
        }
    }
}

struct LibraryThumbnail: View {
    let clip: Clip
    var compact=false
    final class Model: ObservableObject {
        @Published var image: NSImage?
        var request: LibraryThumbnailStore.Request?
        func load(_ clip: Clip) {
            request?.cancel()
            image = nil
            request = LibraryThumbnailStore.shared.image(url: clip.file, frame: clip.start ?? 0, fps: clip.fps) { [weak self] result in
                self?.image = result
            }
        }
        deinit { request?.cancel() }
    }
    @StateObject private var model = Model()
    private var identity: String { "\(clip.id)|\(clip.file.path)|\(clip.start ?? 0)|\(clip.fps)" }

    var body: some View {
        ZStack {
            Color(white: 0.08)
            if let image=model.image {
                Image(nsImage: image).resizable().scaledToFill()
            } else {
                Image(systemName: "film").font(.system(size: 14)).foregroundColor(.secondary)
            }
        }
        .frame(width: compact ? 32:64, height: compact ? 18:36).clipped().cornerRadius(3)
        .accessibilityLabel("Miniatura de \(clip.name)")
        .onAppear { model.load(clip) }
        .onChange(of: identity) { _ in model.load(clip) }
        .onDisappear { model.request?.cancel(); model.request = nil }
    }
}

struct Console:View {
 @StateObject var d=Desk()
 @AppStorage("layout.library") var sidebar=235.0
 @AppStorage("layout.row") var rowPadding=6.0
 @AppStorage("layout.right") var rightBin=false
 @AppStorage("layout.strip") var showStrip=true
 @AppStorage("layout.track") var trackHeight=94.0
 @AppStorage("layout.zoom") var scale=52.0
 @AppStorage("layout.stripHeight") var stripHeight=45.0
 @AppStorage("layout.swap") var reverse=false
 @AppStorage("layout.balance") var balance=0.5
 @AppStorage("layout.full") var wideTrack=true
 func keyName(_ action:String)->String {
  let key=RWShortcuts.key(action,shuttle:d.shuttle)
  return ["space":"Espaço","left":"←","right":"→"][key] ?? key.uppercased()
 }
 func rename(_ c:Clip){d.editID=c.id;d.title=c.name;d.renaming=true}
 func preset(_ edit:Bool){
  balance=0.5;sidebar=edit ? 260:210;rowPadding=edit ? 5:7;rightBin=false
  showStrip=edit;trackHeight=edit ? 94:60;wideTrack=edit;reverse=false;scale=edit ? 64:32;stripHeight=edit ? 55:36
 }
 @AppStorage("layout.custom") private var savedLayout=Data()
 @AppStorage("layout.customB") private var secondLayout=Data()
 @AppStorage("layout.slotB") private var slotB=false
 var currentLayout:Data {slotB ? secondLayout:savedLayout}
 struct Layout:Codable {
  let sidebar,rowPadding,trackHeight,scale,stripHeight,balance:Double
  let rightBin,showStrip,reverse,wideTrack:Bool
 }
 func saveLayout(){
  let state=Layout(sidebar:sidebar,rowPadding:rowPadding,trackHeight:trackHeight,scale:scale,stripHeight:stripHeight,balance:balance,rightBin:rightBin,showStrip:showStrip,reverse:reverse,wideTrack:wideTrack)
  if let data=try? JSONEncoder().encode(state){if slotB {secondLayout=data}else{savedLayout=data}}
 }
 func restoreLayout(){
  guard let state=try? JSONDecoder().decode(Layout.self,from:currentLayout) else{return}
  sidebar=state.sidebar;rowPadding=state.rowPadding;trackHeight=state.trackHeight
  scale=state.scale;stripHeight=state.stripHeight;balance=state.balance
  rightBin=state.rightBin;showStrip=state.showStrip;reverse=state.reverse;wideTrack=state.wideTrack
 }
 var layoutControls:some View{
  VStack(alignment:.leading,spacing:14){
   Text("Área de trabalho").font(.headline)
   HStack{Button("Edição"){preset(true)};Button("Replay"){preset(false)}}
   HStack{
    Picker("Perfil",selection:$slotB){Text("A").tag(false);Text("B").tag(true)}.pickerStyle(.segmented).frame(width:110)
    Button(currentLayout.isEmpty ? "Salvar":"Atualizar"){saveLayout()}
    Button("Restaurar"){restoreLayout()}.disabled(currentLayout.isEmpty)
   }
   Toggle("Biblioteca à direita",isOn:$rightBin)
   Toggle("PGM à esquerda",isOn:$reverse)
   Toggle("Miniaturas da fonte",isOn:$showStrip)
   Toggle("Timeline em toda a largura",isOn:$wideTrack)
   Slider(value:$sidebar,in:190...320){Text("Largura da biblioteca")}
   Slider(value:$balance,in:0.32...0.68){Text("Proporção dos monitores")}
   Slider(value:$rowPadding,in:3...14){Text("Altura dos clipes")}
   if showStrip {Slider(value:$stripHeight,in:30...80){Text("Altura das miniaturas")}}
   Slider(value:$trackHeight,in:56...140){Text("Altura da faixa")}
   Button("Concluir"){d.showLayout=false}.keyboardShortcut(.defaultAction)
  }.padding(22).frame(width:420)
 }
 func curvePanel(_ i:Int)->some View{
  VStack(alignment:.leading,spacing:7){
   let cut=d.cuts[i]
   HStack{
    Text("INSPETOR   /   V1").labelStyleRW()
    Spacer()
    Button("Fechar"){d.laneIndex=nil}
   }
   Text("\(i+1)   "+(d.clips.first{$0.id==cut.id}?.name ?? "Clipe")).font(.headline).lineLimit(2)
   Grid(alignment:.leading,horizontalSpacing:18,verticalSpacing:5){
    GridRow{Text("IN / OUT");Text("\(cut.start) – \(cut.end) q")}
    GridRow{Text("Duração");Text(String(format:"%.2f s",seconds(cut)))}
    GridRow{Text("Zoom");Text(String(format:"%.2f×",cut.crop?.zoom ?? 1))}
   }.monospacedDigit()
   Divider()
   HStack{
    Text("CURVA DE VELOCIDADE").labelStyleRW()
    Spacer()
    Button("Reverter"){d.shape=cut.curve ?? Array(repeating:Int(cut.speed*100),count:3)}
   }
   HStack{
    ForEach([25,50,75,100],id:\.self){rate in
     Button("\(rate)%"){d.shape=Array(repeating:rate,count:d.shape.count)}
    }
   }.help("Ajusta todos os pontos. Use Aplicar para salvar.")
   HStack{Button("Impacto"){d.shape=[100,25,100]};Button("Final"){d.shape=[100,50,25]};Button("Constante"){d.changeCurve(i,nil)}}
   Text("Arraste cada ponto para ajustar a velocidade · 25 a 100%").font(.caption)
   GeometryReader{g in
    ZStack(alignment:.topLeading){
     ForEach(0..<4,id:\.self){j in
      Rectangle().fill(Color.white.opacity(0.14)).frame(height:1).offset(y:CGFloat(j)*40)
     }
     graph(d.shape)
     ForEach(d.shape.indices,id:\.self){k in
      let x=g.size.width*CGFloat(k)/CGFloat(d.shape.count-1)
      let y=2+CGFloat(100-d.shape[k])*116/75
      Circle().fill(Color.white).frame(width:10,height:10).padding(6).contentShape(Rectangle())
       .position(x:x,y:y)
       .gesture(DragGesture(minimumDistance:0,coordinateSpace:.named("speed"))
        .onChanged{v in d.shape[k]=min(100,max(25,100-Int(((v.location.y-2)*75/116).rounded())))})
     }
    }.coordinateSpace(name:"speed")
   }.frame(height:120).padding(12).background(Color.black.opacity(0.4))
   HStack(spacing:1){
    ForEach(d.shape.indices,id:\.self){k in
     Text("\(d.shape[k])%").font(.system(size:10,design:.monospaced)).lineLimit(1).minimumScaleFactor(0.65).frame(maxWidth:.infinity)
    }
   }
   HStack{
    Button("− Ponto"){d.shape.remove(at:d.shape.count-2)}.disabled(d.shape.count<=3)
    Button("+ Ponto"){
     let n=d.shape.count
     d.shape.insert((d.shape[n-2]+d.shape[n-1])/2,at:n-1)
    }.disabled(d.shape.count>=9)
    Text("Intervalos iguais").foregroundStyle(.secondary)
   }
   Button("Aplicar ao clipe"){d.changeCurve(i,d.shape)}.buttonStyle(.borderedProminent)
  }.disabled(d.busy).padding(12).frame(width:300)
 }
 func graph(_ values:[Int])->some View{
  GeometryReader{g in
   Path{p in
    let w=g.size.width/CGFloat(values.count-1)
    func y(_ i:Int)->CGFloat{Double(100-values[i])/75*max(0,g.size.height-4)+2}
    p.move(to:CGPoint(x:0,y:y(0)))
    for k in 1..<values.count{
     let mid=w*(CGFloat(k)-0.5)
     p.addCurve(to:CGPoint(x:w*CGFloat(k),y:y(k)),control1:CGPoint(x:mid-w/6,y:y(k-1)),control2:CGPoint(x:mid+w/6,y:y(k)))
    }
   }.stroke(Color.yellow,lineWidth:1.5)
  }
 }
 func seconds(_ x:Cut)->Double{
  let fps=d.clips.first{$0.id==x.id}?.fps ?? 60
  if x.curve==nil {return Double(x.end-x.start)/Double(fps)/x.speed}
  return Double(x.ranges(fps).reduce(Int64(0)){$0+$1.1})/60000
 }
 var multiple:Bool {!NSEvent.modifierFlags.intersection([.command,.control]).isEmpty}
 var swatches:[Color]{[Color(red:0.37,green:0.53,blue:0.66),.cyan,.mint,.yellow,.orange,.pink,.purple]}
 func tint(_ c:Clip)->Color {swatches[min(6,max(0,c.tint ?? 0))]}
 func labels(_ ids:Set<Int>)->some View {
  ForEach(0...6,id:\.self){k in
   Button(["Sem rótulo","Azul","Verde","Amarelo","Laranja","Rosa","Violeta"][k]){
    d.send("label_clips",["ids":ids.sorted(),"tint":k],"Cor atualizada")
   }.disabled(d.busy)
  }
 }
 func trackIDs(_ i:Int)->Set<Int>{
  let indices=d.chosenCuts.contains(i) ? d.chosenCuts:[i]
  return Set(indices.compactMap{d.cuts.indices.contains($0) ? d.cuts[$0].id:nil})
 }
 @GestureState private var trimming:(Int,Bool,Int)?
 func edgeHandle(_ i:Int,_ x:Cut,_ c:Clip,_ width:Double,_ left:Bool)->some View {
  let active=trimming?.0==i && trimming?.1==left
  func frame(_ dx:CGFloat)->Int{
   let delta=Int((dx*Double(x.end-x.start)/width).rounded())
   return left ? min(x.end-1,max(0,x.start+delta)):max(x.start+1,min(c.frames,x.end+delta))
  }
  return ZStack{
   Rectangle().fill(active ? Color.orange:Color.black.opacity(0.4))
   Rectangle().fill(active ? Color.black:Color.white.opacity(0.75)).frame(width:2,height:20)
  }.frame(width:10,height:trackHeight).contentShape(Rectangle())
   .gesture(DragGesture(minimumDistance:1,coordinateSpace:.global)
    .updating($trimming){v,state,_ in if !d.busy,d.cuts.indices.contains(i),d.cuts[i]==x {state=(i,left,frame(v.translation.width))}}
    .onEnded{v in d.trim(i,expected:x,left:left,value:frame(v.translation.width))})
   .help(left ? "Arraste para ajustar IN":"Arraste para ajustar OUT")
 }
 func markers(_ c:Clip,_ cut:Cut,_ width:Double)->some View {
  let marks=d.clips.filter{$0.url==c.url && ($0.marker ?? -1)>=cut.start && ($0.marker ?? -1)<cut.end}
  return ZStack(alignment:.topLeading){
   ForEach(marks){m in
    let pos=Double((m.marker ?? 0)-cut.start)/Double(cut.end-cut.start)
    VStack(spacing:0){
     Image(systemName:"diamond.fill").font(.system(size:9))
     Rectangle().frame(width:1)
    }.foregroundStyle(m.tint==0 ? Color.orange:tint(m)).frame(width:10,height:max(12,trackHeight-44))
     .offset(x:10+pos*(width-30))
   }
  }.frame(width:width,alignment:.leading).allowsHitTesting(false)
 }
 @GestureState private var moving:Int?
 func clipWidth(_ duration:Double)->Double {min(5000,max(158 + max(0,scale-52)*1.5,duration*scale))}
 func destination(_ point:CGPoint)->Int? {
  guard point.y >= -8,point.y <= trackHeight+34,point.x >= -8 else{return nil}
  var edge=0.0
  for (index,cut) in d.cuts.enumerated(){
   edge+=clipWidth(seconds(cut))+2
   if point.x<edge {return index}
  }
  return d.cuts.indices.last
 }
 // Ruler marks use source frames. Playback speed changes the segment width.
 func ruler(_ i:Int,_ cut:Cut,_ snapshot:[Cut],_ width:Double,_ offset:Double)->some View{
  let divisions=max(2,Int(width/70))
  return ZStack(alignment:.topLeading){
   Color.black.opacity(0.28)
   HStack(spacing:0){
    ForEach(0..<divisions,id:\.self){k in
     let frame=cut.frameAt(Double(k)/Double(divisions))
     HStack(spacing:3){
      Rectangle().fill(Color.white.opacity(0.55)).frame(width:1,height:10)
      Text(k==0 ? String(format:"%02d:%02d.%02d",Int(offset)/60,Int(offset)%60,Int(offset*100)%100):String(frame)+"q").font(.system(size:9,design:.monospaced)).lineLimit(1)
     }.frame(maxWidth:.infinity,alignment:.leading)
    }
   }.foregroundStyle(.secondary)
  }.frame(width:width,height:14)
   .overlay(alignment:.bottomLeading){
    Canvas{context,size in
     let n=divisions*5
     for tick in 1..<n where tick%5 != 0{
      let x=size.width*CGFloat(tick)/CGFloat(n)
      context.fill(Path(CGRect(x:x,y:size.height-2,width:1,height:2)),with:.color(.white.opacity(0.38)))
     }
    }.allowsHitTesting(false)
   }.contentShape(Rectangle())
   .gesture(DragGesture(minimumDistance:0).onChanged{v in
    d.scrub(i,expected:snapshot,fraction:v.location.x/width)
   }).help("Início na montagem · arraste para conferir os quadros da fonte no PVW")
 }
 func thumbnailSource(_ clip:Clip,_ cut:Cut)->Clip{
  var source=clip
  source.start=cut.start
  return source
 }
 func segment(_ i:Int,_ x:Cut,_ snapshot:[Cut],_ c:Clip,_ offset:Double,_ duration:Double)->some View{
  let width=clipWidth(duration)
  return VStack(alignment:.leading,spacing:2){
   ruler(i,x,snapshot,width,offset)
   VStack(alignment:.leading,spacing:2){
    HStack(spacing:4){
     let source=thumbnailSource(c,x)
     LibraryThumbnail(clip:source,compact:true).allowsHitTesting(false)
     if width>195 {Image(systemName:"arrow.left.and.right").foregroundStyle(.white)}
     Text("\(i+1)  "+c.name).bold().lineLimit(1)
     Spacer(minLength:0)
    }.frame(height:20).contentShape(Rectangle())
     .onTapGesture{d.pickCut(i,multiple,expected:snapshot)}
     .gesture(DragGesture(minimumDistance:4,coordinateSpace:.named("track"))
      .updating($moving){v,state,_ in if !d.busy {state=destination(v.location)}}
      .onEnded{v in if let target=destination(v.location){d.moveCut(i,to:target,expected:snapshot)}})
     .help("Arraste ↔ até o clipe que ocupa a posição desejada")
    if trackHeight>86 {Text("\(x.start) – \(x.end)   "+x.description).font(.caption2).lineLimit(1)}
    graph(x.curve ?? Array(repeating:Int(x.speed*100),count:3))
     .contentShape(Rectangle())
     .gesture(DragGesture(minimumDistance:0).onChanged{v in
      d.scrub(i,expected:snapshot,fraction:v.location.x/max(1,width-30))
     }).help("Arraste para navegar na fonte")
    HStack(spacing:4){
     Button("↶"){d.moveCut(i,to:i-1,expected:snapshot)}.disabled(i==0).help("Mover à esquerda")
     Button("Curva"){d.openCurve(i,expected:snapshot)}
     Button("＋"){d.duplicateCut(i,expected:snapshot)}.help("Duplicar")
     Button("×"){d.removeCut(i,expected:snapshot)}.help("Remover da montagem")
    }.controlSize(.mini).disabled(d.busy)
   }.padding(.horizontal,15).padding(.vertical,3).frame(width:width,height:trackHeight,alignment:.leading)
    .background(tint(c).opacity(0.33))
    .overlay(alignment:.top){Rectangle().fill(tint(c)).frame(height:2).allowsHitTesting(false)}
    .overlay(alignment:.topLeading){markers(c,x,width).offset(y:22)}
    .overlay(alignment:.leading){edgeHandle(i,x,c,width,true)}
    .overlay(alignment:.trailing){edgeHandle(i,x,c,width,false)}
    .contextMenu{labels(trackIDs(i))}
    .background(SelectionArea{d.pickCut(i,true,expected:snapshot)}.frame(width:width,height:trackHeight))

  }.frame(width:width,alignment:.leading)
   .overlay(alignment:.topLeading){
    if let t=trimming,t.0==i {
     Text((t.1 ? " IN  ":" OUT  ")+String(t.2)+" q ").font(.caption.monospacedDigit()).foregroundStyle(.black).background(Color.orange).allowsHitTesting(false)
    }
   }
   .overlay{if d.chosenCuts.contains(i) {Rectangle().strokeBorder(Color.white,lineWidth:1.5).allowsHitTesting(false)}}
   .overlay(alignment:.leading){
    if d.queuePlayback && d.points.indices.contains(i) {
     TimelineView(.periodic(from:.now,by:1/20.0)){_ in
      let t=d.program.currentTime().seconds-offset
      if t>=0 && t<duration {Rectangle().fill(.red).frame(width:2).offset(x:width*t/duration)}
     }.allowsHitTesting(false)
    }
   }
   .overlay(alignment:.leading){
    if d.editingCut==i,d.frame>=x.start,d.frame<x.end {
     let pos=(width-2)*Double(d.frame-x.start)/Double(max(1,x.end-x.start-1))
     Rectangle().fill(.mint).frame(width:2).offset(x:pos).allowsHitTesting(false)
     Image(systemName:"arrowtriangle.down.fill").font(.system(size:10)).foregroundStyle(.mint)
      .offset(x:min(width-10,max(0,pos-4)),y:-(trackHeight+6)/2).allowsHitTesting(false)
    }
   }
   .overlay{if moving==i {Rectangle().strokeBorder(Color.mint,lineWidth:3).allowsHitTesting(false)}}
 }
 var track:some View{
  let snapshot=d.cuts
  let lengths=snapshot.map{seconds($0)}
  var elapsed=0.0
  let starts=lengths.map{duration in defer{elapsed+=duration};return elapsed}
  return ScrollView(.horizontal){
   LazyHStack(spacing:2){
    ForEach(snapshot.indices,id:\.self){i in
     let x=snapshot[i]
     if let c=d.clips.first(where:{$0.id==x.id}){
      segment(i,x,snapshot,c,starts[i],lengths[i])
     }
    }
   }.coordinateSpace(name:"track")
  }.frame(height:trackHeight+26)
 }
 var screens:some View {
  GeometryReader{g in
   let available=max(1,g.size.width-7)
   let minimum=min(available/2,365.0)
   let left=min(available-minimum,max(minimum,available*balance))
   HStack(alignment:.center,spacing:0){
    Group{if reverse {program}else{preview}}.frame(width:left)
    PanelDivider(value:$balance,range:minimum/available...1-minimum/available,horizontal:false,factor:1/available,reset:0.5,label:"Dividir PVW e PGM")
    Group{if reverse {preview}else{program}}.frame(width:available-left)
   }.frame(height:g.size.height).background(panel)
  }
 }
 var binDivider:some View{
  PanelDivider(value:$sidebar,range:190...320,horizontal:false,factor:rightBin ? -1:1,reset:235,label:"Largura da biblioteca")
 }
 var adjustableTrack:some View{
  VStack(spacing:0){
   PanelDivider(value:$trackHeight,range:56...140,horizontal:true,factor:-1,reset:78,label:"Altura da timeline")
   queue
  }.fixedSize(horizontal:false,vertical:true)
 }
 var workspace:some View {
  HStack(spacing:0){
   if !rightBin && d.laneIndex==nil {library;binDivider}
   VStack(spacing:0){
    if d.browsing {history}else{instant}
    screens
    if showStrip {
     if !d.strip.isEmpty {
      PanelDivider(value:$stripHeight,range:30...80,horizontal:true,factor:-1,reset:45,label:"Altura das miniaturas")
     }
     timeline
    }
    if !wideTrack {adjustableTrack.disabled(d.laneIndex != nil)}
   }
   if let index=d.laneIndex,d.cuts.indices.contains(index){
    ScrollView{curvePanel(index)}.frame(width:300).background(panel)
   }else if rightBin {binDivider;library}
  }
 }

 var instant:some View {
  HStack(spacing:10){
   Text("ÚLTIMOS").labelStyleRW()
   ForEach([5,10,15],id:\.self){n in
    Button(String(n)+" s   ⌥"+String(n/5)){d.poi(n)}
     .keyboardShortcut(KeyEquivalent(Character(String(n/5))),modifiers:.option)
     .disabled(d.busy || (!d.live && d.watched.isEmpty && d.selected==nil))
   }
   Divider().frame(height:18)
   Text(d.selected.map{"Prévia · "+$0.name} ?? "Importe ou marque um lance").lineLimit(1).truncationMode(.middle).foregroundStyle(.secondary)
   Spacer()
   Button("Enviar trecho ao programa"){d.takePreview()}
    .buttonStyle(.borderedProminent).tint(violet)
    .keyboardShortcut(.return,modifiers:.command)
    .disabled(d.selected==nil || d.b<=d.a || d.playing || d.busy || d.outputStarting)
    .help("⌘ Return · reproduz o trecho I/O sem alterar a montagem. Substitui o programa pausado.")
   Button("Histórico"){d.browsing=true}
  }.card()
 }
 var top:some View {
  HStack(spacing:8){
   Image(systemName:"backward.fill").foregroundStyle(violet).font(.headline)
   Text("REWIND").font(.system(size:15,weight:.bold)).tracking(1)
   let snapshot=d.cuts
   let selectedIndex=d.editingCut
   Button("Inspetor"){if let i=selectedIndex {d.openCurve(i,expected:snapshot)}}
    .disabled(d.busy || d.editingCut==nil || d.laneIndex != nil)
   Toggle("Modo Solo",isOn:$d.soloMode).toggleStyle(.switch).controlSize(.small).help("Marca POIs e enfileira automaticamente quando o programa está fora do ar")
   if d.soloMode {
    let ready=SoloOperator.readiness(soloMode:true,hasSelection:d.selected != nil,isQueued:d.selected.map{c in d.cuts.contains{$0.id==c.id}} ?? false,onAir:d.onAir,busy:d.busy)
    Label(ready.nextStep,systemImage:d.onAir ? "dot.radiowaves.left.and.right":"sparkle").font(.caption).foregroundStyle(d.onAir ? Color.red:Color.mint).help(ready.shortcuts)
    Button("Marcar + fila"){d.poi()}.keyboardShortcut("m",modifiers:[.command,.shift]).disabled(d.busy || (!d.live && d.watched.isEmpty && d.selected==nil)).help("⌘⇧M · marcar POI e enfileirar se o programa estiver fora do ar")
   }
   Button("Área de trabalho"){d.showLayout=true};Button("Atalhos"){d.showKeys=true}
   Spacer()
   Circle().fill(d.live ? Color.red:Color.gray).frame(width:8,height:8)
   Text(d.live ? "GRAVANDO":"PARADO").labelStyleRW()
   let diskView=DiskStatusViewData.make(disk:d.diskAutonomy,fallbackFreeGB:d.free)
   Text(diskView.label).monospacedDigit().foregroundStyle(diskView.level == .critical ? .red : diskView.level == .warn ? .orange : .secondary).help(diskView.helpText)
   Toggle("Shuttle",isOn:$d.shuttle).toggleStyle(.switch).controlSize(.small)
   Menu(!d.trainingPaths.isEmpty ? "TREINO · "+String(d.trainingPaths.count):d.watched.isEmpty ? "Fontes e arquivos":"ISO · "+String(d.watched.count)){
    Button("Carregar treino…"){d.trainVideos()}.disabled(d.live || !d.watched.isEmpty)
    if !d.trainingPaths.isEmpty {
     ForEach(d.trainingPaths.indices,id:\.self){i in Text(["A","B","C","D"][i]+" · "+(d.trainingPaths[i] as NSString).lastPathComponent)}
     Text("Iniciar treino grava em repetição · sem áudio")
     Button("Sair do treino · usar simulação"){d.stopTraining()}.disabled(d.live)
    }
    Divider()
    if !d.watched.isEmpty {
     ForEach(d.fileLabels.indices,id:\.self){i in Text(d.fileLabels[i])}
     Button("Desligar acompanhamento"){d.watched=[];d.fileLabels=[];d.lastBytes=[]}
     Divider()
    }
    Button("Acompanhar gravações…"){d.watchISO()}.disabled(d.live || !d.trainingPaths.isEmpty)
    Button("Extrair tomada · 5 s por câmera…"){d.rustReplay(take:true)}.disabled(d.live || d.exporting)
    Button("Interpolar na GPU · 5 s a 50%…"){d.rustReplay(gpu:true)}.disabled(d.live || d.exporting || d.busy)
    Button("Exportar replay · 5 s a 50%…"){d.rustReplay()}.disabled(d.live || d.exporting)
    Button("Importar vídeo completo…"){d.load()}
    Button("ISO / rede · últimos "+String(d.size)+" s…"){d.tails()}.disabled(d.live)
   }.fixedSize().disabled(d.busy)
   Button(d.programRoute.rawValue+(d.feed==nil ? " · ligar":" · desligar")){if d.feed != nil && !d.guardProgram(.changeOutput){return};d.toggleFeed()}.help("Programa sem áudio · configure em Saídas")
   if let feed=d.feed {Text(feed.status).font(.caption).foregroundStyle(feed.overloaded ? Color.orange:Color.secondary).help(feed.lossSummary+" · Pico da fila: \(feed.peak) · pico da coleta à escrita: \(feed.peakAgeMS) ms · proteção aplicada ao iniciar uma nova fila")}
   if d.skippedOutput>0 {Text("⚠ "+String(d.skippedOutput)).foregroundStyle(.orange).help("Partida: \(d.feed?.startupSkipped ?? 0) · após partida: \(max(0,d.skippedOutput-(d.feed?.startupSkipped ?? 0))) · total por causa · temporizador atrasado: \(d.feed?.lateIntervals ?? 0) · fila cheia: \(d.feed?.queueFull ?? 0) · imagens substituídas (à parte): \(d.feed?.replaced ?? 0)")}
   Button("Saída limpa"){d.output()}
  }
 }
 var cardEditor:some View {
  VStack(alignment:.leading,spacing:8){
   Text("CARD DE LUTAS").font(.caption.bold()).foregroundStyle(.secondary)
   ForEach(d.fights){f in HStack{Text("#\(f.id) · \(f.title) · \(f.rounds.count) rounds").lineLimit(1);Spacer()
    Button("Editar"){d.editingFight=f.id;d.cardTitle=f.title;d.cardRounds=f.rounds.count}
    Button(role:.destructive){d.removeFight(f.id)}label:{Image(systemName:"trash")}
   }}
   Divider()
   TextField("Título (opcional)",text:$d.cardTitle).textFieldStyle(.roundedBorder)
   Stepper("\(d.cardRounds) rounds",value:$d.cardRounds,in:1...15)
   HStack{if d.editingFight != nil {Button("Novo"){d.editingFight=nil;d.cardTitle="";d.cardRounds=3}}
    Spacer();Button(d.editingFight == nil ? "Adicionar luta":"Salvar alterações"){d.saveFight()}.disabled(d.busy)}
   Text(d.note).font(.caption).foregroundStyle(.secondary).lineLimit(2)
  }.padding(12).frame(width:320).background(panel)
 }
 var capture:some View {
  HStack(spacing:10){
   Button(d.captureHD ? "Entradas · 1080p":"Entradas…"){d.showInputs=true}.disabled(d.live)
   Text((d.device == -6 ? "TREINO · sem áudio":d.device == -5 ? "NDI":d.device == -4 ? "SRT":d.device == -3 ? "UDP":d.device == -1 ? "SIM":(d.pgmInput ? "PGM":"A"))+(d.countInputs>2 ? " · "+String(d.countInputs)+" fontes":(d.second == -2 ? "":" + "+d.route))).foregroundStyle(violet)
   if d.live && d.countInputs>1 && d.route != "Multiview" {syncMenu}
   Button("Monitores"){d.openInputs()}
   Picker("",selection:$d.fps){Text("30 fps").tag(30);Text("60 fps").tag(60)}.frame(width:88).disabled(d.live)
   Button("Saídas…"){d.showOutput=true}
   Picker("Luta",selection:Binding(get:{d.fight},set:{d.selectFight($0)})){
    ForEach(d.fights){f in Text("#\(f.id) · \(f.title)").tag(f.id)}
   }.frame(maxWidth:150).disabled(d.live)
   Picker("Round",selection:Binding(get:{d.round},set:{d.selectRound($0)})){ForEach(d.fights.first(where:{$0.id==d.fight})?.rounds ?? [],id:\.self){n in Text("R\(n)").tag(n)}}.frame(width:65).disabled(d.busy)
   Button("Card"){d.showCards=true}.popover(isPresented:$d.showCards){cardEditor}
   Spacer()
   Button(d.live ? (d.trainingPaths.isEmpty ? "Parar captura":"Parar treino"):d.trainingPaths.isEmpty ? "Gravar":"Iniciar treino"){
    d.toggleCapture()
   }.buttonStyle(.borderedProminent).tint(.red).disabled(!d.live && !d.watched.isEmpty).help(d.watched.isEmpty ? "Controla a gravação das fontes em disco":"Desligue o acompanhamento ISO antes de gravar")
   Spacer()
   Picker("",selection:$d.size){ForEach([3,5,10,15],id:\.self){v in Text("\(v) s").tag(v)}}.frame(width:80)
   Button(!d.watched.isEmpty ? "◆  POI ISO":d.live ? "◆  Marcar POI":"◆  POI na prévia"){d.poi()}.buttonStyle(.borderedProminent).disabled(!d.live && d.watched.isEmpty && d.selected==nil)
  }.disabled(d.busy).card()
 }
 var history:some View{
  HStack{
   Button("‹ Voltar"){d.browsing=false};Text("HISTÓRICO").labelStyleRW()
   Picker("",selection:$d.run){
    if d.runs.isEmpty {Text("Sem captura").tag("")}
    ForEach(d.runs,id:\.key){r in Text(""+Date(timeIntervalSince1970:r.started).formatted(date:.numeric,time:.standard)+(r.expires==nil ? "":" · expira")).tag(r.key)}
   }.frame(width:228).onChange(of:d.run){_ in d.follow=true;d.end=d.active?.seconds ?? 0}
   let n=d.active?.seconds ?? 0
   Slider(value:Binding(get:{Double(min(n,d.end))},set:{d.follow=false;d.end=Int($0)}),in:0...Double(max(n,1)),step:1).disabled(n==0)
   Text(stamp(d.end)+" / "+stamp(n)).monospacedDigit()
   Button("Fim"){d.follow=true;d.end=n}
   Button("Salvar trecho"){d.send("mark",["key":d.run,"end":d.end,"size":d.size],"Trecho salvo")}.disabled(d.busy || d.end<d.size)
   Button("Encerrar"){d.confirm=true}.disabled(d.busy || d.run==d.current || d.active?.expires != nil)
    .confirmationDialog("Liberar o buffer em 60 minutos? Os lances salvos permanecem.",isPresented:$d.confirm,titleVisibility:.visible){Button("Encerrar sessão",role:.destructive){d.send("finish",["key":d.run,"minutes":60],"Buffer expira em 60 min")}}
  }.card()
 }
 var trainingControls:some View {
  VStack(alignment:.leading,spacing:6){
   Text("TREINO").labelStyleRW()
   Button {d.trainVideos()} label:{
    Label(d.trainingPaths.isEmpty ? "Carregar treino…":"Trocar vídeos…",systemImage:"rectangle.stack").frame(maxWidth:.infinity)
   }.disabled(d.busy || d.live || !d.watched.isEmpty)
   if !d.trainingPaths.isEmpty {
    Text(d.live ? "Gravando · veja Monitores":"Pronto · clique em Iniciar treino").bold().foregroundStyle(d.live ? Color.green:Color.mint)
    ForEach(d.trainingPaths.indices,id:\.self){i in
     Text(["A","B","C","D"][i]+" · "+(d.trainingPaths[i] as NSString).lastPathComponent).lineLimit(1).truncationMode(.middle).help(d.trainingPaths[i])
    }
   }
  }.font(.caption).fixedSize(horizontal:false,vertical:true)
 }
 var deletionMessage:String {
  let ids=d.pendingDeletion
  let name=ids.count==1 ? (d.clips.first{ids.contains($0.id)}?.name ?? "1 clipe"):"\(ids.count) clipes"
  let count=d.cuts.filter{ids.contains($0.id)}.count
  return "\(name)\nTrechos a remover da timeline: \(count). Os arquivos de vídeo serão preservados."
 }
 var library:some View{
  VStack(alignment:.leading,spacing:7){

   Button {d.load()} label:{
    Label("Importar vídeo…",systemImage:"film").frame(maxWidth:.infinity)
   }.buttonStyle(.borderedProminent).disabled(d.busy).keyboardShortcut("i")

   Divider()
   if !d.trainingPaths.isEmpty {trainingControls}else{Button("Carregar treino…"){d.trainVideos()}.disabled(d.busy || d.live || !d.watched.isEmpty)}
   Divider()
   HStack{
    Text("CLIPES   /   \(d.clips.count)").labelStyleRW()
    Spacer()
    Button("Renomear"){if let c=d.selected {rename(c)}}.disabled(d.selected==nil || d.busy)
   }
   if !d.clips.isEmpty {
    HStack{
     Button("Atleta…"){d.athleteDraft=d.selected?.athlete ?? "";d.showAthleteEditor=true}.popover(isPresented:$d.showAthleteEditor){
      VStack(alignment:.leading,spacing:7){TextField("Nome do atleta",text:$d.athleteDraft)
       if !d.athletes.isEmpty {ScrollView(.horizontal){HStack{ForEach(d.athletes,id:\.self){name in Button(name){d.athleteDraft=name}}}}.frame(maxHeight:25)}
       HStack{Button("Aplicar"){d.tagSelected(athlete:d.athleteDraft);d.showAthleteEditor=false}.disabled(d.busy);Button("Limpar"){d.tagSelected(athlete:"");d.showAthleteEditor=false}.disabled(d.busy)}
      }.padding(10).frame(width:250)
     }.disabled(d.busy || (d.checked.isEmpty && d.selected==nil)).help("Definir ou limpar atleta dos clipes selecionados")
     Button("★ Destaque"){let ids=d.checked.isEmpty ? [d.selected?.id].compactMap{$0}:Array(d.checked);d.tagSelected(highlight:HighlightTagPayload.nextHighlightState(clips:d.clips.map{(id:$0.id,highlight:$0.highlight)},ids:ids))}.disabled(d.busy || (d.checked.isEmpty && d.selected==nil))
     Button(d.checked.isEmpty ? "Todos":"Limpar"){
      d.chosenCuts=[];d.editingCut=nil;d.checked=d.checked.isEmpty ? Set(d.clips.map{$0.id}):[]
     }.disabled(d.busy)
     Spacer()
     Menu("Cor"){labels(d.checked.isEmpty ? Set([d.selected?.id].compactMap{$0}):d.checked)}.fixedSize()
     Button(role:.destructive){
      if !d.checked.isEmpty {d.askDelete(d.checked)}
      else if let id=d.selected?.id {d.askDelete([id])}
     }label:{Label(d.checked.isEmpty ? "Excluir":String(d.checked.count),systemImage:"trash")}
      .help("Excluir da biblioteca").disabled(d.busy || (d.checked.isEmpty && d.selected==nil))
    }.controlSize(.small)
   }
   if d.clips.isEmpty {Text("Ou grave e marque um lance.").foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)}
   ScrollView{
    LazyVStack(spacing:5){
     ForEach(d.clips.reversed()){c in
      HStack(spacing:4){
       Toggle(isOn:Binding(get:{d.checked.contains(c.id)},set:{on in
        d.chosenCuts=[];d.editingCut=nil;if on {d.checked.insert(c.id)}else{d.checked.remove(c.id)}
       })){Text("Marcar "+c.name)}.toggleStyle(.checkbox).labelsHidden().disabled(d.busy)
       Button{d.pickSource(c,multiple)}label:{
       HStack(spacing:6){
        LibraryThumbnail(clip:c)
        VStack(alignment:.leading,spacing:3){
         Text(c.name).bold().lineLimit(1).truncationMode(.middle).help(c.name)
         Text((c.highlight == true ? "★ Destaque  ·  ":"") + (c.athlete?.isEmpty == false ? c.athlete!+"  ·  ":"") + "\((c.end ?? c.frames)-(c.start ?? 0)) q · \(c.fps) fps").font(.caption2).monospacedDigit().lineLimit(1).minimumScaleFactor(0.75).foregroundStyle(.secondary)
        }.frame(maxWidth:.infinity,alignment:.leading)
       }.padding(.vertical,rowPadding).padding(.horizontal,6)
        .overlay(alignment:.leading){Rectangle().fill(tint(c)).frame(width:3)}
        .background((d.checked.isEmpty ? d.selected?.id==c.id:d.checked.contains(c.id)) ? violet.opacity(0.22):Color.white.opacity(0.035),in:RoundedRectangle(cornerRadius:2))
      }.buttonStyle(.plain).background(GeometryReader{g in SelectionArea{d.pickSource(c,true)}.frame(width:g.size.width,height:g.size.height)}).disabled(d.busy).contextMenu{
        Menu("Cor"){labels(d.checked.contains(c.id) ? d.checked:[c.id])}
        Button("Renomear…"){rename(c)}
        Button("Excluir da biblioteca…",role:.destructive){d.askDelete([c.id])}
       }
      }
     }
    }
   }
  }.frame(width:sidebar).card()
 }
 var preview:some View{
  VStack(spacing:5){
   HStack{Text("PVW").font(.caption.bold()).foregroundStyle(.mint);Button(String(format:"Zoom %.2f×",d.crop.zoom)){d.showCrop=true}.popover(isPresented:$d.showCrop){framing};Spacer()
    Button("▶︎ / Ⅱ   "+keyName("preview")){
     if d.preview.rate>0 {d.still()}
     else {if d.frame>=(d.selected?.frames ?? 1)-1 {d.seek(0)};d.playPreview(d.speed)}
    }
    Spacer();if let c=d.selected {Text(stamp(d.frame/c.fps)+String(format:":%02d",d.frame%c.fps)+" / "+stamp(c.frames/c.fps)).font(.caption.monospacedDigit()).help("Quadro "+String(d.frame))}}
   Color.black.aspectRatio(16/9,contentMode:.fit).overlay{Monitor(player:d.preview).scaleEffect(d.crop.zoom,anchor:UnitPoint(x:d.crop.x,y:d.crop.y)).clipped()}.background(.black).clipped()
    .overlay {
     if d.openingVideo {
      ZStack {Color.black.opacity(0.85);ProgressView(d.note).controlSize(.small)}
     } else if d.selected == nil {
      Text("Importe um vídeo para começar").foregroundStyle(.secondary)
     }
    }
    .overlay(Rectangle().strokeBorder(Color.mint.opacity(0.65),lineWidth:1).allowsHitTesting(false))
   Slider(value:Binding(get:{Double(d.frame)},set:{d.seek(Int($0))}),in:0...Double(max(1,(d.selected?.frames ?? 1)-1)),step:1)
   HStack{
    Button("◀"){d.still();d.seek(d.frame-1)}
    Button("▶"){d.still();d.seek(d.frame+1)}
    Button("I  \(d.a)"){d.markIn()}
    Button("O  \(d.b)"){d.markOut()}
    Spacer()

    Picker("",selection:$d.speed){Text("1×").tag(1.0);Text("½×").tag(0.5);Text("¼×").tag(0.25)}.frame(width:65).disabled(d.curve != nil)
    Button(d.editingCut==nil ? "+ Fila":"Aplicar"){if d.editingCut==nil {d.add()}else{d.replaceSelected()}}.disabled(d.busy).buttonStyle(.borderedProminent)
   }
  }.disabled(d.openingVideo || d.selected==nil).card()
 }
 var program:some View{
  VStack(spacing:5){
   HStack{Text(d.playing ? "● PGM":"PGM").font(.caption.bold()).foregroundStyle(d.playing ? Color.red:Color.secondary)
    Toggle("Trava PGM",isOn:$d.programProtected).toggleStyle(.checkbox).font(.caption)
    Picker("Ritmo",selection:$d.programRate){
     Text("¼×").tag(0.25);Text("½×").tag(0.5);Text("1×").tag(1.0)
    }.labelsHidden().pickerStyle(.segmented).frame(width:126).disabled(d.points.isEmpty)
     .onChange(of:d.programRate){v in if d.playing && d.pgm != "Preparando" {d.program.rate=Float(v)}}
     .help("Multiplica a velocidade do programa sem áudio. Não altera a exportação.");Spacer();Text(d.pgm).lineLimit(1);Text(stamp(d.remaining)).monospacedDigit()}
   Color.black.aspectRatio(16/9,contentMode:.fit).overlay{Monitor(player:d.program)}.clipped()
    .overlay(Rectangle().strokeBorder(d.playing ? Color.red:Color.white.opacity(0.12),lineWidth:2).allowsHitTesting(false))
   HStack{
    Button((d.points.isEmpty ? "▶ Tocar":(d.pgm=="Preparando" ? "Cancelar":d.playing ? "Congelar":"Retomar"))+"   "+keyName("program")){
     d.toggleProgram()
    }.buttonStyle(.borderedProminent).disabled(d.points.isEmpty && (d.cuts.isEmpty || d.outputStarting))
    Group{
     Button("Próximo"){d.nextCut()}.disabled(d.pgm=="Preparando")
     Button("Reiniciar"){d.jump(.zero)}.disabled(d.pgm=="Preparando")
     Button("■ Preto"){d.stop()}.keyboardShortcut(.escape,modifiers:[]).help("Interrompe o replay e deixa a saída em preto")
    }.disabled(d.points.isEmpty)
   }.frame(height:43)
  }.card()
 }
 var qualityLabel:String {
  d.dipFrames<0 && d.cuts.count>1 && d.quality>=2 ? "PGM usa Fusão":"60 fps"
 }
 var queue:some View{
  VStack(alignment:.leading){
   HStack{Text("TIMELINE    V1   /   \(d.cuts.count)").labelStyleRW()
    Button{d.restoreTimeline(redo:false)}label:{Image(systemName:"arrow.uturn.backward")}.help("Desfazer na timeline (⌘Z)").disabled(d.busy || d.past.isEmpty)
    Button{d.restoreTimeline(redo:true)}label:{Image(systemName:"arrow.uturn.forward")}.help("Refazer na timeline (⇧⌘Z)").disabled(d.busy || d.future.isEmpty)
    Button{d.restoreQueueSnapshot()}label:{Image(systemName:"clock.arrow.circlepath")}.help(QueueRecoveryPresentation.helpText(for:d.queueRecovery)).disabled(d.busy || (d.queueRecovery?.count ?? 0)==0)
    Button("−"){scale=max(10,scale*0.8)}.help("Reduzir zoom")
    Slider(value:$scale,in:10...300).frame(width:70).help("Zoom da timeline  − / +")
    Button("+"){scale=min(300,scale*1.25)}.help("Ampliar zoom")
    Button{scale=52}label:{Image(systemName:"arrow.counterclockwise")}.help("Restaurar zoom")
    Spacer()
    Button("Multicâmera…"){d.prepareMulticam();d.showMulticam=true}.disabled(d.busy || d.linkedAnglesForSelected().isEmpty).popover(isPresented:$d.showMulticam){
     VStack(alignment:.leading,spacing:8){
      ForEach(MulticamPlan.orderedDisplay(available:d.linkedAnglesForSelected(),selectedIDs:d.multicamOrder),id:\.id){angle in
       HStack{
        Toggle(angle.label,isOn:Binding(get:{d.multicamOrder.contains(angle.id)},set:{enabled in if enabled != d.multicamOrder.contains(angle.id){d.multicamOrder=MulticamPlan.toggle(angle.id,in:d.multicamOrder)}})).toggleStyle(.checkbox)
        Button("↑"){if let i=d.multicamOrder.firstIndex(of:angle.id){d.multicamOrder=MulticamPlan.move(at:i,by:-1,in:d.multicamOrder)}}.disabled(!d.multicamOrder.contains(angle.id) || d.multicamOrder.firstIndex(of:angle.id)==0)
        Button("↓"){if let i=d.multicamOrder.firstIndex(of:angle.id){d.multicamOrder=MulticamPlan.move(at:i,by:1,in:d.multicamOrder)}}.disabled(!d.multicamOrder.contains(angle.id) || d.multicamOrder.firstIndex(of:angle.id)==d.multicamOrder.count-1)
       }
      }
      Toggle("Usar corte atual (In/Out)",isOn:$d.multicamUseTrim)
      Toggle("Anexar à fila",isOn:$d.multicamAppend)
      Picker("Velocidade",selection:$d.multicamSpeed){Text("1×").tag(1.0);Text("½×").tag(0.5);Text("¼×").tag(0.25)}
      Button("Montar sequência"){d.buildMulticam()}.disabled(d.busy || d.multicamOrder.isEmpty)
     }.padding(12).frame(width:250)
    }.fixedSize()
    Button("Destaques…"){d.showHighlights=true}.popover(isPresented:$d.showHighlights){
     VStack(alignment:.leading,spacing:8){
      Picker("Luta",selection:Binding(get:{d.highlightFilter.fight ?? 0},set:{let prior=d.highlightFilter.fight;d.highlightFilter.fight=$0==0 ? nil:$0;d.highlightFilter=HighlightBuildFilter.reconcile(d.highlightFilter,fights:d.fights.map{HighlightFight(id:$0.id,rounds:$0.rounds)},athletes:d.athletes,previousFight:prior)})){Text("Todas").tag(0);ForEach(d.fights){f in Text(f.title).tag(f.id)}}
      Picker("Round",selection:Binding(get:{d.highlightFilter.round ?? 0},set:{d.highlightFilter.round=$0==0 ? nil:$0})){Text("Todos").tag(0);ForEach(d.fights.first(where:{$0.id==d.highlightFilter.fight})?.rounds ?? [],id:\.self){Text("Round \($0)").tag($0)}}.disabled(d.highlightFilter.fight == nil)
      Picker("Atleta",selection:Binding(get:{d.highlightFilter.athlete ?? ""},set:{d.highlightFilter.athlete=$0.isEmpty ? nil:$0})){Text("Todos").tag("");ForEach(d.athletes,id:\.self){Text($0).tag($0)}}
      Toggle("Apenas destaques",isOn:$d.highlightFilter.onlyHighlights)
      Toggle("Anexar à fila",isOn:$d.highlightFilter.append)
      Picker("Velocidade",selection:$d.highlightFilter.speed){Text("1×").tag(1.0);Text("½×").tag(0.5);Text("¼×").tag(0.25)}
      Button("Montar fila"){d.buildHighlights()}.disabled(d.busy || d.clips.isEmpty)
     }.padding(12).frame(width:230)
    }.fixedSize()
    if let i=d.chosenCuts.first {Text(String(d.chosenCuts.count)+" sel.").foregroundStyle(.secondary);Menu("Cor"){labels(trackIDs(i))}.fixedSize()}
    Picker("Transição",selection:$d.dipFrames){
     Text("Corte").tag(0);Text("Dissolver · 0,2 s").tag(-12);Text("Dissolver · 0,4 s").tag(-24);Text("Preto · 0,2 s").tag(6);Text("Preto · 0,4 s").tag(12)
    }.fixedSize().disabled(!d.points.isEmpty).help("Transição da montagem e do MP4 de programa")
    Picker(qualityLabel,selection:$d.quality){Text("Original").tag(0);Text("Fusão").tag(1);Text("Metal · beta").tag(2);Text("Metal amplo · beta").tag(3);Text("Rust GPU · beta").tag(4)}.fixedSize().disabled(!d.points.isEmpty).onChange(of:d.quality){_ in d.refreshCutPreview()}
    Menu(d.exporting ? "Exportando…":"Exportar MP4"){
     Button("Programa · sem áudio"){d.exportProgram()}
     Button("Original com áudio · sem curva ou zoom"){d.send("export",[:],"Exportação salva")}.disabled(d.dipFrames != 0 || d.cuts.contains{$0.curve != nil || $0.crop != nil})
    }.fixedSize().disabled(d.cuts.isEmpty || d.busy || d.exporting)}
   if d.cuts.isEmpty {Text("Marque entrada e saída com I e O. Use + Fila para montar o replay.").foregroundStyle(.secondary).frame(height:trackHeight+26)}
   else{track}
  }.card()
 }
 var body:some View {
  VStack(spacing:3){
   top;capture
   workspace
   if wideTrack {adjustableTrack.disabled(d.laneIndex != nil)}
   HStack{Text(d.note).lineLimit(1);Spacer();if d.live {ForEach(Array(d.health.enumerated()),id:\.offset){i,h in
     Text(["A","B","C","D"][i]+" "+h.label).font(.caption.monospacedDigit()).foregroundStyle(h.alarm ? Color.orange : Color.green)
    }}}.foregroundStyle(.secondary)
  }.padding(4).controlSize(.small).frame(minWidth:1190,minHeight:720).background(Color(white:0.052)).preferredColorScheme(.dark).tint(violet)
   .sheet(isPresented:$d.showKeys){shortcutEditor}
   .sheet(isPresented:$d.showLayout){layoutControls}
   .sheet(isPresented:$d.showOutput){outputSettings}
   .sheet(isPresented:$d.showInputs){routing}
   .onReceive(NotificationCenter.default.publisher(for:Notification.Name("RWPanel"))){n in
    switch n.object as? String {
    case "in":if !d.live && !d.busy {d.showInputs=true}
    case "out":d.showOutput=true
    case "layout":d.showLayout=true
    case "keys":d.showKeys=true
    default:break
    }
   }
   .alert("Excluir da biblioteca?",isPresented:$d.deleting){
    Button("Cancelar",role:.cancel){d.pendingDeletion=[]}
    Button("Excluir",role:.destructive){d.deleteConfirmed()}
   } message:{
    Text(deletionMessage)
   }
   .alert("Renomear clipe",isPresented:$d.renaming){
    TextField("Nome",text:$d.title)
    Button("Cancelar",role:.cancel){}
    Button("Salvar"){if let id=d.editID {d.send("rename",["id":id,"title":d.title],"Clipe renomeado")}}.disabled(d.busy || d.title.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty)
   }
   .alert("Não foi possível abrir o vídeo",isPresented:Binding(get:{d.importError != nil},set:{if !$0 {d.importError=nil}})){
    Button("OK"){d.importError=nil}
   } message:{Text(d.importError ?? "")}
 }
}
@main struct Rewind:App {
 @NSApplicationDelegateAdaptor(Delegate.self) var delegate
 var body:some Scene {Window("REWIND",id:"console"){Console()}.defaultSize(width:1320,height:800).windowResizability(.contentMinSize).commands{
  CommandMenu("Entradas"){Button("Configurar entradas…"){panelRequest("in")}}
  CommandMenu("Saídas"){Button("Configurar saídas…"){panelRequest("out")}}
  CommandMenu("Espaço de trabalho"){
   Button("Personalizar interface…"){panelRequest("layout")}
   Button("Editar atalhos…"){panelRequest("keys")}
  }
 }}
 func panelRequest(_ key:String){NotificationCenter.default.post(name:Notification.Name("RWPanel"),object:key)}
}
