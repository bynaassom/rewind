import AVFoundation
import Metal

class MotionRenderer:NSObject,AVVideoCompositing {
 class var shader:String {"""
 #include <metal_stdlib>
 using namespace metal;
 inline float2 sourcePoint(float2 p,float4 affine,float2 offset) {
   return float2(dot(p,affine.xy),dot(p,affine.zw))+offset;
 }
 kernel void warp(texture2d<float,access::sample> a [[texture(0)]],
                  texture2d<float,access::sample> b [[texture(1)]],
                  texture2d<float,access::write> dst [[texture(2)]],
                  constant float4 &params [[buffer(0)]],
                  constant float4 &affine [[buffer(1)]],
                  uint2 block [[threadgroup_position_in_grid]],
                  uint k [[thread_index_in_threadgroup]]) {
   constexpr sampler s(coord::pixel,address::clamp_to_edge,filter::linear);
   // Exact endpoints need no motion search or threadgroup synchronization.
   if(params.w<=0.001 || params.w>=0.999){
     for(uint i=k;i<1024;i+=320){
       uint2 p=block*32+uint2(i%32,i/32);
       if(p.x>=dst.get_width() || p.y>=dst.get_height())continue;
       float2 q=sourcePoint(float2(p)+0.5,affine,params.yz);
       dst.write((params.w<=0.001 ? a.sample(s,q) : b.sample(s,q))*float4(params.xxx,1.0),p);
     }
     return;
   }

   threadgroup float scores[289];
   threadgroup float2 vector;
   threadgroup float confidence;
   float t=params.w;
   float2 origin=float2(block*32);
   threadgroup float ref[49];
   if(t>0.001 && k<49){
     float2 q=sourcePoint(origin+float2((k%7+1)*4,(k/7+1)*4)+0.5,affine,params.yz);
     ref[k]=dot(a.sample(s,q).rgb,float3(.2126,.7152,.0722));
   }
   threadgroup_barrier(mem_flags::mem_threadgroup);
   if(k<289){
     float2 d=float2(int(k%17)*2-16,int(k/17)*2-16);
     float score=0;
     if(t>0.001){
       for(int y=4;y<=28;y+=4) for(int x=4;x<=28;x+=4){
         float2 q=sourcePoint(origin+float2(x,y)+0.5,affine,params.yz);
         float v=ref[(y/4-1)*7+x/4-1]-dot(b.sample(s,q+d).rgb,float3(.2126,.7152,.0722));
         score+=v*v;
       }
     }
     scores[k]=score+0.00001*dot(d,d);
   }
   threadgroup_barrier(mem_flags::mem_threadgroup);
   if(k==0){
     uint best=144;
     for(uint i=0;i<289;i++)if(scores[i]<scores[best])best=i;
     vector=float2(int(best%17)*2-16,int(best/17)*2-16);
     confidence=1.0-smoothstep(0.0025,0.01,max(0.0,scores[best]-0.00001*dot(vector,vector))/49.0);
   }
   threadgroup_barrier(mem_flags::mem_threadgroup);
   for(uint i=k;i<1024;i+=320){
     uint2 p=block*32+uint2(i%32,i/32);
     if(p.y>=dst.get_height()||p.x>=dst.get_width())continue;
     float2 q=sourcePoint(float2(p)+0.5,affine,params.yz);
     // Unmatched tiles (occlusion or out-of-range motion) use an unwarped blend.
     float4 warped=mix(a.sample(s,q-t*vector),b.sample(s,q+(1-t)*vector),t);
     dst.write((mix(mix(a.sample(s,q),b.sample(s,q),t),warped,confidence))*float4(params.xxx,1.0),p);
   }
 }
 """}
 class var threads:Int {320}
 let device=MTLCreateSystemDefaultDevice()
 lazy var queue=device?.makeCommandQueue()
 lazy var pipeline:MTLComputePipelineState? = {
  guard let d=device,let lib=try? d.makeLibrary(source:Self.shader,options:nil),let f=lib.makeFunction(name:"warp") else{return nil}
  return try? d.makeComputePipelineState(function:f)
 }()
 var cache:CVMetalTextureCache?
 let lock=NSLock()
 var sourcePixelBufferAttributes:[String:any Sendable]? {requiredPixelBufferAttributesForRenderContext}
 var requiredPixelBufferAttributesForRenderContext:[String:any Sendable] {
  [kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,kCVPixelBufferMetalCompatibilityKey as String:true]
 }
 func renderContextChanged(_ newRenderContext:AVVideoCompositionRenderContext){}
 // Return the original only when no composition or resizing is needed.
 static func original(_ a:CVPixelBuffer,_ b:CVPixelBuffer,_ t:Float,_ transform:CGAffineTransform,_ size:CGSize)->CVPixelBuffer? {
  guard transform.isIdentity,t.isFinite,t<=0.001 || t>=0.999 || a === b else{return nil}
  let source=t>=0.999 ? b:a
  guard CGFloat(CVPixelBufferGetWidth(source))==size.width,
        CGFloat(CVPixelBufferGetHeight(source))==size.height,
        CVPixelBufferGetPixelFormatType(source)==kCVPixelFormatType_32BGRA else{return nil}
  return source
 }
 func startRequest(_ r:AVAsynchronousVideoCompositionRequest){
  lock.lock();defer{lock.unlock()}
  func fail(){r.finish(with:NSError(domain:"REWIND",code:7,userInfo:[NSLocalizedDescriptionKey:"Metal indisponível. Use Fusão."]))}
  guard let ins=r.videoCompositionInstruction as? AVVideoCompositionInstruction,
        let main=ins.layerInstructions.last,let top=ins.layerInstructions.first,
        let a=r.sourceFrame(byTrackID:main.trackID) else{return fail()}
  let b=r.sourceFrame(byTrackID:top.trackID) ?? a
  var m=CGAffineTransform.identity,lo:Float=0,hi:Float=0,range=CMTimeRange.zero
  main.getTransformRamp(for:r.compositionTime,start:&m,end:nil,timeRange:nil)
  top.getOpacityRamp(for:r.compositionTime,startOpacity:&lo,endOpacity:&hi,timeRange:&range)
  let t=range.duration.seconds>0 ? lo+(hi-lo)*Float((r.compositionTime-range.start).seconds/range.duration.seconds):lo
  var start:Float=1,end:Float=1,fade=CMTimeRange.zero
  var gain:Float=1
  if main.getOpacityRamp(for:r.compositionTime,startOpacity:&start,endOpacity:&end,timeRange:&fade) {
   gain=fade.duration.seconds>0 ? start+(end-start)*Float((r.compositionTime-fade.start).seconds/fade.duration.seconds):start
   gain=max(0,min(1,gain))
  }
  if gain==1,let source=Self.original(a,b,t,m,r.renderContext.size) {
   r.finish(withComposedVideoFrame:source)
   return
  }
  guard let out=r.renderContext.newPixelBuffer() else{return fail()}
  if gain==1,m.isIdentity, let shared=self as? SharedMotionRenderer,
     shared.render(a,b,out,min(1,max(0,t))) {
   r.finish(withComposedVideoFrame:out)
   return
  }
  guard let d=device,let pipe=pipeline,let cmd=queue?.makeCommandBuffer() else{return fail()}
  if cache==nil {CVMetalTextureCacheCreate(nil,nil,d,nil,&cache)}
  guard let cache else{return fail()}
  func tex(_ frame:CVPixelBuffer)->CVMetalTexture? {
   var result:CVMetalTexture?
   CVMetalTextureCacheCreateTextureFromImage(nil,cache,frame,nil,.bgra8Unorm,CVPixelBufferGetWidth(frame),CVPixelBufferGetHeight(frame),0,&result)
   return result
  }
  guard let x=tex(a),let y=tex(b),let z=tex(out),let enc=cmd.makeComputeCommandEncoder() else{return fail()}
  let inv=m.inverted()
  var params=SIMD4<Float>(gain,Float(inv.tx),Float(inv.ty),min(1,max(0,t)))
  enc.setComputePipelineState(pipe)
  enc.setBytes(&params,length:16,index:0)
  var affine=SIMD4<Float>(Float(inv.a),Float(inv.c),Float(inv.b),Float(inv.d))
  enc.setBytes(&affine,length:16,index:1)
  for (i,v) in [x,y,z].enumerated(){enc.setTexture(CVMetalTextureGetTexture(v),index:i)}
  enc.dispatchThreadgroups(MTLSize(width:(CVPixelBufferGetWidth(out)+31)/32,height:(CVPixelBufferGetHeight(out)+31)/32,depth:1),threadsPerThreadgroup:MTLSize(width:Self.threads,height:1,depth:1))
  enc.endEncoding();cmd.commit()
  withExtendedLifetime([x,y,z]){cmd.waitUntilCompleted()}
  guard cmd.status == .completed else{return fail()}
  r.finish(withComposedVideoFrame:out)
 }
}

