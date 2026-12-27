# QA87 | Saída local Full HD durante quatro gravações

Na versão fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2, o receptor UDP identificou os 180 quadros originais em ordem nas seis reproduções. A maior pausa observada entre os primeiros pacotes de quadros sucessivos durante o movimento foi 83,38 ms. Não houve perda de identificadores nesse intervalo. O teste não reproduziu perda de conteúdo e não altera o produto.

## Mac e método

Mac M1 de 8 GB, macOS 27.3, Swift 6.4.2, Python 3.15.2, FFmpeg 9.0.2 do pacote 0.7.0 RC1. O script extrai a engine e os fontes Swift do commit indicado em pasta temporária. A única adaptação no núcleo da interface é redirecionar a pasta de mídia. Exercita renderPlan e LocalFeed com VideoToolbox, preparação do primeiro quadro, qualidade Original sem interpolação, saída OBS 1920×1080 a 60 fps, sem reserva extra de pacotes. A interface completa não é aberta.

Quatro arquivos sintéticos em repetição, dois MP4 e dois MKV do mesmo padrão H.264. O perfil Direto copia pacotes e solicita aceleração automática para as prévias. Cada rodada confere os marcadores 1 a 180 nos primeiros três segundos de cada gravação. Reproduz o corte A com as quatro gravações em andamento e, depois da parada, reproduz o mesmo arquivo. Há 12 cortes conferidos. O monitor não registrou lacunas nas três consultas finais. O marcador se repete após três segundos e não revela troca por um ciclo inteiro ou troca de arquivos iguais.

| Velocidade e rodada | Gravando | IDs | Atrasos no emissor | Comando até ID 1 (ms) | Comando até ID 2 (ms) | p95 (ms) | Maior intervalo (ms) |
|---|---|---|---|---|---|---|---|
| 1× normal | Sim | 180 | 1 | 267,61 | 351,21 | 63,74 | 83,38 |
| 1× normal | Não | 180 | 0 | 141,05 | 207,95 | 42,09 | 51,55 |
| 0,5× slow | Sim | 180 | 0 | 224,98 | 307,67 | 49,51 | 30,47 |
| 0,5× slow | Não | 180 | 2 | 165,80 | 231,93 | 44,76 | 60,72 |
| 1× repeat | Sim | 180 | 0 | 245,48 | 328,60 | 46,32 | 18,49 |
| 1× repeat | Não | 180 | 0 | 149,31 | 232,57 | 58,91 | 21,30 |

O comando é a chamada de cue com plano pronto e emissor aquecido. ID 1 é a abertura e ID 2 é o primeiro movimento. O instante de cada quadro é a leitura local do datagrama que contém o início do pacote identificado pelo ffprobe. O p95 é o percentil 95 da diferença estimada entre a posição no relógio de mídia e a primeira chegada de cada ID de 2 a 180. O ID 1 pode anteceder o avanço do relógio e foi excluído dessa estimativa. O maior intervalo usa os quadros recebidos do primeiro ID 2 ao primeiro ID 180, inclusive as duplicações normais a 0,5×. O agendamento do leitor também afeta os tempos. Os valores não medem decodificação em tempo real nem exibição.

Após retirar as esperas nas pontas, cada marcador interno apareceu uma vez a 1× e duas a 0,5×. O último ficou por 26 a 28 quadros e foi seguido por 30 ou 31 quadros de marcador zero. O teste de preto usa uma faixa central de 16 amostras, sem inspeção do restante da imagem. As contagens totais incluem aquecimento, pausas e preto. Partida, fila cheia, expirações e substituições ficaram em zero nas seis medições. Atrasos do temporizador incluem a preparação após cue e 80 ms de estabilização depois da pausa. A fila atingiu até três quadros em espera desde a partida. O teste separado de falhas passou em bloqueio, interrupção, timeout e encerramento com processos auxiliares simulados.

O primeiro movimento chegou 76 a 143 ms mais tarde com as gravações. A ordem fixa favorece possível aquecimento na segunda reprodução. A próxima comparação deve alternar a ordem e isolar o tempo até o primeiro quadro preparado, a escrita e a recepção. O pico de 83,38 ms caiu para 18,49 ms na repetição a 1×. Ainda faltam medições com OBS aberto, equipamentos físicos, outras saídas, interpolação e carga prolongada. Não aplicar o patch Linux da QA86 para tratar este caminho.

## Repetição

Na raiz da branch de desenvolvimento em um Mac com a porta UDP 19736 livre, informe a pasta runtime do pacote validado. Cada linha gera um par de ensaios independentes. Use arquivos de saída novos. Não execute com Python otimizado.

```sh
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
D=$(mktemp -d)
python3 -B qa87/run.py "$RT" 1 > "$D/normal.jsonl"
python3 -B qa87/run.py "$RT" 0.5 > "$D/slow.jsonl"
python3 -B qa87/run.py "$RT" 1 > "$D/repeat.jsonl"
python3 -B qa87/verify.py "$D"/*.jsonl
git show fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2:Output.swift > "$D/Output.swift"
git show 6c8c6cb079f29a6de33dc8640a3d27c60b977e02:test_output_failure.py > "$D/test_output_failure.py"
(cd "$D" && python3 test_output_failure.py)
```

No Colab Linux High RAM, o verificador processou apenas registros numéricos e rejeitou cinco adulterações por rodada. Os IDs e tempos de chegada permitem repetir a análise. Os atrasos estimados vêm do ensaio no Mac, sem guardar as amostras brutas do relógio. Nenhuma mídia foi enviada.

```sh
python3 -B qa87/verify.py qa87/normal.jsonl qa87/repeat.jsonl qa87/slow.jsonl
```
