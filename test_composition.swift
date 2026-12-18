import AVFoundation

// Read the actual output of the app's composition, including the last held
// frame and the cut boundary. A fourth bright source frame is outside the cut.
@main struct CompositionCheck {
 static func main() throws {
  // Fusion at 30fps: different source ranges, curve, zoom, 1080p dip.
  for curved in [false,true] {
   let clip=Clip(id:1,name:"30fps",fps:30,frames:12,url:"white30.mov",fight:"1",round:"1")
   let cuts=[Cut(id:1,start:0,end:6,speed:0.5,curve:curved ? [100,25,100]:nil,crop:Crop(zoom:1.5)),Cut(id:1,start:8,end:12,speed:0.5)]
   let (asset,points,video)=try renderPlan(cuts,[clip],blend:true,fullHD:true,dipFrames:6)
   let duration=Double(cuts.flatMap{$0.ranges(30)}.reduce(Int64(0)){$0+$1.1})/60000
   precondition(abs(asset.duration.seconds-duration)<0.0001)
   let reader=try AVAssetReader(asset:asset)
   let output=AVAssetReaderVideoCompositionOutput(videoTracks:asset.tracks(withMediaType:.video),videoSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
   output.videoComposition=video;reader.add(output);precondition(reader.startReading())
   var count=0,minimum=255
   while let sample=output.copyNextSampleBuffer(){
    let image=CMSampleBufferGetImageBuffer(sample)!
    precondition(CVPixelBufferGetWidth(image)==1920 && CVPixelBufferGetHeight(image)==1080)
    CVPixelBufferLockBaseAddress(image,.readOnly)
    let value=Int(CVPixelBufferGetBaseAddress(image)!.assumingMemoryBound(to:UInt8.self)[540*CVPixelBufferGetBytesPerRow(image)+960*4])
    CVPixelBufferUnlockBaseAddress(image,.readOnly)
    let time=CMSampleBufferGetPresentationTimeStamp(sample).seconds
    let expected=255*min(1,abs(time-points[1].seconds)/0.1)
    precondition(abs(Double(value)-expected)<5,"30fps dip brightness")
    minimum=min(minimum,value);count+=1
   }
   precondition(reader.status == .completed && abs(Double(count)-duration*60)<1.01 && minimum<45)
   print("Fusion30 curve",curved,"duration",duration,"frames",count,"minimum",minimum)
  }
  for hd in [false,true] {
   let w=hd ? 1920:1280,h=hd ? 1080:720
   let clip=Clip(id:1,name:"levels",fps:60,frames:4,url:"\(w).mov",fight:"1",round:"1")
   if !hd {
    for length in [6,12] {
     let c=Clip(id:1,name:"white",fps:60,frames:4,url:"white.mov",fight:"1",round:"1")
     let cut=Cut(id:1,start:0,end:4,speed:0.25)
     let (asset,_,video)=try renderPlan([cut,cut,cut],[c],blend:true,dipFrames:length)
     let reader=try AVAssetReader(asset:asset)
     let output=AVAssetReaderVideoCompositionOutput(videoTracks:asset.tracks(withMediaType:.video),videoSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
     output.videoComposition=video;reader.add(output)
     precondition(reader.startReading())
     var index=0
     while let sample=output.copyNextSampleBuffer(){
      let image=CMSampleBufferGetImageBuffer(sample)!
      CVPixelBufferLockBaseAddress(image,.readOnly)
      let actual=Int(CVPixelBufferGetBaseAddress(image)!.assumingMemoryBound(to:UInt8.self)[CVPixelBufferGetBytesPerRow(image)*360+640*4])
      CVPixelBufferUnlockBaseAddress(image,.readOnly)
      let distance=min(abs(index-16),abs(index-32))
      let expected=min(255,255*distance/min(8,length))
      precondition(abs(actual-expected)<=4,"frame \(index) expected \(expected) got \(actual)")
      index+=1
     }
     precondition(index==48 && reader.status == .completed)
     print("three cuts OK",length)
    }
    for white in [true,false] {
    let fixture=white ? Clip(id:1,name:"white",fps:60,frames:4,url:"white.mov",fight:"1",round:"1"):clip
    for mode in 0...4 {
     let cut=Cut(id:1,start:0,end:3,speed:0.5)
     let (asset,points,video)=try renderPlan([cut,cut],[fixture],blend:mode>0,motion:mode>1,wide:mode==3,shared:mode==4,dipFrames:6)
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
     let expectedDip=white ? [255,255,255,255,170,85,0,85,170,255,255,255]:[32,72,112,152,128,64,0,24,75,152,192,192]
     precondition(reader.status == .completed && pixels.count==expectedDip.count)
     if white || mode>0 {
      precondition(zip(pixels,expectedDip).allSatisfy{abs($0-$1)<=4},"mode \(mode) \(pixels)")
     }
     if white {continue}
     precondition(reader.status == .completed && pixels.count==12 && pixels[6]<6 && pixels[5]<pixels[4] && pixels[7]>5 && abs(pixels[11]-192)<5,"mode \(mode) \(pixels)")
    }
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
