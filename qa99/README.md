# QA99 — par nativo preservado e comparação

## Protocolo, medida e limites

A janela QA99 de 100 ms começa antes de abrir o feed; **não** são 100 ms antes do plano. A fase feed/preparação após `window_end` permanece separada do plano e tem mínimo aproximado de 1 s. A apenas espera; B pré-aquece Y até 250 ms, mede prontidão e custo até remoção e `nil`, fica mudo e não chama play. Se o custo excede 100 ms, a janela se alonga para cobri-lo; isso não é ocultado. Não se infere aquecimento 100 ms antes do plano.

São quatro pares por posição, comparando ABBA contra BAAB no mesmo slot; há somente um bloco de cada ordem. Ordem fixa, possível efeito de ordem/cache e medição local limitam a generalização. Os tempos descrevem esta execução no leitor/backend local: não demonstram causalidade A/B nem benefício de exibição.

## Coleta já concluída — não repetir

Os dois únicos blocos desta rodada passaram preflight, execução e verificação. Antes de ABBA (28/12/2026 09:52:54 -03): AC, thermalState 0, `pmset` sem avisos, OBS/REWIND ausentes, UDP 19736 livre, 9.899.556.864 bytes livres e guarda pós-reserva de 7.752.073.216 bytes. Idle nas amostras de `top -l 4 -s 2 -n 0`: 79,72%, 91,39%, 90,99%, 90,81%. ABBA executou 09:53:21–09:54:13 e verificou às 09:54:13.

O resfriamento decorreu 09:54:39–09:55:39 (mínimo 60 s). Novo preflight BAAB às 09:55:39: mesmos controles aprovados, 9.901.449.216 bytes livres e guarda pós-reserva de 7.753.965.568 bytes; idle: 81,52%, 92,97%, 93,31%, 91,40%. BAAB executou 09:56:00–09:56:53 e verificou às 09:56:53. Não há nova captura autorizada nesta rodada.

Ambos os verificadores aprovaram os controles QA91 e rejeitaram 19 negativos QA99. ABBA teve janelas de **100,137–106,059 ms**; BAAB, 100,065–110,764 ms. Em BAAB posição 1, B teve prontidão 110,641 ms e custo até remoção/`nil` 110,764 ms: excedeu o alvo de janela de 100 ms uma vez, mas ficou dentro do limite de 250 ms; a janela refletiu esse custo.

`compare.py` fixa SHA-256 dos oito artefatos preservados, valida ordens, cronologia entre blocos (último request ABBA antes do primeiro BAAB), requests crescentes, oito PIDs distintos, conjuntos separados de 720 replay + 720 capture markers por bloco, contadores de falha do emissor, maior gap ID2–180 no kernel e leitor e hold/black por condição A/B. Também prova que troca de blocos e alteração de medição são rejeitadas. O campo `plan_duration` é somente `plan_ms`; `plan_to_ID2` é `plan_ms + reader_ID2`. O total até ID2 do leitor desde o prazo nominal inclui excedente da janela, fase feed, plano e chegada ID2. Diferenças A−B por posição e médias 1–4/2–4 estão em `report.txt`; não modificam as evidências originais.

## Selftest e reprodução segura

Execute em Bash. Logs e resultados de comparação vão apenas para diretório temporário novo; nunca redirecione para os diretórios de bloco ou arquivos de evidência existentes.

```bash
set -euo pipefail
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
python3 -B qa99/selftest.py | tee "$D/selftest.log"
cmp qa99/checks.txt "$D/selftest.log"
python3 -B qa99/compare.py > "$D/compare-1.txt"
python3 -B qa99/compare.py > "$D/compare-2.txt"
cmp "$D/compare-1.txt" "$D/compare-2.txt"
cmp qa99/report.txt "$D/compare-1.txt"
```

Para reexecutar somente os verificadores sobre evidências existentes, sem sobrescrevê-las:

```bash
set -euo pipefail
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
QA99_ORDER=ABBA python3 -B qa99/verify.py qa99/abba/native.json > "$D/abba-verify.txt" 2> "$D/abba-verify.stderr"
cmp qa99/abba/verify.txt "$D/abba-verify.txt"
test ! -s "$D/abba-verify.stderr"
QA99_ORDER=BAAB python3 -B qa99/verify.py qa99/baab/native.json > "$D/baab-verify.txt" 2> "$D/baab-verify.stderr"
cmp qa99/baab/verify.txt "$D/baab-verify.txt"
test ! -s "$D/baab-verify.stderr"
```

Exemplo de coleta futura, somente com autorização e preflight completo: use `D=$(mktemp -d)` e grave **todos** os JSONs e logs em `"$D"`, nunca em `qa99/abba`, `qa99/baab` nem em qualquer pasta versionada. ABBA e BAAB devem usar `QA99_ORDER` igual em `run.py` e `verify.py`; BAAB somente depois de ABBA verificado, resfriamento mínimo de 60 s e novo preflight. Não reutilize nem repita um bloco iniciado, inclusive em caso de falha. Runtime RC1 somente leitura.
