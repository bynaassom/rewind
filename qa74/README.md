# QA74 | Retorno de faixa em marcação de 15 segundos
Falha reproduzida na main b0b2885. Em qa74, com uma extração de engine dessa revisão em /tmp/rewind-qa74/engine, diretórios A a D inicialmente ausentes, ffmpeg/ffprobe no PATH e helper instalado da RC1, execute python3 check.py e depois python3 poi.py. results.json registra a captura sequencial. poi.json registra uma marcação de quatro câmeras com até dois trabalhos simultâneos. O arquivo de índice 15 é uma cópia para sinalizar fechamento do 14 e fica fora do corte.

Cada saída contém 450 quadros, 15 flashes em intervalos de 30 quadros e 720000 amostras. A permanece muda mesmo após a entrada de áudio no segundo 2. B retoma o tom em 8000 ms após três segmentos sem faixa. C e D apresentam início de tom até 98 ms após o flash. Medição em blocos de 1 ms com pico absoluto acima de 500, agrupados por pausas de até 100 ms. Os segmentos AAC são codificados de forma independente. O desvio observado na saída não identifica a causa.

Sem IDs exclusivos, sem rede ou hardware reais e sem certificação de isolamento dos canais. Não usar como aprovação de sincronismo.
