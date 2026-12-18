"""Exercise the packaged Rust planner and extraction without opening the UI."""
from pathlib import Path
import tempfile, subprocess as sp, json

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
        job = sp.run([runtime/"rwnd", meta], capture_output=True, text=True)
        if not letters:
            assert job.returncode != 0, job
            return
        assert job.returncode == 0, job
        clips = sorted((folder/("RWND-R1-7-"+letters)).glob("*.mp4"))
        assert [p.stem for p in clips] == list(letters)
        for clip in clips:
            frames = sp.check_output([runtime/"ffprobe", "-v", "error", "-count_frames",
                "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", clip], text=True)
            assert frames.strip() == "150", frames
        print(letters, "150 frames each")

    export("ABCD")
    export(None)  # no replacement
    data["breaks"] = {"1": [[2, 4]]}
    export("ACD")
    data["gaps"] = [[3, 5]]
    export(None)
    data.pop("gaps")
    data["fps"] = 60
    data["breaks"]["2"] = [[2, 4]]
    export(None)
    assert not (folder/"RWND-R1-7-AD").exists()
    print("PASS gap, duplicate, frame count and rollback")
