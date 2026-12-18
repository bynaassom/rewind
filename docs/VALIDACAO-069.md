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

## Reavaliação da RC1 em 18/12/2026

Mac, uma carga de cada vez, sem mudança no aplicativo. Em três rodadas de
`python3 test_frame_ids.py` (UDP local, 1080p60, 4 s), chegaram 239, 240 e 240
IDs distintos em ordem, sem repetições internas. Faltou o ID 119 na primeira
rodada, com um intervalo atrasado no emissor. Fila cheia e perdas na partida
zeradas nas três. P95 estimado até o primeiro pacote de 46,9 / 51,4 / 49,2 ms.
Uma perda em 720 (0,139%) excede 0,1%. Amostra curta, sem inferência sobre
a taxa de falha em evento.

O teste agora rejeita preto entre IDs e regressão após a primeira ocorrência
do último ID. Com a verificação reforçada, uma rodada normal recebeu 240/240
(p95 60,1 ms). Para reproduzir a falha, execute
`RW_DELAY_TEST=1 python3 test_frame_ids.py`. Só a cópia temporária do emissor
recebe três pausas de 39 ms. O teste deve continuar exigindo 240 IDs em ordem.
Falhou com 234 IDs, três repetições, nenhum preto interno e p95 de 67 ms.
Faltaram 41–42, 101–102 e 161–162. O emissor contou três atrasos, zero fila
cheia e zero perda inicial. Uma execução preliminar reproduziu os mesmos IDs.

Experimentos descartados sem alteração no motor:
- Recuperar até dois intervalos no mesmo ciclo perdeu 13 IDs sob atraso.
- Antecipar também a consulta em dois quadros perdeu os IDs 2 e 3.
- Separar coleta e envio com antecipação de 1,5 intervalo recebeu 240, 237
  e 236 IDs em condições normais, com 0, 3 e 4 repetições internas e p95 de
  50,2 / 66,0 / 54,8 ms. Nenhuma perda de intervalo indicada no emissor.
  Com pausas, recebeu 240 e 232 IDs. Sem ganho consistente.

Com o runtime da RC1 e uma captura sintética, `python3 test_program.py OBS`
e `RW_NDI_ASYNC=1 python3 test_program.py NDI` validaram separadamente
recorte de 180 quadros, replay a 50%, congelamento, remoção do item, preto
e encerramento. No emissor, quatro intervalos atrasados em OBS e cinco em
NDI durante a reprodução, sem fila cheia ou perda inicial. Pico da coleta
até escrita de 102 e 96 ms, respectivamente. O receptor NDI local coletou
285 quadros completos após descoberta. Sem IDs e sem início simultâneo,
esse total não mede perdas. OBS designa a rota UDP local sem abrir o OBS.
Sem medição da tela, quatro fontes, rede externa ou Windows nesta rodada.

Os oito cenários de falha e encerramento de `python3 test_output_failure.py` passaram.

## Revisão do teste e isolamento das pausas

**Continuidade reprovada.** A revisão independente de e495b46 foi estática.
Confirmou a exigência dos IDs 1 a 240 em ordem, a rejeição de preto interno
e de regressão no fim, e a injeção apenas na cópia temporária. Preto externo
e retenções contíguas nas pontas são permitidos. A revisão não reproduziu
as medições. Na RC1, a pausa bloqueia coleta e envio no mesmo temporizador.

Experimento exploratório separado, fora do aplicativo e descartado. Uma
rodada por condição no Mac, UDP local 1080p60, 4 s, 240 IDs, aquecimento
pausado de 1 s. Coleta e envio em filas distintas, consulta no instante
programado da coleta, fila de cinco amostras em ordem de chegada, descarte
de timestamps iguais e sem recuperação em rajada. Três pausas de 39 ms
nas condições induzidas. Lacuna significa salto superior a 25 ms no tempo
de apresentação da amostra. P95 é estimado até o primeiro pacote local.

| Condição | IDs únicos | IDs ausentes | Repetições internas | Atrasos de envio | Lacunas na coleta | Descartes da fila de amostras | P95 (ms) |
|---|---:|---|---:|---:|---:|---:|---:|
| Normal | 239 | 238 | 0 | 1 | 1 | 0 | 68,0 |
| Pausar envio | 239 | 158 | 0 | 3 | 0 | 1 | 90,5 |
| Pausar coleta | 232 | 39–41, 99–100, 159–161 | 8 | 0 | 3 | 0 | 83,7 |

