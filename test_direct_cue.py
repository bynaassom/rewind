"""Short 720p native OBS opening tests. Loopback only, no real session."""
from pathlib import Path
import socket
import subprocess
import tempfile

runtime = Path("REWIND.app/Contents/Resources/runtime").resolve()
with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("127.0.0.1", 19736))
    root = Path(tmp)
    src = root / "sample.mp4"
    subprocess.run([runtime / "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc2=size=320x180:rate=30", "-t", "1", "-threads", "2", src], check=True)
    (root / "Feed.swift").write_text(Path("Output.swift").read_text().split("extension Desk {")[0])
    (root / "main.swift").write_text("""
import AVFoundation
let player=AVPlayer()
let feed=LocalFeed(fullHD:false)
func wait(_ seconds:Double){RunLoop.main.run(until:Date().addingTimeInterval(seconds))}
func item()->AVPlayerItem{AVPlayerItem(url:URL(fileURLWithPath:CommandLine.arguments[1]))}
try feed.start(player,executable:URL(fileURLWithPath:CommandLine.arguments[2]))
wait(1)
precondition(!feed.starting && feed.primeDirectOBS)
var events=[String]()
func open(_ label:String){
 feed.cue(player,item:item(),failed:{events.append(label+" failed")}){events.append(label)}
}
feed.worker.async {Thread.sleep(forTimeInterval:1.1)}
open("old")
wait(0.15)
open("replacement")
wait(0.8)
precondition(events.isEmpty && player.rate==0)
wait(0.8)
precondition(events==["replacement"])
feed.worker.async {Thread.sleep(forTimeInterval:0.35)}
open("cancelled")
wait(0.08)
player.replaceCurrentItem(with:nil)
wait(0.5)
precondition(events==["replacement"])
feed.worker.async {Thread.sleep(forTimeInterval:2.35)}
open("timeout")
wait(2.2)
precondition(events==["replacement","timeout failed"] && player.rate==0)
wait(0.65)
precondition(events.count==2)
open("shutdown")
feed.stop()
wait(1.2)
precondition(events==["replacement","timeout failed","shutdown failed"] && !feed.process.isRunning)
print("PASS delayed write, replacement, cancel, timeout, shutdown")
""")
    subprocess.run(["xcrun","swiftc","-suppress-warnings",root/"Feed.swift",root/"main.swift","-o",root/"run"],check=True)
    subprocess.run([root/"run",src,runtime/"ffmpeg"],check=True,timeout=16)
