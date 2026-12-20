# RC2 · ensaio curto de integração

Base do produto 5993250, Apple M1, ferramentas da build 39, sessões temporárias.
Os scripts de bancada apontaram para engine da main e usaram o runtime instalado.
Para repetir os testes de aplicativo, use um pacote com engine correspondente.
Os testes de rede precisam de ffmpeg, ffprobe e srt-live-transmit no PATH.

- test_network_channels.py 0 e 1, UDP A e SRT B simultâneos, 720p60 na gravação. Quatro cortes de 180 quadros. Tom de 440 Hz apenas em A, depois 880 Hz apenas em B. Outra faixa silenciosa em cada ensaio.
- test_network_audio.py srt drop 60 e outage 60. Em MPEG-TS a 2 Mb/s, 120 quadros por corte, silêncio durante interrupção, sinal no corte seguinte à retomada. Com RW_SPARSE_TS=1, drop não abriu o segmento 6 no prazo de 9 s. Manter o caso aberto. Não há troca dinâmica de faixa no mesmo corte.
- test_network_copy_lab.py udp e srt. Perfil forçado apenas no processo de teste com H.264 720p60 sem B e GOP 30. Cada corte de 120 quadros igual à referência decodificada, com áudio. Não valida mudança de formato, perdas ou novas conexões. Não habilitar seleção automática por esta evidência.
- RW_FOUR=1 test_program.py SRT NDI. Quatro simulações 1080p60, duas séries de quatro cortes com 180 quadros cada. Congelamento e preto aprovados. SRT teve dois intervalos perdidos pelo emissor. NDI teve 244 durante PLAY, 240 por fila cheia. Desvio de 246 ms ao fim. Houve sobreposição parcial com um teste de rede. Cenário reprovado e sem atribuição de causa.
- RW_FOUR_DIRECT=1 test_program.py NDI. Quatro cópias do mesmo arquivo sintético 1080p60. Padrão e RW_NDI_ASYNC=1, uma execução por modo. Respectivamente 12 e 3 intervalos perdidos durante PLAY, 5 e 1 por fila cheia, 256 e 241 quadros coletados. A descoberta tardia do receptor impede converter essas contagens em perdas de saída. Congelamento e preto aprovados. Oito cortes de 180 quadros em cada execução. Sem mudança do padrão.

Não houve câmera física, áudio de mesa, operação prolongada nem distribuição de uma nova build.

## OBS por último

Em uma cópia isolada com runtime e motor alinhados, execute python3 qa63/obs_train.py > obs.log e depois python3 qa63/measure.py. Requer o OBS instalado no Mac, portas UDP locais 19736 e 19737 livres e diretório sem arquivos de resultados anteriores. O receptor usa a interface binária do libobs desta bancada. A verificação de latência deve falhar enquanto o resultado for maior ou igual a 200 ms.

O teste anterior com item já ligado ao player apresentou quatro amostras ativas antes do PLAY, por isso foi descartado para latência. Na repetição, player vazio, quatro arquivos 1080p60 em Direto, corte de três segundos em meia velocidade, preparação do plano e cue a partir de PLAY. UDP local com encaminhamento para libobs, sem plugin experimental. A primeira amostra não preta na linha central apareceu em 594,6 e 706,5 ms. A liberação da reprodução ocorreu em 341,1 e 454,0 ms. Nenhuma amostra ativa antes de PLAY. Os relógios de parede medem intervalos aproximados. Sem identificação individual de quadros na saída.

Nas duas execuções, cada uma com oito cortes de 180 quadros, houve congelamento e retorno ao preto. O emissor perdeu 1 e 12 intervalos durante a reprodução. Os desvios de entrada no fim ficaram em até 4 ms. A RC2 não passou pelo critério de latência. Sem promoção.
