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
  d.trim(0,left:true,value:5);settle()
  let trimmed=d.cuts
  precondition(trimmed[0].start==5)
  d.moveCut(0,to:1);settle();precondition(d.cuts[0]==y)
  d.chosenCuts=[0,1];d.removeChosen();settle();precondition(d.cuts.isEmpty)
  for expected in [[y,trimmed[0]],trimmed,[x,y],[]] {
   d.restoreTimeline(redo:false);settle();precondition(d.cuts==expected)
  }
  d.restoreTimeline(redo:true);settle();precondition(d.cuts==[x,y])
  d.save([Cut(id:id,start:0,end:5,speed:99)]);settle()
  precondition(d.cuts==[x,y] && d.future.count==3 && d.past.count==1)
  d.save([y]);settle();precondition(d.future.isEmpty)
  d.send("state");settle();precondition(d.cuts==[y])
  d.send("delete_clips",["ids":[id]]);settle()
  precondition(d.past.isEmpty && d.future.isEmpty && d.cuts.isEmpty)
  print("PASS timeline history")
 }
}
