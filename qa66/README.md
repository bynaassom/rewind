# QA66 · Recepção NDI local com quatro gravações 1080p60

Teste curto de bancada. Em cada execução, quatro arquivos iguais de 2 s em loop no perfil Direto, duas marcações de 3 s, replay do primeiro corte a 0,5x e receptor NDI em outro processo no mesmo Mac. O receptor lê quadros BGRA completos. A contagem inclui preto, repetições e congelamento.

| Base Swift e motor | Recebidos | Passos em ordem | Maior intervalo ativo | Fila cheia antes/durante PLAY | Maior desvio final em relação a A |
|---|---:|---:|---:|---:|---:|
| main 8d76d0d | 560 | 180/180 | 18,6 ms | 0/0 | 4 ms |
| experimental bae45b8 | 564 | 180/180 | 32,7 ms | 9/0 | 9 ms |

As 16 sequências gravadas têm 180 quadros cada. Os marcadores coincidem em cada grupo de quatro canais, sem saltos. Nas duas execuções o receptor reproduziu a sequência do corte, manteve o último marcador por mais de um segundo e retornou ao preto por 58 quadros. Os identificadores se repetem a cada 120 quadros, portanto não detectam deslocamentos de ciclos inteiros. A comparação dos cortes foi feita antes e após o replay, com gravação contínua. Não houve medição de latência ponta a ponta, troca sob bloqueio no receptor, câmeras físicas, áudio ou OBS. A causa dos 504 ms da QA64 segue inconclusiva.

A primeira tentativa experimental falhou na descoberta em duas janelas. O ensaio passou a permitir cinco janelas. Nenhum ajuste no produto. Uma execução concluída por configuração não comprova repetibilidade.

## Reprodução

Execute `python3 qa66/verify.py qa66/main qa66/experimental` para comparar os registros. Para repetir a captura num diretório isolado de cada base, use test_program.py e test_program.swift de bae45b8 junto aos fontes Swift e engine da base. Aplique `patch -o run.py test_program.py < qa66/bench.patch`. Em REWIND.app/Contents/Resources, aponte engine para a cópia local e runtime para o runtime da build 39. No diretório do teste, crie um arquivo vazio ffmpeg usado somente para localizar o emissor rw-ndi irmão. Na main use o emissor instalado da build 39. Na experimental use o emissor da QA64 com ndi.c igual ao de bae45b8. O receptor é o da build 39 nas duas. Use RW_NDI_ASYNC=0 e RW_NUMBERED_NDI=1 com RW_NDI_CUE=0 na main ou 1 na experimental ao executar `python3 -u run.py NDI`. Guarde a saída e execute `python3 qa66/verify.py .` para exigir igualdade dos marcadores. Não substitua o aplicativo instalado.