Nenhum preto interno, perda inicial ou bloqueio por fila de escrita cheia.
As três sequências falharam. O contador de atrasos de envio não detectou
as perdas ao pausar a coleta. A fila de amostras também descartou um quadro
ao pausar o envio. O ensaio não testa uma barreira de primeiro quadro nem
trocas de item. Não estima frequência de falhas em operação e não justifica
integrar o protótipo. Manter medições separadas na próxima comparação.

## Correção candidata após d6057ab — UDP nativo 1080p60 no Mac

**Aprovada na amostra curta de IDs. Ainda sem homologação ao vivo.**
No caminho OBS nativo a 60 fps, o emissor consulta até quatro prazos futuros
em ordem, conserva uma reserva limitada e recupera no máximo um envio extra
por ciclo quando a fila de escrita está vazia. A recuperação tem prazo limitado.
Amostras previstas são reavaliadas pelo relógio do item. NDI, SRT, 720p e
o caminho sem codificador nativo continuam com a coleta anterior.

A primeira variante, que tentava enviar até três quadros de uma vez, recebeu
233, 238 e 240 IDs sob pausas. Foi descartada. A tabela abaixo é da variante
gradual final. Uma execução por vez, código Swift compilado pelo teste, runtime
Mac da RC1, UDP local, fonte sintética de quatro segundos e partida pausada
de um segundo. Normal usa `python3 test_frame_ids.py`. Com pausas usa
`RW_DELAY_TEST=1 python3 test_frame_ids.py` (três pausas de 39 ms por rodada).

| Rodada | Condição | IDs em ordem | Atrasos do emissor | p95 até primeiro pacote (ms) |
|---|---|---:|---:|---:|
| 1 | Normal | 240 | 1 | 43,1 |
| 2 | Com pausas | 240 | 3 | 63,9 |
| 3 | Normal | 240 | 0 | 54,6 |
| 4 | Normal | 240 | 0 | 49,5 |
| 5 | Com pausas | 240 | 3 | 84,5 |
| 6 | Normal | 240 | 1 | 51,9 |
| 7 | Normal | 240 | 1 | 53,8 |
| 8 | Com pausas | 240 | 3 | 66,2 |

Nenhuma repetição interna, preto interno, expiração, substituição, fila cheia
ou perda de partida registrada. Atrasos continuam visíveis e não equivalem
a perdas no receptor. Na série histórica normal faltaram 14/1.200, na série
normal final 0/1.200. Com pausas faltavam 6/240 na referência e agora 0/720.
São séries em momentos distintos, sem controle da carga externa. Não há
garantia estatística de perda sustentada abaixo de 0,1% ou de cadência na tela.

A variante gradual passou no teste de programa OBS (recorte de 180 quadros,
congelamento e preto, dois atrasos, pico de coleta até escrita de 144 ms,
incluindo a antecipação) e nos oito cenários de falha antes do ajuste dos
contadores. Um ensaio temporário adicional com a versão instrumentada
confirmou pausa no ID 59, busca exata de 2 s no ID 121, retomada e 29 quadros
pretos ao remover o item. Não houve instalação ou distribuição. Pendentes
a revisão independente, carga multicâmera, receptor externo e uso real.

## Saturação controlada da escrita após f665454

Recompilação isolada de Output.swift e test_frame_ids.py extraídos de
f665454, com o runtime da RC1. Duas novas execuções locais receberam
240/240 IDs cada, normal e com três pausas de 39 ms no temporizador
(p95 de 51,4 e 67,8 ms). A revisão independente foi estática. As novas
medições são da bancada no mesmo Mac, sem outro computador ou monitor.

O teste agora aceita `RW_QUEUE_STALL_MS=115 python3 test_frame_ids.py`
ou 250 no lugar de 115. Após 1,5 s de mídia, uma tarefa bloqueia apenas
a fila serial de escrita. A recepção UDP continua. O teste exige fila
cheia, pico de quatro pendências além da escrita em curso, zero pendências
extras no fim e últimos 60 IDs em ordem. A exigência integral de 1 a 240
sem preto interno continua ativa. Cada cenário usa quatro segundos de mídia.

