"""Short direct and buffered native OBS opening tests. Loopback only, no real session."""
from pathlib import Path
import os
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
    feed_source = Path("Output.swift").read_text().split("extension Desk {")[0]
    # Delay delivery independently of encoding. Observe writes on the main queue.
    marker = "try writer.write(contentsOf:packet)\n         recordWrite(sampled)"
    assert feed_source.count(marker) == 1
    feed_source = feed_source.replace(marker, "if restart {Thread.sleep(forTimeInterval:0.18)}\n         " + marker +
        "\n         if restart && sampled != nil {DispatchQueue.main.async {openingWritten=true}}")
    (root / "Feed.swift").write_text(feed_source)
    (root / "main.swift").write_text("""
import AVFoundation
let player=AVPlayer()
var openingWritten=false
let buffered=CommandLine.arguments[3]=="buffered"
let feed=LocalFeed(fullHD:CommandLine.arguments[3] != "direct")
func wait(_ seconds:Double){RunLoop.main.run(until:Date().addingTimeInterval(seconds))}
func item()->AVPlayerItem{AVPlayerItem(url:URL(fileURLWithPath:CommandLine.arguments[1]))}
try feed.start(player,executable:URL(fileURLWithPath:CommandLine.arguments[2]))
wait(1)
precondition(!feed.starting && feed.needsCue && (buffered ? feed.playoutDepth==6 : feed.primeDirectOBS))
var events=[String]()
func open(_ label:String){
 feed.cue(player,item:item(),failed:{events.append(label+" failed")}){precondition(!buffered || openingWritten);events.append(label)}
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
feed.clearProgram()
precondition(feed.attached == nil)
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
print(CommandLine.arguments[3],"PASS delayed write, replacement, cancel, timeout, shutdown")
""")
    subprocess.run(["xcrun","swiftc","-suppress-warnings",root/"Feed.swift",root/"main.swift","-o",root/"run"],check=True)
    for mode in ("direct", "direct60", "buffered"):
        subprocess.run([root/"run",src,runtime/"ffmpeg",mode],check=True,timeout=16,
                       env=dict(os.environ, RW_PLAYOUT_FRAMES="6" if mode=="buffered" else "0"))
