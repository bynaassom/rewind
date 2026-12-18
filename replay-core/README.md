# RWND 0.4.0 · Windows x64 / macOS

## Português

### Tomada multicâmera

Use uma cópia local da pasta completa de uma tomada REWIND, com `fight.json` e segmentos TS originais. No Windows abra RWND.exe e escolha `fight.json`. No Mac pare a captura e use **Importar → Extrair tomada · 5 s por câmera…**. O programa salva uma pasta RWND com um MP4 por ângulo disponível, sem áudio, em velocidade normal e sem recompressão. Mova a pasta gerada antes de repetir.

O último segmento fica de reserva porque sua abertura comprova o fechamento do anterior. São necessários cinco segundos completos e o segmento seguinte. A seleção usa o número do segmento, sem aplicar deslocamentos de sincronização visual. Confira as letras da pasta de saída. Uma interrupção individual pode excluir um ângulo. Uma lacuna global bloqueia o trecho. A contagem de quadros precisa coincidir com a taxa da tomada.

No Mac o Rust também verifica os segmentos nos POIs durante a captura. Python ainda coordena os gravadores FFmpeg, a duração do histórico, o catálogo e a limpeza. O Windows ainda requer uma tomada existente.

### Vídeo individual
Use um vídeo fechado com pelo menos cinco segundos e duração conhecida em disco NTFS ou APFS. A pasta deve permitir gravação e links físicos. O motor Rust chama o FFmpeg para exportar os últimos cinco segundos a 50% em MP4 H.264 720p60 sem áudio, com repetição de quadros. O resultado recebe o sufixo `-RWND.mp4`. Mova o resultado antes de repetir. Arquivos curtos ou sem índice podem produzir duração diferente ou falhar.

- Windows x64 experimental, sem assinatura e sem teste de execução. Extraia o ZIP. Coloque uma versão confiável do `ffmpeg.exe` com libx264 ao lado do `RWND.exe`. Veja [downloads do FFmpeg](https://ffmpeg.org/download.html#build-windows). Abra RWND.exe, escolha o vídeo e aguarde o aviso. O protótipo não inclui captura, catálogo ou console multicâmera.
- Mac com Rust e Cargo instalados. Compile na raiz com `bash build.sh`. Com a captura parada, escolha **Importar → Exportar replay · 5 s a 50%…**. O Finder mostra o resultado. O console anterior continua em SwiftUI e Python.
- Para compilar o utilitário isolado com Rust estável na pasta replay-core, execute `cargo build --release --locked`. Use `cargo test --locked` para o teste unitário. O ícone do pacote Windows foi incorporado separadamente na vinculação.

## English

### Multi-camera takes

Use a local copy of a complete REWIND take folder containing `fight.json` and its original TS files. On Windows, open RWND.exe and choose `fight.json`. On Mac, stop capture and choose **Importar → Extrair tomada · 5 s por câmera…**. The tool creates a new RWND folder containing a silent, normal-speed MP4 per available angle without re-encoding. Move this folder before repeating.

The newest segment proves the previous one is closed. The tool requires five complete seconds plus the next segment. It matches segment numbers without applying visual sync offsets. Check the camera letters in the output folder. Per-camera gaps exclude affected angles. Global gaps block extraction. Frame counts must match the take rate.

Rust also checks live POI segments on Mac. Python still coordinates FFmpeg recording, history length, catalog and cleanup. Windows requires a previously recorded take.

### Single video
Use an indexed source at least five seconds long in a writable NTFS or APFS folder supporting hard links. Rust runs FFmpeg to export the last five seconds at half speed as silent 720p60 H.264 MP4 using repeated frames. Move the resulting `-RWND.mp4` before repeating. Short or unindexed files may fail or yield different durations.

- Windows x64 is unsigned and untested on Windows. Extract the ZIP and put a trusted [FFmpeg build](https://ffmpeg.org/download.html#build-windows) with libx264 beside RWND.exe as ffmpeg.exe. Open RWND.exe, choose a video and wait for the result dialog. Capture, catalog and multi-camera controls are unavailable.
- On Mac install Rust and Cargo and run `bash build.sh` from the repository root. Stop capture and choose **Importar → Exportar replay · 5 s a 50%…**. Finder reveals the output. The existing console uses SwiftUI and Python.
- To build the standalone tool with stable Rust, run `cargo build --release --locked` in replay-core. Run `cargo test --locked` for the unit test. The packaged Windows icon was embedded separately at link time.
