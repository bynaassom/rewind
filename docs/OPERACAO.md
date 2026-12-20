# REWIND Mac 0.6.2 RC2 · versão de bancada

**Português (Brasil)** · [English](OPERATION.md)

### Replay rápido

1. Durante a captura ou o acompanhamento ISO, use **⌥1**, **⌥2** ou **⌥3** para salvar os últimos **5, 10 ou 15 segundos** na biblioteca. Espere haver material suficiente. A captura fecha o segundo em andamento. Os botões rápidos preservam a duração configurada para P ou M. Abra **Histórico** para buscar um trecho anterior.
2. Ajuste I e O na prévia enquanto o programa toca. Com o programa parado ou congelado, **⌘ Return** reproduz a seleção sem alterar a montagem. Isso substitui o programa congelado. **Esc** corta para preto e libera o programa. Para voltar ao vivo, use a mesa de corte.
3. **¼×**, **½×** e **1×** multiplicam a velocidade já aplicada ao trecho. Um trecho em ½× com programa em ½× toca a ¼×. O multiplicador volta a 1× ao carregar outro programa e não afeta o MP4.
4. Em **Entre lances**, escolha corte ou passagem pelo preto de 0,2 ou 0,4 s. A passagem ocupa os extremos dos trechos e encurta em cortes breves. Vale para a próxima fila e a exportação do programa sem áudio. A seleção dura até fechar o aplicativo.

**Sem referência** indica que o progresso relativo das fontes está indisponível. Após uma interrupção, confira a sincronia com um evento visual comum. O indicador em milissegundos não comprova alinhamento óptico.

A interface SwiftUI usa AVFoundation e Python, FFmpeg e ffprobe incluídos no pacote. Compilado para o Mac Apple Silicon de desenvolvimento com assinatura local. Não requer navegador. Mantém o catálogo anterior em ~/Library/Application Support/REWIND/sessao. Use apenas uma instância.


### Programa e câmera lenta em Full HD

No Mac, antes de gravar, abra **Entradas** e ative **Full HD**. Confira o formato físico de cada câmera e a taxa de gravação. Ativar a opção seleciona 60 fps. A câmera precisa fornecer essa cadência para ter 60 imagens originais por segundo. A importação curta e a leitura de arquivos ISO mantêm o perfil 720p. Para voltar ao perfil leve, pare o programa, desligue a saída, encerre a captura e desmarque Full HD.

Configure a resolução do programa e o destino em **Saídas** e ligue pelo botão correspondente na barra principal. O envio é sem áudio, em 720p30 por padrão ou 1080p60 nominal com Full HD. O aviso junto ao botão conta intervalos que o emissor perdeu, sem confirmar o recebimento. Se aumentar, volte ao perfil leve e teste antes de transmitir.

**Limite observado no M1** · Durante a gravação com replay em Full HD houve perda de intervalos de envio. A saída pode repetir quadros para manter a duração. Com quatro fontes simuladas, o progresso de uma gravação ficou até 1,28 s atrás da referência em uma leitura. Confira a sincronia pelo mesmo movimento em todas as câmeras antes de usar o lance.

- **OBS** envia para `udp://127.0.0.1:19736` em MPEG-TS.
- **SRT** envia em modo caller. Informe o IPv4 e a porta de um receptor listener. Esta saída não usa criptografia. Use apenas em rede confiável.
- **NDI** anuncia **REWIND PGM** na rede. Exige o runtime NDI. Verifique os destinatários antes de ligar.

No Windows, extraia a pasta e abra `Console.cmd` se a política local permitir. A prévia experimental usa Windows Media Player. Para exportar, coloque um FFmpeg compatível ao lado de RWND.exe. Em um vídeo de treino, avance pelo menos cinco segundos e use **Marcar 5 s** para gerar uma cópia em câmera lenta até a posição atual. O botão **GPU · 1080p60** usa o fim do arquivo. A prévia do Windows ainda não usa interpolação em tempo real.

## Câmera lenta e testes com lutas reais

Em Entradas, escolha Quadros independentes antes de gravar para priorizar fluidez. O vídeo ocupa mais disco. Sem essa opção, cada décimo quadro é independente. Em um teste de 4 segundos a 60 fps, os arquivos ocuparam cerca de 12 e 7,6 MiB, respectivamente. O tamanho varia com a cena. Reserve espaço antes da luta. As novas importações usam quadros independentes. Clipes antigos permanecem com a codificação anterior.

