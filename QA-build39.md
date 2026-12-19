# REWIND 0.7.0 RC1 build 39

Teste curto com duas fontes sintéticas a 30 fps. O teste altera apenas o tempo informado pelo primeiro leitor, mantendo o processo de vídeo ativo. O segundo gravador permaneceu no mesmo processo. Tempos desde a injeção, com sondagem a cada 100 ms.

| Execução | Primeiro tempo novo | Segmento confirmado |
| --- | ---: | ---: |
| Referência 38 | 5,71 s | 7,55 s |
| 39 no repositório | 1,28 s | 2,26 s |
| 39 com módulos do pacote | 1,20 s | 2,28 s |

Em ambas as verificações finais, ffprobe leu 30 quadros no primeiro segmento recuperado e em um segmento da câmera B durante a falha. Uma tentativa na câmera A e nenhuma na B. O trecho interrompido pode ficar incompleto. O teste não força o encerramento por SIGKILL.

Reprodução com FFmpeg e ffprobe no PATH e espaço livre superior a 3 GB. Execute python3 -B test_reconnect.py e python3 -B test_capture_freeze.py. O primeiro cobre relógio simulado, intervalos e reinício. O segundo usa processos FFmpeg. test_capture_threads.py também passou.

A via rápida requer dez ou mais repetições durante pelo menos 0,9 s e uma chegada nos últimos 250 ms. Sem mensagens recentes continua valendo o limite de 3 s após o último avanço. A espera por bloqueios pode aumentar o tempo. Imagem estática com relógio avançando não aciona essa regra.

Pacote montado sobre a build 38 assinada, com os dois módulos Python e Info.plist atualizados e nova assinatura local. Sem alterações no executável, no OBS ou no perfil do usuário. A rodada anterior de quatro fontes com OBS registrou uma perda na recepção em 1.143 quadros únicos, sem perda equivalente no envio. Sem homologação física ou transmissão real.
