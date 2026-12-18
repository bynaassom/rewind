"""Exercise the Mac program writer without cameras, network or a packaged app."""
from pathlib import Path
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    source = Path("Output.swift").read_text().split("extension Desk {")[0]
    (root/"Feed.swift").write_text(source)
    (root/"main.swift").write_text("""
import AVFoundation
import AppKit
var pressure=OutputPressure()
pressure.record(1,at:0.95)
precondition(pressure.warning==0)
pressure.record(1,at:1.01)
precondition(pressure.warning==6.01 && pressure.critical==0)
pressure.record(3,at:1.1)
precondition(pressure.critical==6.1)
pressure.record(1,at:2.1)
precondition(pressure.warning==6.1 && pressure.critical==6.1)
pressure.record(5000,at:10)
precondition(pressure.critical==15 && pressure.warning==15)
print("rolling pressure OK")
let player = AVPlayer()
for mode in ["broken", "blocked", "ffmpeg", "timeout", "stalled"] {
    let feed = LocalFeed(fullHD:true)
    var errors = 0, reason = ""
    feed.onFailure = { message in errors += 1; reason = message }
    try feed.start(player, executable:URL(fileURLWithPath:CommandLine.arguments[1]+"/"+mode))
    RunLoop.main.run(until:Date().addingTimeInterval(mode == "timeout" ? 4.3:0.6))
    if mode == "stalled" {
        precondition(!feed.starting && !feed.stopped && feed.queueFull > 0)
        RunLoop.main.run(until:Date().addingTimeInterval(4.1))
        precondition(feed.stopped && errors == 1 && reason.contains("bloqueada"))
    }
    if mode == "blocked" {
        precondition(feed.process.isRunning && feed.queueFull > 0)
    }
    if mode == "timeout" {precondition(feed.stopped && errors == 1)}
    if mode == "ffmpeg" {print("hardware path", feed.nativeActive)}
    feed.stop()
    feed.stop()
    RunLoop.main.run(until:Date().addingTimeInterval(1.2))
    let drained = DispatchSemaphore(value:0)
    feed.worker.async { drained.signal() }
    precondition(drained.wait(timeout:.now()+1) == .success)
    precondition(!feed.process.isRunning && errors == (mode == "blocked" ? 0 : 1))
    print(mode, "OK")
}
for mode in ["quit", "stopThenQuit", "normalSRT"] {
    let feed = LocalFeed()
    var errors = 0
    feed.onFailure = { _ in errors += 1 }
    try feed.start(player, executable:URL(fileURLWithPath:CommandLine.arguments[1]+"/stubborn"),route:.srt)
    RunLoop.main.run(until:Date().addingTimeInterval(0.25))
    precondition(feed.process.isRunning && feed.bridge?.isRunning == true)
    if mode != "quit" {feed.stop()}
    if mode != "normalSRT" {
        NotificationCenter.default.post(name:NSApplication.willTerminateNotification,object:nil)
    } else {
        RunLoop.main.run(until:Date().addingTimeInterval(2.2))
    }
    precondition(!feed.process.isRunning && feed.bridge?.isRunning == false)
    let drained = DispatchSemaphore(value:0)
    feed.worker.async { drained.signal() }
    precondition(drained.wait(timeout:.now()+1) == .success)
    RunLoop.main.run(until:Date().addingTimeInterval(0.05))
    precondition(errors == 0)
    print(mode,"OK")
}
""")
    for name, cmd in [("stubborn", "trap '' TERM; exec /bin/sleep 9"),
                      ("srt-live-transmit", "trap '' TERM; exec /bin/sleep 9"),
                      ("broken", "exec /bin/dd bs=4096 count=1 >/dev/null 2>/dev/null"),
                      ("ffmpeg", "exec /bin/dd bs=1 count=1 >/dev/null 2>/dev/null"),
                      ("timeout", "exec /bin/sleep 10"),
                      ("stalled", "trap '' TERM; /usr/bin/head -c 49766400 >/dev/null 2>/dev/null; exec /bin/sleep 8"),
                      ("blocked", "exec /bin/sleep 10")]:
        path = root/name
        path.write_text("#!/bin/sh\n"+cmd+"\n")
        path.chmod(0o700)
    subprocess.run(["swiftc","-suppress-warnings",root/"Feed.swift",root/"main.swift","-o",root/"check"],check=True)
    subprocess.run([root/"check",root],check=True,timeout=30)
