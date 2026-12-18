import AVFoundation

// Read the actual output of the app's composition, including the last held
// frame and the cut boundary. A fourth bright source frame is outside the cut.
@main struct CompositionCheck {
 static func main() throws {
  for hd in [false,true] {
   let w=hd ? 1920:1280,h=hd ? 1080:720
   let clip=Clip(id:1,name:"levels",fps:60,frames:4,url:"\(w).mov",fight:"1",round:"1")
   for zoom in [1.0,1.5] {
    let cut=Cut(id:1,start:0,end:3,speed:0.5,crop:Crop(zoom:zoom))
    let (asset,_,video)=try renderPlan([cut,cut],[clip],blend:true,motion:true,shared:true,fullHD:hd)
    let reader=try AVAssetReader(asset:asset)
    let output=AVAssetReaderVideoCompositionOutput(videoTracks:asset.tracks(withMediaType:.video),
     videoSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
    output.videoComposition=video
    reader.add(output)
    precondition(reader.startReading())
    let expected=[32,72,112,152,192,192]
    var values=[Int]()
    while let sample=output.copyNextSampleBuffer() {
     let image=CMSampleBufferGetImageBuffer(sample)!
     precondition(CVPixelBufferGetWidth(image)==w && CVPixelBufferGetHeight(image)==h)
     precondition(CVPixelBufferLockBaseAddress(image,.readOnly)==0)
     defer {CVPixelBufferUnlockBaseAddress(image,.readOnly)}
     let data=CVPixelBufferGetBaseAddress(image)!.assumingMemoryBound(to:UInt8.self)
     let stride=CVPixelBufferGetBytesPerRow(image)
     values.append(Int(data[stride*(h/2)+4*(w/2)]))
     for y in [8,h/2,h-9] {for x in [8,w/2,w-9] {for c in 0..<3 {
      let value=Int(data[y*stride+4*x+c])
      precondition(abs(value-expected[(values.count-1)%6])<=4,"\(w) zoom \(zoom) frame \(values.count) value \(value)")
     }}}
    }
    precondition(reader.status == .completed && values.count==12)
    print(w,zoom,values)
   }
  }
 }
}
