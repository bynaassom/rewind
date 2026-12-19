"""Check the recording encoder options without starting cameras or FFmpeg."""
import os, sys, tempfile
from pathlib import Path
from unittest.mock import patch

with tempfile.TemporaryDirectory() as tmp:
    os.environ["REWIND_HOME"] = tmp
    sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))
    import console as c

    for count, hd, fps, intra, capped in [
        (4, True, 60, False, True), (4, True, 60, True, False),
        (4, True, 30, False, False), (4, False, 60, False, False),
        (3, True, 60, False, False), (2, True, 60, False, False)
    ]:
        with patch("console.launch"), patch("console.threading.Thread"), patch("console.stop"):
            c.proc = None
            c.start(fps, 1, 1, second="", third="" if count >= 3 else None,
                    fourth="" if count == 4 else None, config={"fullHD": hd, "intra": intra})
            assert len(c.proc.commands) == count
            for cmd in c.proc.commands:
                assert cmd.count("-threads:v") == int(capped)
                if capped:
                    i = cmd.index("-threads:v")
                    assert cmd[i+1] == "2" and cmd.index("libx264") < i < cmd.index("segment")
                assert cmd[cmd.index("-g")+1] == ("1" if intra else "10")
            c.buffer.current = None
    for route, count in [("Multiview", 1), ("", 4)]:
        with patch("console.launch"), patch("console.threading.Thread"), patch("console.stop"):
            c.proc = None
            c.start(60, 1, 1, second="", third="" if count == 4 else None, fourth="" if count == 4 else None,
                    config={"fullHD": True, "pgm": True, "route": route})
            assert len(c.proc.commands) == count
            assert c.buffer.runs[c.buffer.current]["pgm"]
            for cmd in c.proc.commands:
                assert cmd.count("-threads:v") == int(count == 4)
            c.buffer.current = None
    c.proc = None
    print("PASS capture encoder scope")

    for platform, count, hd, fps, expected in [
        ('darwin',4,True,60,True), ('darwin',3,True,60,False),
        ('darwin',4,False,60,False), ('darwin',4,True,30,False),
        ('linux',4,True,60,False)
    ]:
        paths=[Path(tmp)/f'{i}.mp4' for i in range(count)]
        devices=['training:'+str(p) for p in paths]
        with patch('console.training_files',return_value=paths), patch('console.DEVICE',devices[0]), \
             patch('console.launch'), patch('console.threading.Thread'), patch('console.stop'), \
             patch('console.sys.platform',platform):
            c.proc=None
            c.start(fps,1,1,second=devices[1],third=devices[2],
                    fourth=devices[3] if count==4 else None,config={'fullHD':hd})
            for cmd in c.proc.commands:
                assert cmd.count('-hwaccel')==int(expected)
                if expected:
                    i=cmd.index('-hwaccel')
                    assert cmd[i+1]=='auto' and i < cmd.index('-i')
            c.buffer.current=None
    c.proc=None
print('PASS training decoder scope')