class FastMotionRenderer:MotionRenderer {
 override class var threads:Int {128}
 override class var shader:String {"""
 #include <metal_stdlib>
 using namespace metal;
 inline float2 sourcePoint(float2 p,float4 affine,float2 offset) {
   return float2(dot(p,affine.xy),dot(p,affine.zw))+offset;
 }
 kernel void warp(texture2d<float,access::sample> a [[texture(0)]],
                  texture2d<float,access::sample> b [[texture(1)]],
                  texture2d<float,access::write> dst [[texture(2)]],
                  constant float4 &params [[buffer(0)]],
                  constant float4 &affine [[buffer(1)]],
                  uint2 block [[threadgroup_position_in_grid]],
                  uint k [[thread_index_in_threadgroup]]) {
   constexpr sampler s(coord::pixel,address::clamp_to_edge,filter::linear);
   // Exact endpoints need no motion search or threadgroup synchronization.
   if(params.w<=0.001 || params.w>=0.999){
     for(uint i=k;i<1024;i+=128){
       uint2 p=block*32+uint2(i%32,i/32);
       if(p.x>=dst.get_width() || p.y>=dst.get_height())continue;
       float2 q=sourcePoint(float2(p)+0.5,affine,params.yz);
       dst.write((params.w<=0.001 ? a.sample(s,q) : b.sample(s,q))*float4(params.xxx,1.0),p);
     }
     return;
   }

   threadgroup float scores[81];
   threadgroup float2 vector;
   threadgroup float confidence;
   float t=params.w;
   float2 origin=float2(block*32);
   // Cache the reference tile once instead of sampling it for all 81 candidates.
   threadgroup float ref[49];
   if(k<49){
     float2 q=sourcePoint(origin+float2((k%7+1)*4,(k/7+1)*4)+0.5,affine,params.yz);
     ref[k]=dot(a.sample(s,q).rgb,float3(.2126,.7152,.0722));
   }
   threadgroup_barrier(mem_flags::mem_threadgroup);
   if(k<81){
     float2 d=float2(int(k%9)*2-8,int(k/9)*2-8);
     float score=0;
     if(t>0.001){
       for(int y=4;y<=28;y+=4) for(int x=4;x<=28;x+=4){
         float2 q=sourcePoint(origin+float2(x,y)+0.5,affine,params.yz);
         float v=ref[(y/4-1)*7+x/4-1]-dot(b.sample(s,q+d).rgb,float3(.2126,.7152,.0722));
         score+=v*v;
       }
     }
     scores[k]=score+0.000001*dot(d,d);
   }
   threadgroup_barrier(mem_flags::mem_threadgroup);
   if(k==0){
     uint best=40;
     for(uint i=0;i<81;i++)if(scores[i]<scores[best])best=i;
     vector=float2(int(best%9)*2-8,int(best/9)*2-8);
     confidence=1.0-smoothstep(0.0025,0.01,max(0.0,scores[best]-0.000001*dot(vector,vector))/49.0);
   }
   threadgroup_barrier(mem_flags::mem_threadgroup);
   for(uint i=k;i<1024;i+=128){
     uint2 p=block*32+uint2(i%32,i/32);
     if(p.y>=dst.get_height()||p.x>=dst.get_width())continue;
     float2 q=sourcePoint(float2(p)+0.5,affine,params.yz);
     // Unmatched tiles (occlusion or out-of-range motion) use an unwarped blend.
     float4 warped=mix(a.sample(s,q-t*vector),b.sample(s,q+(1-t)*vector),t);
     dst.write((mix(mix(a.sample(s,q),b.sample(s,q),t),warped,confidence))*float4(params.xxx,1.0),p);
   }
 }
 """
}
}

