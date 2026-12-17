#!/bin/bash
set -eu
D=$(mktemp -d)
sed '/@main struct Rewind/,$d; /  watchKeys();preview/i\
  if ProcessInfo.processInfo.environment["SNAP"]=="1" {device = -5;ndiNames[0]="Fonte de teste";free=Double((try? FileManager.default.attributesOfFileSystem(forPath:NSHomeDirectory())[.systemFreeSize] as? NSNumber)?.int64Value ?? 0)/1e9;note="Prévia de layout · sessão de teste";return}
' Rewind.swift > "$D/Core.swift"
cat > "$D/Snapshot.swift" <<'EOF'
import SwiftUI
import AppKit
@main struct Snapshot{
 @MainActor static func main(){
 _=NSApplication.shared
 NSApp.appearance=NSAppearance(named:.darkAqua)
 func draw<V:View>(_ view:V,_ w:Int,_ h:Int,_ file:String){
 let box=NSHostingView(rootView:view.environment(\\.colorScheme,.dark))
 let rect=NSRect(x:0,y:0,width:w,height:h)
 let win=NSWindow(contentRect:rect,styleMask:[.borderless],backing:.buffered,defer:false)
 win.contentView=box;box.frame=rect
 box.layoutSubtreeIfNeeded()
 RunLoop.main.run(until:Date().addingTimeInterval(0.4))
 let bitmap=box.bitmapImageRepForCachingDisplay(in:box.bounds)!
 box.cacheDisplay(in:box.bounds,to:bitmap)
 try! bitmap.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[1]+"/"+file+".png"))
 }
 draw(Console(),1320,800,"Console")
 draw(Console().routing,461,580,"Entradas")
 let d=Desk();d.device = -5;d.ndiNames[0]="Câmera de teste";d.second = -3;d.extra=[-1,-4]
 draw(InputWall(d:d),960,680,"Monitor")
 }
}
EOF
sed -i '' 's/\\\\.colorScheme/\\.colorScheme/' "$D/Snapshot.swift"
swiftc -suppress-warnings "$D/Core.swift" Extras.swift Effects.swift Motion.swift Inputs.swift Output.swift "$D/Snapshot.swift" -o "$D/snapshot"
SNAP=1 "$D/snapshot" "$PWD"
