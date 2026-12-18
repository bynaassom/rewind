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

    def resolve(letters, frame, expected):
        manifest = folder / ("RWND-R1-7-"+letters) / "replay.json"
        job = sp.run([os.getenv("RWND_BIN", runtime/"rwnd"), "--resolve", manifest,
                      str(frame)], capture_output=True, text=True)
        source = sp.run([os.getenv("RWND_BIN", runtime/"rwnd"), "--resolve-source",
                         manifest, str(frame + 60)], capture_output=True, text=True)
        assert (source.returncode, source.stdout) == (job.returncode, job.stdout), source
        if expected is None:
            assert job.returncode == 1 and not job.stdout, job
            return
        assert job.returncode == 0, job
        result = json.loads(job.stdout)
        assert result["reference_frame"] == frame and result["source_frame"] == frame + 60
        assert {a["camera"]: a["frame"] if a["status"] == "ok" else a["status"]
                for a in result["angles"]} == expected, result
        assert all(a["frame"] is None for a in result["angles"] if a["status"] != "ok")

    def window(letters, cameras, valid=False):
        manifest = folder / ("RWND-R1-7-"+letters) / "replay.json"
        job = sp.run([os.getenv("RWND_BIN", runtime/"rwnd"), "--sync-window",
                      manifest, cameras], capture_output=True, text=True)
        if valid:
            assert job.returncode == 0, job
            return json.loads(job.stdout)
        assert job.returncode == 1 and not job.stdout, job

    export("ABCD")
    window("ABCD", "AB")  # no calibration
    assert window("ABCD", "A", True)["frame_count"] == 150
    resolve("ABCD", 0, dict(A=0, B="uncalibrated", C="uncalibrated", D="uncalibrated"))
    resolve("ABCD", 150, None)
    export(None)  # no replacement
    data["breaks"] = {"1": [[2, 4]]}
    data["sync"] = [0,6]
    export(None)
    data["sync"] = [0,6,-3,9]
    export("ACD")
    data["breaks"]["0"] = [[2,4]]
    export("CD")
    resolve("CD", 0, dict(C="out_of_range", D=9))
    resolve("CD", 149, dict(C=146, D="out_of_range"))
    resolve("CD", 3, dict(C=0, D=12))
    manifest = folder / "RWND-R1-7-CD" / "replay.json"
    for marker, code in [(59, 1), (210, 1), (2**32 + 60, 1), (2**64, 2)]:
        bad = sp.run([os.getenv("RWND_BIN", runtime/"rwnd"), "--resolve-source",
                      manifest, str(marker)], capture_output=True)
        assert bad.returncode == code and not bad.stdout, bad
    for invalid in ("", "CC", "AC", "X"):
        window("CD", invalid)
    w = window("CD", "CD", True)
    assert (w["start_frame"], w["end_frame_exclusive"], w["frame_count"]) == (3,141,138)
    assert (w["source_start_frame"], w["source_end_frame_exclusive"]) == (63,201)
    assert [(a["camera"], a["start_frame"], a["end_frame_exclusive"])
            for a in w["angles"]] == [("C",0,138), ("D",12,150)]
    def cut(first, limit, code=0, option="--sync-cut"):
        manifest = folder / "RWND-R1-7-CD" / "replay.json"
        job = sp.run([os.getenv("RWND_BIN", runtime/"rwnd"), option,
                      manifest, "CD", str(first), str(limit)], capture_output=True, text=True)
        assert job.returncode == code, job
        if code:
            assert not job.stdout
            return
        return json.loads(job.stdout)

    assert cut(3, 141) == w
    assert cut(63, 201, option="--source-cut") == w
    assert cut(90, 150, option="--source-cut") == cut(30, 90)
    for a, b in [(59, 90), (62, 90), (90, 202), (90, 90), (90, 2**32 + 150)]:
        cut(a, b, 1, "--source-cut")
    cut(90, 2**64, 2, "--source-cut")
    for first, limit in [(3, 4), (30, 90), (140, 141)]:
        plan = cut(first, limit)
        assert plan["frame_count"] == limit - first
        assert (plan["source_start_frame"], plan["source_end_frame_exclusive"]) == (60+first, 60+limit)
        assert [(a["start_frame"], a["end_frame_exclusive"]) for a in plan["angles"]] == [
            (first-3, limit-3), (first+9, limit+9)]
    for first, limit in [(2, 4), (140, 142), (4, 4), (10, 9), (3, 2**32-1)]:
        cut(first, limit, 1)
    cut(-1, 10, 2)
    clip = folder / "RWND-R1-7-CD" / "D.mp4"
    clip.rename(clip.with_suffix(".offline"))
    cut(30, 90, 1)
    window("CD", "CD")
    assert window("CD", "C", True)["frame_count"] == 147
    resolve("CD", 3, dict(C=0, D="unavailable"))
    del data["breaks"]["0"]
    data["gaps"] = [[3, 5]]
    export(None)
    data.pop("gaps")
    data["fps"] = 60
    data["breaks"]["2"] = [[2, 4]]
    export(None)
    assert not (folder/"RWND-R1-7-AD").exists()
    print("PASS gap, duplicate, frame count and rollback")
