# REWIND for Mac 0.9.0 RC1 · Operator guide

[Português (Brasil)](OPERACAO.md) · **English** · [Build instructions](../README.en.md)

The 0.8 and 0.9 releases add configurable fight cards without fixed limits, diagnostics and disk autonomy, Program protection, queue recovery, assisted sync, a solo-operator workflow, round and athlete highlights, synchronized multicam sequences, and an opt-in localhost HTTP/JSON API using `RW_API_PORT` and `RW_API_TOKEN`. They also harden output recovery and operation. Qualification with physical equipment and a live event remains pending before `1.0.0`.

### Quick replay

1. During capture or ISO monitoring, press **⌥1**, **⌥2** or **⌥3** to save the last **5, 10 or 15 seconds** to the library. Allow enough footage to accumulate. Capture waits for the current second to close. These shortcuts preserve the P or M duration. Use **Histórico** for earlier footage.
2. Set I and O in Preview while Program plays. With Program stopped or frozen, **⌘ Return** plays the selection without changing the queue. It replaces a frozen program. **Esc** cuts to black and clears Program. Use the switcher to return to live video.
3. **¼×**, **½×** and **1×** multiply the clip speed. A half-speed clip at half Program speed plays at quarter speed. Loading another program resets the multiplier. MP4 export ignores it.
4. **Entre lances** selects a cut or a 0.2 or 0.4 second dip to black within the adjacent clips. Short clips shorten the dip. This session setting applies to the next queue and silent Program export.

**Sem referência** means relative input progress is unavailable. After an interruption, check sync against a shared visual event. Milliseconds alone cannot confirm optical alignment.

This experimental build uses SwiftUI and AVFoundation. The local build bundles Python, FFmpeg, and ffprobe and signs the app locally on Apple Silicon. No browser is required.

**Quit any previous version first.** All versions share the catalog at `~/Library/Application Support/REWIND/sessao`. Only one instance can use it at a time. The interface is in Portuguese. Bold menu names match the controls on screen.


### Full HD program and slow motion

On Mac, **Entradas → Captura Full HD · 1080p** controls recording resolution and selects 60 fps; check each input format. The source must supply that rate for 60 distinct original frames per second. This does not change Program resolution: for 1080p60 output, separately enable **Saídas → Programa Full HD · 1080p60**. Without it, Program remains at 720p30. Short imports and ISO tails remain 720p. Stop program playback, output and capture before disabling either setting. Select a destination in **Saídas** and start it from the top bar; output is silent. The warning counts missed sender intervals. It cannot confirm delivery. If the counter grows, switch back and rehearse before going live.

**M1 test limit** · Simultaneous Full HD recording and replay missed output intervals. Frames may repeat to preserve duration. With four simulated sources one recording lagged the reference by 1.28 s in a progress sample. Check the same movement across angles before using the replay.

- **OBS** sends MPEG-TS to `udp://127.0.0.1:19736`.
- **SRT** calls an IPv4 listener on the configured port. Output is unencrypted. Use a trusted network.
- **NDI** publishes **REWIND PGM** on your network. The NDI runtime is required. Check recipients before starting.

On Windows, extract the folder and open `Console.cmd` if permitted by local policy. Preview requires Windows Media Player. Place a compatible FFmpeg next to RWND.exe to export. Play at least five seconds and select **Marcar 5 s** to export a slow motion clip ending at the playhead. **GPU · 1080p60** uses the end of the file. Windows preview does not yet interpolate in real time.

## Set up cameras and ATEM

