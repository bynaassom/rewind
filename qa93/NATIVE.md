# QA93 — medição nativa macOS (evidência para revisão)

## Resultado e método

Uma única rodada no Apple Silicon, macOS 27.3 arm64, com dois processos e clipes sintéticos diferentes nas ordens X/Y e Y/X. Foram quatro replays Full HD/60 fps, 1×, sem áudio, quatro gravações simultâneas e saída UDP local. O Mac estava em bateria (99%), sem economia e sem alertas térmicos; não foi registrada condição de CPU. Não houve nova captura durante a recuperação ou validação do JSON.

Tempos em ms. `Plano` antecede o comando; as demais etapas são cumulativas após o comando. `Pronto` é a primeira consulta positiva de prontidão. ID 1 indica abertura; ID 2 é o primeiro movimento. A abertura e os marcadores são observações de chegada no sistema; movimento no leitor local é uma observação distinta. Não comprovam exibição em OBS ou em equipamento real.

| Processo / clipe | Plano | Pronto | Cópia | Escrita | ID 1 · abertura no sistema | ID 2 · movimento no sistema | ID 2 · movimento no leitor |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 · X | 49,083 | 169,254 | 182,941 | 205,869 | 239,383 | 323,317 | 323,362 |
| 1 · Y | 16,503 | 8,586 | 12,942 | 35,478 | 68,665 | 152,410 | 152,450 |
| 2 · Y | 46,119 | 136,823 | 153,516 | 176,555 | 209,805 | 292,660 | 292,720 |
| 2 · X | 3,514 | 16,105 | 29,872 | 52,349 | 85,691 | 170,378 | 170,447 |

Diferença de movimento do primeiro para o segundo replay do mesmo processo: X/Y = 170,907 ms; Y/X = 122,282 ms. Incluindo o plano: 203,487 e 164,887 ms. Comparação entre processos, primeiro menos segundo para cada clipe: X teve +153,149 ms em pronto, +153,069 em cópia, +153,520 em escrita, +153,692 em abertura e +152,939 em movimento; Y teve +128,237, +140,574, +141,077, +141,140 e +140,250 ms, respectivamente. São somente dois pares; não isolam causas e não sustentam conclusão de causa ou ganho.

## Integridade, continuidade e encerramento

O verificador reportou 720/720 marcadores, 84 controles negativos rejeitados e identidade/ordem X/Y e Y/X confirmada, incluindo 16 controles de identidade. Cada replay preservou 180 marcadores do clipe esperado. O maior intervalo entre marcadores em movimento foi 58,750 ms entre quadros 154→155 no primeiro X; os intervalos seguintes foram 5,559 e 5,807 ms. Máximos nos demais replays: 31,506, 22,374 e 18,810 ms. Trata-se de irregularidade de chegada, sem marcador ausente reportado.

O pico de espera foi de dois quadros. Os contadores de início, atraso, fila cheia, expiração e substituição não tiveram incremento. O primeiro marcador apareceu cinco vezes e o último 27 vezes por replay, com retorno ao preto. O teste de falhas fixado passou: `test_output_failure.py` do commit `70513a14ad37366c78b2c255b2360dbd83cd5110`, com rolling pressure, broken, blocked, hardware path, ffmpeg, timeout, stalled, quit, stopThenQuit e normalSRT. O registro `failure-test.txt` é evidência externa à árvore deste commit.

## Proveniência e validação cruzada

`native.json` é cópia literal do JSON sintético originalmente salvo como `native.log`; o arquivo temporário inicialmente chamado `native.json` continha marcadores de etapa devido ao redirecionamento e não foi usado. SHA-256 do JSON: `af69a1f11fb7a017a4d8d2f35c91361c1ad103fd650d7a24d71132e70ed4948e`. `native.txt`, SHA-256 `ec387f2c30748ef9ecf997e82591dbd21d90551b48d5f71aeaa3676b298c9db2`, é a saída verificada localmente e confere byte a byte com `verify-confirm.txt`.

A validação cruzada executou somente o verificador no Colab Linux CPU High RAM; não repetiu captura nem teste do produto. A base do produto é `fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2`; o histórico de desenvolvimento e verificador é `4b4c1d3be5b44f5c4c954ce64a32d8725383efaf` em `feature/rwnd-rust`. O verificador `qa93/verify.py` desse commit tem SHA-256 `c54fa8c221ff1575fc3eb84cdf1a094b7019a709b998cf52f7113104e48f8a4f`.

Para reproduzir a conferência, use a raiz da árvore deste commit de evidências, com histórico completo e Python 3 em Linux. Não é preciso repetir captura, configurar Bridge ou criar arquivos temporários:

```bash
set -eo pipefail
python3 -B qa93/verify.py qa93/native.json | diff -u qa93/native.txt -
```

A entrada tem SHA-256 `af69a1f11fb7a017a4d8d2f35c91361c1ad103fd650d7a24d71132e70ed4948e`. A execução foi sem otimização (`sys.flags.optimize == 0`). A saída do verificador tem SHA-256 `ec387f2c30748ef9ecf997e82591dbd21d90551b48d5f71aeaa3676b298c9db2` e conferiu byte a byte com `native.txt`.

Emissão (contadores do emissor), ID 1/abertura, chegada do primeiro movimento ID 2, chegada ao leitor local e exibição visual são conceitos distintos. Os arquivos de clipe foram lidos antes dos replays e o cache do sistema é compartilhado entre processos. Dois pares com ordens invertidas não isolam efeito de cache, ordem ou outra causa; não se conclui causalidade nem ganho de desempenho.
