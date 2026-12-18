# REWIND 0.4.8 no Apple M1

18 de dezembro de 2026. Testes locais com mídia sintética. A saída OBS foi recebida como MPEG-TS em UDP local, sem abrir o OBS.

## Interpolação isolada

Três pares de execuções alternando leitura intermediária (`RW_STAGED_GPU=1`) e direta no mesmo binário. Cada execução mediu 120 imagens interpoladas por resolução com frações de 25%, 50% e 75%. O teste Swift verificou deslocamento conhecido e os casos de reutilização de quadro. O teste Rust confirmou Metal com leitura direta ativa.

| Resolução | Média intermediária | Média direta | Acima de 16,67 ms com intermediária | Acima de 16,67 ms com direta |
|---|---:|---:|---:|---:|
| 1280 × 720 | 5,48 ms | 4,42 ms | 2 de 360 | 0 de 360 |
| 1920 × 1080 | 9,93 ms | 8,06 ms | 8 de 360 | 1 de 360 |

Os tempos abrangem a função de interpolação. Não representam a latência de transmissão. O motor mantém as transferências dos dois quadros de entrada e a cópia final para o destino.

## Replay durante gravação de uma fonte

Fonte 1080p60, lance de três segundos a 50%, Rust GPU solicitado. Cada saída foi testada separadamente. Partida e fila cheia ficaram em zero nas seis medições. Os intervalos perdidos na reprodução vieram do temporizador.

| Saída | Perfil | Intervalos perdidos | Pico de quadros em espera | Quadros recebidos |
|---|---|---:|---:|---:|
| OBS | 720p30 | 0 | 1 | 247 |
| SRT | 720p30 | 0 | 1 | 247 |
| NDI | 720p30 | 0 | 0 | 126 |
| OBS | 1080p60 | 0 | 3 | 493 |
| SRT | 1080p60 | 3 | 2 | 492 |
| NDI | 1080p60 | 1 | 3 | 253 |

Pico nominal de espera de 50 ms além da escrita ativa. As três saídas passaram na verificação de movimento, congelamento e preto nos dois perfis. A recepção inclui pausa e preto. O receptor NDI só começa a ler depois da descoberta. Os totais não medem imagens únicas nem quadros exibidos. A variação entre testes curtos impede concluir estabilidade em eventos.

## Quatro fontes simuladas em 1080p60

Com `RW_FOUR=1 RW_REQUIRE_NATIVE=1 python3 test_program.py OBS`, foram decodificados quatro clipes antes e quatro após o replay, cada um com 180 quadros em 1080p60. O contador da captura avançou 15 segundos em 14,81 segundos de relógio. O monitor informou zero lacunas nas quatro fontes na consulta final. A saída registrou uma perda do temporizador, nenhuma de partida ou fila cheia, uma imagem substituída e pico de dois quadros em espera. O receptor decodificou 497 quadros e passou no congelamento e preto.

A medição curta não comprova a integridade de toda a gravação ou a sincronia de câmeras reais. Ainda faltam o ensaio de oito horas, a homologação externa e os testes em Windows.
