# QA88 | Onde o replay demora a começar

Com quatro gravações, o primeiro movimento chegou 56,289 e 269,790 ms mais tarde que nos respectivos controles. Já na preparação do quadro de abertura, as diferenças eram de 56,069 e 252,270 ms. A escrita e o envio merecem acompanhamento, mas o próximo teste deve investigar o tempo entre a troca do item do AVPlayer e a obtenção da primeira amostra. O teste localiza um intervalo e não identifica sua causa. Nenhuma alteração de produto.

## Comparação na mesma versão

Mac M1, macOS 27.3, Swift 6.4.2, Python 3.15.2, FFmpeg 9.0.2 do pacote RC1. Código extraído de fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2. Apenas a cópia temporária aponta para uma pasta descartável e expõe dois instantes do emissor. A bancada compila o núcleo Swift sem abrir a interface.

Quatro reproduções do mesmo MP4 sintético de três segundos, a 1×, sem interpolação, com VideoToolbox e saída local para OBS em 1080p60. Reserva extra de pacotes desligada. Cada reprodução inicia um emissor e espera um segundo antes de preparar o plano. Na ordem abaixo, as duas centrais compartilham uma sessão de quatro gravações Direto em 1080p60 com prévias, dois MP4 e dois MKV do mesmo padrão. O clipe de reprodução é uma cópia fixa da fonte A, independente da captura. A QA87 usava um corte gravado e sempre começava sob carga. Os valores das duas bancadas não servem para calcular ganho de desempenho entre versões.

| Ordem | Gravando | Preparado (ms) | Escrito (ms) | Play (ms) | ID 1 (ms) | ID 2 (ms) | Maior intervalo em movimento (ms) |
|---|---|---|---|---|---|---|---|
| 1 | Não | 139,607 | 161,914 | 161,928 | 195,253 | 278,604 | 20,097 |
| 2 | Sim | 195,676 | 218,547 | 218,559 | 251,385 | 334,893 | 17,917 |
| 3 | Sim | 364,618 | 387,032 | 387,057 | 421,090 | 520,894 | 18,836 |
| 4 | Não | 112,348 | 134,730 | 134,742 | 168,083 | 251,104 | 21,535 |

- **Emissão.** Zero é a chamada de cue com plano pronto. Preparado é a marca de tempo de prefetch logo após copiar o buffer escolhido para abertura. Escrito é a leitura do relógio após recordWrite, já concluída a escrita no processo auxiliar. Play é o instante antes de chamar player.play na fila principal. De preparado a escrito foram 22,307 a 22,871 ms. A fila chegou a quatro quadros em espera desde a partida. Partida perdida, temporizador atrasado, fila cheia, expiração e substituição ficaram em zero nos contadores observados. A janela das diferenças inclui 80 ms após a pausa.
- **Recepção.** Cada instante UDP usa o relógio monotônico local na leitura do datagrama que contém o início do pacote do quadro, localizado depois com ffprobe. ID 1 marca a abertura e ID 2 o primeiro movimento. A comparação subtrai 1 de 2 e 4 de 3. Da escrita até ID 2 as diferenças foram −0,344 e +17,488 ms. Esse intervalo inclui a reprodução e o trabalho do leitor. O maior intervalo considera ID 2 até a primeira ocorrência de ID 180.
- **Continuidade.** Todos os 180 marcadores chegaram em ordem em cada reprodução, sem duplicações internas. O último apareceu 27 ou 28 vezes antes de 30 ou 31 quadros de marcador zero. O teste usa 16 amostras em uma faixa central. Cada gravação teve os primeiros 180 marcadores conferidos após a parada. As duas consultas de saúde não indicaram lacunas. O teste separado de bloqueio, término inesperado, timeout e encerramento com auxiliares simulados passou.
- **Limites.** Dois pares curtos com ordem invertida reduzem o viés de ordem fixa, mas não controlam aquecimento, escalonamento ou toda a carga do sistema. O padrão se repete a cada três segundos e não distingue câmeras. Sem medição da exibição, OBS aberto, hardware externo, câmera lenta ou uso prolongado. As casas decimais servem para conferir contas, sem garantia de precisão física.

## Repetição

Na raiz de desenvolvimento, com a porta UDP 19736 livre no Mac, use arquivos novos e Python sem otimização.

```sh
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
D=$(mktemp -d)
python3 -B qa88/run.py "$RT" 1 > "$D/normal.json"
python3 -B qa88/verify.py "$D/normal.json"
git show fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2:Output.swift > "$D/Output.swift"
git show 95be238180a68fc628197bbff1ee466b47d7488d:test_output_failure.py > "$D/test_output_failure.py"
(cd "$D" && python3 -B test_output_failure.py)
```

No Colab Linux, o verificador recalculou os intervalos dos registros e rejeitou 12 adulterações. Nenhuma mídia enviada. O arquivo failure.txt registra a execução separada no Mac.

```sh
python3 -B qa88/verify.py qa88/normal.json
```
