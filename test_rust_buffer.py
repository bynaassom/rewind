"""Exercise the packaged Rust planner and extraction without opening the UI."""
from pathlib import Path
import os, tempfile, subprocess as sp, json

runtime = Path("REWIND.app/Contents/Resources/runtime").resolve()
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp) / "tomada 1"
    folder.mkdir()
    meta = folder / "fight.json"
    data = dict(fps=30, cameras=4, rounds=[[0, 1]])
    sp.run([runtime/"ffmpeg", "-v", "error", "-f", "lavfi", "-i",
            "testsrc2=size=320x180:rate=30", "-t", "8", "-c:v", "libx264",
            "-g", "10", "-sc_threshold", "0", "-f", "segment", "-segment_time", "1",
            "-reset_timestamps", "1", folder/"%08d.ts"], check=True)
    for f in list(folder.glob("*.ts")):
        for letter in "BCD":
            (folder/(letter+f.name)).hardlink_to(f)

    def export(letters):
        meta.write_text(json.dumps(data))
        job = sp.run([os.getenv("RWND_BIN", runtime/"rwnd"), meta], capture_output=True, text=True)
        if not letters:
            assert job.returncode != 0, job
            return
        assert job.returncode == 0, job
        clips = sorted((folder/("RWND-R1-7-"+letters)).glob("*.mp4"))
        assert [p.stem for p in clips] == list(letters)
        catalog = json.loads((clips[0].parent/"replay.json").read_text())
        assert catalog["schema"] == 1 and catalog["reference"] == "A"
        assert (catalog["start_frame"],catalog["end_frame_exclusive"]) == (60,210)
        assert catalog["fps"] == 30 and catalog["round"] == 1
        assert len(catalog["angles"]) == len(letters)
        for angle, letter in zip(catalog["angles"], letters):
            delta = data.get("sync",[0,None,None,None])["ABCD".index(letter)]
            assert angle == dict(camera=letter,file=letter+".mp4",delta_frames=delta)
        for clip in clips:
            frames = sp.check_output([runtime/"ffprobe", "-v", "error", "-count_frames",
                "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", clip], text=True)
            assert frames.strip() == "150", frames
        print(letters, "150 frames each")

    export("ABCD")
    export(None)  # no replacement
    data["breaks"] = {"1": [[2, 4]]}
    data["sync"] = [0,6]
    export(None)
    data["sync"] = [0,6,-3,9]
    export("ACD")
    data["breaks"]["0"] = [[2,4]]
    export("CD")
    del data["breaks"]["0"]
    data["gaps"] = [[3, 5]]
    export(None)
    data.pop("gaps")
    data["fps"] = 60
    data["breaks"]["2"] = [[2, 4]]
    export(None)
    assert not (folder/"RWND-R1-7-AD").exists()
    print("PASS gap, duplicate, frame count and rollback")
