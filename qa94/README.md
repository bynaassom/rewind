# QA94 — warm-up prévio de AVPlayer

## Pergunta e protocolo

Experimento de bancada, sem alteração do app/produto. Hipótese: no mesmo `AVPlayer`, um item Y sintético diferente do X medido, mudo e pausado, levado até a primeira prontidão e removido antes do feed, pode alterar o início do replay. Isso não presume nem promete ganho.

- A: espera a janela de 1 s antes de iniciar o feed; nenhum item de warm-up.
- B: dentro da mesma janela, associa Y ao mesmo player mudo, nunca chama `play`, espera `readyToPlay` com limite de 250 ms, pausa, remove o item, exige `currentItem == nil` e espera o restante da janela.
- Em ambos, o `feed.start` só ocorre depois dessa janela; preserva-se o segundo de preparação do feed que já existia na QA91. Depois, mede-se apenas X, no player padrão (`qaEarly == false`), em 1×/1080p60 sem áudio, com quatro gravações sintéticas contínuas e UDP local.
- Ordem ABBA, quatro processos novos e um comando por processo. Y é gerado como em QA93: X com `hflip` e o bit marcador 256 adicional; valida 180 marcadores Y `257..436`. X é validado como 180 marcadores `1..180`.

## Implementação e verificações

`run.py` deriva Trial, runner e instrumentação do QA91 fixado em `70513a14ad37366c78b2c255b2360dbd83cd5110`; não duplica a instrumentação. A adaptação altera apenas o período antes do `feed.start`, condição A/B e argumentos de execução. Popen mantém `meta` em `args[4]`, `standard` em `args[5]`, condição em `args[6]` e o caminho absoluto de Y em `args[7]`. O JSON registra por processo `process_new`, `request`, `warmup`, `plan_ms` (início do plano até request), prontidão, cópia, escrita, ID 1/ID 2 no kernel e leitor, maiores intervalos, contadores do emissor e saúde. `plan_ms` fica separado da janela e não se impõe ordenação entre esses observáveis.

`verify.py` carrega por `git show` a `qa91/verify.py` do mesmo pin e chama `qa91.check(trial, 'standard')` e `qa91.controls(trial, 'standard')` para cada processo. Não usa `early`. Os contadores são separados: **180 marcadores de replay por processo; 720 no conjunto das quatro saídas; 720 marcadores de captura, separadamente, em 4 × 180**. O verificador também rejeita modo/ordem errados, aquecimento no A, prontidão B ausente/atrasada, falta de remoção ou de `currentItem == nil`, play/contaminação, janela desigual, marcador Y no X e contagens incorretas. Não afirma exibição visual.

## Execução reproduzível no Mac

Preflight obrigatório, antes de capturar: `swift -e 'import Foundation; print(ProcessInfo.processInfo.thermalState.rawValue)'` deve imprimir `0`; `pmset -g therm` sem alerta; alimentação AC; carga baixa e CPU folgada; OBS/REWIND ausentes e UDP 19736 livre; pelo menos 8 GiB livres. Estimar conservadoramente menos de 2 GiB temporários e interromper/limpar somente artefatos próprios se o espaço livre ficar abaixo de 6 GiB. Uma única rodada curta, aproximadamente 30 s de gravação no total; sem repetição/stress. Runtime RC1 é somente leitura.

Comando único de captura (saídas novas ficam em diretório temporário, sem sobrescrever evidência versionada):

```sh
set -euo pipefail
D=$(mktemp -d)
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
python3 -B qa94/run.py "$RT" > "$D/native.json" 2> "$D/native.stderr"
python3 -B qa94/verify.py "$D/native.json" > "$D/verify.txt" 2> "$D/verify.stderr"
printf 'evidência temporária: %s\n' "$D"
```

Não executar a captura mais de uma vez para “consertar” resultado. Se falhar, preservar JSON/stderr e informar a etapa. A execução é macOS/Swift; Linux só verifica Python e registros existentes.

## Resultado desta rodada (evidência local em `qa94/evidence/`)

