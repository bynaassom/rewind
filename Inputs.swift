import SwiftUI
import AVKit

extension Console {
 func source(_ i:Int)->some View {
  VStack(alignment:.leading){
   Picker("Entrada "+["A","B","C","D"][i],selection:Binding(get:{d.channels[i]},set:{d.selectInput(i,$0)})){
    if i>0 {Text("Desligada").tag(-2)}
    Text("Rede · MPEG-TS / UDP").tag(-3)
    Text("Rede · SRT listener").tag(-4)
    Text("Rede · NDI nativo").tag(-5)
    Text("Simulação").tag(-1)
    ForEach(d.inputs.keys.sorted(),id:\.self){k in
     let name=d.inputs[k] ?? k
     Text(name.localizedCaseInsensitiveContains("NDI") ? "NDI virtual · "+name:name).tag(Int(k) ?? -1)
    }
   }
   if i==0 {Toggle("Identificar como programa da ATEM (PGM)",isOn:$d.pgmInput)}
   else if i==1 && d.second != -2 {
    Picker("Uso",selection:$d.route){
     Text("Gravar como câmera").tag("Câmera")
     Text("Multiview · só monitor").tag("Multiview")
    }.pickerStyle(.segmented).onChange(of:d.route){v in if v=="Multiview"{d.extra=[-2,-2]}}
   }
   if d.channels[i] == -5 {
    HStack {
     Picker("Fonte",selection:$d.ndiNames[i]){
      Text("Selecione").tag("")
      ForEach(Array(Set(d.ndi+[d.ndiNames[i]]).subtracting([""])).sorted(),id:\.self){s in Text(s).tag(s)}
     }
     Button("Buscar NDI"){d.send("ndi")}.disabled(d.busy)
    }
    Text(d.busy ? "Buscando…":d.note).font(.caption).lineLimit(2)
   } else if d.channels[i] <= -3 {
    HStack {Text(d.channels[i] == -4 ? "Porta SRT":"Porta UDP");TextField("15100",text:$d.ports[i]).frame(width:80)
     Text("Rede confiável").font(.caption)}
    if i != 1 || d.route != "Multiview" {
     Toggle("Gravar áudio da rede nos cortes, se disponível",isOn:$d.networkAudio[i])
      .disabled(d.live || d.busy)
    }
   }
   if d.channels[i]>=0 || d.channels[i] == -5 {
    HStack{
     Picker("Sinal",selection:$d.sizes[i]){Text("720p").tag("1280x720");Text("1080p").tag("1920x1080")}
     Picker("fps",selection:$d.rates[i]){
      ForEach(["25","30000/1001","30","50","60000/1001","60"],id:\.self){v in
       Text(v=="60000/1001" ? "59,94":v=="30000/1001" ? "29,97":v).tag(v)
      }
     }
    }
   }
  }
 }
 var outputSettings:some View {
  VStack(alignment:.leading,spacing:14){
   Text("Saída de programa").font(.headline)
   HStack{
    Picker("Saída",selection:$d.programRoute){
     ForEach(ProgramRoute.allCases,id:\.self){route in Text(route.rawValue).tag(route)}
    }.frame(width:170)
    if d.programRoute == .srt {
     TextField("IPv4",text:$d.srtHost).frame(width:124)
     TextField("Porta",text:$d.srtPort).frame(width:58)
    }
   }.disabled(d.feed != nil || d.onAir)
   Text(d.programRoute == .ndi ? "REWIND PGM · visível na rede ao ligar":d.programRoute == .srt ? "Caller · sem criptografia · use rede confiável":"UDP local · porta 19736").font(.caption)
   Toggle("Programa Full HD · 1080p60",isOn:$d.fullHD)
    .disabled(d.onAir || d.feed != nil || d.busy || !d.points.isEmpty || d.exporting)
    .onChange(of:d.fullHD){_ in d.refreshCutPreview()}
   Button(d.feed==nil ? "Ligar saída":"Desligar saída"){if d.feed != nil {guard d.guardProgram(.changeOutput) else{return}};d.toggleFeed()}
   Button("Concluir"){d.showOutput=false}.keyboardShortcut(.defaultAction)
  }.padding(20).frame(width:440)
 }
 var routing:some View {
  VStack(alignment:.leading,spacing:14){
   if !d.trainingPaths.isEmpty {
    Text("TREINO · vídeos em repetição contínua, sem áudio").font(.headline)
    ForEach(d.trainingPaths.indices,id:\.self){i in Text(["A","B","C","D"][i]+" · "+(d.trainingPaths[i] as NSString).lastPathComponent)}
    Text("Iniciar treino grava em repetição. Veja todas as fontes em Monitores.")
    Button("Sair do treino · usar simulação"){d.stopTraining()}.disabled(d.live || d.busy)
   }
   HStack{Text("Entradas de vídeo").font(.headline);Spacer()
    Button("Buscar dispositivos"){d.send("devices",[:],"Lista atualizada · escolha as fontes")}.disabled(d.live || !d.trainingPaths.isEmpty)}
   Toggle("Captura Full HD · 1080p",isOn:$d.captureHD)
    .disabled(d.live || d.busy)
    .onChange(of:d.captureHD){ enabled in
     if enabled {d.fps=60}

    }
   Picker("Gravação",selection:$d.recordingProfile) {
    Text("Automático · por entrada").tag("auto")
    Text("Direto · H.264 compatível").tag("direct")
    Text("Equilibrado · H.264").tag("balanced")
    Text("Econômico · HEVC experimental, 1 vídeo local").tag("economy")
    Text("Intra · quadros independentes").tag("intra")
   }.disabled(d.live || d.busy)
   Text("Automático usa Direto em vídeos locais compatíveis de até 3.600 quadros e 256 MiB. Demais entradas usam Equilibrado.").font(.caption).foregroundStyle(.secondary)
   Text("Buscar dispositivos redefine as entradas para simulação e desliga B, C e D.").foregroundStyle(.secondary)
   ScrollView {
    VStack(spacing:10){
     if d.trainingPaths.isEmpty {source(0);Divider();source(1)}
     if d.trainingPaths.isEmpty && d.second != -2 && d.route != "Multiview" {
      Divider();source(2)
      if d.extra[0] != -2 {Divider();source(3)}
     }
    }.padding(.horizontal,4)
   }.frame(height:290)
   if d.channels.contains(-5) {
    Text("NDI nativo · informe o formato exato da fonte progressiva. Sem áudio.").font(.caption).fixedSize(horizontal:false,vertical:true)
   }
   Text("Para PGM + multiview, escolha a webcam USB da ATEM em A e a captura HDMI em B. Configure as saídas na mesa.").fixedSize(horizontal:false,vertical:true)
   Button("Concluir"){d.showInputs=false}.buttonStyle(.borderedProminent)
  }.padding(18).frame(width:425).background(panel).preferredColorScheme(.dark)
 }
}
extension Desk {
 func openInputs(){
  if inputWindow==nil {
   let w=NSWindow(contentRect:NSRect(x:0,y:0,width:960,height:680),styleMask:[.titled,.closable,.resizable],backing:.buffered,defer:false)
   w.isReleasedWhenClosed=false;w.title="REWIND • Entradas";w.center()
   w.contentView=NSHostingView(rootView:InputWall(d:self))
   inputWindow=w
  }
  inputWindow?.makeKeyAndOrderFront(nil)
 }
}
struct InputWall:View {
 @ObservedObject var d:Desk
 private let labels=["A","B","C","D"]
 var body:some View {
  GeometryReader { geometry in
   TimelineView(.periodic(from:.now,by:0.2)) { ctx in
    ScrollView {
     VStack(alignment:.leading,spacing:12) {
      HStack {
       VStack(alignment:.leading,spacing:3) {
        Text(d.trainingPaths.isEmpty ? "MONITOR DE ENTRADAS":"FONTES DO TREINO").font(.headline)
        Text("Prévia das fontes · sem áudio").font(.caption).foregroundStyle(Color.white.opacity(0.7))
       }
       Spacer()
       Label(d.trainingPaths.isEmpty ? (d.live ? "CAPTURA ATIVA":"CAPTURA PARADA"):(d.live ? "EM EXECUÇÃO":"AGUARDANDO INÍCIO"),systemImage:d.live ? "record.circle":"pause.circle")
        .font(.caption.bold()).foregroundStyle(d.live ? Color.green:Color.white)
      }
      LazyVGrid(columns:Array(repeating:GridItem(.flexible(),spacing:12),count:geometry.size.width<700 ? 1:2),spacing:12) {
       ForEach(0..<min(4,max(0,d.countInputs)),id:\.self) { i in
        camera(i,at:ctx.date,limit:d.countInputs>2 && geometry.size.width>=700 ? max(135,(geometry.size.height-94)/2-115):geometry.size.height)
       }
      }
      if d.countInputs==0 {Text("Nenhuma entrada configurada").padding()}
     }.padding(14)
    }.background(Color(red:0.055,green:0.063,blue:0.078)).preferredColorScheme(.dark)
   }
  }.frame(minWidth:340,minHeight:240)
 }
 private func camera(_ i:Int,at now:Date,limit:CGFloat)->some View {
  let id=d.channels[i]
  let monitor=i>0 && d.route=="Multiview"
  let identity=i==0 && d.pgmInput ? "PGM":monitor ? "MULTIVIEW":labels[i]
  let name=id == -6 && d.trainingPaths.indices.contains(i) ? "Treino · "+(d.trainingPaths[i] as NSString).lastPathComponent:id == -2 ? "Entrada desligada":id == -5 ? "NDI · "+d.ndiNames[i]:id == -4 ? "SRT · porta \(d.ports[i])":id == -3 ? "Rede UDP · porta \(d.ports[i])":id == -1 ? "Simulação":(d.inputs[String(id)] ?? "Dispositivo indisponível")
  let file=media.appendingPathComponent("fight-buffer/"+d.current+"/input"+String(i)+".jpg")
  let modified=(try? file.resourceValues(forKeys:[.contentModificationDateKey]))?.contentModificationDate
  let age=modified.map{max(0,now.timeIntervalSince($0))}
  let fresh=d.live && id != -2 && (age.map{$0<2} ?? false)
  let image: NSImage? = fresh ? (try? Data(contentsOf:file)).flatMap{NSImage(data:$0)}:nil
  let healthy=image != nil
  let alarm=d.health.indices.contains(i) && d.health[i].alarm
  let tint:Color = !d.live || id == -2 ? .gray:!healthy ? .red:alarm ? .orange:.green
  let state=id == -2 ? "DESLIGADA":!d.live ? "EM ESPERA":!healthy ? "SEM IMAGEM":alarm ? "ATENÇÃO":"IMAGEM ATUALIZADA"
  return VStack(alignment:.leading,spacing:8) {
   HStack(alignment:.top) {
    Text(identity).font(.system(.headline,design:.monospaced)).padding(.horizontal,8).padding(.vertical,5)
     .background(Color.white.opacity(0.12),in:RoundedRectangle(cornerRadius:4))
    VStack(alignment:.leading,spacing:3) {
     Text(name).font(.subheadline.bold()).lineLimit(2).help(name)
     Text(monitor ? "Só monitor · não grava como câmera":"Entrada \(labels[i]) · câmera").font(.caption).foregroundStyle(Color.white.opacity(0.72))
    }
    Spacer(minLength:0)
   }
   Color.black.aspectRatio(16/9,contentMode:.fit).frame(maxHeight:limit).frame(maxWidth:.infinity).background(Color.black).overlay {
    if let image {Image(nsImage:image).resizable().scaledToFit()}
    else {
     VStack(spacing:8) {
      Image(systemName:d.live ? "exclamationmark.triangle":"video.slash").font(.title2)
      Text(id == -2 ? "Entrada desligada":d.live ? "Imagem indisponível":"Aguardando captura").font(.subheadline.bold())
      Text(d.live ? "Confira a fonte e a conexão":"Inicie a gravação para acompanhar").font(.caption)
     }.foregroundStyle(Color.white.opacity(0.85)).padding()
    }
   }.clipped()
   HStack {
    Label(state,systemImage:!d.live ? "pause.circle":healthy ? "checkmark.circle.fill":"exclamationmark.circle.fill").font(.caption.bold()).foregroundStyle(tint)
    Spacer()
    if d.live,let age {Text(String(format:"há %.1f s",age)).font(.caption.monospacedDigit()).foregroundStyle(Color.white.opacity(0.75))}
   }
   Text(d.health.indices.contains(i) ? (i==0 ? "Referência de tempo A · ":"Diferença em relação a A · ")+d.health[i].label:"Saúde de sincronia ainda indisponível")
    .font(.caption.monospacedDigit()).foregroundStyle(alarm ? Color.orange:Color.white.opacity(0.75)).fixedSize(horizontal:false,vertical:true)
  }.padding(10).background(Color.white.opacity(0.045),in:RoundedRectangle(cornerRadius:8))
   .overlay(RoundedRectangle(cornerRadius:8).stroke(tint.opacity(0.65),lineWidth:1))
 }
}

