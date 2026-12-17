# Contributing to REWIND

[Português (Brasil)](CONTRIBUTING.md) · **English** · [Project overview](README.en.md)

Open an issue to report a problem or propose a change. Include your Mac model, macOS version, video source, resolution, frame rate, steps to reproduce, and expected behavior. For capture problems, include the number of active channels and whether the problem also occurs in simulation.

## Check your changes

Work on a branch in your fork. Follow the [build instructions](README.en.md) and run tests from the repository root. Rebuild after engine changes because several tests use the copy inside the app.

```bash
python3 test_reconnect.py
python3 test_engine.py
python3 test_four.py
```

- **Reconnection** checks gaps and recovery with simulated segments.
- **Engine** checks persistence in a temporary session.
- **Multi-camera capture** checks clips from three and four simulated inputs.
- **Playback**. Run `bash test.sh` on a test machine with OBS disconnected. It sends video locally on port 19736 and checks frame blending, cuts, and zoom.
- **Networking**. Run `python3 test_udp.py`, `python3 test_srt.py`, or `python3 test_ndi.py` on an isolated network, depending on installed components. Keep `NDI_INCLUDE` set for the NDI test.
- **Interface**. Run `bash visual.sh` to render local previews. Check interactive behavior separately.

In your pull request, describe what changed, which tests you ran, and what remains untested. Separate simulation results from hardware measurements. Use synthetic footage or media you have permission to share. Exclude sessions, private source names, network addresses, credentials, binaries, and SDKs.

## Where to help

Priorities include checking sync after USB reconnection, verifying output on an external display, and evaluating slow motion during fast movements. Include a reproducible example with each contribution.
