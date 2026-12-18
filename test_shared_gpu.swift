import Foundation
import AVFoundation

@main struct SharedBench {
 static func main(){
  let renderer=SharedMotionRenderer()
  for (w,h) in [(1280,720),(1920,1080)] {
   func frame()->CVPixelBuffer {
    var p:CVPixelBuffer?
    precondition(CVPixelBufferCreate(nil,w,h,kCVPixelFormatType_32BGRA,nil,&p)==0)
    return p!
   }
   let a=frame(),b=frame(),out=frame()
   let size=CGSize(width:w,height:h)
   precondition(MotionRenderer.original(a,b,0,.identity,size) === a)
   precondition(MotionRenderer.original(a,b,1,.identity,size) === b)
   precondition(MotionRenderer.original(a,a,0.5,.identity,size) === a)
   precondition(MotionRenderer.original(a,b,0.5,.identity,size)==nil)
   precondition(MotionRenderer.original(a,b,0,CGAffineTransform(translationX:2,y:0),size)==nil)
   precondition(MotionRenderer.original(a,b,1,.identity,.zero)==nil)
   func access(_ p:CVPixelBuffer,_ fn:(UnsafeMutablePointer<UInt32>)->Void){
    precondition(CVPixelBufferLockBaseAddress(p,[])==0)
    defer {CVPixelBufferUnlockBaseAddress(p,[])}
    fn(CVPixelBufferGetBaseAddress(p)!.assumingMemoryBound(to:UInt32.self))
   }
   access(a){src in access(b){dst in
    var seed:UInt32=19
    for i in 0..<w*h {
     seed=seed &* 1664525 &+ 1013904223
     src[i]=seed | 0xff000000
     dst[i]=src[i%w<4 ? i:i-4]
    }
   }}
   for k in 0...4 {
    precondition(renderer.render(a,b,out,Float(k)/4))
    access(a){src in access(out){dst in
     for y in 0..<h {
      for x in 32..<(w-32) {precondition(dst[y*w+x]==src[y*w+x-k],"wrong displacement")}
     }
    }}
   }
   var ms=[Double]()
   for i in 0..<120 {
    let start=ProcessInfo.processInfo.systemUptime
    precondition(renderer.render(a,b,out,[0.25,0.5,0.75][i%3]))
    ms.append((ProcessInfo.processInfo.systemUptime-start)*1000)
   }
   print(w,h,"120 frames, mean ms",ms.reduce(0,+)/120,"p95",ms.sorted()[113],"over 16.67 ms",ms.filter{$0>1000/60}.count)
  }
 }
}
