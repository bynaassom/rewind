# QA82 | Sincronismo de áudio AAC 48 kHz
Patch sobre acd57ac. Testes locais com FFmpeg e Python, fontes sintéticas de 96×64 a 30 fps. Os scripts dependem das pastas temporárias indicadas, das fontes QA74 e do planejador Rust da RC1. Para repetir, preparar engine com o patch em /tmp/rewind-qa82/engine e executar python3 validate.py e python3 long.py nesta pasta.

Quatro cortes sequenciais de 15 s, soma de capture sem medição posterior. QA81 normal-times 6,92 s. QA82 capture-times15 4,08 s e normal-times 3,64 s. Todos os eventos esperados na resolução de 1 ms. Timeout de subprocesso substituto de 50 ms em três detectores preservou quatro cortes mas voltou ao atraso de até 98 ms. Não mede o prazo real de 3 s.

long.py repete quatro vezes uma mesma fonte de 30 s com margem confirmada (margin30.log). long.log é a primeira rodada sem manifesto e sem margem. 900 quadros e 1440000 amostras por execução. Sem rede ao vivo, carga simultânea ou medição de exibição. A sobreposição é um indício de reinício, não uma prova. Casos ambíguos seguem o caminho anterior.
