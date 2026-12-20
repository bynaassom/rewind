# QA80 | Bloqueada por lacuna interna de áudio

Base acd57ac com candidate.patch em /tmp/rewind-qa80/engine. Usar fontes sintéticas da QA74 e helper Rust instalado. Executar python3 poi.py para o corte de 10 s (saída em /tmp/rewind-qa80) e python3 validate.py nesta pasta. A asserção B falha intencionalmente como teste de regressão ainda aberto.

Aos 15 s, corte de 10 s com margem alinhou os tons aos flashes nas quatro câmeras, incluindo retorno de B aos 3 s. Resolução de 1 ms. TimeoutExpired injetado no detector opcional mantém os quatro clipes de 300 quadros, mas perde a correção de sincronismo.

Corte integral de 15 s com 450 quadros por câmera. A, C e D alinhadas. B perde a faixa nos segundos 5 a 7, volta aos 8 s e atinge 13098 ms no evento de 13 s. O detector exige áudio em todos os segmentos. O tratamento opcional também não cobre StopIteration da busca de vídeo em late_audio. Sem rede ao vivo. Tempos em extra.json não são comparáveis.
