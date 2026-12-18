import Foundation
import Metal

@main struct TestOcclusionGPU {
  static func main() throws {
    guard let d = MTLCreateSystemDefaultDevice(), let queue = d.makeCommandQueue() else {
      fatalError("GPU unavailable")
    }
    for renderer in [MotionRenderer.self, FastMotionRenderer.self] {
      let lib = try d.makeLibrary(source: renderer.shader, options: nil)
      let pipe = try d.makeComputePipelineState(function: lib.makeFunction(name: "warp")!)
      for (w, h) in [(128, 128)] {
        let desc = MTLTextureDescriptor.texture2DDescriptor(
          pixelFormat: .rgba8Unorm, width: w, height: h, mipmapped: false)
        desc.usage = [.shaderRead, .shaderWrite]
        desc.storageMode = .shared
        let a = d.makeTexture(descriptor: desc)!
        let b = d.makeTexture(descriptor: desc)!
        let out = d.makeTexture(descriptor: desc)!
        var seed: UInt32 = 19
        let aa = (0..<w*h*4).map { _ -> UInt8 in
          seed = seed &* 1664525 &+ 1013904223
          return UInt8(seed >> 24)
        }
        var bb = aa
        // Fast pan outside both search windows plus a newly occluding rectangle.
        for y in 0..<h {for x in 0..<w {for c in 0..<4 {
          bb[(y*w+x)*4+c] = x>=48 && x<96 && y>=32 && y<96 ? 255 : aa[(y*w+max(0,x-32))*4+c]
        }}}
        let region = MTLRegionMake2D(0, 0, w, h)
        aa.withUnsafeBytes {
          a.replace(region: region, mipmapLevel: 0, withBytes: $0.baseAddress!, bytesPerRow: w * 4)
        }
        bb.withUnsafeBytes {
          b.replace(region: region, mipmapLevel: 0, withBytes: $0.baseAddress!, bytesPerRow: w * 4)
        }
        for baseline in [true,false] {
        let shader = baseline ? renderer.shader.replacingOccurrences(of:"warped,confidence",with:"warped,1.0") : renderer.shader
        let lib = try d.makeLibrary(source:shader,options:nil)
        let pipe = try d.makeComputePipelineState(function:lib.makeFunction(name:"warp")!)
        for t: Float in [0.5] {
          let cmd = queue.makeCommandBuffer()!
          let e = cmd.makeComputeCommandEncoder()!
          var p = SIMD4<Float>(1, 0, 0, t)
          e.setComputePipelineState(pipe)
          e.setBytes(&p, length: 16, index: 0)
          var affine = SIMD4<Float>(1,0,0,1)
          e.setBytes(&affine,length:16,index:1)
          for (i, tex) in [a, b, out].enumerated() { e.setTexture(tex, index: i) }
          e.dispatchThreadgroups(
            MTLSize(width: (w + 31) / 32, height: (h + 31) / 32, depth: 1),
            threadsPerThreadgroup: MTLSize(width: renderer.threads, height: 1, depth: 1))
          e.endEncoding()
          cmd.commit()
          cmd.waitUntilCompleted()
          precondition(cmd.status == .completed)
          var result = [UInt8](repeating: 0, count: w * h * 4)
          result.withUnsafeMutableBytes {
            out.getBytes($0.baseAddress!, bytesPerRow: w * 4, from: region, mipmapLevel: 0)
          }
          var error=0.0
          for i in result.indices {
            let reference=(Double(aa[i])+Double(bb[i]))/2
            error += abs(Double(result[i])-reference)
          }
          print("baseline=\(baseline) blend-reference MAE=\(error/Double(result.count))")
          print(
            "PASS \(renderer) t=\(t), size \(w)x\(h), GPU ms \((cmd.gpuEndTime-cmd.gpuStartTime)*1000)"
          )
        }
      }
    }
    }
  }
}
