# QA81 | Retorno após lacuna interna

Aplicar candidate.patch sobre acd57ac em /tmp/rewind-qa81, usar fixtures QA74 e helper instalado. Executar python3 validate.py nesta pasta. A marcação de 15 s preservou 450 quadros e 720000 amostras por câmera e alinhou todos os tons aos flashes a 1 ms de resolução, inclusive B após a pausa. TimeoutExpired injetado no detector preservou quatro cortes de 10 s sem garantir sincronismo. Não houve timeout real nem rede ao vivo.

Revisão por leitura sem bloqueador funcional demonstrado. A sobreposição de timestamps não prova reinício do AAC. A margem participa da detecção mas não da reconstrução. Os quatro captures de 15 s somaram 6,92 s na repetição, com análise serial. Aguardar otimização e teste comparável antes de promover.
