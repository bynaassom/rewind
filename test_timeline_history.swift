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
  d.send("import",["path":CommandLine.arguments[1],"fight":1,"round":1]);settle()
  guard let id=d.clips.first?.id else {fatalError(d.note)}
  let x=Cut(id:id,start:0,end:30,speed:1,curve:[100,50,100],crop:Crop(zoom:1.5))
  let y=Cut(id:id,start:30,end:50,speed:0.5)
  d.save([x,y]);settle();precondition(d.cuts==[x,y],d.note)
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
  d.pickCut(0,false);d.pickCut(1,true)
  precondition(d.chosenCuts==[0,1] && d.editingCut==nil)
  d.trim(0,left:true,value:-10)
  precondition(!d.busy && d.chosenCuts==[0,1] && d.past.count==1)
  d.pickCut(1,true);precondition(d.chosenCuts==[0])
  precondition(d.editingCut==0 && d.a==0 && d.b==30 && d.curve==x.curve)
  d.pickCut(1,true);d.pickCut(0,true)
  precondition(d.chosenCuts==[1] && d.editingCut==1 && d.a==30 && d.b==50 && d.speed==0.5)
  d.pickCut(1,true)
  precondition(d.chosenCuts.isEmpty && d.editingCut==nil)
  d.checked=[id];d.selectCut(1)
  precondition(d.checked.isEmpty && d.editingCut==1)
  d.checked=[id];d.trim(0,left:true,value:5)
  d.pickCut(1,true);d.selectCut(1)
  precondition(d.busy && d.checked==[id] && d.chosenCuts==[1] && d.editingCut==1 && d.a==30)
  settle()
  precondition(d.checked.isEmpty && d.chosenCuts==[0] && d.editingCut==0 && d.frame==5 && d.a==5)
  d.save([Cut(id:id,start:0,end:5,speed:99),y],trimFocus:(1,false));settle()
  precondition(d.chosenCuts==[0] && d.editingCut==0 && d.a==5 && d.b==30 && d.frame==5)
  let trimmed=d.cuts
  precondition(trimmed[0].start==5 && trimmed[0].curve==x.curve && trimmed[0].crop==x.crop)
  d.trim(0,left:false,value:0);settle()
  precondition(d.cuts[0].end==6 && d.cuts[1]==y && d.b==6 && d.frame==5)
  d.restoreTimeline(redo:false);settle();precondition(d.cuts==trimmed)
  d.selectCut(0);d.seek(12)
  d.moveCut(0,to:1)
  precondition(d.busy && d.editingCut==0 && d.chosenCuts==[0])
  settle();precondition(d.cuts[0]==y)
  precondition(d.chosenCuts==[1] && d.editingCut==1 && d.frame==12 && d.curve==x.curve)
  d.pickCut(0,true)
  d.moveCut(1,to:0);settle()
  precondition(d.cuts==trimmed && d.chosenCuts==[0,1] && d.editingCut==nil)
  d.moveCut(0,to:1);settle()
  precondition(d.chosenCuts==[0,1] && d.editingCut==nil)
  d.pickCut(0,false);d.pickCut(1,true)
  precondition(d.handleOperatorKey("",repeating:true,code:51) && !d.busy)
  precondition(d.handleOperatorKey("",code:51));settle();precondition(d.cuts.isEmpty)
  for expected in [[y,trimmed[0]],trimmed,[y,trimmed[0]],trimmed,[x,y],[]] {
   d.restoreTimeline(redo:false);settle();precondition(d.cuts==expected)
  }
  d.restoreTimeline(redo:true);settle();precondition(d.cuts==[x,y])
  d.selectCut(0)
  d.replaceSelected()
  precondition(!d.busy && d.editingCut==0 && d.chosenCuts==[0])
  d.pickCut(1,true)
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
  d.changeCurve(0,nil);settle()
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
  d.duplicateCut(0);d.duplicateCut(0)
  precondition(d.busy && d.cuts==[original])
  settle()
  precondition(d.cuts==[original,original] && d.chosenCuts==[0] && d.editingCut==0 && d.frame==39)
  d.pickCut(1,true);d.duplicateCut(0);settle();d.send("state");settle()
  precondition(d.cuts.count==3 && d.chosenCuts==[0,2] && d.editingCut==nil)
  d.restoreTimeline(redo:false);settle();d.restoreTimeline(redo:false);settle()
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