// Keep the bundled library resident while wgpu owns background resources.
private enum SharedGPU {
 typealias Create = @convention(c) (UInt32,UInt32)->UnsafeMutableRawPointer?
 typealias Render = @convention(c) (UnsafeMutableRawPointer,UnsafeRawPointer,UnsafeRawPointer,UnsafeMutableRawPointer,Int,Float)->Int32
 typealias Free = @convention(c) (UnsafeMutableRawPointer)->Void
 static let api:(Create,Render,Free)? = {
  guard let url=Bundle.main.resourceURL?.appendingPathComponent("runtime/librwnd.dylib"),
        let lib=dlopen(url.path,RTLD_NOW | RTLD_LOCAL),
        let make=dlsym(lib,"rwnd_motion_create"),
        let frame=dlsym(lib,"rwnd_motion_frame"),
        let release=dlsym(lib,"rwnd_motion_free") else{return nil}
  return (unsafeBitCast(make,to:Create.self),unsafeBitCast(frame,to:Render.self),unsafeBitCast(release,to:Free.self))
 }()
}

// Accessed only under MotionRenderer.lock. Fall back to native Metal for
// crop/scale, padded rows, unsupported sizes or a lost GPU context.
final class SharedMotionRenderer:FastMotionRenderer {
 private var ctx:UnsafeMutableRawPointer?
 private var width=0
 private var failed=false
 deinit { if let ctx {SharedGPU.api?.2(ctx)} }
 // Initialize the pipeline before the first interpolated frame when possible.
 override func renderContextChanged(_ context:AVVideoCompositionRenderContext){
  let size=context.size
  guard size==CGSize(width:1280,height:720) || size==CGSize(width:1920,height:1080) else{return}
  DispatchQueue.global(qos:.userInitiated).async { [weak self] in
   guard let self else{return}
   self.lock.lock();defer{self.lock.unlock()}
   if self.width==0 {self.prepare(Int(size.width),Int(size.height))}
  }
 }
 private func prepare(_ w:Int,_ h:Int){
  guard width != w,let api=SharedGPU.api else{return}
  if let ctx {api.2(ctx)}
  ctx=api.0(UInt32(w),UInt32(h))
  width=w
 }
 func render(_ a:CVPixelBuffer,_ b:CVPixelBuffer,_ out:CVPixelBuffer,_ t:Float)->Bool {
  guard !failed, let api=SharedGPU.api else{return false}
  let w=CVPixelBufferGetWidth(out),h=CVPixelBufferGetHeight(out)
  guard (w==1280 && h==720)||(w==1920 && h==1080),
        [a,b,out].allSatisfy({CVPixelBufferGetWidth($0)==w && CVPixelBufferGetHeight($0)==h &&
          CVPixelBufferGetBytesPerRow($0)==w*4 && CVPixelBufferGetPixelFormatType($0)==kCVPixelFormatType_32BGRA}),
        a !== out,b !== out else{return false}
  prepare(w,h)
  guard let ctx,CVPixelBufferLockBaseAddress(a,.readOnly)==kCVReturnSuccess else{return false}
  defer {CVPixelBufferUnlockBaseAddress(a,.readOnly)}
  if a !== b && CVPixelBufferLockBaseAddress(b,.readOnly) != kCVReturnSuccess {return false}
  defer {if a !== b {CVPixelBufferUnlockBaseAddress(b,.readOnly)}}
  guard CVPixelBufferLockBaseAddress(out,[])==kCVReturnSuccess else{return false}
  defer {CVPixelBufferUnlockBaseAddress(out,[])}
  guard let x=CVPixelBufferGetBaseAddress(a),let y=CVPixelBufferGetBaseAddress(b),
        let z=CVPixelBufferGetBaseAddress(out) else{return false}
  failed=api.1(ctx,x,y,z,w*h*4,t) != 1
  return !failed
 }
}