Preflight imediatamente antes da captura: `thermalState.rawValue=0`, `pmset -g therm` sem avisos, AC, 8 CPUs, duas amostras com 61,31% e 76,72% idle, 9,9 GiB livres, OBS/REWIND ausentes e UDP 19736 livre. O runner ainda aplicou o gate interno (>=8 GiB no início, reserva conservadora de 2 GiB, aborto abaixo de 6 GiB). Depois da rodada restavam 8,4 GiB. Runtime RC1 permaneceu somente leitura. Uma única captura de quatro processos passou; stdout JSON 28.915 bytes, stderr vazio.

| Ordem | condição | warm-up/custo (ms) | janela (ms) | plano→request (ms) | pronto | cópia | escrita | ID1 kernel | ID2 kernel | ID2 leitor | maior intervalo kernel/leitor (ms) |
|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | A | 0 | 1001,629 | 58,518 | 146,793 | 158,109 | 180,682 | 213,905 | 297,158 | 297,209 | 25,286 / 26,199 |
| 2 | B | 41,320 | 1000,175 | 15,022 | 74,457 | 84,909 | 107,451 | 140,867 | 223,979 | 224,032 | 19,486 / 19,485 |
| 3 | B | 38,677 | 1000,982 | 10,020 | 89,705 | 106,475 | 128,973 | 162,125 | 245,427 | 245,485 | 18,344 / 18,330 |
| 4 | A | 0 | 1000,941 | 28,283 | 105,116 | 121,872 | 144,213 | 177,599 | 277,385 | 277,426 | 19,672 / 19,720 |

QA91 `check` e controles herdados passaram para os quatro trials; 12 controles negativos específicos QA94 foram rejeitados. As saídas validaram 720 marcadores de replay (180/processo); os quatro canais de gravação validaram separadamente 720 marcadores (4 × 180), sem gaps/stale/waiting. O maior hold foi 27 e o retorno teve 30 quadros pretos por replay. Contadores `startupDelta`, `late`, `full`, `expired` e `replaced` ficaram em zero; pico de fila 2 no primeiro processo e 1 nos demais. Teste leve de falhas com `Output.swift` do main passou em rolling pressure, broken, blocked, hardware path, ffmpeg, timeout, stalled, quit, stopThenQuit e normalSRT; stdout em `failure.stdout`, stderr vazio.

Os dois pares próximos mostram B com ID2 no leitor 73,177 ms antes de A no primeiro par e 31,941 ms antes no segundo. São quatro processos numa rodada curta: isso é somente descrição observada, não separa causas, não comprova ganho geral nem exibição visual. A abertura no sistema e a chegada ao leitor são medidas distintas.

Revalidar apenas as evidências já versionadas (não captura nem altera arquivos):

```sh
set -eo pipefail
python3 -B qa94/verify.py qa94/evidence/native.json | diff -u qa94/evidence/verify.txt -
```

No Colab Bridge (`openbot-highram`, `rewind/qa94warm0320`), a validação Linux do JSON nativo coincidiu byte a byte com `verify.txt`; o verificador histórico QA91 também coincidiu com `qa91/colab.txt`. Resultado: quatro processos standard ABBA, 4 × 180 marcadores de replay e, separadamente, 4 × 180 de captura; controles herdados QA91 passaram e os 12 controles negativos QA94 foram rejeitados. O checkpoint sem push foi `703b3863f9f714dd6576ff1d16242fee0e3090fb`; workspace limpo após o checkpoint. Evidências permanecem em `qa94/evidence/` e não foram editadas desde a captura.

## Escopo, origem e interpretação

Produto fixo `main` em `fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2`; desenvolvimento sobre histórico completo até `28ed2d1491c4e5f6a2fcd1d13903f7f61788accf`. QA91: runner SHA-256 `497362adaecff332bfafdf5106ab6a2a080e04d0739f5d9315c8076072037092`, verificador SHA-256 `75354921f3a0f91bbb7c9adb68833fd0503bfd007307a091a40138f2c5ca9453`. QA88/QA93 orientam a continuidade, identidade dos marcadores e a separação entre chegada no sistema/leitor e exibição. Mesmo um resultado válido seria uma única rodada curta e não demonstraria causalidade geral ou exibição em OBS/hardware.
