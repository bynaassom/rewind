"""Offline checks for missing bridges before capture and during recovery."""
import os, sys, tempfile
from pathlib import Path
from unittest.mock import Mock, patch

with tempfile.TemporaryDirectory() as tmp:
    os.environ["REWIND_HOME"] = tmp
    sys.path.insert(0, str(Path(__file__).resolve().parent/"engine"))
    import console as c
    with patch("network.shutil.which",return_value=None):
        for source in ("srt:19001","ndi:Camera"):
            c.DEVICE=source
            try:
                c.start(30,1,1)
            except ValueError as exc:
                assert source[:3].upper() in str(exc)
            else:
                raise AssertionError(source)
            assert not c.buffer.runs and c.buffer.current is None
    folder=c.buffer.begin(1,1,30).parent
    run=c.buffer.runs[c.buffer.current]
    run.update(cameras=2)
    partial=folder/"B00000009.ts"
    partial.write_bytes(b"partial")
    rec=c.Recorders()
    healthy=Mock()
    healthy.poll.return_value=None
    dead=Mock()
    dead.poll.return_value=1
    rec.children=[dead,healthy]
    rec.attempts=[0,0]
    rec.retry=[0,0]
    rec.commands=[["ffmpeg","-segment_time","1"]]*2
    rec.devices=["srt:19001",""]
    c.health=c.Health(2)
    with patch("console.launch",side_effect=ValueError("SRT indisponível")):
        rec.reconnect(run)
    assert rec.poll() is None and rec.children[1] is healthy
    assert not rec.pending and not run.get("breaks") and rec.attempts==[1,0]
    rec.retry[0]=0
    with patch("console.launch") as launch,patch("console.threading.Thread"):
        rec.reconnect(run)
    assert rec.pending=={0:11} and run["breaks"]=={"0":[[0,11]]}
    assert partial.read_bytes()==b"partial" and rec.children[1] is healthy
    assert launch.call_args.args[0][3]=="11"
    print("PASS missing helpers, surviving channel, safe retry")

    rec.children[0].poll.return_value=None
    (folder/"00000012.ts").touch()
    with patch("console.time.monotonic",return_value=100):
        rec.reconnect(run)
        assert not rec.pending and rec.attempts[0]==2
    with patch("console.time.monotonic",return_value=131):
        rec.reconnect(run)
        assert rec.attempts[0]==2
        c.health.line("showinfo@rw0 pts_time:31")
        rec.reconnect(run)
        assert rec.attempts[0]==2
    # A stall between polls and a missing frame both reset the interval.
    c.health.line("showinfo@rw0 frame_rate: 1/1")
    for sec in range(135,186):
        with patch("console.time.monotonic",return_value=sec):
            c.health.line(f"showinfo@rw0 pts_time:{sec-103+int(sec>=155)}")
            rec.reconnect(run)
            assert rec.attempts[0]==(0 if sec==185 else 2),sec
    assert rec.retry[0]==0
    print("PASS 30 continuous seconds after last gap")
