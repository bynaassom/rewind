# QA95 — única rodada curta BAAB

## Escopo e origem

QA95 muda somente a ordem do experimento de warm-up QA94 para **B, A, A, B**. Mantém quatro processos novos `standard`, mesmo Swift/AVPlayer, marcadores, clips X/Y, 1×, 1080p60, áudio mudo, janela pré-feed de 1 s, limites e guardas. Runtime RC1 permanece leitura somente; sem mídia privada. Sem alteração de produto ou de dados históricos.

`run.py` e `verify.py` foram extraídos por `git show` de `qa94/` no commit fixo `66d14fdcd718b83e7c6a0d6752ebc9bc902abf67` (base direta de QA95; o commit tem pai `28ed2d1491c4e5f6a2fcd1d13903f7f61788accf`). Runner e verificador ainda derivam instrumentação/controles de QA91 fixado em `70513a14ad37366c78b2c255b2360dbd83cd5110`; o teste cruzado carrega QA94 do SHA fixo acima. Main produto fixo: `fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2`. No runner efetivo e nos metadados, a única mudança protocolar de ordenação é BAAB. As mutações negativas A/B foram ajustadas para alterar campos ativos da condição visada.

## Preflight e decisão desta sessão

O preflight inicial no Mac falhou apenas no critério de carga: `thermalState.rawValue=0`, sem aviso térmico, AC, 8 CPUs, runtime presente, UDP 19736 livre, sem app REWIND/OBS (somente extensão auxiliar de câmera OBS), 9,5 GiB livres; `top` deu 9,5% e 48,86% idle. Nenhum runner foi iniciado. Após a carga diminuir, fiz novo preflight completo uma vez: `thermalState.rawValue=0`, `pmset -g therm` sem avisos, AC conectado, runtime RC1 presente, 8 CPUs, UDP livre e sem app REWIND/OBS. Disco: 9,4 GiB livres. Após a verificação Swift e espera de 5 s, quatro amostras `top -l 4 -s 2` tiveram **75,95%, 83,18%, 89,57%, 91,32% idle**. O gate passou e então executei a única captura BAAB, sem repetição/stress; ao final restavam 9,4 GiB.

O runner retém gate interno de espaço (>=8 GiB no início, reserva de 2 GiB, aborto abaixo de 6 GiB durante a janela).

```sh
set -euo pipefail
D=$(mktemp -d)
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
python3 -B qa95/run.py "$RT" > "$D/native.json" 2> "$D/native.stderr"
python3 -B qa95/verify.py "$D/native.json" > "$D/verify.txt" 2> "$D/verify.stderr"
printf 'evidência temporária: %s\n' "$D"
```

Não corrigir/repetir uma rodada nativa com falha; preservar seus JSON/stderr e informar etapa. A geração/execução nativa foi realizada uma vez e os registros estão abaixo.

## Resultado nativo desta única rodada

Uma execução Mac `python3 -B qa95/run.py` e uma verificação passaram; runtime RC1 somente leitura. Quatro processos novos `standard`, ordem real/declarada BAAB, 1×, 720 marcadores de replay (180/processo) e, separadamente, 720 marcadores dos quatro canais de captura. `qa91.check` e controles herdados passaram. Os 12 negativos QA95 passaram, incluindo mutações separadas em B para `ready_ms=251`/`cost_ms=251`, `current_item_nil=false`, `item_removed=false`, `played=true`, e em A para `performed=true`. O teste cruzado usou o JSON ABBA original pinado: QA95 o rejeita; QA94 pinado rejeita BAAB. Stderr runner/verificador vazio.

