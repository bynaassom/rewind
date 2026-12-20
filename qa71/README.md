# QA71 | Margem anterior no áudio de rede

Protótipo opcional em capture, ainda sem chamada pelo POI. Base 8d76d0d com qa67/audio.patch, qa69/candidate.patch e qa71/candidate.patch nessa ordem. Scripts usam a cópia em /tmp/rewind-qa71/engine com dependências do motor e ffmpeg e ffprobe no PATH.

check.py e guards.py dependem da captura local QA69. Com o segmento anterior, o corte recuperou o som nas amostras 0 a 1535, preservou os outros impulsos, os 60 quadros de 119 a 178 e os pacotes de vídeo. O teste de câmera B pode também envolver arquivo ausente. Um arquivo inválido específico permitiu voltar ao corte sem margem. Não há garantia para corrupção parcial ou esgotamento do prazo.

limit.py gera 31 segmentos sintéticos leves e compara os 30 últimos com e sem margem. Ambos exportaram 900 quadros a 30 fps e 30 segundos de áudio, com vídeo codificado idêntico e sinal em todas as janelas de 100 ms. Tom contínuo não mede deriva. Não houve teste físico nem alteração da versão operacional.
