# REWIND 0.6.9 RC1 · bancada curta

**Experimental. Reprovado no critério de continuidade UDP.** No Mac, o teste local de 4 s gera 240 identificadores em Full HD a 60 fps e exige todos em ordem, sem repetição interna. Não mede o monitor. Com a amostragem anterior foram observados 238 IDs e uma repetição interna em uma rodada. Com o novo relógio, a coleta usa o prazo previsto de cada quadro em vez de recalcular a partir do instante de execução.

| Rodada | IDs recebidos | Repetições internas | p95 estimado até o primeiro pacote (ms) |
|---|---:|---:|---:|
| 1 | 240 | 0 | 49,8 |
| 2 | 240 | 0 | 46,1 |
| 3 | 238 | 0 | 52,0 |
| 4 | 231 | 0 | 57,9 |
| 5 | 237 | 0 | 52,6 |

14 IDs ausentes entre 1.200 esperados (1,17%). Na terceira rodada houve atividade de empacotamento no período do teste. A quarta falhou mesmo sem empacotamento. Na quinta, o emissor registrou três atrasos de temporizador, zero descartes por fila cheia e zero na partida. Nas duas primeiras, o contador do emissor incluía também 250 ms de retenção final, corrigido a partir da terceira. Isto não altera os IDs recebidos. Não há evidência de ganho sustentado. Investigar atrasos do temporizador e custo de preparação antes de aumentar filas.

Outras verificações no Mac incluíram oito cenários de falha de saída, seis testes simulados de saúde e recuperação e barreira de lacunas. A comparação NDI descrita no README ocorreu antes da alteração do relógio e sem receptor. Faltam validação com quatro câmeras físicas, recepção NDI, SRT em rede real e execução em Windows. O Windows foi compilado para x64 e os scripts passaram por análise estática. A assinatura do Mac é local. Nenhum ensaio prolongado.
