# RC2 · QA64 em bancada no Mac

Sem promoção. Quatro cópias do mesmo arquivo sintético H.264 em loop, perfil Direto, 1080p60, corte de três segundos a meia velocidade. Motor de captura da main 5993250 e runtime da build 39. Sem capturadora física nem áudio de mesa.

## Entradas e NDI

- test_network_channels.py 0 e 1 passou com UDP e SRT simultâneos. Apenas a entrada selecionada teve tom. Desvios finais estimados de 8 e 6 ms. A interrupção isolada de áudio SRT com pouco tráfego continua aberta. O segmento 6 apareceu perto de 8 s em um diagnóstico e excedeu 9 s na QA63. Sem alterar a captura.
- test_output_failure.py passou. Não comprova troca de item durante bloqueio da saída NDI.
- Em pacote de desenvolvimento correspondente, executar RW_NDI_CUE=1 RW_NUMBERED_NDI=1 python3 test_program.py NDI. A bancada apontou o emissor para o rw-ndi recompilado e o receptor para o instalado. Sem interpolação. O receptor compara a ordem módulo 120 após agrupar repetições consecutivas. Os 180 passos não são 180 valores distintos.
- Três ensaios preliminares com preparação tiveram 180 passos e 0, 1 e 0 intervalos perdidos durante PLAY. Uma execução posterior falhou na descoberta. Após ajustar a espera e inicializar o player vazio, 560 quadros recebidos incluindo preto e congelamento, 180 passos em ordem, intervalo máximo observado de 61,1 ms na leitura. Um atraso antes do PLAY e dois durante, zero filas cheias, zero expirações. Congelamento e preto aprovados. Oito cortes de 180 quadros. Desvio final estimado de B em relação a A de 504 ms excedeu 150 ms. A contagem passou e o conjunto reprovou. A opção permanece desligada por padrão.

## OBS por último

Em uma cópia isolada da main 5993250 com pacote correspondente, copiar qa63 e o conteúdo de qa64 para a raiz. Usar a porta local 19736 livre. Compilar com os cabeçalhos de bancada indicados em probe60/plugin.sh. Não instalar o módulo. Executar em pasta nova, pois native.py reutiliza obscheck. Guardar os logs e hdslice.json antes de trocar STAGE de 0 para 1.

```sh
patch -o stage.swift Output.swift < stage.patch
sh probe60/plugin.sh
clang -O2 -c probe60/sender.c -o sender.o
clang -dynamiclib sender.o -o sender.dylib
STAGE=0 RW_REQUIRE_NATIVE=1 python3 native.py >obs.log
cp obs.log obs0.log
cp hdslice.json hd0.json
python3 measure64.py 0
```

O plugin experimental recebe por memória compartilhada. UDP permanece ativo para verificar congelamento e preto. A primeira amostra ativa na linha central do libobs mede latência aproximada, sem comprovar continuidade individual. STAGE=1 antecipa o plano e a ligação do item em um segundo. O critério a frio inclui o preparo. A ponte ainda requer proteção contra sobrescrita de um slot durante a cópia pelo leitor.

Para o segundo ensaio, trocar STAGE=0 por STAGE=1, salvar obs1.log e hd1.json e executar python3 measure64.py 1. Os dados das duas execuções estão em results, onde se pode executar python3 ../measure64.py 0 ou 1.

- A frio, 774,6 ms desde o início do plano, incluindo 278,8 ms antes do marcador PLAY. O intervalo após esse marcador foi 495,8 ms. Reprovado.
- Com espera de um segundo após vincular o item, 81,3 ms após PLAY e 1188,9 ms desde o plano. Um caso abaixo da meta com preparo, sem validação de repetibilidade.
- Sem amostras ativas antes de PLAY. Preto final, congelamento na testemunha UDP, oito cortes de 180 quadros por execução, nenhum intervalo perdido pelo emissor e desvios finais de até 2 e 6 ms. Não foi medida a tela física.
