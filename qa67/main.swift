import AVFoundation
import AppKit
let f=LocalFeed(fullHD:true)
f.destination="NDI"
f.writer=FileHandle.standardOutput
func frame(_ id:Int32) {
 var b:CVPixelBuffer?
 CVPixelBufferCreate(nil,f.width,f.height,kCVPixelFormatType_32BGRA,nil,&b)
 CVPixelBufferLockBaseAddress(b!,[])
 memset(CVPixelBufferGetBaseAddress(b!)!,id,CVPixelBufferGetBytesPerRow(b!)*f.height)
 CVPixelBufferUnlockBaseAddress(b!,[])
 f.latest=b!
 precondition(f.sendFrame(missed:0))
}
func log(_ s:String){FileHandle.standardError.write(Data((s+"\n").utf8))}
frame(48)
precondition(readLine()=="blocked")
frame(96)
f.bindItem(nil)
frame(160)
frame(224)
log("queued")
f.worker.sync {}
precondition(f.completed==3 && f.pending==0)
log("3 complete")
