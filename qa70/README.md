# QA70 | Áudio na borda do corte SRT30

Na captura QA69, o tom a 5,368 s chegou após a interrupção e ficou no segmento 3. O primeiro flash do corte 4–5 corresponde ao quadro 119 da fonte, em aproximadamente 5,388 s. A comparação dos picos e tempos está em results.json. A falta desse tom neste recorte não explica necessariamente o incidente da QA67.

Usando os segmentos 3–6, comparei o trecho central de 1 até 3 s com o corte direto. Os 60 quadros decodificados coincidem por hash. A 48 kHz, o trecho central recupera sinal nas primeiras 1536 amostras (32 ms), preservando os outros dois intervalos detectados acima de 500. Teste em memória com margens dos dois lados. Ainda falta validar a exportação com margem apenas anterior no motor.

Duas amostras por codec com quadros B apresentaram diferença inferior a 1 microssegundo no início do vídeo entre análise individual e em lote. Isso não valida a exportação com reordenação.

check.py usa o motor experimental QA69 em /tmp/rewind-qa70/engine e a sessão preservada da QA69. Executar em ambiente temporário novo com ffmpeg e ffprobe, depois executar trim.py junto ao results.json gerado. Mídia local não incluída.
