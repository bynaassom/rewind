# REWIND • Desempenho e estabilidade • 19/12/2026

MacBook Pro M1 com 8 GB. Mídia sintética e console instrumentado em cópia isolada. CPU de 100% equivale a um núcleo. A RAM soma a memória física contabilizada para o aplicativo e subprocessos. Metal mede alocações gráficas do processo na memória unificada. Somar Metal à RAM pode contar recursos duas vezes.

## Captura de quatro canais em 1080p60

Comparação A/B/B/A, duas passagens por configuração. Sete segundos de captura, marca de três segundos e seis segundos de replay a 50% com gravação ativa. Médias por fase após descartar as duas primeiras amostras. A e D usam o padrão. B e C limitam o x264 a duas threads por câmera.

| Fase | RAM padrão | RAM ajustada | CPU padrão | CPU ajustada |
|---|---:|---:|---:|---:|
| Gravação | 998 MiB | 586 MiB | 241% | 216% |
| Gravação e replay | 1.147 MiB | 732 MiB | 261% | 236% |

Cada passagem registrou quatro cortes de 180 quadros, 16 segmentos por fonte e nenhum alerta nas amostras. O ajuste exclui a gravação em que cada quadro é independente. Quatro arquivos com o mesmo padrão não representam a complexidade de quatro lutas reais.

## Memória

No ensaio anterior com duas fontes de 720p30, a média do terceiro round foi 463 MiB e 58% de CPU. Seis clipes ao fim, sem alarmes nem lacunas reportadas. O teste original conservava referências durante o laço. Ao liberar os objetos temporários ao fim de cada ciclo, a contagem de itens ainda vivos dentro de cada passagem foi 1, 1, 1. O mesmo aconteceu sem monitor de programa.

Em três reproduções de três segundos a 50% com Metal em 1080p60, a RAM média ficou próxima de 136 MiB por ciclo. Picos gráficos de 405,5, 524,3 e 334,2 MiB. Após a parada, Metal caiu para 1,48 MiB e RAM para 85,5 MiB. A retenção anterior depende do ensaio. Este teste curto não exclui vazamento em uso prolongado.

## Saída local

Fonte de mídia do libobs instalado, OpenGL BGRA. Vídeos numerados de 12 segundos, parada solicitada após oito segundos. Os totais abrangem do primeiro ao último código visível, com repetições na partida. As medições não incluem a tela física nem transmissão. Em recepcao.tsv, obsfix indica protótipo, obsnew indica saída direta e obsdual inclui cópia do envio UDP para comparação. orig indica Original, long intervalo longo de quadros-chave, hd indica 1080p60. Demais passagens usam Fusão, intervalo de dez quadros e 720p30 conforme o sufixo.

Nas seis passagens de Fusão da candidata, inclusive as duas com intervalo longo, o receptor começou em 1 e não houve lacunas, recuos nem preto interno. A otimização dispensa a segunda camada em cortes a 1× com taxa idêntica à saída direta, sem curvas, transições ou interpolação Metal. Mudança manual de ritmo durante a reprodução não foi validada.

No modo Original 1080p60 o quadro 2 apareceu nas três passagens. Na primeira, faltou o 301 no receptor, que registrou um atraso. A origem dessa ausência não foi localizada. Nas duas seguintes, uma cópia do fluxo local foi decodificada em paralelo à análise dos registros do OBS. Na primeira o envio continha todos os códigos de 1 a 476, mas faltaram 10 a 26 no OBS, com intervalo de 396 ms entre duas amostras e atraso registrado pelo motor. Na repetição, 475 códigos consecutivos em ambos. Não há garantia de recepção contínua em produção.

A compilação e a assinatura local da candidata passaram. O ensaio de histórico da Timeline registrou um aviso de permissão do macOS na cópia temporária e terminou com sucesso, inclusive na importação. Atraso, troca, cancelamento, tempo limite e encerramento passaram em três modos de preparação. O teste de composição mista leu 72 quadros. A captura de dados usa arquivos sintéticos e não altera as sessões do operador.

## Conferência adicional após revisão

Fusão a 50%, duas pistas e intervalo longo entre quadros-chave. Uma execução por resolução. O primeiro código foi 1 tanto no UDP quanto no libobs. As sequências binarizadas entre o primeiro e o último código coincidiram nas 240 amostras em 720p30 e 480 em 1080p60. Os 5 e 7 zeros internos do leitor correspondem a misturas com pico 127 na escala de cinza do envio, abaixo do limiar de 128. Os códigos intermediários misturados não permitem medir a ordem pelo valor inteiro. O teste verifica a partida nesses cenários, sem garantir o tempo de conclusão do posicionamento assíncrono em todas as fontes. PGM e Multiview foram conferidos na construção dos comandos de captura, sem dispositivos físicos.
