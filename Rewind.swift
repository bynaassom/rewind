import SwiftUI
import AVKit
import UniformTypeIdentifiers

let home = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/REWIND")
let media = home.appendingPathComponent("sessao")
let violet = Color(red:0.65,green:0.51,blue:1)
let panel = Color(red:0.105,green:0.108,blue:0.13)
func stamp(_ s:Int)->String {String(format:"%02d:%02d",s/60,s%60)}
struct Clip:Decodable,Identifiable {
 let id:Int,name:String,fps:Int,frames:Int,url:String,fight:String,round:String
 var start:Int?,end:Int?
 var file:URL {media.appendingPathComponent((url as NSString).lastPathComponent)}
}

struct Run:Equatable,Decodable {let key:String,seconds:Int,fight:Int,started:Double,expires:Double?;var sync:[Int]?,candidate:[Int]?}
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
 var health:[FeedHealth]?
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
  let v=AVPlayerView();v.controlsStyle = .none;v.player=player;return v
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
 @Published var intra=false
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
 @Published var fullHD=false
 @Published var outputStarting=false
 @Published var skippedOutput=0
 @Published var feed:LocalFeed? {
  didSet {
   outputStarting=feed?.starting ?? false
   skippedOutput=feed?.skipped ?? 0
  }
 }
 @Published var showInputs=false
 @Published var sizes=Array(repeating:"1280x720",count:4)
 @Published var rates=Array(repeating:"60",count:4)
 @Published var confirm=false
 @Published var curve:[Int]?
 @Published var angles=[Angle]()
 @Published var reference:(Clip,Int)?
 @Published var strip=[(Int,NSImage)]()
 @Published var shuttle=UserDefaults.standard.bool(forKey:"shuttle") {didSet{UserDefaults.standard.set(shuttle,forKey:"shuttle")}}
 @Published var showCurve=false
 var generator:AVAssetImageGenerator?,keyMonitor:Any?

 @Published var clips=[Clip](); @Published var cuts=[Cut](); @Published var runs=[Run]()
 @Published var live=false; @Published var busy=false; @Published var free=0.0; @Published var current=""; @Published var run=""; @Published var end=0; @Published var follow=true
 @Published var fight=1; @Published var round=1; @Published var size=5; @Published var fps=60; @Published var device = -1; @Published var second = -2
 @Published var selected:Clip?; @Published var a=0; @Published var b=1; @Published var frame=0; @Published var speed=1.0
 @Published var note="Abrindo biblioteca…"; @Published var pgm="Em espera"; @Published var remaining=0
 let preview=AVPlayer(),program=AVPlayer()
 var inputWindow:NSWindow?;var timer:Timer?,query=false,points=[CMTime](),clean:NSWindow?,playing=false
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
   if item.status == .failed {pgm="Falha de reprodução";playing=false}
   else if seconds.isFinite {remaining=max(0,Int(ceil(seconds/programRate)));if seconds<0.005 && program.rate==0 {pgm="Fim da fila";playing=false}}
  }
  if !busy && !query && (live || feed != nil || fileTicks%20==0) {send("status")}
 }
 func send(_ op:String,_ args:[String:Any]=[:],_ ok:String="",training:[URL]=[]){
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
   if let sources=r.ndi {ndi=sources;note=sources.isEmpty ? "Sem fontes NDI · confira a rede": "NDI · escolha a fonte e o formato"}
   if let devices=r.devices {inputs=devices;device = -1;selectInput(1,-2);pgmInput=false}
   let feeds=r.health ?? [], sessions=r.runs ?? []
   if health != feeds {health=feeds}
   if live != (r.live ?? false) {live=r.live ?? false}
   if free != (r.free ?? 0) {free=r.free ?? 0}
   if current != (r.current ?? "") {current=r.current ?? ""}
   if runs != sessions {runs=sessions}
   if op=="start" || active==nil {
    let next=runs.first?.key ?? ""
    if run != next {run=next}
    if !follow {follow=true}
   }
   if follow && end != (active?.seconds ?? 0) {end=active?.seconds ?? 0}
   if let warning=r.warning,!warning.isEmpty {note=warning}
   if let list=r.clips {
    clips=list;cuts=r.queue ?? [];angles=r.angles ?? [];if op=="angles"{reference=nil}
    if let clip=list.first(where:{$0.id==r.id}) ?? (selected==nil ? list.first:nil) {
     choose(clip)
     if op=="import" {
      if !training.isEmpty {configureTraining(training)}
      browsing=false
      playPreview(1)
     }
    }
   }
   if op=="export",let url=r.url {NSWorkspace.shared.activateFileViewerSelecting([media.appendingPathComponent((url as NSString).lastPathComponent)])}
  }
 }
 func choose(_ clip:Clip,_ cut:Cut?=nil){
  crop=cut?.crop ?? Crop();thumbs(clip);curve=cut?.curve;selected=clip;a=cut?.start ?? clip.start ?? 0;b=cut?.end ?? clip.end ?? clip.frames;speed=cut?.speed ?? 1
  frame=a;refreshCutPreview()
 }
 private var previewFailure:NSObjectProtocol?
 private func stopObservingPreview(){
  if let token=previewFailure {NotificationCenter.default.removeObserver(token);previewFailure=nil}
 }
 deinit {stopObservingPreview()}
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
 func save(_ list:[Cut]){
  send("save",["clips":[],"queue":list.map{x -> [String:Any] in var v:[String:Any]=["id":x.id,"speed":x.speed,"start":x.start,"end":x.end];if let curve=x.curve{v["curve"]=curve};if let c=x.crop{v["crop"]=["zoom":c.zoom,"x":c.x,"y":c.y]};return v}],"Fila salva")
 }
 @Published var programRate=1.0
 @Published var dipFrames=0; @Published var browsing=false
 func toggleCapture(){
  guard !busy,live || watched.isEmpty else{return}
    if live {send("stop",[:],trainingPaths.isEmpty ? "Captura parada":"Treino parado · fontes mantidas")}
    else {
     var args:[String:Any]=["fight":fight,"round":round,"fps":fps,"device":sourceID(0)]
     args["fullHD"]=fullHD;args["intra"]=intra;args["route"]=route;args["pgm"]=pgmInput;args["names"]=inputs
     for i in 0..<countInputs {args["size"+String(i)]=sizes[i];args["rate"+String(i)]=rates[i]}
     for i in 1..<countInputs {args[["second","third","fourth"][i-1]]=sourceID(i)}
     send("start",args,trainingPaths.isEmpty ? "Captura iniciada":"Treino em execução · confira as fontes em Monitores")
    }
 }
 func takePreview(){
  guard let c=selected,a>=0,b>a,b<=c.frames,!playing,!busy else{return}
  play([Cut(id:c.id,start:a,end:b,speed:curve==nil ? speed:1,curve:curve,crop:crop.zoom>1 ? crop:nil)])
 }
 func play(_ selection:[Cut]?=nil){
  let cuts=selection ?? self.cuts
  guard !cuts.isEmpty else{return}
  guard feed?.starting != true else {note="Aguarde o aquecimento da saída";return}
  do{
   let level=feed?.critical==true ? 0:feed?.overloaded==true ? min(quality,1):quality
   let (comp,times,video)=try renderPlan(cuts,clips,blend:level != 0,motion:level>=2,wide:level==3,shared:level==4,fullHD:fullHD,dipFrames:dipFrames)
   if level != quality {note=level==0 ? "Proteção da saída · fila em Original":"Proteção da saída · fila em Fusão"}
   let item=AVPlayerItem(asset:comp);item.videoComposition=video;points=times
   programRate=1;remaining=Int(ceil(comp.duration.seconds))
   if let feed,feed.playoutDepth>0 {
    playing=true;pgm="Preparando"
    feed.cue(program,item:item){[weak self] in
     guard let self,self.playing,self.pgm=="Preparando" else{return}
     self.resume()
    }
   } else {program.replaceCurrentItem(with:item);resume()}
  }catch{note="Não foi possível abrir um dos lances"}
 }
 func resume(){playing=true;pgm="Em reprodução";if programRate==1 {program.play()}else{program.rate=Float(programRate)}}
 func jump(_ t:CMTime){program.seek(to:t,toleranceBefore:.zero,toleranceAfter:.zero);resume()}
 func stop(){program.pause();program.replaceCurrentItem(with:nil);points=[];programRate=1;playing=false;remaining=0;pgm="Em espera"}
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
 func card()->some View {padding(13).background(panel,in:RoundedRectangle(cornerRadius:12))}
 func labelStyleRW()->some View {font(.system(size:11,weight:.bold)).tracking(1.4).foregroundStyle(.secondary)}
}
struct Console:View {
 @StateObject var d=Desk()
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
    .buttonStyle(.borderedProminent).tint(.indigo)
    .keyboardShortcut(.return,modifiers:.command)
    .disabled(d.selected==nil || d.b<=d.a || d.playing || d.busy || d.outputStarting)
    .help("⌘ Return · reproduz o trecho I/O sem alterar a montagem. Substitui o programa pausado.")
   Button("Histórico"){d.browsing=true}
  }.card()
 }
 var top:some View {
  HStack(spacing:14){
   Image(systemName:"backward.fill").foregroundStyle(violet).font(.title)
   Text("REWIND").font(.system(size:20,weight:.black)).tracking(1)
   Text("MAC   /   0.6.9 RC1").labelStyleRW()
   Spacer()
   Circle().fill(d.live ? Color.red:Color.gray).frame(width:8,height:8)
   Text(d.live ? "GRAVANDO":"PARADO").labelStyleRW()
   Text(String(format:"%.1f GB livres",d.free)).monospacedDigit()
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
   Button(d.programRoute.rawValue+(d.feed==nil ? " · ligar":" · desligar")){d.toggleFeed()}.help("Programa sem áudio · configure em Entradas")
   if let feed=d.feed {Text(feed.status).font(.caption).foregroundStyle(feed.overloaded ? Color.orange:Color.secondary).help(feed.lossSummary+" · Pico da fila: \(feed.peak) · pico da coleta à escrita: \(feed.peakAgeMS) ms · proteção aplicada ao iniciar uma nova fila")}
   if d.skippedOutput>0 {Text("⚠ "+String(d.skippedOutput)).foregroundStyle(.orange).help("Partida: \(d.feed?.startupSkipped ?? 0) · após partida: \(max(0,d.skippedOutput-(d.feed?.startupSkipped ?? 0))) · total por causa · temporizador atrasado: \(d.feed?.lateIntervals ?? 0) · fila cheia: \(d.feed?.queueFull ?? 0) · imagens substituídas (à parte): \(d.feed?.replaced ?? 0)")}
   Button("Saída limpa"){d.output()}
  }
 }
 var capture:some View {
  HStack(spacing:10){
   Button(d.fullHD ? "Entradas · 1080p":"Entradas…"){d.showInputs=true}.popover(isPresented:$d.showInputs){routing}.disabled(d.live)
   Text((d.device == -6 ? "TREINO · sem áudio":d.device == -5 ? "NDI":d.device == -4 ? "SRT":d.device == -3 ? "UDP":d.device == -1 ? "SIM":(d.pgmInput ? "PGM":"A"))+(d.countInputs>2 ? " · "+String(d.countInputs)+" fontes":(d.second == -2 ? "":" + "+d.route))).foregroundStyle(violet)
   if d.live && d.countInputs>1 && d.route != "Multiview" {syncMenu}
   Button("Monitores"){d.openInputs()}
   Picker("",selection:$d.fps){Text("30 fps").tag(30);Text("60 fps").tag(60)}.frame(width:88).disabled(d.live)
   Picker("",selection:$d.fight){Text("Luta 1").tag(1);Text("Luta 2").tag(2)}.frame(width:94).disabled(d.live)
   Picker("",selection:$d.round){ForEach(1...3,id:\.self){i in Text("R"+String(i)).tag(i)}}.pickerStyle(.segmented).frame(width:130)
    .onChange(of:d.round){v in if d.live {d.send("round",["key":d.current,"round":v],"Round atualizado")}}
   Button(d.live ? (d.trainingPaths.isEmpty ? "Parar captura":"Parar treino"):d.trainingPaths.isEmpty ? "Gravar":"Iniciar treino"){
    d.toggleCapture()
   }.buttonStyle(.borderedProminent).tint(.red).disabled(!d.live && !d.watched.isEmpty).help(d.watched.isEmpty ? "Controla a gravação das fontes em disco":"Desligue o acompanhamento ISO antes de gravar")
   Spacer()
   Picker("",selection:$d.size){ForEach([3,5,10,15],id:\.self){v in Text("\(v) s").tag(v)}}.frame(width:80)
   Button(!d.watched.isEmpty ? "◆  POI ISO":d.live ? "◆  Marcar POI":"◆  POI na prévia"){d.poi()}.buttonStyle(.borderedProminent).keyboardShortcut(d.shuttle ? "m":"p",modifiers:[]).disabled(!d.live && d.watched.isEmpty && d.selected==nil)
  }.disabled(d.busy).card()
 }
 var history:some View{
  HStack{
   Button("‹ Voltar"){d.browsing=false};Text("HISTÓRICO").labelStyleRW()
   Picker("",selection:$d.run){
    if d.runs.isEmpty {Text("Sem captura").tag("")}
    ForEach(d.runs,id:\.key){r in Text("L\(r.fight) · "+Date(timeIntervalSince1970:r.started).formatted(date:.numeric,time:.standard)+(r.expires==nil ? "":" · expira")).tag(r.key)}
   }.frame(width:228).onChange(of:d.run){_ in d.follow=true;d.end=d.active?.seconds ?? 0}
   let n=d.active?.seconds ?? 0
   Slider(value:Binding(get:{Double(min(n,d.end))},set:{d.follow=false;d.end=Int($0)}),in:0...Double(max(n,1)),step:1).disabled(n==0)
   Text(stamp(d.end)+" / "+stamp(n)).monospacedDigit()
   Button("Fim"){d.follow=true;d.end=n}
   Button("Salvar trecho"){d.send("mark",["key":d.run,"end":d.end,"size":d.size],"Trecho salvo")}.disabled(d.busy || d.end<d.size)
   Button("Encerrar"){d.confirm=true}.disabled(d.busy || d.run==d.current || d.active?.expires != nil)
    .confirmationDialog("Liberar o buffer em 60 minutos? Os lances salvos permanecem.",isPresented:$d.confirm,titleVisibility:.visible){Button("Encerrar luta",role:.destructive){d.send("finish",["key":d.run,"minutes":60],"Buffer expira em 60 min")}}
  }.card()
 }
 var trainingControls:some View {
  VStack(alignment:.leading,spacing:6){
   Text("TREINO").labelStyleRW()
   Button {d.trainVideos()} label:{
    Label(d.trainingPaths.isEmpty ? "Carregar treino…":"Trocar vídeos…",systemImage:"rectangle.stack").frame(maxWidth:.infinity)
   }.disabled(d.busy || d.live || !d.watched.isEmpty)
   if d.trainingPaths.isEmpty {
    Text(!d.watched.isEmpty ? "Desligue o acompanhamento ISO para treinar.":d.live ? "Pare a captura para treinar.":"1 a 4 vídeos em repetição sem áudio").foregroundStyle(.secondary)
   } else {
    Text(d.live ? "Gravando · veja Monitores":"Pronto · clique em Iniciar treino").bold().foregroundStyle(d.live ? Color.green:Color.mint)
    ForEach(d.trainingPaths.indices,id:\.self){i in
     Text(["A","B","C","D"][i]+" · "+(d.trainingPaths[i] as NSString).lastPathComponent).lineLimit(1).truncationMode(.middle).help(d.trainingPaths[i])
    }
   }
  }.font(.caption).fixedSize(horizontal:false,vertical:true)
 }
 var library:some View{
  VStack(alignment:.leading,spacing:7){
   Text("VÍDEO LOCAL").labelStyleRW()
   Button {d.load()} label:{
    Label("Importar vídeo…",systemImage:"film").frame(maxWidth:.infinity)
   }.buttonStyle(.borderedProminent).disabled(d.busy).keyboardShortcut("i")
   Text("Vídeo completo · POI e cortes").font(.caption).foregroundStyle(.secondary)
   Divider()
   trainingControls
   Divider()
   Text("LANCES    /    \(d.clips.count)").labelStyleRW()
   if d.clips.isEmpty {Text("Ou grave e marque um lance.").foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)}
   ScrollView{
    LazyVStack(spacing:5){
     ForEach(d.clips.reversed()){c in
      Button{d.choose(c)}label:{
       VStack(alignment:.leading,spacing:5){
        Text(c.name).bold().lineLimit(1).truncationMode(.middle).help(c.name)
        Text("L\(c.fight)   R\(c.round)    ·    \((c.end ?? c.frames)-(c.start ?? 0)) q    ·    \(c.fps) fps").font(.caption).foregroundStyle(.secondary)
       }.frame(maxWidth:.infinity,alignment:.leading).padding(10).background(d.selected?.id==c.id ? violet.opacity(0.22):Color.white.opacity(0.035),in:RoundedRectangle(cornerRadius:7))
      }.buttonStyle(.plain)
     }
    }
   }
  }.frame(width:193).card()
 }
 var preview:some View{
  VStack(spacing:9){
   HStack{Text("PRÉVIA DO LANCE").font(.caption.bold()).foregroundStyle(.mint);Button(String(format:"Zoom %.2f×",d.crop.zoom)){d.showCrop=true}.popover(isPresented:$d.showCrop){framing};Spacer()
    Button("▶︎ / Ⅱ  Prévia"){
     if d.preview.rate>0 {d.still()}
     else {if d.frame>=(d.selected?.frames ?? 1)-1 {d.seek(0)};d.playPreview(d.speed)}
    }
    Spacer();if let c=d.selected {Text(stamp(d.frame/c.fps)+" / "+stamp(c.frames/c.fps)).monospacedDigit().help("Quadro "+String(d.frame))}}
   Color.black.overlay{Monitor(player:d.preview).aspectRatio(16/9,contentMode:.fit).scaleEffect(d.crop.zoom,anchor:UnitPoint(x:d.crop.x,y:d.crop.y)).clipped()}.background(.black).clipped()
    .overlay {
     if d.openingVideo {
      ZStack {Color.black.opacity(0.85);ProgressView(d.note).controlSize(.small)}
     } else if d.selected == nil {
      Text("Importe um vídeo para começar").foregroundStyle(.secondary)
     }
    }
   Slider(value:Binding(get:{Double(d.frame)},set:{d.seek(Int($0))}),in:0...Double(max(1,(d.selected?.frames ?? 1)-1)),step:1)
   HStack{
    Button("◀"){d.still();d.seek(d.frame-1)}.keyboardShortcut(.leftArrow,modifiers:[])
    Button("▶"){d.still();d.seek(d.frame+1)}.keyboardShortcut(.rightArrow,modifiers:[])
    Button("I  \(d.a)"){d.markIn()}.keyboardShortcut("i",modifiers:[])
    Button("O  \(d.b)"){d.markOut()}.keyboardShortcut("o",modifiers:[])
    Spacer()
    Button(d.curve==nil ? "Curva":"Curva ✓"){d.showCurve=true}.popover(isPresented:$d.showCurve){rampControls}
    Picker("",selection:$d.speed){Text("1×").tag(1.0);Text("½×").tag(0.5);Text("¼×").tag(0.25)}.frame(width:65).disabled(d.curve != nil)
    Button("+ Fila"){d.add()}.disabled(d.busy).buttonStyle(.borderedProminent)
   }
  }.disabled(d.selected==nil).card()
 }
 var program:some View{
  VStack(spacing:9){
   HStack{Text(d.playing ? "● PROGRAMA":"PROGRAMA · SAÍDA").font(.caption.bold()).foregroundStyle(d.playing ? Color.red:Color.secondary)
    Picker("Ritmo",selection:$d.programRate){
     Text("¼×").tag(0.25);Text("½×").tag(0.5);Text("1×").tag(1.0)
    }.labelsHidden().pickerStyle(.segmented).frame(width:126).disabled(d.points.isEmpty)
     .onChange(of:d.programRate){v in if d.playing && d.pgm != "Preparando" {d.program.rate=Float(v)}}
     .help("Multiplica a velocidade do programa sem áudio. Não altera a exportação.");Spacer();Text(d.pgm).lineLimit(1);Text(stamp(d.remaining)).monospacedDigit()}
   Monitor(player:d.program).frame(maxWidth:.infinity,maxHeight:.infinity).background(.black).clipped()
   HStack{
    Button(d.points.isEmpty ? "▶ Tocar fila":(d.playing ? "Congelar":"Retomar")){
     if d.points.isEmpty {d.play()}else if d.playing {d.program.pause();d.playing=false;d.pgm="Congelado"}else if d.pgm=="Fim da fila"{d.jump(.zero)}else{d.resume()}
    }.keyboardShortcut(.space,modifiers:[]).buttonStyle(.borderedProminent).disabled(d.points.isEmpty && (d.cuts.isEmpty || d.outputStarting))
    Group{
     Button("Próximo"){if let t=d.points.first(where:{$0.seconds>d.program.currentTime().seconds+0.001}) {d.jump(t)}else{d.stop()}}
     Button("Reiniciar"){d.jump(.zero)}
     Button("■ Preto"){d.stop()}.keyboardShortcut(.escape,modifiers:[]).help("Interrompe o replay e deixa a saída em preto")
    }.disabled(d.points.isEmpty)
   }.frame(height:44)
  }.card()
 }
 var queue:some View{
  VStack(alignment:.leading){
   HStack{Text("MONTAGEM    /    \(d.cuts.count)").labelStyleRW();Spacer()
    Picker("Entre lances",selection:$d.dipFrames){
     Text("Corte").tag(0);Text("Preto · 0,2 s").tag(6);Text("Preto · 0,4 s").tag(12)
    }.fixedSize().disabled(!d.points.isEmpty).help("Saída e entrada graduais pelo preto na fila e no MP4 do programa")
    Picker("60 fps",selection:$d.quality){Text("Original").tag(0);Text("Fusão").tag(1);Text("Metal · beta").tag(2);Text("Metal amplo · beta").tag(3);Text("Rust GPU · beta").tag(4)}.fixedSize().disabled(!d.points.isEmpty).onChange(of:d.quality){_ in d.refreshCutPreview()}
    Menu(d.exporting ? "Exportando…":"Exportar MP4"){
     Button("Programa · sem áudio"){d.exportProgram()}
     Button("Original com áudio · sem curva ou zoom"){d.send("export",[:],"Exportação salva")}.disabled(d.dipFrames>0 || d.cuts.contains{$0.curve != nil || $0.crop != nil})
    }.fixedSize().disabled(d.cuts.isEmpty || d.busy || d.exporting)}
   if d.cuts.isEmpty {Text("Marque entrada e saída com I e O. Use + Fila para montar o replay.").foregroundStyle(.secondary).frame(height:72)}
   else{
    ScrollView(.horizontal){
     HStack{
      ForEach(d.cuts.indices,id:\.self){i in
       let x=d.cuts[i]
       if let c=d.clips.first(where:{$0.id==x.id}){
        VStack(alignment:.leading){
         Button("\(i+1)   "+c.name){d.choose(c,x)}.lineLimit(1).buttonStyle(.plain).bold()
         Text("\(x.start) → \(x.end)     \(x.description)").font(.caption).monospacedDigit()
         HStack{
          Button("←"){var q=d.cuts;q.swapAt(i,i-1);d.save(q)}.disabled(i==0)
          Button("Duplicar"){var q=d.cuts;q.insert(x,at:i);d.save(q)}
          Button("×"){var q=d.cuts;q.remove(at:i);d.save(q)}
         }.controlSize(.small).disabled(d.busy)
        }.frame(width:150,alignment:.leading).padding(8).background(violet.opacity(0.14),in:RoundedRectangle(cornerRadius:7))
       }
      }
     }
    }.frame(height:90)
   }
  }.card()
 }
 var body:some View {
  VStack(spacing:7){
   top;capture
   if d.browsing {history}else{instant}
   HStack(spacing:10){library;preview.disabled(d.openingVideo || d.selected==nil);program}
   timeline
   queue
   HStack{Text(d.note).lineLimit(1);Spacer();if d.live {ForEach(Array(d.health.enumerated()),id:\.offset){i,h in
     Text(["A","B","C","D"][i]+" "+h.label).font(.caption.monospacedDigit()).foregroundStyle(h.alarm ? Color.orange : Color.green)
    }}else{Text("\(d.shuttle ? "M":"P")   POI      /      ← →   QUADRO      /      ESPAÇO   PROGRAMA").labelStyleRW()}}.foregroundStyle(.secondary)
  }.padding(16).frame(minWidth:1190,minHeight:720).background(Color(white:0.055)).preferredColorScheme(.dark).tint(violet)
   .alert("Não foi possível abrir o vídeo",isPresented:Binding(get:{d.importError != nil},set:{if !$0 {d.importError=nil}})){
    Button("OK"){d.importError=nil}
   } message:{Text(d.importError ?? "")}
 }
}
@main struct Rewind:App {
 @NSApplicationDelegateAdaptor(Delegate.self) var delegate
 var body:some Scene {Window("REWIND",id:"console"){Console()}.defaultSize(width:1320,height:800).windowResizability(.contentMinSize)}
}
