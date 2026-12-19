// Compile with the app entry point removed, home redirected to a new temporary
// directory, and the executable inside a disposable copy of the signed bundle.
import Foundation
@main struct TimelineHistoryCheck {
 static func main(){
  precondition(home.path.hasPrefix("/tmp/") && !FileManager.default.fileExists(atPath:home.path))
  let d=Desk()
  defer {Delegate.engine.close()}
  func settle(){
   let deadline=Date().addingTimeInterval(15)
   while d.busy && Date()<deadline {RunLoop.main.run(until:Date().addingTimeInterval(0.02))}
   precondition(!d.busy,d.note)
  }
  settle()
  d.pgm="Preparando";d.playing=true;d.points=[.zero]
  d.nextCut();d.jump(.zero)
  precondition(d.pgm=="Preparando" && d.playing && d.points.count==1)
  d.toggleProgram()
  precondition(!d.playing && d.points.isEmpty && d.pgm=="Em espera")
  let started=Date()
  d.send("import",["path":CommandLine.arguments[1],"fight":1,"round":1]);settle()
  print("Synthetic import ms",Date().timeIntervalSince(started)*1000)
  guard let id=d.clips.first?.id else {fatalError(d.note)}
  let x=Cut(id:id,start:0,end:30,speed:1,curve:[100,50,100],crop:Crop(zoom:1.5))
  let y=Cut(id:id,start:30,end:50,speed:0.5)
  d.save([x,y]);settle();precondition(d.cuts==[x,y],d.note)
  let layout=Console.Layout(sidebar:260,rowPadding:5,trackHeight:94,scale:64,stripHeight:55,balance:0.4,rightBin:true,showStrip:false,reverse:true,wideTrack:false)
  let restored=try! JSONDecoder().decode(Console.Layout.self,from:JSONEncoder().encode(layout))
  precondition(restored.sidebar==260 && restored.balance==0.4 && restored.reverse && restored.rightBin && !restored.showStrip && !restored.wideTrack)
  let ready=DispatchSemaphore(value:0)
  let thumb=LibraryThumbnailStore.shared.image(url:d.clips[0].file,frame:0,fps:d.clips[0].fps){image in
   precondition(image != nil && image!.size.width<=128 && image!.size.height<=72)
   ready.signal()
  }
  let deadline=Date().addingTimeInterval(4)
  while ready.wait(timeout:.now()) != .success {
   precondition(Date()<deadline)
   RunLoop.main.run(until:Date().addingTimeInterval(0.02))
  }
  thumb.cancel()
  // Request more frames than the decoder queue admits simultaneously.
  let rows=(0..<40).map{_ in LibraryThumbnail.Model()}
  for (i,row) in rows.enumerated(){
   var source=d.clips[0];source.start=i;row.load(source)
  }
  let limit=Date().addingTimeInterval(6)
  while rows.contains(where:{$0.image==nil}) && Date()<limit {
   RunLoop.main.run(until:Date().addingTimeInterval(0.02))
  }
  precondition(rows.allSatisfy{$0.image != nil},"Missing thumbnail after queue saturation")
  precondition(x.frameAt(-1)==0 && x.frameAt(1)==29 && y.frameAt(2)==49)
  d.scrub(1,expected:[x,y],fraction:0.5)
  precondition(d.frame==40 && d.editingCut==1)
  d.scrub(0,expected:[y,x],fraction:0)
  precondition(d.frame==40 && d.editingCut==1)
  d.openCurve(1,expected:[x,y])
  d.scrub(0,expected:[x,y],fraction:0)
  precondition(d.frame==40 && d.laneIndex==1)
  d.laneIndex=nil
  for panel in [\Desk.showInputs,\Desk.showKeys,\Desk.showLayout,\Desk.showOutput,\Desk.renaming,\Desk.deleting,\Desk.openingVideo] {
   d[keyPath:panel]=true
   precondition(!d.handleHistoryKey(redo:false,repeating:false) && !d.busy)
   precondition(!d.handleOperatorKey("",code:51))
   d[keyPath:panel]=false
  }
  precondition(d.handleHistoryKey(redo:false,repeating:true) && !d.busy)
  precondition(d.handleHistoryKey(redo:false,repeating:false));settle()
  precondition(d.cuts.isEmpty)
  d.showKeys=true
  precondition(!d.handleHistoryKey(redo:true,repeating:false) && !d.busy)
  d.showKeys=false
  precondition(d.handleHistoryKey(redo:true,repeating:false));settle()
  precondition(d.cuts==[x,y])
  d.pickCut(0,false,expected:d.cuts);d.pickCut(1,true,expected:d.cuts)
  precondition(d.chosenCuts==[0,1] && d.editingCut==nil)
  d.trim(0,expected:x,left:true,value:-10)
  precondition(!d.busy && d.chosenCuts==[0,1] && d.past.count==1)
  d.pickCut(1,true,expected:d.cuts);precondition(d.chosenCuts==[0])
  precondition(d.editingCut==0 && d.a==0 && d.b==30 && d.curve==x.curve)
  d.pickCut(1,true,expected:d.cuts);d.pickCut(0,true,expected:d.cuts)
  precondition(d.chosenCuts==[1] && d.editingCut==1 && d.a==30 && d.b==50 && d.speed==0.5)
  d.pickCut(1,true,expected:d.cuts)
  precondition(d.chosenCuts.isEmpty && d.editingCut==nil)
  d.checked=[id];d.selectCut(1)
  precondition(d.checked.isEmpty && d.editingCut==1)
  d.checked=[id];d.trim(0,expected:x,left:true,value:5)
  d.pickCut(1,true,expected:d.cuts);d.selectCut(1)
  precondition(d.busy && d.checked==[id] && d.chosenCuts==[1] && d.editingCut==1 && d.a==30)
  settle()
  precondition(d.checked.isEmpty && d.chosenCuts==[0] && d.editingCut==0 && d.frame==5 && d.a==5)
  d.save([Cut(id:id,start:0,end:5,speed:99),y],trimFocus:(1,false));settle()
  precondition(d.chosenCuts==[0] && d.editingCut==0 && d.a==5 && d.b==30 && d.frame==5)
  let trimmed=d.cuts
  precondition(trimmed[0].start==5 && trimmed[0].curve==x.curve && trimmed[0].crop==x.crop)
  d.trim(0,expected:trimmed[0],left:false,value:0);settle()
  precondition(d.cuts[0].end==6 && d.cuts[1]==y && d.b==6 && d.frame==5)
  d.restoreTimeline(redo:false);settle();precondition(d.cuts==trimmed)
  d.selectCut(0);d.seek(12)
  d.openCurve(0,expected:trimmed)
  precondition(d.laneIndex==0 && d.shape==x.curve)
  d.moveCut(0,to:1,expected:trimmed)
  precondition(d.busy && d.editingCut==0 && d.chosenCuts==[0])
  settle();precondition(d.cuts[0]==y)
  precondition(d.chosenCuts==[1] && d.editingCut==1 && d.frame==12 && d.curve==x.curve)
  for multi in [false,true] {
   d.pickCut(0,multi,expected:trimmed)
   precondition(d.chosenCuts==[1] && d.editingCut==1 && d.frame==12 && d.curve==x.curve,"Delayed click changed selection after reorder")
  }
  let historyBeforeDrop=d.past
  precondition(d.laneIndex==nil && d.operatorKeysEnabled,"Stale curve panel after reorder")
  d.openCurve(0,expected:trimmed)
  precondition(d.laneIndex==nil && d.operatorKeysEnabled,"Late curve action reopened a replacement cut")
  d.openCurve(0,expected:d.cuts)
  precondition(d.laneIndex==0 && d.shape==[50,50,50])
  d.shape=[50,75,50]
  d.openCurve(1,expected:d.cuts)
  precondition(d.laneIndex==0 && d.shape==[50,75,50])
  d.changeCurve(0,nil)
  precondition(d.laneIndex==nil && !d.busy)
  d.moveCut(0,to:1,expected:trimmed)
  precondition(!d.busy,"Late drop reordered a replacement cut")
  d.moveCut(0,to:1,expected:[y,x])
  precondition(!d.busy,"Drop target changed while source stayed put")
  d.removeCut(0,expected:trimmed)
  precondition(!d.busy,"Late removal targeted a replacement cut")
  d.duplicateCut(1,expected:trimmed)
  precondition(!d.busy,"Late duplication copied a replacement cut")
  d.changeCurve(0,[100,25,100])
  d.trim(0,expected:trimmed[0],left:true,value:12)
  d.trim(0,expected:trimmed[0],left:false,value:42)
  precondition(!d.busy && d.cuts==[y,trimmed[0]] && d.past==historyBeforeDrop)
  precondition(d.chosenCuts==[1] && d.editingCut==1 && d.frame==12)
  d.pickCut(0,true,expected:d.cuts)
  d.moveCut(1,to:0,expected:d.cuts);settle()
  precondition(d.cuts==trimmed && d.chosenCuts==[0,1] && d.editingCut==nil)
  d.moveCut(0,to:1,expected:trimmed);settle()
  precondition(d.chosenCuts==[0,1] && d.editingCut==nil)
  d.pickCut(0,false,expected:d.cuts);d.pickCut(1,true,expected:d.cuts)
  precondition(d.handleOperatorKey("",repeating:true,code:51) && !d.busy)
  precondition(d.handleOperatorKey("",code:51));settle();precondition(d.cuts.isEmpty)
  for expected in [[y,trimmed[0]],trimmed,[y,trimmed[0]],trimmed,[x,y],[]] {
   d.restoreTimeline(redo:false);settle();precondition(d.cuts==expected)
  }
  d.restoreTimeline(redo:true);settle();precondition(d.cuts==[x,y])
  d.selectCut(0)
  d.replaceSelected()
  precondition(!d.busy && d.editingCut==0 && d.chosenCuts==[0])
  d.pickCut(1,true,expected:d.cuts)
  d.save([Cut(id:id,start:0,end:5,speed:99)])
  d.pickSource(d.clips[0],true)
  precondition(d.busy && d.checked.isEmpty && d.chosenCuts==[0,1])
  settle()
  precondition(d.cuts==[x,y] && d.future.count==5 && d.past.count==1)
  precondition(d.chosenCuts==[0,1])
  d.save([y]);settle();precondition(d.future.isEmpty && d.chosenCuts.isEmpty)
  d.selectCut(0)
  d.laneIndex=0;d.shape=[100,20,100]
  d.changeCurve(0,d.shape);settle()
  precondition(d.laneIndex==0 && d.shape==[100,20,100])
  precondition(d.cuts==[y] && d.curve==nil && d.speed==0.5 && d.editingCut==0)
  let shape=[100,75,25,50,100]
  d.shape=shape;d.changeCurve(0,shape)
  precondition(d.busy && d.laneIndex==0)
  precondition(d.curve==nil && d.speed==0.5)
  settle();d.send("state");settle()
  precondition(d.laneIndex==nil)
  d.laneIndex=0;d.changeCurve(0,shape)
  precondition(!d.busy && d.laneIndex==nil)
  precondition(d.cuts[0].curve==shape && d.curve==shape && d.speed==1 && d.editingCut==0)
  d.laneIndex=0;d.changeCurve(0,nil);settle()
  precondition(d.cuts[0].curve==nil && d.curve==nil && d.editingCut==0)
  d.restoreTimeline(redo:false);settle();precondition(d.cuts[0].curve==shape)
  d.restoreTimeline(redo:false);settle();precondition(d.cuts==[y])
  d.selectCut(0);d.still();d.seek(39);d.poi(3);settle()
  precondition(d.clips.contains{$0.marker==39 && $0.start==0 && $0.end==40},d.note)
  d.send("state");settle();precondition(d.cuts==[y])
  d.selectCut(0);d.a=32;d.replaceSelected();settle()
  precondition(d.cuts.count==1 && d.cuts[0].start==32 && d.editingCut==0 && d.chosenCuts==[0])
  d.b=48;d.replaceSelected();settle();d.send("state");settle()
  precondition(d.cuts.count==1 && d.cuts[0].end==48 && d.editingCut==0 && d.chosenCuts==[0])
  d.restoreTimeline(redo:false);settle()
  precondition(d.cuts[0].start==32 && d.cuts[0].end==50)
  guard let marker=d.clips.first(where:{$0.marker==39}) else {fatalError("Missing POI")}
  d.selectCut(0)
  let before=d.past,after=d.future
  d.send("delete_clips",["ids":[marker.id]]);settle()
  precondition(!d.clips.contains{$0.id==marker.id})
  precondition(d.past==before && d.future==after && d.editingCut==0 && d.chosenCuts==[0],"Unrelated POI deletion reset timeline")
  d.restoreTimeline(redo:true);settle();precondition(d.cuts[0].end==48)
  let original=d.cuts[0]
  d.selectCut(0);d.still();d.seek(39)
  d.duplicateCut(0,expected:d.cuts);d.duplicateCut(0,expected:d.cuts)
  precondition(d.busy && d.cuts==[original])
  settle()
  precondition(d.cuts==[original,original] && d.chosenCuts==[0] && d.editingCut==0 && d.frame==39)
  d.pickCut(1,true,expected:d.cuts);d.duplicateCut(0,expected:d.cuts);settle();d.send("state");settle()
  precondition(d.cuts.count==3 && d.chosenCuts==[0,2] && d.editingCut==nil)
  d.removeCut(3,expected:d.cuts);precondition(!d.busy)
  d.removeCut(1,expected:d.cuts);d.removeCut(0,expected:d.cuts)
  precondition(d.busy && d.chosenCuts==[0,2])
  settle();precondition(d.cuts==[original,original] && d.chosenCuts==[0,1])
  d.removeCut(0,expected:d.cuts);settle()
  precondition(d.chosenCuts==[0] && d.editingCut==0 && d.a==original.start && d.b==original.end)
  d.restoreTimeline(redo:false);settle()
  d.selectCut(1);d.seek(39);d.removeCut(0,expected:d.cuts);settle();d.send("state");settle()
  precondition(d.chosenCuts==[0] && d.editingCut==0 && d.frame==39)
  d.removeCut(0,expected:d.cuts);settle();precondition(d.cuts.isEmpty && d.chosenCuts.isEmpty && d.editingCut==nil)
  d.restoreTimeline(redo:false);settle()
  precondition(d.cuts==[original])
  d.selectCut(0);d.still();d.seek(39);d.poi(3);settle()
  guard let other=d.clips.first(where:{$0.marker==39}) else {fatalError("Missing second POI")}
  let prior=d.cuts
  d.save(prior+[Cut(id:other.id,start:0,end:40,speed:1)]);settle()
  precondition(d.cuts.count==2)
  d.restoreTimeline(redo:false);settle();precondition(d.cuts==prior && !d.future.isEmpty)
  d.send("delete_clips",["ids":[other.id]]);settle()
  precondition(d.future.isEmpty && !d.past.isEmpty && d.cuts==prior)
  d.send("delete_clips",["ids":[id]]);settle()
  precondition(d.past.isEmpty && d.future.isEmpty && d.cuts.isEmpty)
  print("PASS timeline history")
 }
}
