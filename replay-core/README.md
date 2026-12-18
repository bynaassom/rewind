# RWND 0.4.6 · Windows x64 / macOS

## Português

**Diagnóstico Windows x64** · Extraia tudo em uma pasta gravável e abra `Testar-GPU.cmd`. O `GPU-Check.exe` usa a `rwnd.dll` ao lado dele, sem FFmpeg ou vídeos pessoais. O relatório local `RWND-GPU-*.txt` identifica a placa e a interface, testa cinco posições de um deslocamento de quatro pixels (região interna nos intermediários) e mede 120 interpolações por resolução com transferências. O p95 é o tempo que cobre 95% das medições. Acima de 16,67 ms, a etapa já ultrapassa o tempo de um quadro a 60 fps. O teste exclui captura, reprodução e codificação. O RWND.exe usa o mesmo motor compilado internamente para exportar arquivos. O console de prévia ao vivo no Windows continua pendente.

### Programa e câmera lenta em Full HD

No Mac, antes de gravar, abra **Entradas** e ative **Full HD**. Confira o formato físico de cada câmera e a taxa de gravação. Ativar a opção seleciona 60 fps. A câmera precisa fornecer essa cadência para ter 60 imagens originais por segundo. A importação curta e a leitura de arquivos ISO mantêm o perfil 720p. Para voltar ao perfil leve, pare o programa, desligue a saída, encerre a captura e desmarque Full HD.

Escolha uma saída em **Entradas** e ligue pelo botão correspondente na barra principal. O envio é sem áudio, em 720p30 por padrão ou 1080p60 nominal com Full HD. O aviso junto ao botão conta intervalos que o emissor perdeu, sem confirmar o recebimento. Se aumentar, volte ao perfil leve e teste antes de transmitir.

- **OBS** envia para `udp://127.0.0.1:19736` em MPEG-TS.
- **SRT** envia em modo caller. Informe o IPv4 e a porta de um receptor listener. Esta saída não usa criptografia. Use apenas em rede confiável.
- **NDI** anuncia **REWIND PGM** na rede. Exige o runtime NDI. Verifique os destinatários antes de ligar.

No Windows, extraia a pasta e abra `Console.cmd` se a política local permitir. A prévia experimental usa Windows Media Player. Para exportar, coloque um FFmpeg compatível ao lado de RWND.exe. Em um vídeo de treino, avance pelo menos cinco segundos e use **Marcar 5 s** para gerar uma cópia em câmera lenta até a posição atual. O botão **GPU · 1080p60** usa o fim do arquivo. A prévia do Windows ainda não usa interpolação em tempo real.

### Interpolação experimental por GPU

No Mac, selecione **Montagem → 60 fps → Rust GPU · beta** para usar a interpolação na prévia, na fila e na exportação de programa. O programa usa 720p60 ou 1080p60. O motor compartilhado processa quadros BGRA sem redimensionamento e com linhas contíguas. O compositor Metal nativo assume cortes com zoom, conversões de tamanho e falhas do motor compartilhado. Use **Original** para avaliar contato.

Na exportação de arquivo pelo Rust, o REWIND testa o codificador H.264 antes de iniciar. No Mac usa VideoToolbox. No Windows tenta NVENC, Quick Sync e AMF, conforme o FFmpeg e os drivers disponíveis. Se nenhum funcionar, tenta libx264 na CPU. O aviso final identifica o codificador utilizado. A aceleração de codificação desta opção não muda a captura ou a saída OBS.

No Windows, coloque um `ffmpeg.exe` recente com libx264 e suporte a `scale=reset_sar=1` ao lado do executável. Abra **RWND.exe → Sim → Amostra.mp4 → Sim**. No Mac, pare a captura e escolha **Importar → Interpolar na GPU · 5 s a 50%…**. Na linha de comando, use `rwnd --gpu video.mp4`. A mensagem final identifica a GPU e a interface usada. Se falhar, escolha a exportação sem interpolação.

