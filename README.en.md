# REWIND

[Português (Brasil)](README.md) · **English**

**Every angle. Every moment.** Multi-camera instant replay for combat sports on macOS.

Mark a strike while recording continues, review the same moment from up to four angles, and build a slow-motion sequence. Trim clips in Preview and play the queue through the Program output.

**0.4.0 · Experimental · Apple Silicon** | [Operator guide](docs/OPERATION.md) | [Contributing](CONTRIBUTING.en.md) | [MIT license](LICENSE)

![REWIND console with clips on the left, Preview in the center, Program on the right, and the sequence along the bottom](docs/console.png)

*Console rendered with simulated data. This repository provides source code. Physical capture devices, HDMI output, OBS reception, and stability during live events still need testing.*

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

The interface is in Portuguese. The guides keep the labels you’ll see on screen.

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
| Program | Clean output window, experimental local feed to OBS, and 720p60 MP4 export. |

### Optional components

Export the relevant environment variables **before** running `bash build.sh`. The base build requires neither variable.

- **SRT**. Build or install [SRT](https://github.com/Haivision/srt) with `srt-live-transmit`. Set `SRT_BIN` to the executable’s absolute path. The packager accepts system libraries and dependencies with absolute paths under `/opt/homebrew`. Use an isolated network because this mode has no password.
- **NDI**. Obtain the [NDI SDK](https://ndi.video/for-developers/ndi-sdk/) separately and install the runtime at `/usr/local/lib/libndi.dylib`. Set `NDI_INCLUDE` to the directory containing `Processing.NDI.Lib.h`. The runtime stays outside the app.

## Architecture

`Rewind.swift` and `Inputs.swift` manage the interface. The app exchanges JSON commands with `engine/main.py` over standard input and output. The engine coordinates FFmpeg recorders, saves segments per camera, and catalogs clips in SQLite. `Motion.swift` handles Metal interpolation and `Output.swift` handles output.

Sessions live in `~/Library/Application Support/REWIND/sessao`. Run one instance at a time. Quit the app and back up the session before testing catalog changes.

## License and dependencies

REWIND’s own code uses the [MIT license](LICENSE). The repository excludes fight footage, SDKs, and third-party executables. Local builds copy [Python](https://docs.python.org/3/license.html), [FFmpeg](https://ffmpeg.org/legal.html), and their libraries. Review the licenses for these components and any optional integrations before distributing a compiled app.