extension Desk {
 func watchISO(){
  let p=NSOpenPanel();p.allowsMultipleSelection=true
  p.message="Escolha até quatro gravações em disco ou em um volume montado. O REWIND observa o tamanho dos arquivos até você desligar."
  if p.runModal() == .OK {
   guard (1...4).contains(p.urls.count) else {note="Escolha de um a quatro vídeos";return}
   watched=p.urls.map{$0.path};lastBytes=[];fileLabels=[];pollFiles()
  }
 }
 func pollFiles(){
  guard !watched.isEmpty && !readingFiles else{return}
  readingFiles=true
  let paths=watched
  DispatchQueue.global(qos:.utility).async {
   let bytes=paths.map{path -> Int64 in
    guard let attrs=try? FileManager.default.attributesOfItem(atPath:path),let n=attrs[.size] as? NSNumber else{return -1}
    return n.int64Value
   }
   DispatchQueue.main.async { [weak self] in
    guard let self else{return}
    self.readingFiles=false
    guard paths==self.watched else{return}
    self.fileLabels=bytes.enumerated().map{ i,n in
     let old=self.lastBytes.indices.contains(i) ? self.lastBytes[i] : -1
     let state=n<0 ? "Indisponível" : old<0 ? "Lendo" : n>old ? "Crescendo" : n<old ? "Reduzido" : "Estável"
     return (paths[i] as NSString).lastPathComponent+" · "+state
    }
    self.lastBytes=bytes
   }
  }
 }
 func poi(_ duration:Int?=nil){
  guard !busy else{return}
  let size=duration ?? self.size
  if live {send("mark",["size":size],"Lance salvo")}
  else if !watched.isEmpty {
   send("tails",["paths":watched,"size":size,"fight":fight,"round":round],"POI dos arquivos · confira os ângulos")
  } else if let clip=selected {
   let pos=preview.currentTime().seconds*previewSpeed
   let q=preview.rate>0 && pos.isFinite ? min(clip.frames-1,max(0,Int(pos*Double(clip.fps)))):frame
   send("preview_poi",["source":clip.id,"end":q+1,"size":size],"POI salvo em Lances · "+stamp(q/clip.fps))
  }
 }
}
extension Console {
 func offsets(_ values:[Int])->String {
  values.enumerated().map{["A","B","C","D"][$0.offset]+" "+String(format:"%+d",$0.element)}.joined(separator:"   ")
 }
 var syncMenu:some View {
  let run=d.runs.first{$0.key==d.current}
  return Menu(run?.sync == nil ? "Sincronia":"Sincronia ✓"){
   Text("Mostre um cartão branco em todas as câmeras e aguarde 2 s.")
   Button("Diagnosticar sincronismo"){d.clearSyncDiagnosis();d.send("diagnose_sync",["key":d.current],"Diagnóstico concluído")}.disabled(!d.live || d.current.isEmpty || d.busy)
   if d.live, let diagnosis=d.syncDiagnosis {
    Text(diagnosis.message).font(.caption).fixedSize(horizontal:false,vertical:true)
    ForEach(Array(diagnosis.lines().enumerated()),id:\.offset){_,line in Text(line).font(.caption2).fixedSize(horizontal:false,vertical:true)}
   }
   Button("Medir últimos 5 s"){d.send("measure",["key":d.current],"Medição pronta · abra Sincronia para aplicar")}
   if let candidate=run?.candidate {
    Button("Aplicar em quadros · "+offsets(candidate)){d.send("apply_sync",["key":d.current],"Calibrado para novos POIs")}
   }
   if let values=run?.sync {
    Text("Ativo · "+offsets(values))
    Button("Remover dos próximos POIs"){d.send("clear_sync",["key":d.current],"Calibração removida")}
   }
  }.fixedSize()
 }
}

