# QA92 | Primeiro e segundo replay no mesmo processo

O primeiro movimento do segundo replay chegou ao sistema 163,885 ms e 88,316 ms mais cedo nos dois pares. A maior diferença já aparece na primeira leitura de prontidão do AVPlayerItem. A bancada da QA91 iniciava um processo por reprodução, o que impedia observar o segundo comando com o mesmo player. Aqui ambos usam a ordem padrão do produto.

## Dois pares em 1080p60 com quatro gravações

Cada processo prepara a saída durante um segundo e toca duas vezes uma cópia fixa do mesmo clipe sintético. Mantém o AVPlayer, o emissor, o auxiliar e o receptor UDP. A cada comando reconstrói o plano e o item com composição. Após a pausa espera 430 ms, retorna ao preto, remove o item e espera 500 ms antes de prosseguir. O segundo processo reinicia a reprodução enquanto os mesmos quatro gravadores continuam ativos.

Valores em ms. Plano começa na criação do corte e termina antes de cue. As outras colunas contam a partir de cue com plano pronto. Pronto é a primeira consulta positiva, com janela de 5,404 a 5,681 ms desde a consulta anterior. Cópia mede a primeira amostra copiada em prefetch. Escrita mede a conclusão da primeira escrita no auxiliar. ID 1 marca a abertura e ID 2 o primeiro movimento, pelo datagrama que contém o início do pacote do quadro.

| Processo | Replay | Plano | Pronto | Cópia | Escrita | ID 1 sistema | ID 2 sistema | ID 2 leitor |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Primeiro | 40,124 | 182,175 | 193,379 | 216,158 | 249,015 | 332,725 | 332,779 |
| 1 | Segundo | 4,372 | 16,915 | 28,918 | 52,970 | 84,576 | 168,840 | 168,896 |
| 2 | Primeiro | 9,373 | 95,401 | 107,278 | 129,622 | 162,785 | 246,229 | 246,267 |
| 2 | Segundo | 4,675 | 17,046 | 18,222 | 44,061 | 74,522 | 157,913 | 157,963 |

Incluindo o plano, a diferença até ID 2 no sistema foi de 199,637 e 93,014 ms. Da escrita até ID 2 no leitor, os quatro tempos ficaram entre 113,902 e 116,645 ms. Os dois pares curtos de ordem fixa não separam cache do mesmo arquivo, aquecimento de componentes ou variação de carga. Próximo controle sugerido para a partida é alternar clipes distintos com as mesmas características e inverter a ordem no segundo processo. Nenhuma mudança de produto.

## Continuidade e limites

- **Emissão.** Pico de um quadro em espera por processo. Partida antes e depois de cada comando igual a zero. Atraso do temporizador, fila cheia, expiração e substituição sem incremento do comando até 80 ms após a pausa. O teste separado do emissor padrão com auxiliares simulados passou em bloqueio, término inesperado e encerramento.
- **Recepção.** Em cada replay chegaram os 180 marcadores na ordem esperada. Cinco ocorrências do primeiro, uma de cada intermediário e 27 do último. Entre os replays houve 33 e 32 quadros com marcador preto, ao final 30 e 31. O verificador divide a faixa intermediária 250 ms antes do segundo comando pelo relógio do sistema. Assim, o campo black do primeiro replay inclui apenas a parte anterior à divisão. Os horários de cada fluxo contínuo têm origem no primeiro comando, com delta_ms até o segundo.
- **Cadência.** Maior intervalo no sistema entre os IDs 2 e 180 foi 20,678 ms. No segundo replay do primeiro processo, do ID 11 ao 12, o leitor mediu 25,240 ms e o sistema 16,575 ms. A diferença entre leitura e recepção passou de 0,055 para 8,720 ms. Mesma validação do relógio Mach e dos datagramas da QA91.
- **Cobertura.** Velocidade 1×, sem áudio, interpolação ou reserva adicional. VideoToolbox e saída local para OBS. Quatro gravações Direto com prévias, dois MP4 e dois MKV do mesmo padrão periódico de três segundos. A bancada consultou o estado dos gravadores ao fim de cada par e conferiu os primeiros 180 marcadores de cada gravação após a parada. Apenas 16 amostras de uma faixa por quadro. Sem medição da exibição, OBS aberto, captura física ou evento.

## Repetição

Raiz da branch de desenvolvimento com histórico completo das duas branches. Produto fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2 extraído em pasta temporária. A bancada reutiliza a instrumentação fixada das QA88, QA90 e QA91 e reinicia a marca de primeira cópia sob a trava de amostragem a cada vínculo. Mac Apple Silicon, macOS 27.3, Swift 6.4.2, Python 3.15.2 sem otimização, FFmpeg 9.0.2 do pacote RC1 e porta UDP local 19736 livre.

```sh
D=$(mktemp -d)
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
python3 -B qa92/run.py "$RT" > "$D/normal.json"
cp qa92/verify.py "$D/"
python3 -B "$D/verify.py"
git show fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2:Output.swift > "$D/Output.swift"
git show 70513a14ad37366c78b2c255b2360dbd83cd5110:test_output_failure.py > "$D/test_output_failure.py"
(cd "$D" && python3 -B test_output_failure.py)
```

O Colab recalculou os tempos e rejeitou 56 adulterações individuais e 12 dos pares. Swift, mídia sintética e auxiliares de falha foram executados somente no Mac. Para conferir os números registrados com o histórico disponível, execute na raiz de desenvolvimento.

```sh
python3 -B qa92/verify.py | diff -u qa92/colab.txt -
```
