"""Run against a built Mac app, with an isolated catalog and no live output."""
import subprocess, tempfile, sys
from pathlib import Path

source = Path(sys.argv[1]).resolve(strict=True)
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    app = root / 'Check.app'
    subprocess.run(['cp','-cR','REWIND.app',app],check=True)
    harness = root/'Check.swift'
    text = Path('Rewind.swift').read_text().split('@main struct Rewind:App')[0]
    text = text.replace('FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/REWIND")','URL(fileURLWithPath:CommandLine.arguments[1])')
    assert 'let home = URL(fileURLWithPath:CommandLine.arguments[1])' in text
    text=text.replace('@StateObject var d=Desk()', '@ObservedObject var d:Desk')
    harness.write_text(text + '''
@main struct Check {
 @MainActor static func main(){
  _ = NSApplication.shared
  let d=Desk()
  defer {Delegate.engine.close()}
  func wait(_ condition:()->Bool){
   let deadline=Date().addingTimeInterval(30)
   while !condition() && Date()<deadline {RunLoop.main.run(until:Date().addingTimeInterval(0.05))}
   precondition(condition(),d.note)
  }
  wait{!d.busy}
  let first=URL(fileURLWithPath:CommandLine.arguments[2])
  let second=URL(fileURLWithPath:CommandLine.arguments[3])
  d.openVideo(first)
  wait{!d.busy && d.frame>0}
  let original=d.selected!.id
  d.still()
  precondition(d.selected!.frames==960 && d.b==960)
  d.seek(750)
  d.poi(5)
  wait{!d.busy}
  precondition(d.clips.count==2 && d.selected?.id==original && d.program.currentItem==nil)
  let marker=d.clips.last!
  d.seek(959)
  d.poi(3)
  wait{!d.busy}
  precondition(d.clips.last?.start==870 && d.clips.last?.end==960)
  d.choose(marker)
  precondition(d.a==601 && d.b==751 && d.frame==601)
  d.seek(840);d.markIn()
  d.seek(929);d.markOut()
  d.add()
  wait{!d.busy}
  precondition(d.cuts.count==1 && d.cuts[0].start==840 && d.cuts[0].end==930)
  d.quality=0
  d.takePreview()
  wait{d.program.currentTime().seconds>0}
  precondition(abs(d.program.currentItem!.duration.seconds-3)<0.01)
  d.stop()
  d.send("rename",["id":marker.id,"title":"Câmera geral"])
  wait{!d.busy}
  precondition(d.selected?.name=="Câmera geral" && d.a==840 && d.b==930)
  let console=Console(d:d)
  console.changeCurve(0,[100,50,100])
  wait{!d.busy}
  precondition(d.cuts.first?.curve==[100,50,100])
  d.save(d.cuts+d.cuts)
  wait{!d.busy}
  let overrides=["rw.shortcut.in":"z","rw.shortcut.out":"x","rw.shortcut.queue":"q","rw.shortcut.toIn":"h","rw.shortcut.toOut":"l","rw.shortcut.right":"right","rw.shortcut.left":"left"]
  UserDefaults.standard.setVolatileDomain(overrides,forName:UserDefaults.argumentDomain)
  d.selectCut(1)
  d.seek(850)
  precondition(d.handleOperatorKey("z") && d.a==850)
  d.seek(900)
  precondition(d.handleOperatorKey("x") && d.b==901)
  precondition(d.handleOperatorKey("h") && d.frame==850)
  precondition(d.handleOperatorKey("right") && d.frame==851)
  precondition(d.handleOperatorKey("l") && d.frame==900)
  precondition(d.handleOperatorKey("left") && d.frame==899)
  d.renaming=true
  precondition(!d.handleOperatorKey("z") && d.a==850)
  d.renaming=false
  precondition(d.handleOperatorKey("q"))
  wait{!d.busy}
  precondition(d.cuts.count==2 && d.cuts[0].start==840 && d.cuts[1].start==850 && d.cuts[1].end==901)
  precondition(PanelDivider.adjusted(235,180,1,190...320)==320)
  precondition(PanelDivider.adjusted(78,50,-1,56...140)==56)
  print("OK keyboard, rename guard, targeted trim and divider limits")
  let suite=UUID().uuidString
  let store=UserDefaults(suiteName:suite)!
  defer {store.removePersistentDomain(forName:suite)}
  let view=NSHostingView(rootView:console.defaultAppStorage(store))
  let w=NSWindow(contentRect:NSRect(x:0,y:0,width:1320,height:800),styleMask:[.borderless],backing:.buffered,defer:false)
  w.contentView=view
  var sizes=[CGSize]()
  func measure(_ v:NSView){
   if v is AVPlayerView {sizes.append(v.frame.size)}
   v.subviews.forEach{measure($0)}
  }
  for mode in 0...2 {
   if mode>0 {
    store.set(mode==1 ? 0.38:0.55,forKey:"layout.balance")
    store.set(mode==1 ? 190:320,forKey:"layout.library")
    store.set(mode==1 ? 60:140,forKey:"layout.track")
    store.set(mode==2,forKey:"layout.full")
    store.set(mode==2,forKey:"layout.right")
   }
   w.setContentSize(mode==2 ? NSSize(width:1190,height:720):NSSize(width:1320,height:800))
   RunLoop.main.run(until:Date().addingTimeInterval(0.35))
   view.layoutSubtreeIfNeeded()
   sizes=[];measure(view)
   print("Layout",mode,view.bounds,sizes)
   precondition(sizes.count==2 && sizes.allSatisfy{$0.height>100 && abs($0.width/$0.height-16.0/9)<0.02})
  }
  d.save([])
  wait{!d.busy}
  print("OK 960/960 frames, two POIs, IN 840 OUT 930, 3s program")
  d.program.replaceCurrentItem(with:AVPlayerItem(url:d.selected!.file))
  let pgm=d.program.currentItem
  d.openVideo(second,training:[second,first])
  precondition(d.openingVideo)
  wait{!d.busy && d.selected?.id != original && d.frame>0 && !d.strip.isEmpty}
  precondition(d.program.currentItem === pgm && !d.live && d.cuts.isEmpty)
  precondition(d.trainingPaths==[second.path,first.path] && d.device == -6)
  print("Preview",d.selected!.frames,d.selected!.fps,"frame",d.frame,"thumbnails",d.strip.count)
  let id=d.selected!.id
  let missing=home.appendingPathComponent("missing.mp4")
  d.openVideo(missing,training:[missing])
  wait{!d.busy}
  precondition(d.importError != nil && d.selected?.id==id && d.trainingPaths==[second.path,first.path] && !d.openingVideo)
  d.fps=30
  d.toggleCapture()
  wait{!d.busy}
  precondition(d.live && d.countInputs==2,d.note)
  wait{(0...1).allSatisfy{i in
   NSImage(contentsOf:media.appendingPathComponent("fight-buffer/"+d.current+"/input"+String(i)+".jpg")) != nil
  }}
  precondition(d.program.currentItem === pgm && d.selected?.id==id)
  d.toggleCapture()
  wait{!d.busy}
  precondition(!d.live && d.program.currentItem === pgm && d.selected?.id==id)
  d.stopTraining()
  precondition(d.trainingPaths.isEmpty && d.device == -1)
  d.quality=0
  d.takePreview()
  wait{d.program.currentItem !== pgm && d.program.currentTime().seconds>0}
  precondition(d.cuts.isEmpty && d.playing)
  d.stop()
  print("OK: isolated preview, failed import, training A+B, monitors, stop, explicit program playback")
 }
}
''')
    binary=app/'Contents/MacOS/REWIND'
    subprocess.run(['swiftc','-parse-as-library','-suppress-warnings',harness,'Extras.swift','Effects.swift','Motion.swift','Inputs.swift','Output.swift','-o',binary],check=True)
    subprocess.run(['codesign','-s','-','--force',app],check=True)
    old=root/'old.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','smptebars=s=320x180:r=30','-t','32','-preset','ultrafast',old],check=True)
    subprocess.run([binary,root/'session',old,source],check=True,timeout=100)
