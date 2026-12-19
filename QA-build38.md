# REWIND 0.7.0 RC1 • candidata 38 • 19/12/2026

MacBook Pro M1, 8 GB. Ensaios curtos com console instrumentado, quatro arquivos H.264 sintéticos 1080p60 em loop e gravação simultânea. O ajuste de decodificação automática do FFmpeg vale somente para treino com quatro arquivos no macOS e saída de captura 1080p60. Acelerador selecionado no teste de decodificação isolado: VideoToolbox. Os 240 quadros decodificados em YUV420p tiveram hashes idênticos com CPU, automático e VideoToolbox explícito. Isso não mede fidelidade da recodificação.

## Ensaio exploratório sem OBS

Ordem A/B/B/A. Sete segundos de gravação, quatro cortes de três segundos (180 quadros cada no catálogo) e seis segundos de replay a 50%. Onze amostras por passagem após excluir a primeira. CPU média de 253,4% para 193,6% e memória de 749 para 641 MiB com VideoToolbox explícito. A análise de hashes começou durante o fim da última referência, portanto use os números abaixo para avaliar o produto.

## Gravação e replay Original com OBS

libobs isolado OpenGL, fonte de mídia com fpsprobesize=0 em UDP local. Dois segundos de aquecimento, cinco de PLAY com barras numeradas e dois de preto. CPU e memória física atribuída ao console, receptor e filhos, sem instrumentos de medição. 100% equivale a um núcleo. Nove intervalos por passagem, excluindo a primeira amostra de PLAY. Latência até a primeira leitura de conteúdo na saída bruta do OBS.

| Execução | CPU | MiB | ms | IDs únicos UDP e OBS | Fila cheia no aquecimento |
|---|---:|---:|---:|---:|---:|
| 37 A | 378,5% | 855,1 | 369 | 292 | 4 |
| 38 A | 311,9% | 766,8 | 404 | 290 | 1 |
| 38 B | 311,7% | 750,2 | 348 | 289 | 1 |
| 37 B | 346,5% | 849,8 | 309 | 294 | 0 |
| 38 C após ajuste de STOP | 327,2% | 762,1 | 342 | 290 | 0 |
| 38 D após ajuste de STOP | 310,1% | 742,8 | 320 | 291 | 0 |

A e B da 38 retrocederam ao ID 251 antes do preto, já no UDP. A contagem de IDs únicos sozinha não detecta o erro. Em C e D a leitura é desligada antes de pausar e desvincular o item. A ordem ficou contínua desde o ID 1, sem preto interno e com preto final. Sem atrasos do temporizador, lacunas ou alertas de captura nas seis passagens. Quatro cortes de 180 quadros por execução segundo o catálogo. Contagem de IDs não equivale a 300 imagens distintas em cinco segundos, pois a abertura repete o primeiro quadro e PLAY inclui preparo. A diferença média de 8 ms não comprova melhora de latência.

## Recuperação e qualidade

Injeção de timestamp constante em um dos dois leitores sintéticos 720p30, mantendo o processo de captura ativo. Primeiro novo timestamp em 5,61 s, segmento confirmado em 7,56 s e uma tentativa. Segundo processo permaneceu vivo. O monitor usa limite de três segundos após início e verifica a cada dois segundos. O teste não cobre falha do decodificador externo do OBS.

Passaram 72 comparações Metal de movimento, duas sequências de dissolução de 48 quadros, montagem 720/1080, marcações de 5/10/15 s, reconexão e isolamento de canais. Sem ensaio prolongado, capturadora externa ou transmissão real. Faltam validar os limites de CPU abaixo de 300%, latência abaixo de 200 ms e recuperação em até dois segundos. Manter RC1.
