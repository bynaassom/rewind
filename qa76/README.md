# QA76 | Recuperação de áudio após início sem faixa
Candidato sobre b0b2885. A análise inicial continua obrigatória. Se a recuperação opcional falhar, a câmera afetada fica muda e o vídeo é preservado.

Com a bancada QA74, instalar a cópia do motor com o patch em /tmp/rewind-qa76/engine. check.py usa o POI da QA74 e o planejador instalado. ids.py verifica quadros e tons. Ambos gravam os resultados no temporário. Em qa76, limit.py verifica os registros e aplica o patch a uma extração limpa da base para exportação direta.

Os quatro cortes de 15 s foram preservados no sucesso e nas quatro falhas opcionais injetadas. B/C/D mantiveram as medições, inclusive os desvios da QA74. O ensaio direto de 30 s repete duas vezes a sequência sintética A, com retorno do tom aos 2 e 17 s e canais esquerdo e direito idênticos após duplicar mono. Não representa rede ao vivo, entrada multicanal ou captura física.
