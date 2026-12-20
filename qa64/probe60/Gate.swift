import Foundation
import Darwin

// Serial worker. The first accepted byte commits the access unit.
// A partial unit must finish to preserve H.264 framing.
func sendCurrent(_ packet:Data,fd:Int32,lock:NSLock,accepted:()->Void = {},valid:()->Bool)throws->Bool {
 try packet.withUnsafeBytes { (raw:UnsafeRawBufferPointer) -> Bool in
  guard let start=raw.baseAddress, raw.count>0 else {throw CocoaError(.fileWriteUnknown)}
  var offset=0
  let deadline=DispatchTime.now()+0.5
  while offset<raw.count {
   if offset==0 {
    lock.lock()
    guard valid() else {lock.unlock();return false}
   }
   let n=Darwin.send(fd,start.advanced(by:offset),raw.count-offset,MSG_DONTWAIT)
   let err=errno
   if offset==0 {if n>0 {accepted()};lock.unlock()}
   if n>0 {offset+=n;continue}
   guard n<0, (err==EINTR || err==EAGAIN || err==EWOULDBLOCK),
         DispatchTime.now()<deadline else {throw CocoaError(.fileWriteUnknown)}
   var p=pollfd(fd:fd,events:Int16(POLLOUT),revents:0)
   if poll(&p,1,5)<0 && errno != EINTR {throw CocoaError(.fileWriteUnknown)}
  }
  return true
 }
}
func nonBlockingSender(_ fd:Int32)throws {
 let flags=fcntl(fd,F_GETFL)
 guard flags>=0,fcntl(fd,F_SETFL,flags | O_NONBLOCK)==0 else {throw CocoaError(.fileWriteUnknown)}
}
import CoreImage
final class Mirror58 {
 var pending=false
 let space=CGColorSpaceCreateDeviceRGB()
 func prepare(_ image:CVPixelBuffer?,_ ctx:CIContext){
  pending=false
  guard let dst=prepare60() else { print("DROP58");return }
  if let image {ctx.render(CIImage(cvPixelBuffer:image),toBitmap:dst,rowBytes:7680,bounds:CGRect(x:0,y:0,width:1920,height:1080),format:.BGRA8,colorSpace:space)}
  else {memset(dst,0,1920*1080*4)}
  pending=true
 }
 func publish(){if pending {publish60();pending=false}}
}