| Código | Bloqueio | Fila cheia | Expirados | IDs | p95 (ms) | Maior intervalo entre pacotes (ms) |
|---|---:|---:|---:|---:|---:|---:|
| f665454 | 115 ms | 3 | 0 | 240 | 55,4 | sem medição |
| f665454 | 250 ms | 11 | 7 | 233 | 83,5 | 265,6 |
| Correção | 115 ms | 2 | 0 | 240 | 68,4 | 125,3 |
| Correção | 250 ms | 10 | 0 | 240 | 181,3 | 256,6 |

Na referência de 250 ms faltaram os IDs 96 a 102 em duas execuções.
A correção amplia temporariamente de quatro para doze os prazos vencidos
retidos após fila cheia. O limite volta ao normal ao recuperar o atraso
ou após meio segundo. O teto de escrita permanece em cinco. Na rodada
corrigida de 250 ms houve uma ocorrência na partida, fora da reprodução.
A estimativa até o primeiro pacote atingiu 287,9 ms. Preservar todos os
IDs tem custo de latência e não elimina a interrupção do fluxo durante
o bloqueio. O maior intervalo inclui todo o tráfego observado no teste.

Os oito cenários de falha passaram. Com captura simultânea, o teste OBS
confirmou recorte de 180 quadros, congelamento e preto, mas registrou dez
atrasos, quatro ocorrências de fila cheia, uma substituição e pico de
280 ms da coleta à escrita. Esse cenário não valida a sequência por ID.
Sem homologação para uso ao vivo, bloqueios repetidos, troca de item sob
saturação, NDI, SRT ou Windows.

Na verificação final da correção, as rodadas normal e com pausas de 39 ms
também receberam 240/240 cada, p95 de 54,1 e 67,5 ms, sem expiração,
repetição interna ou preto interno. São quatro condições distintas com uma
rodada final por condição, sem estimativa de estabilidade prolongada.

## Reserva opcional após a codificação no Mac

No OBS nativo a 60 fps, `RW_PLAYOUT_FRAMES` define de 0 a 16 quadros
de antecedência. Zero preserva o envio direto. O prazo é calculado pelo
relógio original de cada quadro. Uma segunda fila serial entrega os dados
H.264 já prontos ao FFmpeg. Há no máximo 20 entregas pendentes, além da
escrita e da reserva de amostras anteriores. Se não houver espaço por
500 ms, o envio sinaliza falha. Só o vídeo comprimido aguarda aqui.
A saída final precisa continuar disponível para que a reserva funcione.

Mac, UDP local 1080p60, quatro segundos de IDs. Executar separadamente
`RW_QUEUE_STALL_MS=250 RW_PLAYOUT_FRAMES=16 python3 test_frame_ids.py`
com profundidades 0, 6 e 16. O bloqueio ocorre no trabalhador que codifica
e, no modo direto, também escreve. Não simula indisponibilidade do destino.
Todas as linhas receberam os 240 IDs em ordem, sem preto ou repetição
interna, com 11 ocorrências de fila cheia, zero expirações, zero atrasos
do temporizador e zero perdas de partida.

| Quadros de reserva | Maior intervalo entre os primeiros pacotes dos IDs 2 a 239 | Atraso estimado do ID 2 | p95 até o primeiro pacote |
|---:|---:|---:|---:|
| 0 | 265,3 ms | 50,8 ms | 189,7 ms |
| 6 | 168,5 ms | 143,0 ms | 187,0 ms |
| 16 | 20,5 ms | 314,6 ms | 315,2 ms |

O ID 1 pode permanecer parado no aquecimento. O ID 2 estima a chegada
da primeira mudança de imagem, sem medir a tela nem o tempo desde o clique.

Com uma captura sintética simultânea, recorte de 180 quadros e replay a
50%, executar `RW_PROGRAM_STALL=1 RW_REQUIRE_NATIVE=1 RW_PLAYOUT_FRAMES=16 python3 test_program.py OBS`
e comparar com 0. Um bloqueio de 250 ms no segundo 2 do replay reduziu
o fluxo de pacotes. O maior intervalo entre datagramas da execução inteira
foi de 264,2 ms sem reserva e 106,9 ms com 16 quadros. O pico da coleta à
escrita subiu de 317 a 392 ms. Houve dois e quatro atrasos de temporizador,
dez e onze ocorrências de fila cheia, respectivamente, sem perda na partida.
Ambos passaram em movimento, congelamento, preto e encerramento. Sem pausa
induzida houve zero e nove atrasos, respectivamente, em rodadas distintas.
Não há evidência de menor custo de processamento. Esse teste não conta IDs.

