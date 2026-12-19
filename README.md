# REWIND

**Português (Brasil)** · [English](README.en.md)

**Every angle. Every moment.** Replay multicâmera para esportes de combate no macOS.

Marque um golpe enquanto a gravação continua, reveja o mesmo intervalo de até quatro câmeras e monte uma sequência em câmera lenta. O operador escolhe os cortes na prévia e envia a fila para a saída de programa.

**0.7.0 RC1 · experimental · Apple Silicon** | [Manual do operador](docs/OPERACAO.md) | [Como contribuir](CONTRIBUTING.md) | [Licença MIT](LICENSE)

Na Timeline, a miniatura de cada corte mostra o quadro de entrada. Arraste na régua para navegar na prévia. Use os botões de zoom para mudar a escala e a seta circular para restaurá-la. Em Área de trabalho, escolha A ou B e salve ou restaure o perfil. No inspetor, Reverter recupera a curva salva antes de aplicar uma mudança.

### Estabilidade da 0.6.9 RC1

Em repouso, o console consulta o motor a cada 10 segundos. Durante a captura ou com saída ligada, consulta a cada meio segundo. A diferença entre fontes estima a deriva dos relógios descontando o tempo entre observações. Recalibre pelo mesmo movimento após reconectar.

Passe o cursor sobre o estado da saída para ver a proporção de intervalos perdidos após o aquecimento. Para medir recepção UDP local, use `python3 test_frame_ids.py` com a porta 19736 livre e o aplicativo compilado. Para medir um processo no Mac, use `python3 bench_resources.py PID --seconds 6`. O consumo de CPU e a memória residente são do processo informado. A GPU é do sistema inteiro e pode aparecer sem leitura. O limite é de 30 segundos.

O envio NDI assíncrono é opcional. Inicie o binário com `RW_NDI_ASYNC=1` para alternar dois buffers, com uma imagem adicional em memória (cerca de 7,9 MiB em Full HD). Em duas execuções de cerca de seis segundos com um clipe local em 1080p60 a 50%, sem receptor, não houve descartes do emissor. Picos entre coleta e escrita de 43 ms no padrão e 44 ms no modo assíncrono. Sem evidência de ganho ou validação multicâmera.

[Console Windows x64 e dependências](windows/README.md)

### Programa e câmera lenta em Full HD

No Mac, antes de gravar, abra **Entradas** e ative **Full HD**. Confira o formato físico de cada câmera e a taxa de gravação. Ativar a opção seleciona 60 fps. A câmera precisa fornecer essa cadência para ter 60 imagens originais por segundo. A importação curta e a leitura de arquivos ISO mantêm o perfil 720p. Para voltar ao perfil leve, pare o programa, desligue a saída, encerre a captura e desmarque Full HD.

Configure a resolução do programa e o destino em **Saídas** e ligue pelo botão correspondente na barra principal. O envio é sem áudio, em 720p30 por padrão ou 1080p60 nominal com Full HD. O aviso junto ao botão conta intervalos que o emissor perdeu, sem confirmar o recebimento. Passe o cursor sobre o aviso para separar atrasos do temporizador de envios descartados por fila cheia. O total inclui a partida. O aviso separa os intervalos perdidos nas primeiras 7 escritas em 720p ou 15 em 1080p dos perdidos depois. Aguarde “Aquecendo” desaparecer e confira o sinal no receptor antes de colocar o replay no ar. Se aumentar, volte ao perfil leve e teste antes de transmitir.

No Mac, use `python3 test_output_failure.py` para simular um codificador que deixa de ler ou encerra no meio do quadro. Com o aplicativo recompilado e o runtime NDI instalado, rode `python3 test_program.py` e depois `RW_TEST_LIGHT=1 python3 test_program.py`. Os testes comparam movimento, congelamento e retorno ao preto em amostras recebidas de cada saída local. Execute um perfil por vez.

**Limite observado no M1** · Durante a gravação com replay em Full HD houve perda de intervalos de envio. A saída pode repetir quadros para manter a duração. Com quatro fontes simuladas, o progresso de uma gravação ficou até 1,28 s atrás da referência em uma leitura. Confira a sincronia pelo mesmo movimento em todas as câmeras antes de usar o lance.

