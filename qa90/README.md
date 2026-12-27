# QA90 | Quando o primeiro quadro fica disponível

Com quatro gravações em andamento, a maior parte da espera até copiar o primeiro quadro ocorreu enquanto o item ainda não havia informado que estava pronto. Nos dois pares, associar a saída de vídeo antes de trocar o item antecipou a chegada do primeiro movimento em 19,900 e 9,732 ms. O maior intervalo entre leituras de quadros em movimento também ocorreu nessa variante. Repetir com ordem inversa e verificar a cadência antes de considerar qualquer mudança no produto.

## Mesma composição e mesma carga

A QA89 encontrou variação entre a associação do item e a amostra escolhida para abertura. Aqui mantivemos videoComposition nas quatro execuções e mudamos só a ordem de associação de AVPlayerItemVideoOutput em uma cópia temporária de Output.swift. No controle, a associação ocorre dentro de bindItem após replaceCurrentItem. Na variante, o item recebe a saída antes de replaceCurrentItem, e bindItem entrega essa mesma saída ao leitor. A amostragem continua sob a mesma trava. Cada processo recebe um único comando após um segundo de aquecimento.

Tempos em milissegundos desde o comando com plano pronto. A janela vai da última leitura de estado desconhecido à primeira leitura de readyToPlay. ID 1 indica abertura e ID 2 o primeiro movimento recebido.

| Ordem | Associação | Fim de tick | Janela de prontidão | Primeira cópia | Escrita | ID 1 | ID 2 | Maior intervalo em movimento |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Padrão | 5,841 | 112,254 a 117,320 | 124,184 | 146,374 | 179,669 | 263,299 | 19,934 |
| 2 | Antecipada | 2,537 | 93,828 a 98,943 | 104,033 | 126,226 | 159,769 | 243,399 | 19,234 |
| 3 | Antecipada | 1,131 | 83,197 a 88,969 | 96,007 | 118,328 | 151,737 | 235,079 | 27,277 |
| 4 | Padrão | 2,514 | 91,722 a 96,840 | 105,748 | 128,053 | 161,341 | 244,811 | 19,778 |

- **Prontidão.** O piloto por notificação não registrou o estado pronto nas quatro tentativas e foi excluído. A bancada final consulta o estado no laço existente com espera nominal de 5 ms. As janelas mediram 5,066 a 5,772 ms. A primeira cópia bem-sucedida em prefetch ocorreu 5,090 a 8,908 ms após observar o estado pronto e coincidiu com a amostra escolhida. A cópia não mede o instante exato da decodificação. Os resultados localizam a espera, sem explicar o trabalho interno do AVPlayer.
- **Emissor.** Entre cópia e escrita no auxiliar decorreram 22,190 a 22,321 ms. O pico foi de um quadro em espera. Partida antes do comando, leitura final e diferença ficaram em zero. A partida abrange apenas o aquecimento inicial. Atraso do temporizador, fila cheia, expiração e substituição ficaram em zero do comando até 80 ms após a pausa. O teste separado do emissor de produção com auxiliares simulados passou, inclusive bloqueio, término inesperado e encerramento. Ele não exercita a variante antecipada em falha.
- **Recepção.** Pares 2 menos 1 e 3 menos 4. A leitura UDP local usa o início do pacote de cada quadro. Os 180 marcadores chegaram em ordem nas quatro reproduções, com cinco ocorrências do primeiro, uma de cada intermediário e 27 do último antes de 30 ou 31 de preto amostrado. Na terceira execução, do ID 40 ao 41 passaram 27,277 ms e do 41 ao 42 mais 5,758 ms. O relógio inclui atrasos do próprio leitor. Não se pode atribuir a oscilação à variante ou inferir a exibição.
- **Limites.** Dois pares curtos, com o controle nas pontas. O padrão de vídeo sintético se repete a cada três segundos. Quatro gravadores Direto com prévias em 1080p60, dois MP4 e dois MKV. Conferidos os 180 marcadores iniciais por gravação após a parada. Replay de uma cópia fixa da fonte, 1×, sem áudio ou interpolação, VideoToolbox e saída local para OBS em 1080p60, sem reserva extra. São 16 amostras por quadro. Sem OBS aberto, captura real, trocas sucessivas de item ou ensaio de evento.

## Repetir

Na raiz de desenvolvimento com histórico de 83f182d1c6e0c82f98be78cb1da4059aa2a2f69d (QA88) e fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2 (produto). Mac Apple Silicon, macOS 27.3, Swift 6.4.2, Python 3.15.2 sem otimização e FFmpeg 9.0.2 do pacote RC1. Porta UDP 19736 livre.

```sh
D=$(mktemp -d)
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
python3 -B qa90/run.py "$RT" > "$D/normal.json"
cp qa90/verify.py "$D/"
python3 -B "$D/verify.py"
git show fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2:Output.swift > "$D/Output.swift"
git show aefd5829c92955c0c0af4043d5915b4acee29903:test_output_failure.py > "$D/test_output_failure.py"
(cd "$D" && python3 -B test_output_failure.py)
```

O Colab recalculou os intervalos dos registros numéricos e rejeitou 56 adulterações, sem mídia nem execução Swift. Para comparar com a saída registrada, use Python sem otimização.

```sh
python3 -B qa90/verify.py | diff -u qa90/colab.txt -
```
