"""Run an isolated AVFoundation composition with known brightness levels."""
import subprocess as sp
import tempfile
from pathlib import Path

rt=Path("REWIND.app/Contents/Resources/runtime").resolve()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    (root/"runtime").symlink_to(rt)
    (root/"sessao").mkdir()
    core=Path("Rewind.swift").read_text().split("@main struct Rewind")[0]
    (root/"Core.swift").write_text("\n".join('let home=URL(fileURLWithPath:"'+tmp+'")' if line.startswith('let home =') else line for line in core.splitlines()))
    sp.run(["swiftc","-suppress-warnings",root/"Core.swift","Extras.swift","Effects.swift","Motion.swift","Inputs.swift","Output.swift","test_composition.swift","-o",root/"check"],check=True)
    for w,h in [(1280,720),(1920,1080)]:
        data=b"".join(bytes([level])*w*h*3 for level in [32,112,192,248])
        sp.run([rt/"ffmpeg","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r","60","-i","-","-c:v","libx264","-pix_fmt","yuv420p","-crf","1","-bf","0",root/"sessao"/f"{w}.mov"],input=data,check=True)
    sp.run([rt/"ffmpeg","-v","error","-f","lavfi","-i","color=white:s=1280x720:r=60","-frames:v","4","-c:v","libx264","-threads","1","-bf","0",root/"sessao"/"white.mov"],check=True)
    # Four distinct quadrants, varying in brightness at every source frame.
    src=root/"sessao"/"markers.mov"
    data=b"".join(b"".join((bytes([a+i])*1920+bytes([b+i])*1920)*360 for a,b in [(20,68),(116,164)]) for i in [0,24,48,72])
    sp.run([rt/"ffmpeg","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s","1280x720","-r","60","-i","-","-c:v","libx264","-pix_fmt","yuv420p","-crf","1","-bf","0",src],input=data,check=True)
    sp.run([rt/"ffmpeg","-v","error","-display_rotation:v:0","90","-i",src,"-c","copy",src.with_name("rotated.mov")],check=True)
    sp.run([rt/"ffmpeg","-v","error","-f","lavfi","-i","color=white:s=1920x1080:r=30","-frames:v","12","-c:v","libx264","-threads","1","-bf","0",root/"sessao"/"white30.mov"],check=True)
    sp.run([root/"check"],check=True,timeout=90)