- **OBS** envia para `udp://127.0.0.1:19736` em MPEG-TS.
- **SRT** envia em modo caller. Informe o IPv4 e a porta de um receptor listener. Esta saída não usa criptografia. Use apenas em rede confiável.
- **NDI** anuncia **REWIND PGM** na rede. Exige o runtime NDI. Verifique os destinatários antes de ligar.

No Windows, extraia a pasta e abra `Console.cmd` se a política local permitir. A prévia experimental usa Windows Media Player para abrir até quatro vídeos locais juntos. Selecione na lista o ângulo a exportar. **Alinhar pelo ativo** aproxima os tempos dos vídeos e os deixa pausados. Para exportar, coloque um FFmpeg compatível ao lado de RWND.exe. Em um vídeo de treino, avance pelo menos cinco segundos e use **Marcar 5 s** para gerar uma cópia em câmera lenta até a posição atual. O botão **GPU · 1080p60** usa o fim do arquivo. A prévia do Windows ainda não usa interpolação em tempo real.

### Interpolação experimental por GPU

No Mac, selecione **Montagem → 60 fps → Rust GPU · beta** para usar a interpolação na prévia, na fila e na exportação de programa. O programa usa 720p60 ou 1080p60. O motor compartilhado processa quadros BGRA sem redimensionamento e com linhas contíguas. O compositor Metal nativo assume cortes com zoom, conversões de tamanho e falhas do motor compartilhado. Use **Original** para avaliar contato.

Na exportação de arquivo pelo Rust, o REWIND testa o codificador H.264 antes de iniciar. No Mac usa VideoToolbox. No Windows tenta NVENC, Quick Sync e AMF, conforme o FFmpeg e os drivers disponíveis. Se nenhum funcionar, tenta libx264 na CPU. O aviso final identifica o codificador utilizado. A aceleração de codificação desta opção não muda a captura ou a saída OBS.

No Windows, coloque um `ffmpeg.exe` recente com libx264 e suporte a `scale=reset_sar=1` ao lado do executável. Abra **RWND.exe → Sim → Amostra.mp4 → Sim**. No Mac, pare a captura e escolha **Fontes e arquivos → Interpolar na GPU · 5 s a 50%…**. Na linha de comando, use `rwnd --gpu video.mp4`. A mensagem final identifica a GPU e a interface usada. Se falhar, escolha a exportação sem interpolação.

![Console do REWIND com lances à esquerda, prévia ao centro, programa à direita e montagem na faixa inferior](docs/console.png)

*Renderização de bancada com dados simulados. A versão pública contém o código-fonte. Ainda falta validar capturadoras físicas, saída HDMI, recepção no OBS e estabilidade em eventos.*

## Roadmap de desenvolvimento

**Prioridade atual** · Consolidar a câmera lenta na GPU, a saída OBS, as entradas NDI e SRT e o motor Rust compartilhado antes de ampliar o console.

Na versão 0.4.3 para Mac, os dois modos Metal evitam calcular movimento nos extremos da interpolação. A saída OBS ajusta o vídeo ao quadro 720p e avisa se o codificador parar. O motor verifica os componentes de rede antes de abrir uma tomada. Ao reconectar uma câmera, o Rust calcula o próximo índice livre considerando inclusive segmentos parciais de todas as câmeras. O Python ainda controla os processos e as tentativas.

**Objetivo:** operar replays de até quatro câmeras no Mac e no Windows com o mesmo motor Rust. Não há datas de lançamento definidas.

| Etapa | Situação | Critério para avançar |
| --- | --- | --- |
| 1. Console Mac | Disponível para bancada | Já permite marcar lances, trocar ângulos, montar uma fila e exportar MP4. Validar com capturadoras e saída HDMI reais. |
| 2. Motor Rust compartilhado | Em andamento | A seleção de trechos e a contagem de segundos completos já usam Rust. Migrar o controle dos gravadores, a reconexão e a limpeza sem perder sessões antigas. |
| 3. Captura Windows x64 | Protótipo compilado | Testar uma câmera DirectShow e a simulação no Windows. Depois, ampliar para quatro canais e verificar se os demais continuam gravando quando um falha. |
| 4. Catálogo e sincronia | Em andamento | Reabrir a mesma tomada nos dois sistemas preservando os rounds, cortes, vínculos e ajustes em quadros. O [CLI Rust](replay-core/README.md) já consulta quadros e planeja cortes sincronizados com quadros do replay portátil de 5 s ou da tomada original (`--resolve-source`, `--source-cut`). |
| 5. Console Windows | Protótipo | Completar o fluxo de marcação, prévia, fila, atalhos e saída limpa sem interromper a captura. |
| 6. Câmera lenta e rede | Experimental | Comparar Metal e uma implementação para GPU no Windows com os mesmos vídeos. Validar SRT, UDP, NDI e gravações ISO com fontes externas. |
| 7. Operação ao vivo | Pendente | Medir perdas de quadros, deriva, latência e uso de disco em gravações prolongadas. Conferir retorno à ATEM e recepção no OBS antes de recomendar uso em eventos. |

