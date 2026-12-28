# QA100 — Broadcast Replay: feed antes da janela

## Escopo e protocolo

QA100 compara A (espera pela prontidão do feed) com B (prepara sinteticamente Y sem `play`) usando AVPlayer mudo e pausado. Cada processo mede o feed, espera a prontidão e então arma uma janela de 100 ms. Uma guarda temporária, inserida só no `Output.swift` gerado, bloqueia `bindItem` nessa janela; antes da liberação o Trial exige item nil, `rate == 0` e nenhuma primeira cópia. Instrumentação QA91/QA99 existente é reutilizada: não se duplicam `qaFirstCopy` nem `qaCopyTime`; o timer, emissão de preto e contadores não são alterados.

A base de fixtures do selftest vem dos JSON QA99 fixados pelo próprio `qa100/selftest.py` e é transformada em memória. O verificador conserva `check` e `controls` de QA91. A comparação abaixo é observacional, com quatro pares na mesma posição dos blocos ABBA e BAAB: **não demonstra causalidade, não é resultado do produto e não prova exibição real**.

## Coleta sintética registrada — 28/12/2026

Foram executados somente dois blocos curtos, cada um com quatro gravações sintéticas 1080p60, 1×, sem áudio, sem mídia real. ABBA ocorreu primeiro; BAAB veio depois de mais de 60 s de resfriamento e novo preflight completo. Nenhum bloco foi repetido.

Preflight ABBA: AC; `thermalState=0`; sem avisos `pmset`; OBS/REWIND ausentes; UDP 19736 livre; 9.1 GiB disponíveis; as três últimas amostras de idle foram 87.98%, 88.88% e 87.81%. Preflight BAAB, 13:55:07 UTC: HEAD `0624322d…`, árvore QA100 `1a52da8f…`, diff de trabalho limpo; destino ausente; AC; `thermalState=0`; as três notas literais de `pmset -g therm` indicavam que nenhum aviso térmico, de desempenho ou de potência da CPU havia sido registrado; OBS/REWIND ausentes; UDP livre; 9,602,056 KB livres; idle 85.33%, 86.33%, 90.27%. BAAB iniciou às 13:55:07 e terminou às 13:55:59 UTC.

| Bloco | Ordem | Janela real (ms) | Excesso sobre 100 ms (ms) |
|---|---|---|---|
| ABBA | A B B A | 100.188, 100.075, 100.083, 100.347 | 0.188, 0.075, 0.083, 0.347 |
| BAAB | B A A B | 113.208, 100.127, 100.172, 100.098 | 13.208, 0.127, 0.172, 0.098 |

A janela B inicial de 113.208 ms mostra excesso de 13.208 ms; ele é mantido nos cálculos, não descartado. O feed anterior à janela é excluído da soma até ID2.

## Comparação pareada

Cada linha compara A e B na mesma posição; A−B positivo significa que B chegou ao ID2 mais cedo. `reader` mede pedido→ID2 no leitor; `plan` mede plano→ID2; `deadline` é prazo nominal (`window_start + 100 ms`)→ID2, recalculado como excesso + gap + plano + chegada e conferido contra timestamps. O feed anterior não entra nessa soma.

| Posição | A PID | B PID | A−B reader | A−B plan→ID2 | A−B prazo→ID2 | B pronto | B custo | B janela | excesso | gap | plano | chegada | B prazo→ID2 | maior gap A kernel/leitor | B kernel/leitor | hold A/B | preto A/B |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 68068 | 68958 | 104.896 | 146.397 | 133.393 | 113.093 | 113.207 | 113.208 | 13.208 | 0.002 | 7.227 | 234.715 | 255.152 | 18.982 / 19.049 | 18.966 / 19.131 | 27/27 | 30/30 |
| 2 | 68975 | 68089 | 31.759 | 33.238 | 33.291 | 44.528 | 44.711 | 100.075 | 0.075 | 0.010 | 5.590 | 216.681 | 222.356 | 19.686 / 19.690 | 18.550 / 18.561 | 27/27 | 30/30 |
| 3 | 68993 | 68110 | 24.728 | 32.883 | 32.988 | 33.225 | 33.401 | 100.083 | 0.083 | 0.013 | 4.821 | 234.131 | 239.047 | 19.674 / 19.684 | 18.883 / 18.897 | 27/27 | 31/30 |
| 4 | 68122 | 69004 | 9.376 | 16.342 | 16.598 | 18.106 | 18.203 | 100.098 | 0.098 | 0.016 | 4.279 | 234.611 | 239.004 | 25.078 / 25.736 | 18.729 / 18.744 | 27/27 | 30/30 |

| Média A−B | reader | plano→ID2 | prazo nominal→ID2 |
|---|---:|---:|---:|
| Posições 1–4 | 42.690 ms | 57.215 ms | 54.067 ms |
| Posições 2–4 | 21.954 ms | 27.488 ms | 27.626 ms |

Os oito PIDs são distintos e cronológicos (ABBA antes de BAAB). Y recebido = 0; contadores de falha do emissor pré-cue/replay = 0; saúde em todos os trials: gaps 0, stale false, waiting false. QA91 `check`/`controls` passou em ambos os blocos; controles negativos de ordem trocada e feed alterado foram rejeitados. O preto 31 no A da posição 3 é o valor observado e passou o controle: não foi forçado a 30.

## Reprodução somente de análise

Execute da **raiz do checkout com o histórico Git disponível**: o selftest usa `git show` para ler fixtures QA99 fixados. Não faça `cd` para a pasta temporária. Toda saída redirecionada vai a uma pasta temporária nova.

```sh
set -euo pipefail
OUT="$(mktemp -d)/qa100-analysis"
mkdir "$OUT"
python3 -B qa100/selftest.py > "$OUT/checks.txt"
cmp qa100/checks.txt "$OUT/checks.txt"
QA100_ORDER=ABBA python3 -B qa100/verify.py qa100/abba/native.json > "$OUT/abba.verify.txt" 2> "$OUT/abba.stderr"
cmp qa100/abba/verify.txt "$OUT/abba.verify.txt"
test ! -s "$OUT/abba.stderr"
QA100_ORDER=BAAB python3 -B qa100/verify.py qa100/baab/native.json > "$OUT/baab.verify.txt" 2> "$OUT/baab.stderr"
cmp qa100/baab/verify.txt "$OUT/baab.verify.txt"
test ! -s "$OUT/baab.stderr"
python3 -B qa100/compare.py > "$OUT/report.txt"
cmp qa100/report.txt "$OUT/report.txt"
python3 -B qa100/compare.py > "$OUT/report-again.txt"
cmp "$OUT/report.txt" "$OUT/report-again.txt"
if python3 -O -B qa100/compare.py > "$OUT/optimized.txt" 2>&1; then
  echo 'compare.py inesperadamente aceitou -O' >&2; exit 1
fi
```

A comparação fixa SHA-256 dos oito arquivos de evidência e faz a revalidação QA100/QA91. A análise acima não executa `run.py`, não captura mídia e não testa exibição real. Não repetir a coleta nativa nesta etapa.