Os oito cenários de falha passaram com a variável em 16. Só o caminho
nativo OBS 60 fps usa a reserva. Os demais cenários verificam regressões.
O modo permanece experimental e desligado por padrão. Nenhuma medição de
rede externa, recepção no OBS, sincronismo físico ou sessão prolongada.

Repetição com 16 quadros e bloqueio de 250 ms: 240/240, intervalo máximo
entre IDs de 35,0 ms, p95 de 313,9 ms e 11 ocorrências de fila cheia.
Sem bloqueio: 240/240, intervalo de 40,0 ms e p95 de 315,5 ms. Sem perda
inicial, substituição, expiração, preto ou repetição interna nas duas.

### Drenagem da entrega

Após a revisão de e2e9692, a contagem de entregas inclui pacotes em espera
e em escrita até sucesso ou falha. A fila de codificação é medida à parte.
O teste aguarda a barreira de fechamento, exige entrega vazia, zero falhas
de escrita da reserva e processo encerrado. O limite é 20 pacotes.

Com bloqueio de 250 ms, a fila de codificação indicava zero pendências extras
antes do encerramento em ambos os modos. Com reserva de 16, ainda havia 16
pacotes na entrega (pico 16). Após encerrar, zero, sem falhas. No modo direto
o contador ficou em zero. Recebidos 240/240 em ambos, intervalo máximo
entre IDs de 46,3 e 258,8 ms e p95 de 311,9 e 188,5 ms, respectivamente.
Os oito cenários de falha passaram. A drenagem não cancela conteúdo já
codificado em uma troca de lance. A latência continua sendo medida sem
limiar de aprovação. O indicador visual não foi verificado na interface.

### Corte de item com reserva de 16 quadros

Mac, H.264 nativo, UDP local, 1080p60. Em `python3 test_playout_cut.py`,
três substituições de item pausado e retirada do item. Com
`RW_LIVE_CUT=1`, reprodução ativa. Vídeos sintéticos de um segundo.
Tempo do pedido até o primeiro pacote da nova cor, identificado após
decodificação, sem medir a tela do OBS. Referência 48bcbcb com o mesmo
estímulo, sem exigir quadro-chave para medir a versão antiga.

| Cenário | Antes (ms) | Depois (ms) | Preto final antes/depois (ms) |
| --- | --- | --- | --- |
| Pausado | 351,2 / 348,2 / 346,5 | 85,6 / 83,0 / 83,4 | 326,7 / 64,6 |
| Tocando | 425,8 / 339,8 / 371,8 | 102,6 / 93,3 / 86,1 | 333,2 / 65,0 |

Antes, preto a cada troca. Depois, transições diretas com quadros-chave,
15 ou 16 pacotes antes de cada comando. Maior intervalo entre pacotes
25,7 ms em pausa e 43,4 ms tocando. Limite experimental local de 150 ms
para intervalo entre pacotes e primeira imagem em ambos os casos.

O primeiro protótipo perdeu a reserva ao tocar. Outro chegou a segurar
o segundo quadro por 16 ciclos. Agora o console vincula o item pausado
e aguarda a preparação antes de tocar (limite de 750 ms). A saída mantém
a imagem inicial durante a pré-reprodução (~267 ms), sem antecipar o
movimento pelo mesmo valor do corte. A nova cadeia H.264 começa com
quadro-chave. Pacotes antigos na fila são invalidados quando a imagem
nova fica disponível. Bytes já enviados não podem ser cancelados.

Com bloqueio de 250 ms após troca, uma rodada intermediária perdeu o ID 97
por expiração e outra perdeu o 240. A recuperação considera a profundidade
até 16 posições e preserva a previsão do último intervalo quando o relógio
para no fim. Duas rodadas após preparação, trocando do mesmo vídeo pausado
para novo item, receberam 240/240 cada, sem preto ou repetição interna.
Picos entre IDs de 76,7 e 31,7 ms, p95 estimado de 317,7 e 319,4 ms do
relógio de mídia ao pacote. A segunda teve sete eventos de partida.
Sem expiração, 13 filas cheias em cada e drenagem completa.

