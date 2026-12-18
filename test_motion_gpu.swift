import Foundation
import Metal

@main struct TestMotionGPU {
  static func main() throws {
    guard let d = MTLCreateSystemDefaultDevice(), let queue = d.makeCommandQueue() else {
      fatalError("GPU unavailable")
    }
    for renderer in [MotionRenderer.self, FastMotionRenderer.self] {
      let lib = try d.makeLibrary(source: renderer.shader, options: nil)
      let pipe = try d.makeComputePipelineState(function: lib.makeFunction(name: "warp")!)
      for (w, h) in [(131, 75), (1280, 720), (1920, 1080)] {
        let desc = MTLTextureDescriptor.texture2DDescriptor(
          pixelFormat: .rgba8Unorm, width: w, height: h, mipmapped: false)
        desc.usage = [.shaderRead, .shaderWrite]
        desc.storageMode = .shared
        let a = d.makeTexture(descriptor: desc)!
        let b = d.makeTexture(descriptor: desc)!
        let out = d.makeTexture(descriptor: desc)!
        // A known four-pixel translation gives exact integer reference positions.
        var seed: UInt32 = 19
        let aa = (0..<w * h * 4).map { _ -> UInt8 in
          seed = seed &* 1_664_525 &+ 1_013_904_223
          return UInt8(seed >> 24)
        }
        var bb = aa
        for y in 0..<h {
          let row = y * w * 4
          bb.replaceSubrange((row + 16)..<(row + w * 4), with: aa[row..<(row + w * 4 - 16)])
        }
        let region = MTLRegionMake2D(0, 0, w, h)
        aa.withUnsafeBytes {
          a.replace(region: region, mipmapLevel: 0, withBytes: $0.baseAddress!, bytesPerRow: w * 4)
        }
        bb.withUnsafeBytes {
          b.replace(region: region, mipmapLevel: 0, withBytes: $0.baseAddress!, bytesPerRow: w * 4)
        }
        for t: Float in [0, 0.25, 0.5, 0.75, 1] {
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
          if t == 0 || t == 1 {
            precondition(result == (t == 0 ? aa : bb), "Endpoint mismatch")
          } else {
            // Ignore borders where the translated reference leaves the image.
            let shift = Int(t * 4) * 4
            for y in 0..<h {
              let left = (y * w + 32) * 4
              let right = (y * w + w / 32 * 32 - 32) * 4
              precondition(
                result[left..<right].elementsEqual(aa[(left - shift)..<(right - shift)]),
                "Motion mismatch")
            }
          }
          print(
            "PASS \(renderer) t=\(t), size \(w)x\(h), GPU ms \((cmd.gpuEndTime-cmd.gpuStartTime)*1000)"
          )
        }
      }
    }
  }
}
