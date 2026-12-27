# QA89 | Entrada do replay com quatro gravações

Retirar a composição de vídeo do item não reduziu o tempo total de forma consistente. O primeiro movimento chegou 71,858 ms antes no primeiro par e 26,310 ms depois no segundo. A variação mais ampla ocorreu após a associação do item e antes da primeira amostra escolhida. Manter o caminho de produto. No próximo ensaio, separar o tempo até o item estar pronto do tempo até a primeira imagem disponível.

## Comparação em milissegundos desde o comando

| Ordem | Composição | Item associado | Quadro preparado | Escrita concluída | ID 1 recebido | ID 2 recebido |
|---|---|---:|---:|---:|---:|---:|
| 1 | Sim | 3,941 | 186,031 | 208,486 | 241,642 | 325,151 |
| 2 | Não | 5,407 | 130,937 | 153,312 | 186,584 | 253,293 |
| 3 | Não | 8,860 | 142,839 | 165,646 | 198,443 | 265,495 |
| 4 | Sim | 1,639 | 100,247 | 122,660 | 155,987 | 239,185 |

- **Referência.** QA88 mediu 56 a 270 ms adicionais até o ID 2 com gravação. Aqui todas as execuções têm carga. Os pares são 2 menos 1 e 3 menos 4, sem comparação direta entre bancadas. Mesma fonte sintética H.264 de 3 s, sem áudio, 1×, 1080p60, sem efeitos, rotação ou redimensionamento. Mesmo renderPlan em todos os casos. Somente na variante direct o item deixa de receber videoComposition. A composição de faixas é mantida.
- **Emissor.** Saída local para OBS via VideoToolbox, sem reserva extra, um segundo de aquecimento por processo. O relógio começa com o plano pronto. A marca bound vem após replaceCurrentItem e tick, sem esperar a decodificação. Até a amostra escolhida pelo emissor decorreram mais 98,608 a 182,090 ms. A escrita no auxiliar levou outros 22,375 a 22,807 ms. O pico da fila foi de 1 ou 2. Atrasos do temporizador, fila cheia, expirações e substituições zerados na janela do comando até 80 ms após a pausa. A QA88 lia startupSkipped somente antes do comando. Agora warmup guarda essa leitura, startup guarda a final e startupDelta a diferença. Os três ficaram zerados. O contador só cobre os primeiros 15 envios concluídos a 60 fps, antes do comando nesta bancada.
- **Recepção.** ID 1 permaneceu por cinco quadros com composição e quatro sem ela. Entre a escrita e o ID 2, foram 116,5 a 116,7 ms com composição e 99,8 a 100,0 ms sem ela. É uma diferença de cerca de um quadro nesse trecho. As quatro sequências tiveram 180/180 marcadores, sem repetição interna, com intervalo máximo de 19,610 ms em movimento. O último marcador apareceu 27 vezes antes de 30 ou 31 quadros de preto amostrado. A chegada é estimada pela leitura local do datagrama que inicia o pacote do quadro. Exibição não medida.
- **Regressões e limites.** Quatro gravadores Direto com prévias, dois MP4 e dois MKV do mesmo padrão. Conferidos 180 marcadores iniciais por gravação depois da parada. O recorte de 16 amostras por quadro não prova equivalência de cor ou geometria. Dois pares curtos não isolam efeitos de aquecimento ou carga externa. Sem OBS aberto, câmera real ou teste de evento. O teste separado de bloqueio, timeout, término inesperado e encerramento usa o emissor de produção e auxiliares simulados. Nenhuma mudança no aplicativo.

## Repetir na raiz da branch de desenvolvimento

Necessário histórico contendo 83f182d1c6e0c82f98be78cb1da4059aa2a2f69d (bancada) e fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2 (produto). Mac Apple Silicon, macOS 27.3, Swift 6.4.2, Python 3.15.2 sem otimização, FFmpeg 9.0.2 do pacote RC1. Porta UDP 19736 livre. Para conferir outra execução sem alterar a evidência, copie o verificador para junto do novo JSON.

```sh
D=$(mktemp -d)
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
python3 -B qa89/run.py "$RT" > "$D/normal.json"
cp qa89/verify.py "$D/"
python3 -B "$D/verify.py"
git show fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2:Output.swift > "$D/Output.swift"
git show 83f182d1c6e0c82f98be78cb1da4059aa2a2f69d:test_output_failure.py > "$D/test_output_failure.py"
(cd "$D" && python3 -B test_output_failure.py)
```

No Colab Linux, a partir dos registros numéricos, o verificador recalculou os tempos e rejeitou 40 alterações inválidas, inclusive uma perda de inicialização simulada. O Colab não recebeu mídia nem executou Swift.

```sh
python3 -B qa89/verify.py | diff -u qa89/colab.txt -
```