1. Open **Entradas → Buscar dispositivos** (Inputs → Scan for devices). Choose each source by name. Scanning again resets A to simulation and disables the other inputs. If names repeat, check each picture before recording.
2. For camera HDMI, use an AVFoundation-compatible capture device. For program (PGM), use a compatible ATEM’s USB webcam output or connect its HDMI program output to a capture device. Label A as **PGM**.
3. To monitor the ATEM mosaic, route a Multiview output to a second capture input on the Mac. In B, choose the device and **Multiview · só monitor**. The mosaic produces no replay clips or individual camera files. For two clean angles, choose **Câmera** and supply independent feeds.
4. Match each device’s format. REWIND requests progressive 720p or 1080p at 25, 29.97, 30, 50, 59.94, or 60 fps. Devices may offer fewer choices. Conversion to 720p30 or 720p60 may duplicate or drop frames. Physical inputs record silent audio.
5. Start recording and open **Monitores** (Monitors). Previews sample 480 × 270 images five times per second. **Sem atualização** means no new image arrived for two seconds. A frozen picture that keeps arriving can go undetected. Each camera has a separate recorder. A runs independently if B fails in Multiview mode.
6. REWIND does not control the switcher. Check your [ATEM model](https://www.blackmagicdesign.com/products/atemmini) and the [ATEM Mini manual](https://documents.blackmagicdesign.com/UserManuals/ATEM_Mini_Manual.pdf). When sending replay back to the switcher, avoid marking a replay already on PGM.

### Record up to four inputs

In **Entradas**, select A and enable B in **Câmera** mode to unlock C. Enable C to unlock D. Scroll down to see the remaining sources. Choose distinct physical devices. Check the pictures in **Monitores** and watch the recording counter.

Simulation mirrors B, C, and D and links angles automatically. With real cameras, calibrate before marking points of interest (POIs) or align clips manually. Each POI saves one clip per source for the same interval. History uses only full seconds available across active inputs.

### Calibrate visual sync before a fight

1. Start recording two to four cameras. Wait five seconds.
2. Make a quick dark-to-light transition visible to every camera. For example, reveal a large white card in the center of the shared view. Hold it for two seconds.
3. Choose **Sincronia → Medir últimos 5 s** (Sync → Measure last 5 seconds). Wait for the result and reopen the menu.
4. Read each offset in frames relative to A. A positive value means the event appeared later. Apply the values only if they make sense.

The experimental detector compares average brightness. It rejects weak or multiple changes and events more than half a second apart. Lighting changes and cuts can mislead it. Avoid using a switched program feed. A failed measurement preserves the previous adjustment.

Applying offsets affects new POIs and new clips extracted from that take’s history. Saved clips stay unchanged. **Remover** disables the adjustment. Repeat after restarting capture or if you notice drift. There is no continuous clock correction or frame padding outside the shared interval.

### Interpret warnings and recover a feed

The footer and **Monitores** compare elapsed video time against A, starting at each source’s first frame. Startup and scheduling affect this value. Check visual sync separately.

| Indicator | Meaning |
| --- | --- |
| Offset above 150 ms or a gap | REWIND raises a warning. The cumulative estimate counts missing frames when intervals exceed 1.65 times the nominal frame period before rate conversion. Variable frame rates can trigger false positives. Regularly timed duplicates go undetected. |
| No frames for two seconds | A warning appears. The engine checks every two seconds and disables inputs that have gone more than three seconds without an update or twelve seconds without a first frame. |
| A goes offline | Ignore the millisecond offset until you restart the take. |

A group POI may stall or fail during detection. Once the failed input drops out, history continues with the remaining sources. Partial POIs retain the original camera letters without automatically linking angles. A clip window spanning a failure excludes the affected angle.

REWIND retries each input up to three times per failure cycle. The counter automatically rearms after 30 seconds of healthy operation. Local cameras must keep the same device index and a unique name. If two devices share a name, select them manually in a new take. Monitor-only Multiview does not reconnect automatically.

After recovery, wait for fresh footage and recalibrate. The monitor’s relative time may remain offset. Restarting the take resets the reference.

## Network inputs

**Use a trusted, isolated production network.** The UDP receiver listens on all interfaces without authentication or encryption. Keep these ports off the public internet. Network tests ran locally without external equipment. RTSP is unsupported.

### Native NDI reception · experimental

Build with [NDI support](../README.en.md). Install the [official runtime](https://ndi.link/NDIRedistV6Apple) separately. The app expects `/usr/local/lib/libndi.dylib`.

1. In **Entradas**, select **Rede · NDI nativo** for one camera.
2. Start the sender, click **Buscar NDI** (Find NDI), and choose the source by name. Allow local network access if prompted.
3. Match the exact progressive resolution and rate. Supported formats are 720p and 1080p at 25, 29.97, 30, 50, 59.94, or 60 fps. A mismatch stops the input.
4. Confirm, start recording, and check **Monitores**. By default recordings use 720p30 or 720p60 with silent audio. The gap counter uses FFmpeg’s reconstructed clock and cannot measure NDI packet loss.

A synthetic sender used a test group on the same Mac. The receiver discovered the source and saved 90 frames of changing video at 720p30. External sources and simultaneous NDI inputs remain unverified.

An experimental alternative is to install [NDI Virtual Input](https://docs.ndi.video/all/using-ndi/ndi-tools/ndi-tools-for-mac/virtual-input), select the feed there, then click **Buscar dispositivos** in REWIND and choose the virtual camera. This path was not tested on the reference Mac.

### SRT

Build with SRT support and choose **Rede · SRT listener**. Start recording and connect the sender in caller mode to the selected port within 12 seconds. Use H.264 in MPEG-TS on an isolated network without a password. The local test captured 90 frames in three seconds.

### UDP

Choose **Entradas → Rede · MPEG-TS / UDP**. Send progressive H.264 in MPEG-TS over unicast UDP to the Mac’s IPv4 address and the channel port. Assign distinct ports from 1024 through 65535, excluding 19736. For example, use 15100 through 15103. Send a keyframe every second. Choose 30 or 60 fps for recording. REWIND reads only the first video stream.

Network audio defaults to silence. For UDP and SRT, enable **Gravar áudio da rede nos cortes, se disponível** per input before recording. The first audio track detected at startup is converted to stereo at 48 kHz. Clips remain silent if no track is present. If the first second lacks decodable audio, the entire clip may be silent even if audio resumes midway. Check a new clip after recovery. Use a stable source format and check the original MP4 before the event. Monitoring and program output remain silent.

## Preview a file

Choose **Importar vídeo…** (⌘I) under **Lances**. The full video plays in Preview. With capture and ISO monitoring off, **POI na prévia** saves the last 3, 5, 10 or 15 seconds through the current frame without interrupting playback. Select the marker in Lances to refine its range with I and O. Use **Enviar trecho ao programa** only when ready to replace the program. Training also creates a preview clip from source A.

## Training with videos

1. Stop capture on Mac. Choose **Carregar treino…** and select one to four distinct MOV, MP4, M4V, MKV, MXF or TS files. Check the A–D assignments in **TREINO**.
2. Select 30 fps and 3 seconds. Click **Iniciar treino** and open **Monitores**. Each video starts at the beginning and loops independently without sound. For angle changes, use matching durations and check sync visually.
3. After five seconds, click **Marcar POI**. Select a clip, trim it with **I** and **O**, and try slow motion and the queue.
4. Click **Parar treino**, then **TREINO → Sair do treino · usar simulação**. Select your inputs again before the event.

Training records to disk and keeps clips labeled **TREINO** in the session catalog. Original files remain unchanged. Clean output and OBS remain available, so check your outputs before playback.

## Import from disk or a network share

Stop capture. Choose 3, 5, 10, or 15 seconds in the POI control. Under **Fontes e arquivos → ISO / rede**, select up to four distinct files on local storage or a share mounted in Finder. FFmpeg can attempt MOV, MP4, MXF, MKV, M4V, and TS files.

Each clip ends at the last time reported by that file’s duration check. REWIND creates a local 720p60 copy and preserves the originals. Select the files again to repeat. One error blocks the entire batch.

Growing files must expose a duration and allow seeking. The local test used fragmented MP4. If the index is unavailable, wait until recording finishes. There is no automatic import, timecode reading, HyperDeck control, or direct ATEM ISO connection. File ends can differ. Align by picture.

### Monitor growing recordings

With capture stopped, choose **Fontes e arquivos → Acompanhar gravações** (Monitor recordings) and select up to four videos. The **ISO** menu reports file size and whether each file is growing, stable, or unavailable. REWIND polls every two seconds. A growing file may still be undecodable.

**POI ISO** reads the selected interval from the current end of each file. Monitoring continues until you turn it off in the menu or quit. Turn it off before starting direct capture.

## Build a replay sequence

Record in **Simulação** and mark a POI once the selected interval has elapsed. Alternatively, a standard import loads the full video at 720p. Sources at 30 or 29.97 fps become 30 fps. Other sources become 60 fps.

1. Click a clip thumbnail and fine-tune the position with the arrow keys.
2. Set the in and out points with **I** and **O**. Both include the current frame. The number displayed for **O** is the first excluded frame.
3. Click **+ Fila** to add an independent queue entry. To revise it, click its title in the sequence, adjust I and O, then click **Aplicar**. Use **×** to remove an entry. The arrow moves an entry left.

### Link camera angles manually

Pause Preview at a reference moment and click **Marcar referência**. Choose a different clip from the same session and locate the same moment. **Sincronizar aqui** saves a permanent link. Links cannot be edited.

Choose **Base** or another camera in **Fonte** (Source). Switching preserves the equivalent instant and limits the cut to the shared range. A group can contain up to eight recorded angles. Simultaneous capture supports up to four experimental inputs.

### Speed curves and zoom

Click **+ Fila**. Drag clip titles on V1 to reorder. In the clip’s **Curva** panel, choose **Impacto** or **Final**. Set **Início**, **Meio**, and **Fim** (start, middle, and end) from 25% to 100%. Click **Aplicar ao clipe**. Preview uses a fixed speed. Program applies curves in blocks of up to three frames.

Open **Zoom**, choose 1× to 4× magnification, and pan horizontally and vertically. Check Preview and click **+ Fila**. Thumbnails show the original. Each entry keeps its own settings.

### Choose a slow-motion mode

In **Entradas → Gravação** (Recording), choose **Intra · quadros independentes** (Intra · independent frames) to force independent frames; this can use more disk. **Automático · por entrada** (Automatic · per input) uses **Direto** (Direct) for compatible local videos, preserving the source GOP structure, and **Equilibrado** (Balanced) for other inputs. **Direto · H.264 compatível** (Direct · compatible H.264) requests direct copying when the source passes validation and may preserve a different GOP structure; it is not the same as Intra. **Intra** forces independent frames. Disk use varies by scene. Reserve space before the fight; existing clips retain their encoding.

Stop Program before changing modes in **Montagem** (Sequence). The editing preview keeps the source frames. Actual playback cadence depends on the Mac and its workload.

| Mode | Behavior |
| --- | --- |
| **Original** | Use source frames to judge a strike or check contact. |
| **Fusão** | The default blends adjacent frames using AVFoundation without motion estimation. Double edges can appear. |
| **Metal · beta** | Searches up to eight pixels per axis. The lighter Metal option is preferable for live playback. |
| **Metal amplo · beta** | Estimates motion in blocks, searching up to 16 pixels per axis in two-pixel steps for Program playback and 720p60 export. |

Watch for distortion along edges, where arms cross, during fast movements, and at cuts.

## Export and output

**Exportar MP4 → Programa** saves a silent 1280 × 720 / 1920 × 1080 sequence at 60 fps with speed curves and framing. Wait for Finder to open before quitting. **Original com áudio** uses the earlier exporter for cuts without zoom or curves. Audio export occupies the engine until completion. The library original stays intact.

### Local OBS output · experimental

Click **OBS · ligar** to send the silent Program feed as MPEG-TS/H.264 at a nominal 720p30 or 1080p60. In OBS, add a Media Source, clear Local File, enter `udp://127.0.0.1:19736`, and set the input format to `mpegts`. Check the preview and latency before use.

REWIND cannot switch OBS scenes or confirm reception. Use only one receiver per port. Local processes can read the stream. Turn it off when finished. Avoid feeding OBS Virtual Camera into a scene that plays its own output.

## Shuttle shortcuts

Keep REWIND focused and configure the driver to send keystrokes. The app neither configures the driver nor accesses USB directly. With the optional Shuttle profile **off**, **P** marks a POI. With it **on**, use the following keys.

| Keys | Action |
| --- | --- |
| M | Mark a POI |
| I / O | Set in / out |
| K / A | Toggle Preview playback / add to queue |
| U / P | Navigate clips |
| H / L | Jump to the first / last included frame |
| D / N | Preview at half / normal speed |
| B or 0 | Pause |
| Arrow keys | Step one frame |
| 1 through 7 | Step 1, 2, 3, 5, 10, 15, or 30 frames per pulse, respectively. Shift reverses direction. |
| Space | Control Program playback |

## End a take

Stop capture and click **Encerrar**. Leave the app open for 60 minutes to allow segment cleanup. Saved POIs remain. The current setup offers two fights with three rounds each. Capture is experimental and excludes external audio. HDMI, Shuttle hardware, and OBS reception need physical testing. This build has not been validated for live events.

## Bench tests and limitations

### Clip recovery

REWIND copies recorded H.264 video into MP4 without recompression, running up to two jobs concurrently. Audio still requires processing. A live POI waits for the current second to finish.

### Slow motion with fight footage

The wider search was tested on an Apple M1 using public video excerpts obtained with yt-dlp and FFmpeg without audio. The footage is excluded from the repository.

| Source | File fps | Approximate interval | Intermediate frames beating blending | Mean squared error reduction |
| --- | ---: | --- | ---: | ---: |
| [McGregor vs. Aldo](https://www.youtube.com/watch?v=eXwS7LeyuGc) | 30 | 00:08–00:18 | 141 of 149 | 28.5% |
| [Thurman vs. Diaz](https://www.youtube.com/watch?v=gyii54nujXc) | 59.94 | 03:02–03:12 | 266 of 299 | 29.4% |

The 300 and 600 decoded frames in the two samples had distinct hashes. File cadence does not establish the original camera rate. The monochrome prototype omitted alternate frames and compared reconstructed brightness with each withheld frame, using simple blending as the baseline. This measures neither color playback quality nor conversion above the source rate.

Standard Metal reduced mean squared error by 20.9% and 28.9% respectively and beat blending on 413 of 448 frames. The wider search won on 407. A lower average error can still mean worse individual frames. Both samples were used for tuning. No independent fights were evaluated.

In the first integrated 60 fps run, the wider search delivered 338 images by 5.95 seconds versus 358 with blending. In the final color player build, the run used three seconds of independent frames at 50% speed. All six exports decoded to 360 frames over six seconds each. Polling the player returned 358 images by 5.95 seconds in each run. This did not measure HDMI, SDI, or a physical display.

### Optional SRT support

`Motion.swift` contains the integrated compositor. For optional SRT builds, set `SRT_BIN` as described in the [build instructions](../README.en.md).


### Mac output protection

Start output before the first replay and verify the receiver. A new playlist waits for local warm-up. If the first writes take over four seconds, output stops independently of recording. OBS and SRT use hardware VideoToolbox directly when available, with FFmpeg packaging H.264 into MPEG-TS. Session setup failure falls back to the previous path. Set `RW_RAW_OUTPUT=1` to compare. NDI retains its own sender. Up to four frames at 60 fps or two at 30 fps can wait behind an active write, nominally 67 ms plus transport and receiver latency.

Two missed intervals in a one-second window after startup cap new playlists at blend. Five select original frames. Protection lasts five seconds after detection. Current playback, recording, resolution and export settings stay unchanged. Set `RW_REQUIRE_NATIVE=1` for native loopback tests. Counts include warm-up, freeze and black. Received frames can repeat content.