// Training sources use the same capture and monitor paths as live cameras.
extension Desk {
 func stopTraining(){
  guard !live && !busy else{return}
  trainingPaths=[];device = -1;second = -2;extra=[-2,-2];route="Câmera";pgmInput=false
  note="Treino encerrado · simulação selecionada"
 }
 func trainVideos(){
  guard !live && !busy else{return}
  let panel=NSOpenPanel()
  panel.allowsMultipleSelection=true;panel.canChooseDirectories=false
  panel.allowedFileTypes=["mov","mp4","m4v","mkv","mxf","ts"]
  panel.prompt="Carregar treino"
  panel.message="Escolha 1–4 vídeos para A–D, na ordem exibida. A prévia abre o vídeo completo da câmera A. Iniciar treino grava os vídeos inteiros em repetição, sem áudio."
  guard panel.runModal() == .OK else{return}
  guard !live && !busy else{return}
  let urls=panel.urls
  guard (1...4).contains(urls.count),urls.allSatisfy({$0.isFileURL && ["mov","mp4","m4v","mkv","mxf","ts"].contains($0.pathExtension.lowercased()) && FileManager.default.isReadableFile(atPath:$0.path)}) else {
   note="Escolha de 1 a 4 vídeos locais legíveis MOV, MP4, M4V, MKV, MXF ou TS";return
  }
  openVideo(urls[0],training:urls)
 }
 func configureTraining(_ urls:[URL]){
  trainingPaths=urls.map{$0.path}
  device = -6;second=urls.count>1 ? -6 : -2
  extra=[urls.count>2 ? -6 : -2,urls.count>3 ? -6 : -2]
  route="Câmera";pgmInput=false
  watched=[];fileLabels=[];lastBytes=[]

 }
}
