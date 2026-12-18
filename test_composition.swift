import AVFoundation

// Read the actual output of the app's composition, including the last held
// frame and the cut boundary. A fourth bright source frame is outside the cut.
@main struct CompositionCheck {
 static func main() throws {
  for hd in [false,true] {
   let w=hd ? 1920:1280,h=hd ? 1080:720
   let clip=Clip(id:1,name:"levels",fps:60,frames:4,url:"\(w).mov",fight:"1",round:"1")
   if !hd {
    for mode in 0...4 {
     let cut=Cut(id:1,start:0,end:3,speed:0.5)
     let (asset,points,video)=try renderPlan([cut,cut],[clip],blend:mode>0,motion:mode>1,wide:mode==3,shared:mode==4,dipFrames:6)
     precondition(points.count==2 && points[1].seconds==0.1 && asset.duration.seconds==0.2)
     let reader=try AVAssetReader(asset:asset)
     let output=AVAssetReaderVideoCompositionOutput(videoTracks:asset.tracks(withMediaType:.video),videoSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
     output.videoComposition=video;reader.add(output)
     precondition(reader.startReading())
     var pixels=[Int]()
     while let sample=output.copyNextSampleBuffer(){
      let image=CMSampleBufferGetImageBuffer(sample)!
      CVPixelBufferLockBaseAddress(image,.readOnly)
      pixels.append(Int(CVPixelBufferGetBaseAddress(image)!.assumingMemoryBound(to:UInt8.self)[CVPixelBufferGetBytesPerRow(image)*360+640*4]))
      CVPixelBufferUnlockBaseAddress(image,.readOnly)
     }
     print("dip",mode,pixels)
     precondition(reader.status == .completed && pixels.count==12 && pixels[6]<6 && pixels[5]<pixels[4] && pixels[7]>5 && abs(pixels[11]-192)<5,"mode \(mode) \(pixels)")
    }
   }
   for markers in [false,true] {
   for zoom in [1.0,1.5] {
    let cut=Cut(id:1,start:0,end:3,speed:0.5,crop:Crop(zoom:zoom))
    let pair=["rotated.mov","markers.mov"].enumerated().map {
     Clip(id:$0.offset+1,name:"marker",fps:60,frames:4,url:$0.element,fight:"1",round:"1")
    }
    let second=Cut(id:2,start:0,end:3,speed:0.5,crop:Crop(zoom:zoom))
    let (asset,_,video)=try renderPlan(markers ? [cut,second]:[cut,cut],markers ? pair:[clip],blend:true,motion:true,shared:true,fullHD:hd)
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
     if markers {
      let frame=values.count-1
      let levels=frame<6 ? [68,164,20,116]:[20,68,116,164]
      let delta=[0,12,24,36,48,48][frame%6]
      for j in 0..<4 {
       let x=j%2==0 ? w/4:3*w/4, y=j<2 ? h/4:3*h/4
       let actual=Int(data[y*stride+4*x])
       precondition(abs(actual-levels[j]-delta)<=4,"frame \(frame) quadrant \(j) actual \(actual)")
      }
      continue
     }
     for y in [8,h/2,h-9] {for x in [8,w/2,w-9] {for c in 0..<3 {
      let value=Int(data[y*stride+4*x+c])
      precondition(abs(value-expected[(values.count-1)%6])<=4,"\(w) zoom \(zoom) frame \(values.count) value \(value)")
     }}}
    }
    precondition(reader.status == .completed && values.count==12)
    print(w,zoom,markers ? "orientation OK":"levels OK",values.count)
   }
   }
  }
 }
}
