# QA96 — leitura descritiva de latências QA94/QA95

Análise somente dos JSONs sintéticos nativos de QA94 e QA95; sem mídia, recaptura ou alteração de produto. O script fixa os arquivos por SHA-256. Origens: QA94 `66d14fdcd718b83e7c6a0d6752ebc9bc902abf67`; QA95 `e31994f316acfb8675715795ee510913da4944c1`. Ambos registram base `fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2`, speed 1, `qaEarly=false`, 720 IDs replay/capture e janela 1000 ms; ordens ABBA e BAAB. Cada trial é `standard`.

## Reprodução e validação

No checkout completo: `python3 qa96/analyze.py` lê por padrão `qa94/evidence/{native.json,verify.txt}` e `qa95/evidence/{native.json,verify.txt}`. A opção `--temp` usa os quatro nomes correspondentes em `.qa96-inputs/`. Os dois modos produzem saída idêntica.

A análise valida os hashes realmente usados para ler os bytes, base, ordem, condições, modo/janela, índices dos trials em `verify.txt`, cronologia observada, valores finitos, warm-up e vetores ID/kernel/reader. Exige `performed == (condition == B)`: A é controle sem aquecimento; B é pré-aquecido. Compara cada linha publicada em programa: custo/janela warm-up, plan→request, ready, copy, write, ID1 kernel, ID2 kernel e ID2 reader, com tolerância de 0,0011 ms. Valida somas sem arredondar: total desde request é a soma dos trechos após `plan_ms`; total desde plano acrescenta `plan_ms`. O aquecimento fica fora de ambos.

## Leitura dos números

`analysis.txt` discrimina pré-aquecimento, `plan_ms`, request→ready, ready→firstCopy, firstCopy→written, written→ID1 kernel, ID1→ID2 kernel e ID2 kernel→leitor, além dos totais desde request e desde plano. Usa o primeiro índice de ID1 e ID2; o leitor vem de `arrival_ms` no primeiro índice ID2. `ready` é consulta/observação e a cronologia checada vale para estes dados, não uma garantia geral de precedência.

Os pares adjacentes AB e BA mostram deltas A−B. No contraste QA94−QA95, a variação de delta mais ampla em AB está em request→ready (**+63,451 ms**); em BA, em `plan_ms` (**+23,347 ms**). No primeiro par de QA95 (BA), a diferença desde plano é **+0,214 ms**. A diferença entre A e B não deve ser interpretada como causa.

A primeira condição/processo difere entre as rodadas: QA94 começa em A e QA95 em B. Portanto, a posição/ordem não está isolada. São duas rodadas curtas, sintéticas e descritivas, insuficientes para generalizar. Kernel e leitor são observações locais de etapas distintas da emissão e da exibição; não são medidas desses eventos finais. Próxima medição curta: mais blocos ABBA/BAAB, posição balanceada e telemetria igual, mantendo aquecimento fora dos totais.

Os negativos executados e valores estão em [`analysis.txt`](analysis.txt): arquivo trocado, adulteração/hash, ordem, cronologia, ID2 ausente, tempo não finito, warm-up inválido/invertido e linha `verify.txt` adulterada.
