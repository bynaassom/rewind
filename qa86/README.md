# QA86 | Custo da prévia com quatro gravações em 1080p60

Experimento de bancada. Produto de referência fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2. Testes auxiliares de 596e445f85573599189dc0a1e71f40a03e3bda2e. Colab Linux High RAM, 8 CPUs e FFmpeg 6.1.1. A alteração experimental em candidate.patch fica para desenvolvimento. Não há evidência para promover esta alteração à main como correção de perdas do Mac.

## Comparação

Quatro entradas locais sintéticas H.264 sem quadros B, duas MP4 e duas MKV, mesmo padrão testsrc2 de dois segundos em repetição no perfil Direto. A gravação copia os pacotes. Para as prévias, a base deixa cada decodificador escolher seu paralelismo. A candidata limita a dois os threads por fluxo principal de vídeo nesse perfil com quatro arquivos em 1080p60 sem aceleração automática. O caminho do Mac continua usando -hwaccel auto.

Duas execuções por versão, primeiro a base. Após o retorno de start, o teste aguarda os quatro JPEGs e três segundos fechados, corta cada ângulo e decodifica A em ritmo nominal enquanto os gravadores continuam. Compara os hashes dos quadros decodificados dos quatro cortes contra o padrão original. Os cortes B, C e D são conferidos após a parada.

| Medida | Base | Candidata |
| --- | --- | --- |
| Soma da memória residente dos gravadores, mediana por execução em MiB | 534,0 e 533,2 | 322,5 e 321,1 |
| Máximo observado de threads somados | 136 e 136 | 108 e 108 |
| Quatro prévias disponíveis em ms | 394 e 312 | 269 e 281 |
| Três segundos fechados em ms | 3206 e 3162 | 3072 e 3087 |
| Primeira linha de hash de A em ms | 174 e 182 | 184 e 178 |
| Maior intervalo entre linhas de hash de A em ms | 20 e 23 | 20 e 19 |
| Maior desvio absoluto estimado no fim em ms | 36 e 16 | 17 e 12 |
| Parada em ms | 64 e 66 | 64 e 65 |

A soma da memória residente pode contar páginas compartilhadas mais de uma vez. Amostras a cada 50 ms após as primeiras prévias até o terceiro segundo fechado e uma ao fim da leitura de A. A média das duas medianas caiu de 533,6 para 321,8 MiB. O desvio é uma estimativa dos relógios de entrada. Os horários das linhas de hash incluem o processamento do FFmpeg e a leitura do pipe.

Todos os 16 cortes preservaram a sequência de 180 quadros. A base não reproduziu perda de conteúdo. O teste não mede intervalos do emissor Swift, fila cheia, partida do emissor, recepção no OBS/NDI ou exibição física. O congelamento injetado é de entrada. Ainda é preciso avaliar a saída no Mac com reprodução simultânea, congelamento, preto, bloqueio e encerramento. Não extrapolar para câmeras reais ou Windows.

## Repetição em Linux

Com a pasta qa86 em uma cópia Git que contenha os dois commits acima, executar na raiz com Bash, GNU sed, Python 3 e FFmpeg com libx264.

```sh
bash qa86/run.sh baseline bench
bash qa86/run.sh candidate bench
bash qa86/run.sh baseline
bash qa86/run.sh candidate
```

As regressões incluem perfil automático, verificação de MKV truncado nos quatro perfis da main, captura, relógio congelado e recuperação, cortes rápidos, 14 casos multicâmera e seis testes de saúde. O teste original de desenvolvimento pede o perfil experimental economy no Linux para MKV truncado e falha nas duas versões antes de verificar o arquivo. O roteiro remove esse perfil apenas dessa lista na cópia temporária e mantém a verificação de rejeição de perfil inválido. Sete verificações da candidata inspecionam argumentos sem executar dispositivos ou plataformas nativas.
