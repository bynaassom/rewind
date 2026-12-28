# REWIND

[Português (Brasil)](README.md) · **English**

**Every angle. Every moment.** Multi-camera instant replay for combat sports on macOS.

Mark a strike while recording continues, review the same moment from up to four angles, and build a slow-motion sequence. Trim clips in Preview and play the queue through the Program output.

**0.7.0 RC2 · Experimental · Apple Silicon** | [Operator guide](docs/OPERATION.md) | [Contributing](CONTRIBUTING.en.md) | [MIT license](LICENSE)

Each timeline thumbnail shows the first frame of its cut. Drag on the ruler to scrub Preview. Use the zoom controls to change the scale and the circular arrow to reset it. In the workspace panel, select A or B to save or recall a layout. Revert in the inspector restores the saved curve before you apply changes.

### Stability in 0.7.0 RC2

When local output (`LocalFeed`) starts, the program AVPlayer is safely and cancellably warmed up without leaking frames to output or blocking cue, direct switching, or stopping. Valid cuts are preserved when another angle fails; optional UDP/SRT network audio has AAC drift limits and late-audio recovery. NDI-queued frames are discarded after a cut change or stop. Validated H.264 training profiles are also available.

These checks are software validation on macOS. Qualification with physical capture devices, HDMI and OBS/NDI/SRT output on real equipment, Shuttle hardware, and live-event operation remains pending.

Test UDP reception separately with `python3 test_frame_ids.py` after building the Mac app and freeing port 19736. Run `python3 bench_resources.py PID --seconds 6` for process CPU and resident memory plus system-wide GPU utilization when available (30 seconds maximum).

[Windows x64 console and prerequisites](windows/README.md)

### Full HD program and slow motion

On Mac, **Entradas → Captura Full HD · 1080p** controls recording resolution and selects 60 fps; check each input format. The source must supply that rate for 60 distinct original frames per second. This does not change Program resolution: for 1080p60 output, separately enable **Saídas → Programa Full HD · 1080p60**. Without it, Program remains at 720p30. Imports and ISO tails remain 720p. Stop program playback, output and capture before disabling either setting. Select a destination in **Saídas** and start it from the top bar; output is silent. The warning counts missed sender intervals. It cannot confirm delivery. Hover over the warning to distinguish timer delays from a full send queue. The total includes startup. The tooltip separates missed intervals during the first 7 writes at 720p or 15 at 1080p from later misses. Wait for “Aquecendo” to clear and check the receiver before taking a replay live. If the counter grows, switch back and rehearse before going live.

On Mac, run `python3 test_output_failure.py` to simulate an encoder that stops reading or exits mid-frame. With the rebuilt app and the NDI runtime installed, run `python3 test_program.py` followed by `RW_TEST_LIGHT=1 python3 test_program.py`. These tests check motion, freeze and return to black in samples received from each local output. Run one profile at a time.

**M1 test limit** · Simultaneous Full HD recording and replay missed output intervals. Frames may repeat to preserve duration. With four simulated sources one recording lagged the reference by 1.28 s in a progress sample. Check the same movement across angles before using the replay.

- **OBS** sends MPEG-TS to `udp://127.0.0.1:19736`.
- **SRT** calls an IPv4 listener on the configured port. Output is unencrypted. Use a trusted network.
- **NDI** publishes **REWIND PGM** on your network. The NDI runtime is required. Check recipients before starting.

On Windows, extract the folder and open `Console.cmd` if permitted by local policy. Preview supports up to four local files with Windows Media Player. Select the export angle in the list. **Alinhar pelo ativo** pauses the players and seeks to the selected time approximately. Place a compatible FFmpeg next to RWND.exe to export. Play at least five seconds and select **Marcar 5 s** to export a slow motion clip ending at the playhead. **GPU · 1080p60** uses the end of the file. Windows preview does not yet interpolate in real time.

### Experimental GPU interpolation

On Mac select **Montagem → 60 fps → Rust GPU · beta** to enable interpolation for preview, queue playback and program export. Program output is 720p60 or 1080p60. The shared renderer accepts unscaled tightly packed BGRA frames. Native Metal handles zoom, resizing and shared renderer failures. Choose **Original** to judge contact.

Rust file export probes H.264 encoders before starting. It tries VideoToolbox on Mac and NVENC, Quick Sync and AMF on Windows depending on the FFmpeg build and installed drivers. It falls back to CPU encoding with libx264. The completion message identifies the encoder. This change applies only to Rust file export. Capture and OBS output keep their own encoding paths.