Não cobre busca no mesmo item, falha de abertura, corte durante bloqueio,
composições reais, NDI, SRT ou Windows. Reserva segue opcional.

Controle final com origem preta para impedir que o item anterior forneça
o ID 1 (`RW_REPLACE_TEST=live RW_PLAYOUT_FRAMES=16 RW_QUEUE_STALL_MS=250 python3 test_frame_ids.py`):
240/240, sem repetição interna ou preto, 13 filas cheias, zero atrasos
e expirações, 24,4 ms de intervalo máximo entre IDs e p95 de 308,1 ms.
Nova rodada tocando com cores distintas 89,7 / 86,9 / 79,7 ms e preto
em 63,3 ms. Oito cenários de test_output_failure.py passaram.

### Desempenho da preparação de 16 quadros

Comparação local com 5eef3bd, Mac, H.264 nativo, UDP 1080p60.
O teste injeta a medição de preparação apenas na cópia temporária.
Com `RW_LIVE_CUT=1 python3 test_playout_cut.py`, duas rodadas antes
e duas depois (três trocas e preto por rodada). Medianas agrupadas:

| Indicador | Antes | Depois |
| --- | ---: | ---: |
| Preparar e enfileirar a reserva, incluindo preto | 93,6 ms | 83,7 ms |
| Pedido até chamar play() | 179,2 ms | 127,4 ms |

A segunda rodada antiga falhou (intervalo de 184,9 ms e apenas cinco
pacotes no primeiro corte). Tempos incluídos, sem excluir a falha.
Apenas antecipar até três submissões ao codificador manteve a mediana
por rodada até play() em 172,8 e 165,5 ms. A segunda mudança libera
o player pela conclusão do corte correspondente, sem consultar a fila
a cada 5 ms. O limite de segurança permanece em 750 ms.
Repetição final em reprodução e pausa aprovada, primeiros pacotes das
novas imagens em 74,5–100,0 ms e 78,7–81,3 ms, respectivamente.

Com `RW_REPLACE_TEST=live RW_PLAYOUT_FRAMES=16 RW_QUEUE_STALL_MS=250 python3 test_frame_ids.py`,
um par de medições do comando ao pacote do quadro 2 deu 669,4 e 553,0 ms.
O bloqueio ocorre depois da entrada. Em ambos 240/240 ordenados, sem
preto ou repetições internas, 12 ocorrências de fila cheia, zero atrasos
do relógio, expirações e falhas de entrega. Maior intervalo entre IDs
34,3 para 46,6 ms e p95 mídia-pacote 313,5 para 315,2 ms. Não se conclui
melhora da cadência ou da latência sustentada. A medição termina na
recepção local, antes da apresentação em tela. Sem medição de CPU ou GPU.

### Interrupção durante a codificação

`python3 test_encoder_cut.py` compila uma cópia temporária no Mac com
VideoToolbox nativo, 1080p60 e reserva 16. O contador mede submissões
até a sinalização da conclusão, sem medir paralelismo físico da GPU.
Injeções simulam rejeição após a chamada, conclusão sem amostra e
sinalização retida por 1,2 s. Não são defeitos físicos do hardware.

Na referência 98221a9, desligar com três pendentes resultou em 17
submissões no total e o timeout em sete. Agora ambas param em três.
Um corte substituído drena as conclusões anteriores antes de abrir
a próxima cadeia com quadro-chave. A primeira tentativa de cancelar
sem essa drenagem falhou na asserção de limite durante retorno ao preto.

Rodada final, seis cenários aprovados. Pico normal três. Rejeição, erro
e timeout geraram um aviso cada em 4, 8 e 1010 ms. Stop duplo com três
conclusões retidas por 120 ms retornou em menos de 1 ms. Desligar só a
saída preserva a liberação do player local. Remover o item durante
preparação não liberou o replay, manteve o processo ativo e os últimos
12 quadros H.264 enviados ao FFmpeg foram pretos após sinal branco.
Todos terminaram sem pendências, erros de escrita ou processo ativo.

Regressão UDP local, RW_REPLACE_TEST=live, RW_PLAYOUT_FRAMES=16,
RW_QUEUE_STALL_MS=250, test_frame_ids.py: 240/240 ordenados, sem preto
ou repetição interna, 12 filas cheias, zero atrasos e expirações, pico
entre IDs de 45,7 ms, p95 mídia-pacote 318,3 ms. Sem teste de tela OBS.
