# RC2 AVPlayer warm-up regression test

Run on macOS with Xcode Command Line Tools and Homebrew FFmpeg available at `/opt/homebrew/bin/ffmpeg`:

```sh
swiftc -parse-as-library -suppress-warnings Output.swift tests/rc2_warmup/WarmupTest.swift -o /tmp/rewind-warmup-tests
/tmp/rewind-warmup-tests
rm -f /tmp/rewind-warmup-tests
```

The test uses real `AVPlayer`/`LocalFeed` instances and a temporary H.264 clip. It covers continuous warm-up isolation and startup progress, `cue` cancellation during pending generation and after item attachment, `clearProgram`/`stop` in both states, preservation of an existing item, and direct `replaceCurrentItem` cancellation through `tick`. The injected `WarmWriter` mock deterministically exercises cancellation, deadline, writer failure, and delayed finish-callback cleanup. It waits for warm-up generation and async cleanup before checking temporary-file leftovers. It does not test physical external display output.