On Windows place a recent `ffmpeg.exe` with libx264 and `scale=reset_sar=1` support next to the executable. Open **RWND.exe → Yes → Amostra.mp4 → Yes**. On Mac stop recording and select **Fontes e arquivos → Interpolar na GPU · 5 s a 50%…**. From the command line use `rwnd --gpu video.mp4`. The completion message identifies the GPU and backend. If initialization fails, choose the regular export.

![REWIND console with clips on the left, Preview in the center, Program on the right, and the sequence along the bottom](docs/console.png)

*Console rendered with simulated data. This repository provides source code. Physical capture devices, HDMI output, OBS reception, and stability during live events still need testing.*

## Development roadmap

**Current priority** · Stabilize GPU slow motion, OBS output, NDI and SRT inputs, and the shared Rust engine before expanding the console.

In the 0.4.3 Mac build, both Metal modes skip motion estimation at interpolation endpoints. OBS output fits video into a 720p frame and reports encoder exits. The engine checks network helpers before creating a take. On camera reconnect, Rust computes a safe restart index across all cameras, including partial segments. Python still controls processes and retries.

Our goal is to run instant replay from up to four cameras on macOS and Windows using a shared Rust engine. Release dates are open.

| Stage | Status | What we need to verify or deliver |
| --- | --- | --- |
| 1. Mac console | Available for bench testing | Mark clips, switch angles, build a queue, and export MP4 today. Verify physical capture devices and HDMI output. |
| 2. Shared Rust engine | In progress | Rust selects segments and counts complete seconds. Move recorder control, reconnection, and cleanup into Rust while preserving older sessions. |
| 3. Windows x64 capture | Cross-compiled prototype | Test a DirectShow camera and simulation on Windows. Expand to four inputs and verify recording continues when one fails. |
| 4. Catalog and sync | In progress | Reopen a take on both systems with rounds, cuts, angle links, and frame offsets intact. The [Rust CLI](replay-core/README.md) now resolves frames and plans synchronized cuts with frame numbers from the portable 5 s replay or the original take (`--resolve-source`, `--source-cut`). |
| 5. Windows console | Prototype | Support marking, preview, queue playback, shortcuts, and clean output without interrupting capture. |
| 6. Slow motion and networking | Experimental | Compare Metal and a Windows GPU implementation using the same footage. Check SRT, UDP, NDI, and ISO recordings with external sources. |
| 7. Live production | Pending | Measure dropped frames, drift, latency, and disk use over extended sessions. Verify ATEM return and OBS reception before recommending live use. |

**Windows prototype 0.4.6** · [Engine and Windows guide](replay-core/README.md). Windows recording is limited to one silent input and up to 60 seconds of video. Simultaneous multi-camera recording is currently Mac-only.

## Build on a Mac