**Protótipo Windows 0.4.6** · [Guia do motor e do Windows](replay-core/README.md). A gravação Windows é limitada a uma fonte, sem áudio, por até 60 segundos de vídeo. A gravação simultânea de várias câmeras continua disponível apenas no Mac.

## Compilar no Mac

Instale [Rust e Cargo](https://rustup.rs/) antes de compilar. Veja o [replay em Rust e o protótipo Windows](replay-core/README.md).

Ambiente de referência: Mac M1, ferramentas de linha de comando do Xcode, Homebrew em `/opt/homebrew`, Python 3.15 e FFmpeg com ffprobe e libx264. O empacotador depende da estrutura do Python do Homebrew. Use uma pasta limpa.

Se as ferramentas da Apple ainda não estiverem instaladas, execute `xcode-select --install` e aguarde a instalação. Com o [Homebrew](https://brew.sh/) disponível, execute:

```bash
brew install python ffmpeg
git clone https://github.com/bynaassom/rewind.git
cd rewind
bash build.sh
open REWIND.app
```

O script gera e verifica uma assinatura local. Para recompilar, feche e mova o app gerado para fora da pasta. Se o empacotamento falhar, confira `/opt/homebrew/bin/python3 --version`, `which ffprobe` e `ffmpeg -encoders | grep libx264`. Um app gerado parcialmente também precisa ser movido antes de repetir.

## Primeiro replay sem câmera

**Vídeo local** · Clique em **Importar vídeo…** (⌘I) para abrir o vídeo completo. Sem captura ou ISO, use **POI na prévia** para salvar os últimos segundos e **I** e **O** para ajustar o corte. **Enviar trecho ao programa** reproduz o trecho na saída.

Para usar suas próprias imagens no Mac, escolha **Carregar treino…** e selecione de um a quatro arquivos. Confira a prévia A e clique em **Iniciar treino**. Os vídeos se repetem sem áudio. [Veja como encerrar o treino](docs/OPERACAO.md#treino-com-vídeos).

1. Em **Entradas**, selecione **Simulação** para A e B. Deixe C e D desligadas e confirme.
2. Selecione 30 fps, um intervalo de 3 segundos e clique em **Gravar**. Aguarde pelo menos cinco segundos.
3. Com o perfil Shuttle desligado, pressione **P** para marcar um ponto de interesse (POI). Confira se apareceu um lance por ângulo.
4. Selecione um lance, marque entrada e saída com **I** e **O**, escolha a velocidade e clique em **+ Fila**. Repita para o segundo ângulo.
5. Use **Tocar fila** para conferir a sequência. Pare a captura ao terminar.

Para analisar contato, escolha **Original**. Fusão e Metal geram imagens intermediárias que podem distorcer golpes rápidos. A captura de câmeras é experimental e sem áudio externo.

## Entradas e saídas

| Caminho | O que esperar |
| --- | --- |
| USB / HDMI | Capturadora reconhecida pelo macOS por ângulo. O sinal de programa de uma ATEM contém os cortes da mesa. Multiview serve para monitorar. |
| Arquivos | Importação e acompanhamento de até quatro fontes. Gravações abertas precisam permitir leitura e busca. |
| MPEG-TS por UDP | Incluído na compilação básica. Use uma rede isolada e confiável. |
| SRT e NDI | Opcionais, ensaiados em rede local. As opções continuam visíveis sem os componentes. |
| Programa | Janela de saída limpa, OBS, SRT, NDI e exportação MP4 em 720p60 ou 1080p60. |

### Componentes opcionais

Configure as variáveis desejadas **antes** de rodar `bash build.sh`. A compilação básica funciona sem elas.

- **SRT**: compile ou instale [SRT](https://github.com/Haivision/srt) com o utilitário `srt-live-transmit`. Defina `SRT_BIN` com o caminho absoluto desse executável. O empacotador aceita bibliotecas do sistema e dependências com caminhos absolutos sob `/opt/homebrew`. Use uma rede isolada, pois este modo não configura senha.
- **NDI**: obtenha o [SDK do NDI](https://ndi.video/for-developers/ndi-sdk/) separadamente e instale o runtime em `/usr/local/lib/libndi.dylib`. Defina `NDI_INCLUDE` com o diretório que contém `Processing.NDI.Lib.h`. O runtime continua externo ao app.

## Estrutura

`Rewind.swift` e `Inputs.swift` controlam a interface. O aplicativo troca comandos JSON com `engine/main.py` por entrada e saída padrão. O motor coordena gravadores FFmpeg, salva segmentos por câmera e registra lances no SQLite. `Motion.swift` implementa a interpolação Metal e `Output.swift` cuida da saída.

A sessão fica em `~/Library/Application Support/REWIND/sessao`. Use uma instância por vez. Faça uma cópia da sessão com o app fechado antes de testar mudanças no catálogo.

## Licença e dependências

O código próprio está sob a [licença MIT](LICENSE). O repositório não inclui vídeos das lutas, SDKs ou executáveis de terceiros. O build local copia [Python](https://docs.python.org/3/license.html), [FFmpeg](https://ffmpeg.org/legal.html) e suas bibliotecas. Verifique as licenças desses componentes e das integrações opcionais antes de distribuir um app compilado.


### Proteção da saída no Mac

Ligue a saída antes do primeiro lance. Aguarde o aquecimento e confira o receptor. O botão de iniciar a fila aguarda as primeiras escritas locais. Se elas não terminarem em quatro segundos, o aplicativo desliga a saída. A gravação continua independente.

OBS e SRT usam VideoToolbox (VT) diretamente quando a sessão de hardware está disponível. O FFmpeg empacota o H.264 em MPEG-TS. Se a criação da sessão falhar, o aplicativo usa o caminho anterior. Para comparação, inicie com `RW_RAW_OUTPUT=1`. NDI continua com o emissor próprio. A fila admite até quatro quadros aguardando em 60 fps ou dois em 30 fps, cerca de 67 ms nominais além da escrita ativa. A latência total depende também da rede e do receptor.

Na saída OBS nativa do Mac em 1080p60, a reserva opcional de vídeo já codificado permite continuar transmitindo durante pausas curtas do codificador. Inicie o binário recompilado com `RW_PLAYOUT_FRAMES=16` para uma reserva nominal de 267 ms ou `RW_PLAYOUT_FRAMES=6` para 100 ms. O padrão é zero. A faixa é de 0 a 16 quadros. Esse atraso também afeta pausa, mudança de lance e retorno ao preto no receptor. Não cobre bloqueios da escrita final ou da rede. Confira a [bancada](docs/VALIDACAO-069.md) antes de usar.

A partir de duas perdas em uma janela de um segundo após a partida, uma nova fila usa no máximo Fusão. Com cinco, usa Original. A proteção dura cinco segundos após a última detecção. A fila em andamento, a resolução, a gravação e a qualidade escolhida para exportação permanecem como estavam. Para exigir VT nos testes locais, use `RW_REQUIRE_NATIVE=1 python3 test_program.py`. As contagens incluem aquecimento, pausa e preto. Quadros recebidos podem repetir conteúdo.

### Interpolação no Apple Silicon

A composição reutiliza o quadro original quando não precisa de recorte, escala ou interpolação. No modo Rust GPU, o aplicativo começa a preparar o contexto ao conhecer a resolução. Em Macs Apple Silicon com suporte do Metal, o motor lê o resultado diretamente do buffer de cálculo. Ainda há transferências de entrada e cópia para o quadro de saída. Para comparar com a leitura intermediária, execute o processo com `RW_STAGED_GPU=1`.

Para testar com quatro fontes sintéticas, use `RW_FOUR=1 RW_REQUIRE_NATIVE=1 python3 test_program.py OBS` na pasta com o app atualizado. O teste verifica tomadas antes e depois da reprodução. Não mede a sincronia de câmeras físicas.
