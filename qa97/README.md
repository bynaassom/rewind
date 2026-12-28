# QA97 — comparação por posição de warm-up AVPlayer

## Escopo e proveniência

Etapa 2, análise somente no Colab Bridge `openbot-highram`, CPU High RAM. Base de produto `fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2`; workspace `rewind/qa97order0620`. Sem execução/edição local nesta etapa e sem repetição de captura no Mac. Runtime RC1 somente leitura na etapa nativa. Os oito registros QA97 e verifies são byte a byte os transportados da etapa 1; hashes fixados e checados por `compare.py`.

Os únicos insumos transportados para análise foram `qa96/analyze.py` e `qa94/qa95/evidence/{native.json,verify.txt}`. Hashes conferidos; cópias temporárias isoladas fora do checkout, removidas ao terminar. Nenhum histórico foi versionado ou alterado. `qa96/analyze.py` foi importado sem modificação e sua regressão executada com layout `--temp` isolado.

## Coletas macOS já encerradas

Scripts originais, sem alterações, executados uma vez cada, na ordem **QA95 BAAB e depois QA94 ABBA**. Quatro processos novos por bloco, gravações sintéticas, 1080p60, 1×, UDP local, sem áudio. BAAB iniciou 06:21:55 −0300 e sua verificação encerrou 06:22:52; ABBA teve novo preflight às 06:24:00, iniciou 06:24:19 e sua verificação encerrou 06:25:15. Houve resfriamento mínimo de 60 s e novo preflight completo entre blocos. Runtime `$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime`, leitura somente.

Preflight resumido, sem dados privados:

| Bloco | AC | thermalState | `pmset -g therm` | OBS/REWIND | UDP 19736 | livre | idle (4 amostras; 3 últimas exigidas) |
|---|---|---:|---|---|---|---:|---|
| BAAB, 06:21:34 | sim | 0 | sem avisos | ausentes | livre | 9,97 GiB | 82,13%; 93,38%; 93,28%; 93,44% |
| ABBA, 06:24:00 | sim | 0 | sem avisos | ausentes | livre | 9,91 GiB | 82,82%; 93,75%; 94,10%; 92,88% |

Os três últimos idle de cada linha superam 60%. Verificadores originais QA95 e QA94 passaram: quatro processos standard, 720 marcadores de replay e, separadamente, 720 de captura por bloco; 12 negativos específicos por QA rejeitados, controles herdados e testes cruzados de ordem passaram. `native.stderr` e `verify.stderr` vazios nos dois blocos.

## Comparação

`report.txt` é saída determinística de `compare.py`. Para cada posição 1–4, cruza A (sem pré-aquecimento) e B (pré-aquecido) na **mesma posição** entre os dois blocos de ordem oposta. Delta A−B para ID2 no leitor, desde `request` e desde `plan` (`plan_ms + ID2 leitor desde request`). Sem reagrupamento por pares adjacentes. Custo de prontidão B à parte, fora do caminho medido. Médias para posições 1–4 e, separadamente, 2–4.

| Conjunto | posição | A−B desde request (ms) | A−B desde plan (ms) | custo B fora do caminho (ms) |
|---|---:|---:|---:|---:|
| QA94+QA95 histórico | 1 | +57,858 | +100,097 | 159,246 |
| | 2 | +20,616 | +16,790 | 41,320 |
| | 3 | +0,179 | +0,191 | 38,677 |
| | 4 | +44,829 | +66,424 | 88,486 |
| **Histórico — média 1–4** | | **+30,870** | **+45,875** | — |
| **Histórico — média 2–4** | | **+21,875** | **+27,802** | — |
| QA97 BAAB+ABBA | 1 | +56,406 | +83,584 | 104,687 |
| | 2 | +14,979 | +16,677 | 53,265 |
| | 3 | +26,816 | +33,366 | 37,611 |
| | 4 | +17,879 | +33,245 | 31,016 |
| **QA97 — média 1–4** | | **+29,020** | **+41,718** | — |
| **QA97 — média 2–4** | | **+19,891** | **+27,763** | — |

QA96 validou base, ordem, modo, marcadores, cronologia e aritmética; `compare_verify` conferiu os dois verifies QA97 e os dois históricos. A regressão QA96 passou e rejeitou nove negativos reais. Oito PIDs QA97 distintos; IDs 2–180 contínuos; `health` sem gaps/stale/waiting; contadores de falha do emissor zerados. Máximos de intervalo kernel/leitor ID2→ID180 (ms) por processo: BAAB `18,838/18,846; 31,288/32,012; 23,731/23,726; 21,231/21,223`; ABBA `25,947/26,016; 20,131/20,449; 18,496/21,271; 22,812/23,585`.

Negativos QA97 rejeitados pelos validadores efetivos: troca de diretórios reais ABBA/BAAB, byte adulterado validado pela função de hash QA96, condição incorreta, perda de ID2 mantendo vetores alinhados, sinal invertido pelo validador dos deltas e request adulterada pelo validador temporal. Deltas de QA96 foram conferidos em todas as posições contra oráculo independente dos vetores brutos de chegada ID2. Requests crescem estritamente BAAB→ABBA. Saída repetida byte a byte; `git diff --check` passou antes do checkpoint.

## Reprodutibilidade

No destino `feature/rwnd-rust`, que contém QA94–QA96 versionados, executar da raiz com pipefail:

```sh
set -o pipefail
python3 -B qa97/compare.py --source-root . | cmp - qa97/report.txt
```

Na VM baseada em `main`, os insumos históricos não pertencem ao checkout. Disponibilize-os apenas numa árvore temporária externa `$SRC`, com `qa96/analyze.py`, `qa94/evidence/{native.json,verify.txt}` e `qa95/evidence/{native.json,verify.txt}`, então rode `python3 -B qa97/compare.py --source-root "$SRC"` da raiz. Não versionar esses insumos.

## Limites e decisão conservadora

Os deltas same-slot são positivos nas oito posições, mas há poucas observações e apenas dois blocos por conjunto. Inverter a ordem dos blocos reduz confusão por uma ordem fixa; não isola cache, ambiente ou carga. A posição 1 continua sensível a diferenças do primeiro processo. Chegada ao leitor/kernel não comprova exibição. Não inferir causa, ganho geral, exibição em OBS/monitor, homologação nem justificar mudança de produto. Decisão conservadora: manter comportamento atual e exigir evidência adicional balanceada e reproduzível antes de propor implementação.
