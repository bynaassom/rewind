# REWIND 0.5.0 RC1 | 18/12/2026

Candidata de bancada para Mac e Windows x64. A versão estável e o uso profissional em 1080p60 continuam pendentes. Os marcos 0.4.11 a 0.4.15 foram integrados em uma única distribuição. O Mac usa o runtime do pacote 0.4.10, com o console Swift e a captura Python atualizados. A assinatura é local. No Windows, os binários Rust foram recompilados no Mac. O motor mantém a numeração própria 0.4.6. O pacote Windows requer FFmpeg externo para captura/exportação e não oferece paridade com o Mac.

## Mudanças

- 0.4.11. Um relógio com busca do próximo quadro um intervalo antes do envio, com reserva do quadro mais recente. Mantém a fila de escrita adaptativa. O relógio chama a interface para vincular itens e publicar métricas. O teste de identificação usa barras binárias sintéticas e marca a chegada do primeiro pacote UDP de cada quadro.
- 0.4.12. O Metal rápido reutiliza 49 amostras de luminância entre 81 candidatos. Não foi medida uma aceleração isolada.
- 0.4.13. A interface informa o maior tempo da coleta à escrita. A saída para com aviso após quatro segundos sem concluir escritas. O orçamento de três tentativas por câmera é renovado depois de 30 segundos desde a confirmação de novos segmentos, se a fonte continua ativa. Teste simulado de reconexão, sem retirar cabos.
- 0.4.14. Foram aprovadas 72 combinações com deslocamentos de 4 e 8 pixels, rotações de 90°, 180° e 270°, espelho, translação e identidade em dois processadores Metal. Verificação do centro de uma imagem 128 × 128. Outro teste aprovou 96 quadros de composição em 720p e 1080p. Falta avaliação visual em lutas reais.
- 0.4.15. Limite de duas threads por conjunto de filtros com três ou quatro entradas. A prévia sintética espelha após a redução de frequência e tamanho. Ensaio prolongado com quatro fontes, retenção temporária e registro acumulado.
- 0.5.0 RC1. Console Windows com diagnóstico de dez ciclos da GPU. A arquitetura x64 e a integridade do ZIP foram verificadas. Faltam execução Windows e testes nas placas físicas.

## Resultados locais no Mac

O teste de quatro segundos em velocidade normal via UDP recebeu 237 de 240 identificadores na primeira rodada e 240 de 240 na segunda. Na segunda rodada não houve repetição interna. A estimativa entre o relógio da mídia e o primeiro pacote teve mediana de 47,6 ms e percentil 95 de 53,9 ms. Exclui decodificação e monitor. As retenções inicial e final ficam fora da contagem de repetições. Nenhuma identificação foi inserida em vídeos do usuário.

Nos ensaios de replay a 50% por cerca de seis segundos, o número abaixo representa intervalos perdidos pelo emissor, excluindo partida. Há concorrência variável com outras tarefas do Mac. A série curta não demonstra ganho sustentado.

| Cenário | OBS local | SRT | NDI |
|---|---:|---:|---:|
| Base 0.4.10, uma fonte 1080p60 | 5 | 5 | 34 |
| Novo relógio, uma fonte 1080p60 | 6 | 7 | 22 |
| Nova saída 720p30 com carga de compilação | 11 | 5 | 8 |

Congelamento e retorno ao preto passaram nas três saídas. Foram verificados encerramento inesperado, bloqueio na partida e parada repetida. O bloqueio após o aquecimento ainda precisa de um ensaio específico.

Com quatro fontes, o primeiro ensaio OBS coincidiu com compilação e perdeu 35 intervalos. Após ajuste dos filtros e término da compilação, a repetição perdeu 7 (1 atraso, 6 por fila cheia). O pico da coleta à escrita foi 152 ms. Oito clipes tinham 180 quadros cada. O monitor registrou zero lacunas e diferença de progresso de até 17 ms na consulta final. São duas condições distintas e não se pode atribuir a mudança a um único fator.

Com quatro fontes e saída NDI sem receptor, em 75,8 segundos foram medidos dois replays com 293 e 114 intervalos perdidos. Dos 407 intervalos, 373 foram por fila cheia. A diferença máxima de progresso foi 1.767 ms. O monitor não detectou lacunas, o que não garante sincronismo. Não usar esse perfil em evento.

## Ensaio de oito horas

Em uma pasta com o código e o aplicativo correspondente, execute `python3 test_soak.py --seconds 28800 --interval 120 --route OBS`. Usa porta UDP local isolada, fontes sintéticas, 30 segmentos fechados recentes por fonte e contagem de 180 quadros por clipe amostrado. Para se o espaço livre cair abaixo de 8 GiB ou o diretório temporário ultrapassar 2 GiB. O limite de retenção não limita o volume acumulado de escrita. Registros rotativos mais resumo cumulativo. Os resultados deste ensaio serão publicados separadamente. Recepção UDP não comprova exibição no OBS, e diferença de progresso das fontes não mede alinhamento óptico.