Na montagem, pare o programa e selecione Original, Fusão, Metal · beta ou Metal amplo · beta. Metal mantém a busca de até 8 pixels por eixo da versão anterior e é a opção mais leve entre os dois modos Metal. Metal amplo pesquisa deslocamentos de até 16 pixels por eixo, em passos de dois pixels, e estima movimento em blocos para a reprodução do programa e sua exportação em 720p60. A prévia de edição mantém os quadros de origem. Pode haver distorção nos contornos, cruzamentos de braços, deslocamentos rápidos e trocas de plano. Use Original para avaliar um golpe ou conferir contato. Fusão continua sendo o padrão.

Teste da busca ampliada em Apple M1 com vídeos públicos obtidos por yt-dlp e FFmpeg, sem áudio. Os links abaixo identificam as fontes. Os vídeos não fazem parte dos pacotes.

| Luta | Taxa do arquivo | Intervalo aproximado | Quadros intermediários melhores | Redução do erro médio quadrático |
|---|---|---|---|---|
| [McGregor × Aldo](https://www.youtube.com/watch?v=eXwS7LeyuGc) | 30 | 00:08 a 00:18 | 141 de 149 | 28,5% |
| [Thurman × Diaz](https://www.youtube.com/watch?v=gyii54nujXc) | 59,94 | 03:02 a 03:12 | 266 de 299 | 29,4% |

Os 300 e 600 quadros decodificados nos trechos tinham hashes distintos. A taxa indica a cadência do arquivo, sem comprovação da taxa original da câmera. O ensaio de bancada omite quadros alternados e compara a luminosidade reconstruída com a imagem real omitida, usando a fusão simples como referência. O resultado mede o protótipo monocromático, não a qualidade visual em cores nem a conversão para taxas superiores à da fonte.

No reprodutor em cores, test_real.sh usou três segundos a 50% de velocidade com quadros independentes. Seis arquivos exportados e decodificados com 360 quadros cada, em 6 s. Na compilação final, o reprodutor forneceu 358 imagens em cada uma das seis execuções até 5,95 s. A medição é por consulta ao reprodutor, sem medir saída HDMI, SDI ou exibição física. O script visual.sh renderiza o console e a grade de quatro câmeras com dados de teste. O ajuste da grade mantém os avisos inferiores visíveis em 960 × 680. Não houve validação interativa nem teste de estabilidade.

A busca convencional reduzia o erro médio em 20,9% e 28,9% e superava a fusão em 413 dos 448 quadros. A busca ampliada venceu em 407. No primeiro ensaio integrado a 60 fps a busca ampliada forneceu 338 imagens até 5,95 s, ante 358 com Fusão. Prefira Metal convencional para reprodução ao vivo. Um erro médio menor não significa que todos os quadros melhoraram. As amostras serviram também para ajustar a busca. Não houve avaliação independente em outras lutas.

## Recepção NDI nativa experimental

1. Em Entradas, selecione Rede · NDI nativo em uma das câmeras.
2. Com o emissor ligado, clique em Buscar NDI. Escolha a fonte pelo nome. Se necessário, permita o acesso do aplicativo à rede local.
3. Selecione exatamente a resolução e a cadência progressiva da fonte. São aceitos 720p ou 1080p a 25, 29,97, 30, 50, 59,94 ou 60 fps. Um formato diferente interrompe a entrada.
4. Conclua, inicie a gravação e confira a imagem em Monitores. Por padrão a gravação é 720p30 ou 720p60 com áudio silencioso. A contagem de lacunas usa o relógio reconstruído pelo FFmpeg e não mede perdas de pacotes NDI.

Compile com suporte NDI conforme o [guia](../README.md). A biblioteca /usr/local/lib/libndi.dylib é externa ao pacote. Use o [runtime oficial](https://ndi.link/NDIRedistV6Apple). O teste test_ndi.py usa um emissor sintético em grupo de teste no mesmo Mac. O receptor descobriu a fonte e salvou um lance com 90 quadros em 720p30, com mudança de imagem. Fontes externas e múltiplas entradas NDI ainda não foram validadas. Use rede de produção confiável.

## SRT e UDP

Com suporte SRT compilado, selecione Rede · SRT listener. Inicie a gravação e conecte o emissor em modo caller à porta escolhida nos primeiros 12 segundos. Use MPEG-TS com H.264 e rede isolada, sem senha. Teste local com 90 quadros em 3 segundos. Para NDI, a alternativa experimental é [NDI Virtual Input](https://docs.ndi.video/all/using-ndi/ndi-tools/ndi-tools-for-mac/virtual-input) instalado separadamente. Selecione o sinal nesse programa, use Buscar dispositivos no REWIND e escolha a câmera virtual. Essa rota não foi validada no Mac de teste.


Em Entradas, escolha Rede · MPEG-TS / UDP. Configure o emissor para enviar vídeo H.264 progressivo em MPEG-TS, via UDP unicast, ao endereço IPv4 do Mac na porta do canal. Use portas distintas entre 1024 e 65535, exceto 19736. Sugestão de 15100 até 15103. Envie quadros-chave a cada segundo. Selecione 30 ou 60 fps para a gravação. Somente o primeiro vídeo é lido.

Por padrão, o áudio da rede é substituído por silêncio. Em UDP e SRT, ative **Gravar áudio da rede nos cortes, se disponível** por entrada antes de iniciar. A primeira faixa de áudio detectada na abertura é convertida para estéreo a 48 kHz. Sem faixa, o corte mantém silêncio. Se o primeiro segundo não contiver áudio decodificável, o corte inteiro poderá ficar silencioso mesmo que o som volte no meio. Confira um novo corte após a recuperação. Use uma fonte com formato estável e confira o MP4 original antes do evento. O monitor e a saída de programa permanecem sem áudio.

O receptor escuta em todas as interfaces, sem autenticação ou criptografia. Use apenas rede de produção confiável e isolada. Não abra portas na internet. Não há receptor RTSP. A validação foi local, sem equipamento de rede externo.

## Saúde das entradas
O rodapé e Monitores indicam o avanço dos tempos de vídeo em relação à fonte A, relativo ao primeiro quadro de cada fonte. O desvio inclui diferenças de inicialização e agendamento. Não comprova sincronia visual. O alerta aparece acima de 150 ms ou se houver lacunas. A contagem cumulativa estima quadros ausentes por intervalos superiores a 1,65 vez o período nominal antes de converter a cadência. Pode haver falsos positivos com cadência variável. Quadros repetidos com marcações regulares não são detectados.

Sem quadros por dois segundos gera alerta. O motor verifica a cada dois segundos e desativa entradas sem atualização há mais de três segundos ou sem primeiro quadro após doze segundos. Durante a detecção, o POI coletivo pode esperar ou falhar. Após a exclusão, o histórico avança pelas demais fontes e novos POIs parciais mantêm a letra original sem vínculo automático entre os ângulos. Se A cair, ignore a diferença em ms até reiniciar. O gravador tenta recuperar cada entrada até três vezes por tomada. A reconexão exige o mesmo índice e nome único nas câmeras locais. Se houver dois dispositivos com o mesmo nome, refaça a seleção manualmente em nova tomada. A janela que atravessa uma falha exclui o ângulo afetado. Depois da volta, aguarde um trecho novo e recalibre. O tempo relativo do monitor pode ficar deslocado após a reconexão. Reiniciar a tomada redefine a referência. O Multiview de monitor não é recuperado automaticamente.

## Recuperação rápida
O vídeo H.264 gravado pelo REWIND é copiado para o MP4 sem nova compressão, em até duas tarefas simultâneas. O áudio continua sendo processado. Ao vivo, o POI aguarda o fechamento do segundo atual. O teste bench.py usa uma janela já fechada. test_exact.py compara os quadros decodificados. test_udp.py requer uma porta temporária e transmite apenas para o próprio Mac.

## Sincronia visual experimental
Antes da luta, inicie a gravação com duas a quatro câmeras. Após 5 segundos faça uma transição rápida de escuro para claro visível por todas, por exemplo revelando um cartão branco grande no centro comum. Mantenha por dois segundos. Em Sincronia → Medir últimos 5 s, aguarde o resultado e abra o menu de novo. Os valores indicam em que quadro o evento apareceu em relação à câmera A. Um valor positivo significa que surgiu depois. Só aplique se os valores fizerem sentido.

O detector compara brilho médio, rejeita mudanças fracas, múltiplas ou separadas por mais de meio segundo. Pode confundir iluminação e mudanças de cena. Não use com cortes de programa. Um erro de medição mantém o ajuste anterior. Ao aplicar, os novos POIs da tomada e novas extrações do histórico dessa tomada usam o ajuste, sem alterar os lances já salvos. Remover desativa o ajuste. Repita ao reiniciar a captura ou se notar deriva. Não há correção contínua de relógio nem preenchimento de quadros fora do intervalo comum.

## Arquivos acompanhados
Com a captura parada, use Fontes e arquivos → Acompanhar gravações e escolha até quatro vídeos. No menu ISO, confira o tamanho de cada arquivo pelas indicações de crescimento, estabilidade ou indisponibilidade. A leitura ocorre a cada dois segundos. Crescimento não garante que o vídeo já possa ser decodificado. POI ISO lê novamente os finais dos arquivos pelo intervalo escolhido. Os finais podem ter tempos diferentes. O acompanhamento dura até desligar pelo menu ou sair do app. Desligue antes de usar captura direta.

## Montagem
Grave em Simulação e marque um POI após o tempo selecionado. Também é possível importar o vídeo completo em 720p, preservando 30 fps para fontes 30 ou 29,97 e usando 60 nas demais. Clique numa miniatura do lance e refine com as setas. I e O incluem o quadro atual. O número exibido em O é o primeiro quadro excluído. Cada toque em + Fila cria uma ocorrência independente. Para refazer um trecho, clique no título na montagem, ajuste I e O e escolha **Aplicar**. Somente a ocorrência selecionada muda. × remove o clipe da montagem. A seta move para a esquerda.

Use + Fila. Na faixa V1, arraste o título para reordenar os clipes. Em Curva, no próprio clipe, escolha Impacto ou Final. Ajuste Início, Meio e Fim de 25% a 100%. Clique em Aplicar ao clipe. A prévia usa velocidade fixa. O programa aplica as curvas em blocos de até três quadros.

## Área de trabalho no Mac

Use **Área de trabalho** para alternar entre Edição e Replay, mover a biblioteca, inverter os monitores, mudar a largura da lista e ajustar a altura da faixa, das linhas e das miniaturas. Arraste as divisórias da biblioteca, dos monitores, das miniaturas e da timeline. Dois cliques restauram a medida inicial. **Atalhos** configura dez ações, incluindo navegar até I e O, reproduzir PVW e aplicar o corte. Para renomear, selecione o clipe e clique em **Renomear**. O arquivo original mantém seu nome.

Em **Transição**, escolha Dissolver para misturar o último quadro do clipe anterior com o início do seguinte. A duração da montagem é preservada. Esse modo usa o compositor padrão do Mac, mesmo com interpolação experimental selecionada.

## Zoom e saída
Abra Zoom, ajuste a ampliação de 1 a 4× e desloque o quadro na horizontal e vertical. Confira na prévia e use + Fila. As miniaturas mostram o original. Cada ocorrência guarda seus ajustes. Pare o programa antes de trocar a opção Fusão. Ela mistura quadros vizinhos via composição do AVFoundation e pode produzir contornos duplos. Não há estimação de movimento nesse modo. A cadência real depende do Mac e da carga.

Exportar MP4 → Programa grava a montagem em 1280 × 720 / 1920 × 1080 a 60 fps sem áudio, inclusive as curvas e o enquadramento. Aguarde a abertura no Finder antes de sair. Original com áudio usa o exportador anterior para cortes sem zoom e sem curva. O original na biblioteca permanece intacto.

## Até quatro entradas
Em Entradas, selecione A e ative B no modo Câmera para liberar C. Ative C para liberar D. Role o painel para ver as últimas fontes. Abra Monitores para conferir as imagens. A simulação espelha B, C e D. Um POI gera um lance por fonte do mesmo intervalo. O histórico considera somente segundos completos nas fontes ativas. Cada câmera grava em processo próprio. Confira o contador. Para entradas físicas selecione dispositivos distintos. Na simulação o vínculo é automático. Com câmeras reais, calibre antes dos POIs ou alinhe manualmente.

## Abrir um vídeo na prévia

Em **Lances**, clique em **Importar vídeo…** (⌘I). A prévia reproduz o vídeo completo. Sem captura nem acompanhamento ISO, **POI na prévia** salva os últimos 3, 5, 10 ou 15 segundos até o quadro atual, sem interromper a reprodução. Selecione o POI em Lances para recuperar os pontos I/O e refine com I e O. Use **Enviar trecho ao programa** só quando quiser substituir a imagem da saída. Configurar o treino também cria um lance da câmera A.

## Treino com vídeos

1. Com a captura parada no Mac, escolha **Carregar treino…**. Selecione de um a quatro arquivos diferentes (MOV, MP4, M4V, MKV, MXF ou TS). Confira a ordem A–D no menu **TREINO**.
2. Escolha 30 fps e 3 s. Clique em **Iniciar treino** e abra **Monitores**. Cada vídeo começa do início e se repete sem áudio. Para treinar troca de ângulo, prefira gravações com a mesma duração e confira a sincronia por imagem. Cada vídeo reinicia quando chega ao fim.
3. Após cinco segundos, clique em **Marcar POI**. Selecione um lance, ajuste os cortes com **I** e **O** e teste a câmera lenta e a fila.
4. Clique em **Parar treino** e escolha **TREINO → Sair do treino · usar simulação**. Escolha novamente as entradas antes do evento.

O treino grava no disco e mantém os lances com o prefixo **TREINO** no catálogo da sessão. Os originais permanecem intactos. Saída limpa e OBS continuam disponíveis, então confira as saídas antes de reproduzir.

## Importar de disco ou rede
Pare a captura do REWIND. Selecione 3, 5, 10 ou 15 segundos no controle do POI. Em Fontes e arquivos → ISO / rede selecione até quatro arquivos diferentes em disco local ou em um compartilhamento montado no Finder. Extensões aceitas para tentativa de leitura pelo FFmpeg incluem MOV, MP4, MXF, MKV, M4V e TS. Cada trecho termina no último instante identificado na consulta de duração do respectivo arquivo. A cópia local é 720p60. As fontes originais ficam intactas. Para repetir, selecione os arquivos novamente.

É possível tentar ler uma gravação em curso se o arquivo já expuser duração e permitir busca. O teste local usou MP4 fragmentado. Se o índice não estiver disponível, aguarde o fechamento do arquivo. Um erro impede a inclusão de todo o lote. Não há importação automática, leitura de timecode, controle de HyperDeck ou conexão ISO direta à ATEM. Não presuma que os finais de arquivo coincidem. Sincronize por imagem.

## Câmeras
Pare a prévia no instante de referência, clique em Marcar referência, escolha outro lance da mesma luta e round e localize o mesmo instante. Sincronizar aqui registra o vínculo permanente. Escolha Base ou outra câmera na faixa Fonte. A troca usa o instante equivalente e restringe o corte à área comum. Até oito ângulos gravados por grupo, com até quatro entradas simultâneas experimentais. Não há edição dos vínculos.

## Teclas do Shuttle
O modo é opcional. Use a janela REWIND em foco, com o driver enviando as teclas. Sem o perfil, P marca um POI. Com o perfil, use M para marcar, I e O para cortar, K para tocar ou pausar a prévia e A para adicionar. U e P navegam entre lances. H e L saltam ao início e ao último quadro do corte. D e N reproduzem a prévia em meia velocidade e normal. B ou 0 pausam. As setas movem um quadro. As teclas 1 a 7 deslocam 1, 2, 3, 5, 10, 15 e 30 quadros por pulso. Shift inverte o sentido. Espaço controla o programa. O app não configura o driver nem acessa o USB diretamente.

## Operação
Pare a captura e clique em Encerrar para liberar os segmentos após 60 minutos com o app aberto. POIs salvos permanecem. A exportação com áudio ocupa o motor até terminar. Há duas lutas com três rounds e captura experimental de vídeo sem áudio externo. HDMI, dispositivo Shuttle e recepção do programa no OBS precisam de validação física. Não homologado para eventos.

## Entradas e ATEM · 0.3.8

Encerre a versão anterior antes de abrir a nova. As duas compartilham o catálogo e só uma pode usá-lo por vez.

1. Em Entradas → Buscar dispositivos, selecione cada fonte pelo nome. Buscar novamente redefine A para simulação e desliga B. Em caso de nomes repetidos, confira a imagem de cada entrada antes de usar.
2. Para HDMI de câmera use uma capturadora compatível com AVFoundation. Para o programa (PGM) use a saída webcam USB de uma ATEM compatível ou uma saída HDMI de programa ligada à capturadora. Marque a identificação PGM em A.
3. Para ver o mosaico, configure uma saída da ATEM para Multiview e ligue-a a outra entrada de captura no Mac. Em B escolha o dispositivo e Multiview · só monitor. O mosaico não gera um POI e não fornece os arquivos individuais das câmeras. Para gravar dois ângulos limpos escolha Câmera e alimente cada entrada com um sinal independente.
4. Ajuste o formato que cada dispositivo oferece ao Mac. O aplicativo solicita 720p ou 1080p progressivo e 25, 29,97, 30, 50, 59,94 ou 60 fps. Nem todos os dispositivos aceitam todas as opções. O gravador converte para 720p30 ou 720p60, com possibilidade de duplicar ou descartar quadros. Entradas físicas usam áudio silencioso.
5. Inicie a gravação e abra Monitores. As prévias são amostras de 480 × 270 a 5 imagens/s. Sem atualização indica ausência de uma imagem nova por dois segundos, não detecta imagem congelada na origem. Se B falhar no modo Multiview, A usa outro processo. Cada câmera tem gravador independente.
6. A seleção de entrada não controla a mesa. Confira as opções do modelo em https://www.blackmagicdesign.com/products/atemmini e no manual https://documents.blackmagicdesign.com/UserManuals/ATEM_Mini_Manual.pdf . Se o replay volta à mesa, evite marcar um POI do próprio replay que já está no PGM.

## Saída local para OBS · experimental
Em OBS · ligar, o app envia somente o programa sem áudio, via MPEG-TS/H.264, 720p30 ou 1080p60 nominal. No OBS use Fonte de mídia, desmarque Arquivo local, informe udp://127.0.0.1:19736 e formato mpegts. Verifique a prévia e a latência antes de usar. Não há comando de cenas nem confirmação de recepção. Apenas um receptor por porta. Processos locais podem ler o sinal. Desligue após o uso. Não use OBS Virtual Camera como entrada de uma cena que reproduz a própria saída.

## Validação
python3 test_inputs.py verifica simulação PGM e monitor isolado. bash test.sh transmite a amostra localmente na mesma porta durante o ensaio, portanto use só em bancada com o OBS desconectado. Motion.swift é o compositor integrado. Para compilar com suporte opcional a SRT, defina `SRT_BIN` conforme o [guia de compilação](../README.md).

Testes adicionais após compilar com bash build.sh: python3 test_four.py, python3 test_tails.py e python3 test_growing.py. Use somente em bancada.

Testes de sincronia e reprodução concorrente: python3 test_sync.py e python3 test_play.py.


### Proteção da saída no Mac

Ligue a saída antes do primeiro lance. Aguarde o aquecimento e confira o receptor. O botão de iniciar a fila aguarda as primeiras escritas locais. Se elas não terminarem em quatro segundos, o aplicativo desliga a saída. A gravação continua independente.

OBS e SRT usam VideoToolbox (VT) diretamente quando a sessão de hardware está disponível. O FFmpeg empacota o H.264 em MPEG-TS. Se a criação da sessão falhar, o aplicativo usa o caminho anterior. Para comparação, inicie com `RW_RAW_OUTPUT=1`. NDI continua com o emissor próprio. A fila admite até quatro quadros aguardando em 60 fps ou dois em 30 fps, cerca de 67 ms nominais além da escrita ativa. A latência total depende também da rede e do receptor.

A partir de duas perdas em uma janela de um segundo após a partida, uma nova fila usa no máximo Fusão. Com cinco, usa Original. A proteção dura cinco segundos após a última detecção. A fila em andamento, a resolução, a gravação e a qualidade escolhida para exportação permanecem como estavam. Para exigir VT nos testes locais, use `RW_REQUIRE_NATIVE=1 python3 test_program.py`. As contagens incluem aquecimento, pausa e preto. Quadros recebidos podem repetir conteúdo.
