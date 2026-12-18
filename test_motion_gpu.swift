import Foundation
import Metal
@main struct TestMotionGPU {
 static func main() throws {
 guard let d=MTLCreateSystemDefaultDevice(),let queue=d.makeCommandQueue() else {fatalError("GPU unavailable")}
 for renderer in [MotionRenderer.self,FastMotionRenderer.self] {
 let lib=try d.makeLibrary(source:renderer.shader,options:nil)
 let pipe=try d.makeComputePipelineState(function:lib.makeFunction(name:"warp")!)
 let w=131,h=75
 let desc=MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.rgba8Unorm,width:w,height:h,mipmapped:false)
 desc.usage=[.shaderRead,.shaderWrite];desc.storageMode = .shared
 let a=d.makeTexture(descriptor:desc)!,b=d.makeTexture(descriptor:desc)!,out=d.makeTexture(descriptor:desc)!
 let aa=(0..<w*h*4).map{UInt8(($0*13)%251)},bb=(0..<w*h*4).map{UInt8(($0*7+51)%251)}
 let region=MTLRegionMake2D(0,0,w,h)
 aa.withUnsafeBytes{a.replace(region:region,mipmapLevel:0,withBytes:$0.baseAddress!,bytesPerRow:w*4)}
 bb.withUnsafeBytes{b.replace(region:region,mipmapLevel:0,withBytes:$0.baseAddress!,bytesPerRow:w*4)}
 for t:Float in [0,1] {
 let cmd=queue.makeCommandBuffer()!,e=cmd.makeComputeCommandEncoder()!
 var p=SIMD4<Float>(1,0,0,t)
 e.setComputePipelineState(pipe);e.setBytes(&p,length:16,index:0)
 for (i,tex) in [a,b,out].enumerated(){e.setTexture(tex,index:i)}
 e.dispatchThreadgroups(MTLSize(width:(w+31)/32,height:(h+31)/32,depth:1),threadsPerThreadgroup:MTLSize(width:renderer.threads,height:1,depth:1));e.endEncoding();cmd.commit();cmd.waitUntilCompleted()
 precondition(cmd.status == .completed)
 var result=[UInt8](repeating:0,count:w*h*4)
 result.withUnsafeMutableBytes{out.getBytes($0.baseAddress!,bytesPerRow:w*4,from:region,mipmapLevel:0)}
 precondition(result == (t==0 ? aa:bb),"Endpoint mismatch")
 print("PASS \(renderer) endpoint \(t), odd size \(w)x\(h), GPU ms \((cmd.gpuEndTime-cmd.gpuStartTime)*1000)")
 }
 }
 }
}
