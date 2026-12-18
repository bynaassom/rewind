import Foundation
import Metal

@main struct TestExtendedMotionGPU {
  static func main() throws {
    guard let d = MTLCreateSystemDefaultDevice(), let queue = d.makeCommandQueue() else {
      fatalError("GPU unavailable")
    }
    for renderer in [MotionRenderer.self, FastMotionRenderer.self] {
      let lib = try d.makeLibrary(source: renderer.shader, options: nil)
      let pipe = try d.makeComputePipelineState(function: lib.makeFunction(name: "warp")!)
      for distance in [4,8] {
        let w=128,h=128
        let desc = MTLTextureDescriptor.texture2DDescriptor(
          pixelFormat: .rgba8Unorm, width: w, height: h, mipmapped: false)
        desc.usage = [.shaderRead, .shaderWrite]
        desc.storageMode = .shared
        let a = d.makeTexture(descriptor: desc)!
        let b = d.makeTexture(descriptor: desc)!
        let out = d.makeTexture(descriptor: desc)!
        // A known horizontal translation gives exact integer reference positions.
        var seed: UInt32 = 19
        let aa = (0..<w * h * 4).map { _ -> UInt8 in
          seed = seed &* 1_664_525 &+ 1_013_904_223
          return UInt8(seed >> 24)
        }
        var bb = aa
        for y in 0..<h {
          let row = y * w * 4
          bb.replaceSubrange((row + distance*4)..<(row + w * 4), with: aa[row..<(row + w * 4 - distance*4)])
        }
        let region = MTLRegionMake2D(0, 0, w, h)
        aa.withUnsafeBytes {
          a.replace(region: region, mipmapLevel: 0, withBytes: $0.baseAddress!, bytesPerRow: w * 4)
        }
        bb.withUnsafeBytes {
          b.replace(region: region, mipmapLevel: 0, withBytes: $0.baseAddress!, bytesPerRow: w * 4)
        }
        let transforms:[(String,SIMD4<Float>,Float,Float)] = [
          ("identity",[1,0,0,1],0,0),("90",[0,-1,1,0],128,0),
          ("180",[-1,0,0,-1],128,128),("mirror",[-1,0,0,1],128,0),
          ("270",[0,1,-1,0],0,128),("pan",[1,0,0,1],6,-4)]
        for (mode,matrix,dx,dy) in transforms {
        for t: Float in [0, 0.5, 1] {
          let cmd = queue.makeCommandBuffer()!
          let e = cmd.makeComputeCommandEncoder()!
          var p = SIMD4<Float>(1, dx,dy, t)
          e.setComputePipelineState(pipe)
          e.setBytes(&p, length: 16, index: 0)
          var affine=matrix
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
          for y in 32..<96 { for x in 32..<96 {
            let position:(Int,Int)
            switch mode {
            case "90":position=(127-y,x)
            case "180":position=(127-x,127-y)
            case "270":position=(y,127-x)
            case "mirror":position=(127-x,y)
            case "pan":position=(x+6,y-4)
            default:position=(x,y)
            }
            let sx=position.0-Int(t*Float(distance))
            for c in 0..<4 {
              precondition(result[(y*w+x)*4+c]==aa[(position.1*w+sx)*4+c],"Transform mismatch")
            }
          }}
          print(
            "PASS mode=\(mode) distance=\(distance) \(renderer) t=\(t), size \(w)x\(h), GPU ms \((cmd.gpuEndTime-cmd.gpuStartTime)*1000)"
          )
        }
      }
      }
    }
  }
}