Install [Rust and Cargo](https://rustup.rs/) first. See [Rust replay and the Windows prototype](replay-core/README.md).

The reference setup uses an M1 Mac, Xcode Command Line Tools, Homebrew under `/opt/homebrew`, Python 3.15, and FFmpeg with ffprobe and libx264. The packaging script expects Homebrew’s Python directory layout. Start with a clean directory.

If needed, run `xcode-select --install` and wait for installation to finish. Once [Homebrew](https://brew.sh/) is available, run the following commands.

```bash
brew install python ffmpeg
git clone https://github.com/bynaassom/rewind.git
cd rewind
bash build.sh
open REWIND.app
```

The script signs the app locally and verifies the signature. Before rebuilding, quit the app and move `REWIND.app` out of the project directory. This also applies to incomplete builds. If packaging fails, check `/opt/homebrew/bin/python3 --version`, `which ffprobe`, and `ffmpeg -encoders | grep libx264`.

## Your first replay without cameras

**Local video** · Click **Importar vídeo…** (⌘I) to preview the entire video. With capture and ISO monitoring off, use **POI na prévia** to save the last few seconds. **Enviar trecho ao programa** sends the selection to Program.

The interface is in Portuguese. The guides keep the labels you’ll see on screen.

On Mac, choose **Carregar treino…** to rehearse with one to four files, then check preview A and click **Iniciar treino**. Videos loop without sound. [Learn how to exit training](docs/OPERATION.md#training-with-videos).

1. Open **Entradas** (Inputs). Select **Simulação** (Simulation) for A and B. Leave C and D off and confirm.
2. Choose 30 fps and a 3-second interval. Click **Gravar** (Record) and wait at least five seconds.
3. With the Shuttle profile off, press **P** to mark a point of interest (POI). Look for one clip per angle.
4. Select a clip, set the in and out points with **I** and **O**, choose a speed, and click **+ Fila** (Add to queue). Repeat for the second angle.
5. Click **Tocar fila** (Play queue) to review the sequence. Stop recording when finished.

**Use Original to check contact.** Fusão (Frame blending) and Metal generate intermediate frames that can distort fast strikes. Camera capture is experimental and records no external audio.

## Inputs and outputs

| Path | What to expect |
| --- | --- |
| USB / HDMI | Use one macOS-compatible capture device per angle. An ATEM program feed includes the switcher’s cuts. Multiview is for monitoring only. |
| Files | Import or monitor up to four sources. Files still being recorded must support reading and seeking. |
| MPEG-TS over UDP | Included in the base build. Use an isolated, trusted network. |
| SRT and NDI | Optional and tested locally. The menu items remain visible even without the components. |
| Program | Clean output window, OBS, SRT, NDI and 720p60 or 1080p60 MP4 export. |

### Optional components

Export the relevant environment variables **before** running `bash build.sh`. The base build requires neither variable.

- **SRT**. Build or install [SRT](https://github.com/Haivision/srt) with `srt-live-transmit`. Set `SRT_BIN` to the executable’s absolute path. The packager accepts system libraries and dependencies with absolute paths under `/opt/homebrew`. Use an isolated network because this mode has no password.
- **NDI**. Obtain the [NDI SDK](https://ndi.video/for-developers/ndi-sdk/) separately and install the runtime at `/usr/local/lib/libndi.dylib`. Set `NDI_INCLUDE` to the directory containing `Processing.NDI.Lib.h`. The runtime stays outside the app.

## Architecture

`Rewind.swift` and `Inputs.swift` manage the interface. The app exchanges JSON commands with `engine/main.py` over standard input and output. The engine coordinates FFmpeg recorders, saves segments per camera, and catalogs clips in SQLite. `Motion.swift` handles Metal interpolation and `Output.swift` handles output.

Sessions live in `~/Library/Application Support/REWIND/sessao`. Run one instance at a time. Quit the app and back up the session before testing catalog changes.

## License and dependencies

REWIND’s own code uses the [MIT license](LICENSE). The repository excludes fight footage, SDKs, and third-party executables. Local builds copy [Python](https://docs.python.org/3/license.html), [FFmpeg](https://ffmpeg.org/legal.html), and their libraries. Review the licenses for these components and any optional integrations before distributing a compiled app.


### Mac output protection

Start output before the first replay and verify the receiver. A new playlist waits for local warm-up. If the first writes take over four seconds, output stops independently of recording. OBS and SRT use hardware VideoToolbox directly when available, with FFmpeg packaging H.264 into MPEG-TS. Session setup failure falls back to the previous path. Set `RW_RAW_OUTPUT=1` to compare. NDI retains its own sender. Up to four frames at 60 fps or two at 30 fps can wait behind an active write, nominally 67 ms plus transport and receiver latency.

For native Mac OBS output at 1080p60, an optional encoded video buffer can bridge brief encoder stalls. Launch the rebuilt binary with `RW_PLAYOUT_FRAMES=16` for a nominal 267 ms reserve or `RW_PLAYOUT_FRAMES=6` for 100 ms. The default is zero, with a range of 0 to 16 frames. This delay also applies to pause, clip changes and return to black at the receiver. It cannot mask a blocked final write or network. See the [bench results](docs/VALIDACAO-069.md) before use.

Two missed intervals in a one-second window after startup cap new playlists at blend. Five select original frames. Protection lasts five seconds after detection. Current playback, recording, resolution and export settings stay unchanged. Set `RW_REQUIRE_NATIVE=1` for native loopback tests. Counts include warm-up, freeze and black. Received frames can repeat content.

### Apple Silicon interpolation

Composition returns unmodified source frames directly when no scaling, cropping or interpolation is needed. Rust GPU starts preparing the context once the resolution is known. On supported Apple Silicon Macs the engine reads the Metal compute result directly. Input uploads and a final output copy remain. Set `RW_STAGED_GPU=1` for the intermediate readback path.

Run `RW_FOUR=1 RW_REQUIRE_NATIVE=1 python3 test_program.py OBS` alongside the updated Mac app for a synthetic four-source rehearsal. It checks takes before and after playback. It does not measure synchronization between physical cameras.
