# REWIND 0.7.0 RC1 · build 36

MacBook Pro M1, 8 GB. Mídia sintética, catálogo temporário e rede local sem transmissão externa.

## Montagem

Comparação com a build 35 usando xcrun swiftc sem otimização. O teste test_plan_latency.swift usa oito cortes com o clipe no fim de um catálogo de 2.001 entradas. Mediana de sete preparações após uma de aquecimento, em milissegundos.

| Modo | Antes | Depois |
| --- | ---: | ---: |
| 720p | 4,44 | 1,86 |
| 720p com dissolução | 5,92 | 1,82 |
| 1080p | 4,39 | 1,40 |
| 1080p com dissolução | 5,84 | 1,84 |
| 720p com movimento | 4,23 | 1,40 |

As cinco sequências de 48 quadros com velocidade de 50% e curva tiveram os mesmos hashes de pixels antes e depois. O teste misto de 30 e 60 fps confirmou 72 quadros e amostras nas duas fontes. A dissolução usa o compositor padrão. O teste Metal separado usou translação conhecida. O pico de memória do teste sem Metal ficou próximo de 50,5 MB nas duas versões. A importação isolada de um vídeo de um segundo levou 261 ms em uma execução da suíte da Timeline. Não há evidência de ganho de memória ou importação.

## OBS 32.1.0

Processo isolado com libobs e obs-ffmpeg instalados, OpenGL, NV12 a 1280×720 e 30 fps. A inicialização do Metal do OBS falhou no processo isolado. Fonte de mídia MPEG-TS em UDP local na porta 19736. O emissor LocalFeed usou o padrão de 120 quadros de test_frame_ids.py, dois segundos de aquecimento e retorno ao preto. Tempos entre a chamada de preparação e o primeiro quadro identificado no callback de vídeo da composição, incluindo o custo de leitura. Sem medição do painel físico.

| Modo | Tempo (ms) | IDs únicos | Atrasos do temporizador |
| --- | ---: | ---: | ---: |
| Padrão | 1309 | 120 | 0 |
| Experimental | 1102 | 119 | 1 |
| Padrão | 1084 | 120 | 0 |

Sem repetições internas, preto interno, descartes de inicialização ou fila cheia. Último quadro mantido por 15 amostras, seguido de preto nos três ensaios. O ensaio com probesize=32768 analyzeduration=100000 perdeu o ID 20. A causa não foi isolada. Configuração experimental descartada. A sessão do operador, cenas reais e saídas externas não foram testadas.
