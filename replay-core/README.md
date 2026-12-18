# RWND 0.3.9 · Windows x64 / macOS

## Português

Protótipo para um arquivo local por vez. Use um vídeo fechado com pelo menos cinco segundos e duração conhecida em disco NTFS ou APFS. A pasta deve permitir gravação e links físicos. O motor Rust chama o FFmpeg para exportar os últimos cinco segundos a 50% em MP4 H.264 720p60 sem áudio, com repetição de quadros. O resultado recebe o sufixo `-RWND.mp4`. Mova o resultado antes de repetir. Arquivos curtos ou sem índice podem produzir duração diferente ou falhar.

- Windows x64 experimental, sem assinatura e sem teste de execução. Extraia o ZIP. Coloque uma versão confiável do `ffmpeg.exe` com libx264 ao lado do `RWND.exe`. Veja [downloads do FFmpeg](https://ffmpeg.org/download.html#build-windows). Abra RWND.exe, escolha o vídeo e aguarde o aviso. O protótipo não inclui captura, catálogo ou console multicâmera.
- Mac com Rust e Cargo instalados. Compile na raiz com `bash build.sh`. Com a captura parada, escolha **Importar → Exportar replay · 5 s a 50%…**. O Finder mostra o resultado. O console anterior continua em SwiftUI e Python.
- Para compilar o utilitário isolado com Rust estável na pasta replay-core, execute `cargo build --release --locked`. Use `cargo test --locked` para o teste unitário. O ícone do pacote Windows foi incorporado separadamente na vinculação.

## English

This prototype processes one finalized local video at a time. Use an indexed source at least five seconds long in a writable NTFS or APFS folder supporting hard links. Rust runs FFmpeg to export the last five seconds at half speed as silent 720p60 H.264 MP4 using repeated frames. Move the resulting `-RWND.mp4` before repeating. Short or unindexed files may fail or yield different durations.

- Windows x64 is unsigned and untested on Windows. Extract the ZIP and put a trusted [FFmpeg build](https://ffmpeg.org/download.html#build-windows) with libx264 beside RWND.exe as ffmpeg.exe. Open RWND.exe, choose a video and wait for the result dialog. Capture, catalog and multi-camera controls are unavailable.
- On Mac install Rust and Cargo and run `bash build.sh` from the repository root. Stop capture and choose **Importar → Exportar replay · 5 s a 50%…**. Finder reveals the output. The existing console uses SwiftUI and Python.
- To build the standalone tool with stable Rust, run `cargo build --release --locked` in replay-core. Run `cargo test --locked` for the unit test. The packaged Windows icon was embedded separately at link time.