Para um arquivo de 30 fps com pelo menos cinco segundos, espere 10 s em 720p30 sem áudio no arquivo `-RWND.mp4`. A entrada é convertida para 30 fps antes do cálculo. Cada par de quadros recebe um intermediário e o último quadro é repetido. Imagens sintéticas podem distorcer movimentos rápidos. Use o original para analisar contato.

O mesmo código Rust e WGSL usa Metal no Mac e tenta DirectX 12 e depois Vulkan no Windows durante a inicialização. O ensaio no Mac usou Apple M1. A compilação Windows x64 e a tradução do shader foram verificadas. A execução em placas NVIDIA, AMD e Intel está pendente.

### Captura de bancada no Windows x64

O executável foi compilado em um Mac. Ainda falta executar o programa no Windows. Extraia o ZIP em uma pasta gravável e coloque ao lado de RWND.exe um [FFmpeg](https://ffmpeg.org/download.html#build-windows) com libx264, lavfi e [DirectShow](https://ffmpeg.org/ffmpeg-devices.html#dshow). Reserve espaço em disco. Não há limpeza automática das tomadas de bancada.

1. Abra RWND.exe. Na primeira pergunta, **Sim** abre arquivos e **Não** entra na captura.
2. Na captura, **Não** inicia uma simulação. **Sim** lista câmeras com nomes únicos, uma por vez. Confirme o dispositivo para iniciar. **Cancelar** sai.
3. Aguarde cinco segundos completos. A janela mostra um retrato do estado. **Sim** salva um replay, **Não** atualiza o contador e **Cancelar** encerra a gravação. A saída fica na pasta RWND criada ao lado do executável.
4. A gravação produz até 60 segundos de vídeo 720p30 sem áudio. Se a fonte travar, encerre a sessão. O limite é de duração do vídeo. Os segmentos e o arquivo capture.log permanecem no disco. Após os cinco segundos iniciais, use **Não** para atualizar o estado. Se o FFmpeg sair com erro, a janela indica a falha e aponta para capture.log. Ainda é possível tentar salvar os últimos cinco segundos completos. Não há reinício automático.

### Tomada multicâmera

Use uma cópia local da pasta completa de uma tomada REWIND, com `fight.json` e segmentos TS originais. No Windows abra RWND.exe e escolha `fight.json`. No Mac pare a captura e use **Importar → Extrair tomada · 5 s por câmera…**. O programa salva uma pasta RWND com um MP4 por ângulo disponível, sem áudio, em velocidade normal e sem recompressão. Mova a pasta gerada antes de repetir.

O último segmento fica de reserva porque sua abertura comprova o fechamento do anterior. São necessários cinco segundos completos e o segmento seguinte. A seleção usa o número do segmento, sem aplicar deslocamentos de sincronização visual. Confira as letras da pasta de saída. Uma interrupção individual pode excluir um ângulo. Uma lacuna global bloqueia o trecho. A contagem de quadros precisa coincidir com a taxa da tomada.

No Mac o Rust também verifica os segmentos nos POIs durante a captura. Rust calcula o avanço do histórico. Python ainda coordena os gravadores FFmpeg, o catálogo e a limpeza no Mac.

### Vídeo individual
Use um vídeo fechado com pelo menos cinco segundos e duração conhecida em disco NTFS ou APFS. A pasta deve permitir gravação e links físicos. O motor Rust chama o FFmpeg para exportar os últimos cinco segundos a 50% em MP4 H.264 720p60 sem áudio, com repetição de quadros. O resultado recebe o sufixo `-RWND.mp4`. Mova o resultado antes de repetir. Arquivos curtos ou sem índice podem produzir duração diferente ou falhar.

- Windows x64 experimental, sem assinatura e sem teste de execução. Extraia o ZIP. Coloque uma versão confiável do `ffmpeg.exe` com libx264 ao lado do `RWND.exe`. Veja [downloads do FFmpeg](https://ffmpeg.org/download.html#build-windows). Abra RWND.exe, escolha o vídeo e aguarde o aviso. O protótipo ainda não inclui catálogo ou console multicâmera.
- Mac com Rust e Cargo instalados. Compile na raiz com `bash build.sh`. Com a captura parada, escolha **Importar → Exportar replay · 5 s a 50%…**. O Finder mostra o resultado. O console anterior continua em SwiftUI e Python.
- Para compilar o utilitário isolado com Rust estável na pasta replay-core, execute `cargo build --release --locked`. Use `cargo test --locked` para o teste unitário. O ícone do pacote Windows foi incorporado separadamente na vinculação.

## English

**Windows x64 diagnostics** · Extract everything to a writable folder and open `Testar-GPU.cmd`. `GPU-Check.exe` uses the adjacent `rwnd.dll` without FFmpeg or personal media. The local `RWND-GPU-*.txt` report names the adapter and backend, checks five positions of a four-pixel shift (interior pixels for intermediate frames), then times 120 interpolations per resolution including transfers. The p95 is the 95th percentile. Times above 16.67 ms exceed one frame at 60 fps. Capture, playback and encoding are excluded. RWND.exe embeds the same engine for file export. The live Windows preview console is still pending.

### Full HD program and slow motion

On Mac, enable **Full HD** in **Entradas** before recording. Check each input format and recording rate. Enabling Full HD selects 60 fps. The source must supply that rate for 60 distinct original frames per second. Short imports and ISO tails remain 720p. Stop program playback, output and capture before switching back to the lighter profile.

Select one destination in **Entradas** and start it from the top bar. Output is silent, nominally 720p30 by default or 1080p60 in Full HD. The warning counts missed sender intervals. It cannot confirm delivery. If the counter grows, switch back and rehearse before going live.

- **OBS** sends MPEG-TS to `udp://127.0.0.1:19736`.
- **SRT** calls an IPv4 listener on the configured port. Output is unencrypted. Use a trusted network.
- **NDI** publishes **REWIND PGM** on your network. The NDI runtime is required. Check recipients before starting.

On Windows, extract the folder and open `Console.cmd` if permitted by local policy. Preview requires Windows Media Player. Place a compatible FFmpeg next to RWND.exe to export. Play at least five seconds and select **Marcar 5 s** to export a slow motion clip ending at the playhead. **GPU · 1080p60** uses the end of the file. Windows preview does not yet interpolate in real time.

### Experimental GPU interpolation

On Mac select **Montagem → 60 fps → Rust GPU · beta** to enable interpolation for preview, queue playback and program export. Program output is 720p60 or 1080p60. The shared renderer accepts unscaled tightly packed BGRA frames. Native Metal handles zoom, resizing and shared renderer failures. Choose **Original** to judge contact.

Rust file export probes H.264 encoders before starting. It tries VideoToolbox on Mac and NVENC, Quick Sync and AMF on Windows depending on the FFmpeg build and installed drivers. It falls back to CPU encoding with libx264. The completion message identifies the encoder. This change applies only to Rust file export. Capture and OBS output keep their own encoding paths.

On Windows place a recent `ffmpeg.exe` with libx264 and `scale=reset_sar=1` support next to the executable. Open **RWND.exe → Yes → Amostra.mp4 → Yes**. On Mac stop recording and select **Importar → Interpolar na GPU · 5 s a 50%…**. From the command line use `rwnd --gpu video.mp4`. The completion message identifies the GPU and backend. If initialization fails, choose the regular export.

For a 30 fps source at least five seconds long, expect a silent 10 s 720p30 file ending in `-RWND.mp4`. Input is normalized to 30 fps. The engine generates one midpoint per frame pair and repeats the last frame. Synthetic frames can distort fast motion. Use original footage to judge contact.

The shared Rust and WGSL implementation uses Metal on Mac and tries DirectX 12 then Vulkan at startup on Windows. Tests ran on Apple M1. Windows x64 cross-compilation and shader translation passed. Execution on NVIDIA, AMD and Intel hardware is pending.

### Windows x64 bench capture

Cross-compiled on Mac. Windows execution is unverified. Extract the ZIP to a writable folder and place [FFmpeg](https://ffmpeg.org/download.html#build-windows) with libx264, lavfi and [DirectShow](https://ffmpeg.org/ffmpeg-devices.html#dshow) beside RWND.exe. Reserve disk space. Bench takes are retained.

1. Launch RWND.exe. In the first dialog, Yes opens files and No enters capture.
2. Choose No for simulation or Yes to review uniquely named cameras one at a time. Confirm the device to start. Cancel exits.
3. Wait for five complete seconds. The dialog shows a snapshot. Yes saves a replay, No refreshes the counter and Cancel stops capture. Look for the RWND folder beside the executable.
4. Capture produces up to 60 seconds of silent 720p30 video. Stop manually if the source stalls. The limit applies to video duration. Segments and capture.log remain on disk. After the first five seconds, choose **No** to refresh the status. If FFmpeg exits with an error, the dialog reports the failure and points to capture.log. You can still try to save the last five complete seconds. Capture does not restart automatically.

### Multi-camera takes

Use a local copy of a complete REWIND take folder containing `fight.json` and its original TS files. On Windows, open RWND.exe and choose `fight.json`. On Mac, stop capture and choose **Importar → Extrair tomada · 5 s por câmera…**. The tool creates a new RWND folder containing a silent, normal-speed MP4 per available angle without re-encoding. Move this folder before repeating.

The newest segment proves the previous one is closed. The tool requires five complete seconds plus the next segment. It matches segment numbers without applying visual sync offsets. Check the camera letters in the output folder. Per-camera gaps exclude affected angles. Global gaps block extraction. Frame counts must match the take rate.

Rust also checks live POI segments on Mac. Rust tracks completed seconds. Python still coordinates FFmpeg recording, catalog and cleanup on Mac.

### Single video
Use an indexed source at least five seconds long in a writable NTFS or APFS folder supporting hard links. Rust runs FFmpeg to export the last five seconds at half speed as silent 720p60 H.264 MP4 using repeated frames. Move the resulting `-RWND.mp4` before repeating. Short or unindexed files may fail or yield different durations.

- Windows x64 is unsigned and untested on Windows. Extract the ZIP and put a trusted [FFmpeg build](https://ffmpeg.org/download.html#build-windows) with libx264 beside RWND.exe as ffmpeg.exe. Open RWND.exe, choose a video and wait for the result dialog. Catalog and multi-camera controls are unavailable.
- On Mac install Rust and Cargo and run `bash build.sh` from the repository root. Stop capture and choose **Importar → Exportar replay · 5 s a 50%…**. Finder reveals the output. The existing console uses SwiftUI and Python.
- To build the standalone tool with stable Rust, run `cargo build --release --locked` in replay-core. Run `cargo test --locked` for the unit test. The packaged Windows icon was embedded separately at link time.

## Catálogo portátil · Portable catalog

Ao extrair cinco segundos de uma tomada com o executável Rust, mantenha `replay.json` junto dos MP4. O esquema 1 guarda luta (se disponível), round, taxa de quadros, início inclusivo e fim exclusivo na tomada. Cada ângulo indica um arquivo relativo. Some `delta_frames` ao índice da câmera A para localizar o mesmo instante na outra câmera. O valor nulo indica ausência de calibração. A referência continua sendo A mesmo se ela faltar. Os vídeos permanecem sem corte de sincronização. A reabertura no console ainda está pendente.

When extracting five seconds from a take with the Rust executable, keep `replay.json` beside the MP4 files. Schema 1 stores the fight if available, round, frame rate and the inclusive start and exclusive end in source frames. Each angle uses a relative filename. Add `delta_frames` to the camera A frame index to find the matching frame in another angle. Null means uncalibrated. A remains the reference even when missing. Videos are not trimmed for sync. Console import is pending.

### Consultar um quadro · Resolve a frame

Com o motor recompilado, execute na pasta do replay. Use o caminho do executável local. No Windows, capture a saída padrão por redirecionamento ou por um processo que aguarde o término do programa.

With a rebuilt engine, run from the replay folder using the path to your local executable. On Windows, redirect standard output or use a calling process that waits for the program to exit.

```sh
rwnd --resolve replay.json 30
rwnd --resolve-source replay.json 90
```

Se o replay começa no quadro 60 da tomada, os dois comandos retornam o mesmo JSON. Use `--resolve-source` para consultar um marcador absoluto da tomada. O início é válido e o fim é exclusivo.

If the replay starts at take frame 60, both commands return the same JSON. Use `--resolve-source` to look up an absolute take marker. The start is included and the end is excluded.

O índice começa em zero na linha do tempo de A, mesmo sem o arquivo A. Para 5 s a 30 ou 60 fps, use 0 a 149 ou 0 a 299. A resposta JSON inclui o quadro da tomada (`source_frame`) e o quadro local de cada MP4 (`angles[].frame`). Com ajuste de −3, o quadro 30 corresponde ao 27. O estado `ok` indica arquivo regular não vazio e índice válido, sem verificar a decodificação. O quadro é nulo se o arquivo estiver indisponível (`unavailable`), faltar calibração (`uncalibrated`) ou o ajuste ultrapassar o trecho (`out_of_range`). Não altera os arquivos.

The index starts at zero on A’s timeline even without A's file. For 5 s at 30 or 60 fps, use 0 through 149 or 0 through 299. The JSON response includes the take frame (`source_frame`) and the local frame per MP4 (`angles[].frame`). With an offset of −3, frame 30 maps to 27. Status `ok` means a nonempty regular file and valid index, without checking decoding. The frame is null for missing or unusable files (`unavailable`), missing calibration (`uncalibrated`) or offsets beyond the clip (`out_of_range`). Files remain unchanged.

### Trecho sincronizado · Synced range

```sh
rwnd --sync-window replay.json CD
```

Informe as letras desejadas juntas, sem repetir. O comando calcula o maior trecho comum às câmeras selecionadas dentro dos cinco segundos de A, mesmo sem o arquivo de A. Com 150 quadros, C a −3 e D a +9, são 138 quadros. O intervalo de referência vai de 3 a 141, o de C de 0 a 138 e o de D de 12 a 150, sempre com fim exclusivo. No JSON, `start_frame` e `end_frame_exclusive` usam a referência, os campos `source_*` usam a tomada original e `angles` traz os cortes locais. Se faltar arquivo ou calibração em qualquer câmera selecionada ou não houver sobreposição, o comando termina com erro. Não decodifica nem corta vídeos.

Pass the requested camera letters together without duplicates. This computes the longest shared range within A’s five seconds even if A’s file is missing. With 150 frames, C at −3 and D at +9, 138 frames overlap. The reference range is 3 to 141, C spans 0 to 138 and D spans 12 to 150, all ends exclusive. In JSON, `start_frame` and `end_frame_exclusive` use the reference timeline, `source_*` uses the original take and `angles` lists local cuts. Missing files or calibration on any requested camera or an empty intersection cause an error. No videos are decoded or trimmed.

### Planejar um corte exato · Plan an exact cut

```sh
rwnd --sync-cut replay.json CD 30 90
```

Escolha o início e o fim exclusivo em quadros de A, contando a partir de zero. Com os ajustes acima, o corte de 60 quadros usa [27, 87) em C e [39, 99) em D. A resposta segue o formato de `--sync-window`. O comando rejeita cortes vazios, invertidos ou fora do trecho comum. Apenas calcula os pontos de corte, sem alterar os arquivos.

Choose the start and exclusive end in zero-based frames on A. With the offsets above, this 60-frame cut uses [27, 87) on C and [39, 99) on D. The response follows the `--sync-window` format. Empty, reversed or partially unavailable cuts fail. The command only calculates edit points and leaves all files unchanged.

### Usar marcas da tomada original · Use original take markers

```sh
rwnd --source-cut replay.json CD 90 150
```

Se o replay começa no quadro 60 da tomada, o intervalo original [90, 150) equivale a `--sync-cut replay.json CD 30 90`. Use quadros absolutos da referência A, com fim exclusivo. Todo o corte precisa caber no trecho comum. O JSON é o mesmo nos dois comandos.

If the replay starts at take frame 60, the original range [90, 150) is equivalent to `--sync-cut replay.json CD 30 90`. Use absolute reference A frames with an exclusive end. The entire cut must fit the shared window. Both commands return the same JSON.
