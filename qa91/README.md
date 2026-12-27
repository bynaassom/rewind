# QA91 | Associação antecipada em ordem inversa

O ganho da QA90 não se repetiu nos dois pares. Com a saída associada antes da troca de item, o leitor recebeu o primeiro movimento 96,879 ms mais tarde no primeiro par e 10,723 ms mais cedo no segundo. Manter a ordem do produto. O próximo teste deve separar a primeira reprodução da sessão das seguintes usando o código padrão, antes de tentar outra mudança.

## Partida com quatro gravações em 1080p60

A é a ordem atual. B antecipa a associação de AVPlayerItemVideoOutput, mantendo a composição. A QA90 executou ABBA e mediu ganhos de 19,900 e 9,732 ms em B. Esta rodada usa BAAB, com a mesma variante temporária, e adiciona o horário de recepção UDP do macOS nas quatro execuções. Comparar dentro de cada rodada. As condições de carga do computador e a instrumentação do leitor podem variar entre rodadas.

Tempos em ms desde o comando com plano pronto. Prontidão indica a primeira consulta com readyToPlay. Escrita indica o fim da primeira escrita no auxiliar. ID 1 identifica a abertura. ID 2 identifica o primeiro movimento.

| Ordem | Prontidão | Primeira cópia | Escrita | ID 1 no sistema | ID 2 no sistema | ID 2 no leitor |
|---|---:|---:|---:|---:|---:|---:|
| B1 | 187,112 | 201,995 | 224,916 | 258,059 | 341,083 | 341,124 |
| A2 | 95,654 | 104,971 | 127,508 | 160,827 | 244,185 | 244,245 |
| A3 | 130,800 | 133,159 | 155,494 | 189,141 | 272,284 | 272,349 |
| B4 | 105,924 | 122,451 | 144,814 | 178,129 | 261,568 | 261,626 |

Em B1 menos A2, 91,458 ms de diferença já aparecem na consulta de prontidão. Em B4 menos A3, a vantagem de 24,876 ms nessa consulta cai para 10,708 ms na primeira cópia. As janelas entre consultas mediram 5,294 a 5,918 ms. Cada comando usa um processo novo após um segundo de aquecimento da saída. A primeira execução foi a mais lenta nas duas rodadas, em modos diferentes. A amostra não identifica a causa.

## Cadência e estabilidade

- **Emissão.** Pico de um quadro em espera. Contagem de perdas na partida antes e depois do comando igual a zero. Atraso do temporizador, fila cheia, expiração e substituição sem incremento até 80 ms após a pausa. O ensaio separado com o emissor de produção passou em bloqueio, término inesperado e encerramento. Esse ensaio não exercita a variante B.
- **Recepção.** Nas quatro reproduções os 180 marcadores chegaram em ordem. Cinco ocorrências do ID 1, uma ocorrência de cada intermediário, 27 do último e 30 de preto amostrado ao final. Os 180 marcadores iniciais de cada gravação também foram conferidos após a parada.
- **Medição.** Para o datagrama que contém o início de cada quadro, comparamos o horário do sistema (SCM_TIMESTAMP_MONOTONIC convertido pela base de tempo Mach) com o relógio após recvmsg. A bancada valida os relógios por loopback e rejeita mensagens truncadas ou sem marca temporal. A recepção inclui o caminho até a pilha UDP local. A leitura inclui o tempo até o retorno ao Python.
- **Exibição.** Não medida. Sem OBS aberto, capturadora física, rede externa ou evento. O teste usa uma cópia fixa da fonte sintética de três segundos, velocidade 1×, sem áudio ou interpolação, VideoToolbox, sem reserva extra, quatro gravadores Direto com prévias, dois MP4 e dois MKV. A faixa de identificação usa 16 amostras por quadro.

Maiores intervalos entre marcadores do ID 2 ao 180. O máximo do leitor e o do sistema ocorreram no mesmo par de IDs em cada execução.

| Ordem | IDs | Sistema (ms) | Leitor (ms) |
|---|---|---:|---:|
| B1 | 128 → 129 | 20,020 | 20,026 |
| A2 | 140 → 141 | 20,833 | 20,829 |
| A3 | 169 → 170 | 21,124 | 21,580 |
| B4 | 116 → 117 | 19,293 | 19,318 |

No maior intervalo, o atraso do leitor passou de 0,058 para 0,514 ms, explicando 0,456 ms dos 21,580 ms. A oscilação de 27,277 ms da QA90 não se repetiu e não pode ser atribuída ao leitor ou ao emissor sem os horários do sistema naquela rodada.

## Reproduzir

Raiz da branch de desenvolvimento com histórico completo de ambas as branches. macOS 27.3 em Apple Silicon, Swift 6.4.2, Python 3.15.2 sem otimização, FFmpeg 9.0.2 do pacote RC1 e porta UDP local 19736 livre. A bancada reutiliza os scripts fixados da QA90 e QA88 e extrai o produto de fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2 em diretório temporário.

```sh
D=$(mktemp -d)
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
python3 -B qa91/run.py "$RT" > "$D/normal.json"
cp qa91/verify.py "$D/"
python3 -B "$D/verify.py"
git show fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2:Output.swift > "$D/Output.swift"
git show ee9d94893c02b067f5a688609e63bddde1b10d64:test_output_failure.py > "$D/test_output_failure.py"
(cd "$D" && python3 -B test_output_failure.py)
```

No Colab, o verificador recalculou os tempos dos registros numéricos e rejeitou 56 adulterações da BAAB. A execução Swift e a validação da mídia ficaram no Mac. Para conferir a evidência registrada com Python sem otimização, execute na raiz do repositório com o histórico da QA90 disponível.

```sh
python3 -B qa91/verify.py | diff -u qa91/colab.txt -
```
