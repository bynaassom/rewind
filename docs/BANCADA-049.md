# REWIND 0.4.9 | Proteção de saída no Apple M1

Em 18/12/2026, o teste local verificou a detecção de perdas em torno da virada de segundo. A proteção agora observa os últimos 1.000 ms na fila de envio, sem incluir o aquecimento. Dois intervalos perdidos limitam a próxima fila a Fusão. Cinco ativam Original. Cada limite vale por cinco segundos a partir da última ocorrência que atingiu o respectivo limite. O replay em curso não muda de qualidade.

## Verificações

- `python3 test_output_failure.py` passou com perdas simuladas aos 0,95 s, 1,01 s e 1,10 s, expiração da janela e uma rajada grande. Também passaram interrupção, bloqueio, caminho nativo e tempo limite de preparação.
- `python3 test_composition.py` leu 48 quadros via AVAssetReader a 50% em 720p e 1080p com zoom 1× e 1,5×. Nove pontos por quadro em três canais. A sequência central de brilho foi 31, 72, 112, 152, 192, 192 nos dois cortes de cada teste. O quarto quadro da fonte (248) ficou fora do corte. A imagem uniforme testa a mistura e o tempo de corte. Não verifica geometria, movimento complexo nem qual caminho de GPU foi efetivamente usado.

## Saídas com uma fonte sintética 1080p60 em gravação

`RW_REQUIRE_NATIVE=1 python3 test_program.py` com e sem `RW_TEST_LIGHT=1`. Clipe de três segundos a 50%, composição Rust GPU solicitada. Cada saída foi exercitada separadamente. A referência histórica é a bancada 0.4.8. A tentativa de nova linha de base não forneceu dados. Antecipar a leitura em meio intervalo foi descartado após uma rodada inconclusiva. A versão distribuída mantém a cadência anterior.

| Saída | Descartes 0.4.8 | Atraso 0.4.9 | Fila cheia 0.4.9 | Substituições | Pico em espera | Recebidos 0.4.9 |
|---|---:|---:|---:|---:|---:|---:|
| OBS 720p30 | 0 | 0 | 0 | 0 | 1 | 247 |
| SRT 720p30 | 0 | 0 | 0 | 1 | 2 | 247 |
| NDI 720p30 | 0 | 0 | 1 | 11 | 2 | 123 |
| OBS 1080p60 | 0 | 1 | 0 | 1 | 3 | 503 |
| SRT 1080p60 | 3 | 3 | 0 | 1 | 3 | 496 |
| NDI 1080p60 | 1 | 4 | 0 | 1 | 3 | 259 |

Sem perdas de partida. Atraso e fila cheia contam intervalos do emissor durante o replay. As substituições são imagens trocadas antes da coleta, contadas à parte. Os picos equivalem a até 67 ms nominais de espera além da escrita ativa. A latência total não foi medida. A recepção inclui pausa e preto e começa após descoberta no NDI. OBS foi simulado por um receptor UDP local. Movimento, congelamento e preto passaram nas seis condições. Não houve contagem de imagens únicas ou exibidas em monitor externo. Os ensaios curtos não demonstram redução sustentada de perdas.

## Quatro fontes simuladas em 1080p60

Com RW_FOUR=1 e saída OBS local, os oito clipes de amostra (quatro antes e quatro depois) apresentaram 180 quadros cada. A captura avançou 19 s em 18,91 s e a consulta final indicou zero lacunas nas quatro fontes. O emissor perdeu quatro intervalos antes do replay, um deles durante o aquecimento, e um por atraso durante o replay. Duas imagens substituídas, pico de quatro em espera e 490 quadros recebidos. Congelamento e preto aprovados. Sem teste de oito horas, Windows ou equipamento externo.
