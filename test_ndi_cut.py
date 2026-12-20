"""Block a raw NDI frame mid-write, then replace the selection or stop."""
from pathlib import Path
import os
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    source = Path("Output.swift").read_text().split("extension Desk {")[0]
    (root/"Feed.swift").write_text(source.replace("private(set) ", "").replace("private ", ""))
    (root/"main.swift").write_text("""
import AVFoundation
import AppKit
let mode = CommandLine.arguments[1]
let feed = LocalFeed(fullHD:true)
feed.destination = ProgramRoute.ndi.rawValue
let pipe = Pipe()
feed.writer = pipe.fileHandleForWriting
func submit(_ id:Int32) {
    var image:CVPixelBuffer?
    precondition(CVPixelBufferCreate(nil,feed.width,feed.height,kCVPixelFormatType_32BGRA,nil,&image)==0)
    let frame = image!
    CVPixelBufferLockBaseAddress(frame,[])
    memset(CVPixelBufferGetBaseAddress(frame)!,id,CVPixelBufferGetBytesPerRow(frame)*feed.height)
    CVPixelBufferUnlockBaseAddress(frame,[])
    feed.latest = frame
    precondition(feed.sendFrame(missed:0))
}
feed.cutPending = true
submit(17)
var bytes = pipe.fileHandleForReading.readData(ofLength:4096)
precondition(bytes.count == 4096)
if mode != "freeze" {submit(34)}
switch mode {
case "stop":
    feed.stop()
case "freeze", "black":
    if mode == "black" {feed.bindItem(nil)}
    precondition(feed.sendFrame(missed:0))
    feed.worker.async {try? feed.writer?.close()}
default:
    feed.bindItem(nil)
    feed.cutPending = true
    submit(51)
    submit(68)
    feed.worker.async {try? feed.writer?.close()}
}
bytes.append(pipe.fileHandleForReading.readDataToEndOfFile())
feed.worker.sync {}
let sequences:[String:[UInt8]] = ["stop":[17], "switch":[17,51,68], "freeze":[17,17], "black":[17,0]]
let expected = sequences[mode]!
let size = feed.width*feed.height*4
precondition(bytes.count == size*expected.count)
for (i,id) in expected.enumerated() {
    precondition(bytes[i*size..<(i+1)*size].allSatisfy{$0==id})
}
precondition(feed.completed == expected.count && feed.pending == 0)
print(CommandLine.arguments[1],expected)
""")
    subprocess.run(["swiftc", "-suppress-warnings", "Feed.swift", "main.swift", "-o", "check"],
                   cwd=root, check=True, timeout=60)
    for cue in ("0", "1"):
        for mode in ("switch", "stop", "freeze", "black"):
            subprocess.run(["./check", mode], cwd=root, check=True, timeout=10,
                           env=dict(os.environ, RW_NDI_CUE=cue))
