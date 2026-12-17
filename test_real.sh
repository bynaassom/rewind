#!/bin/bash
set -eu
D=$(mktemp -d)
mkdir "$D/sessao"
sed '/@main struct Rewind/,$d' Rewind.swift >"$D/Core.swift"
sed -i '' "s|^let home = .*|let home = URL(fileURLWithPath:\"$D\")|" "$D/Core.swift"
cat > "$D/Real.swift" <<'END'
import AVFoundation
@main struct Real {
 static func main()throws{
 let token=ProcessInfo.processInfo.beginActivity(options:[.userInitiated,.latencyCritical],reason:"Reprodução de teste")
 defer {ProcessInfo.processInfo.endActivity(token)}
 for fps in [60,30] {
 let clip=Clip(id:1,name:"Luta",fps:fps,frames:fps*4,url:"luta\(fps).mp4",fight:"1",round:"1")
 let cut=Cut(id:1,start:0,end:fps*3,speed:0.5)
 for gpu in ["Metal","Amplo","Fusão"]{
 let (asset,_,video)=try renderPlan([cut],[clip],blend:true,motion:gpu != "Fusão",wide:gpu=="Amplo")
 let item=AVPlayerItem(asset:asset)
 item.videoComposition=video
 let player=AVPlayer(playerItem:item)
 let output=AVPlayerItemVideoOutput(pixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
 item.add(output)
 let deadline=Date().addingTimeInterval(10)
 var n=0
 player.play()
 while Date()<deadline && player.currentTime().seconds<5.95 {
 RunLoop.main.run(until:Date().addingTimeInterval(0.003))
 let t=player.currentTime()
 if output.hasNewPixelBuffer(forItemTime:t),output.copyPixelBuffer(forItemTime:t,itemTimeForDisplay:nil) != nil {n+=1}
 }
 player.pause()
 print(fps,gpu,n,player.currentTime().seconds,item.error as Any,asset.duration.seconds,player.timeControlStatus.rawValue);fflush(stdout)
 precondition(n>=300 && player.currentTime().seconds>=5.95)
 let job=AVAssetExportSession(asset:asset,presetName:AVAssetExportPresetHighestQuality)!
 job.videoComposition=video;job.outputFileType = .mp4;job.outputURL=media.appendingPathComponent("out\(fps)-\(gpu).mp4")
 let sem=DispatchSemaphore(value:0)
 job.exportAsynchronously{sem.signal()}
 _=sem.wait(timeout:.now()+30)
 precondition(job.status == .completed)
 }
 }
 }
}
END
ffmpeg -v error -ss 8 -i "$1" -an -t 4 -vf fps=30 -c:v libx264 -preset ultrafast -g 1 -sc_threshold 0 "$D/sessao/luta30.mp4"
ffmpeg -v error -ss 2 -i "$2" -an -t 4 -vf fps=60 -c:v libx264 -preset ultrafast -g 1 -sc_threshold 0 "$D/sessao/luta60.mp4"
swiftc -suppress-warnings "$D/Core.swift" Extras.swift Effects.swift Motion.swift Inputs.swift Output.swift "$D/Real.swift" -o "$D/test"
"$D/test"
for f in "$D"/sessao/out*.mp4; do
 echo "$(basename "$f")"
 test "$(ffprobe -v error -show_entries stream=nb_frames -of csv=p=0 "$f")" = 360
 ffmpeg -v error -xerror -i "$f" -f null -
done
echo "360 frames each OK"