| posição | condição | warm-up até pronto (ms) | plano→request (ms) | pronto | cópia | escrita | ID1 kernel | ID2 kernel | ID2 leitor | maior gap kernel/leitor (ms) |
|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | B | 159,246 | 16,279 | 89,108 | 100,234 | 123,091 | 156,421 | 239,300 | 239,351 | 19,502 / 19,488 |
| 2 | A | 0 | 11,195 | 103,437 | 105,442 | 127,735 | 160,932 | 244,593 | 244,648 | 19,759 / 19,747 |
| 3 | A | 0 | 10,032 | 93,437 | 106,608 | 128,963 | 162,013 | 245,618 | 245,664 | 19,986 / 22,715 |
| 4 | B | 88,486 | 6,688 | 84,552 | 93,524 | 115,899 | 149,586 | 232,545 | 232,597 | 19,159 / 19,175 |

Nos pares vizinhos BA e AB, delta pedido **A−B do ID2 leitor desde request** foi **+5,297 ms** (244,648−239,351) e **+13,067 ms** (245,664−232,597): B chegou antes em ambos. Delta **A−B de `plan_ms`** nos mesmos pares foi **−5,083208438 ms** e **+3,343458287 ms**. Somando `plan_ms` ao ID2 leitor desde request (plano→ID2), os deltas A−B foram **+0,213791562 ms** e **+16,410458287 ms**, calculados com valores completos do JSON. QA94 ABBA reportou A−B +73,177 ms e +31,941 ms (B antes nos dois). Não prova melhora/causa; uma rodada por ordem não é comparação controlada.

Continuidade: gaps=0, stale=false e waiting=false em cada processo; maior intervalo: 19,986 ms kernel e 22,715 ms leitor. Hold máximo 27 e retorno ao preto 30 quadros por processo. Contadores do emissor `startupDelta`, `startup`, `late`, `full`, `expired`, `replaced` e `warmup` ficaram em zero; pico de fila 2 no primeiro B e 1 nos demais. Contadores de emissor são distintos de chegada. Chegada no kernel/leitor não comprova exibição. `cost_ms` é só custo até prontidão; `player_same` e `played` são declarativos, não prova visual.

Captura em `evidence/native.json`, `verify.txt`, `native.stderr`, `verify.stderr`; arquivos distintos do registro preliminar abaixo. Regressão leve `test_output_failure.py` passou contra `Output.swift` extraído por `git show fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2:Output.swift`, compilado/executado em diretório temporário: rolling pressure, broken, blocked, hardware path, ffmpeg, timeout, stalled, quit, stopThenQuit e normalSRT OK; stdout/stderr preservados em `evidence/failure.stdout` e `failure.stderr` (stderr vazio). Sem câmeras, rede, runtime de produto ou mídia.

## Validação preliminar de protocolo (separada; não é captura nativa)

`--protocol-fixture` deriva em memória os quatro registros históricos QA94 por `git show` no pin `66d14fdcd718b83e7c6a0d6752ebc9bc902abf67` e permuta para slots BAAB; não há JSON redundante. Seu stdout Mac está em `evidence/protocol-mac.txt`; Linux reproduziu byte a byte. A regressão QA94 original também reproduziu seu `verify.txt` histórico byte a byte.



## Conferência no Colab

O verificador no Linux reproduziu byte a byte o relatório do Mac para a captura nativa BAAB, o protocolo com registros reordenados e a regressão ABBA original. O Colab conferiu os registros. A captura com AVPlayer ocorreu no Mac. A chegada do segundo marcador ao leitor não mede a exibição no OBS ou em monitor externo.

Para reproduzir as comparações, use uma cópia de desenvolvimento com o histórico completo até QA95 e Python sem otimização. Na VM com base em main, os três arquivos de QA94 vieram de `git show` no commit de desenvolvimento indicado acima.

```sh
set -eu
D=$(mktemp -d)
python3 -B qa95/verify.py qa95/evidence/native.json > "$D/native.txt"
cmp qa95/evidence/verify.txt "$D/native.txt"
python3 -B qa95/verify.py --protocol-fixture > "$D/protocol.txt"
cmp qa95/evidence/protocol-mac.txt "$D/protocol.txt"
python3 -B qa94/verify.py qa94/evidence/native.json > "$D/qa94.txt"
cmp qa94/evidence/verify.txt "$D/qa94.txt"
```
