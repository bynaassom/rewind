# QA67 · Troca sob bloqueio NDI e sincronismo pós-interrupção

Bancada local no Mac, fontes sintéticas. Base de produto 8d76d0d e ferramentas de mídia da build 39. Sem alteração do app instalado, OBS ou sessões do operador.

## NDI

Três ciclos em 1080p60 com LocalFeed da main, emissor e receptor reais no mesmo Mac. A bancada suspende apenas seu próprio processo emissor, confirma dados no canal, enfileira A2, invalida a seleção via bindItem(nil), envia B1 e B2 e mantém o bloqueio por mais 120 ms. Ao retomar, o receptor leu 46, 157 e 221, compatíveis com os níveis de entrada 48, 160 e 224. A2 (96) ficou ausente nos três ciclos. A1 já estava em trânsito. O preto entre ciclos vem do gerador de teste. Não exercita a interface, relógio do AVPlayer, troca física ou perda na rede externa.

Para repetir em diretório temporário, copie Output.swift da base, main.swift e blocked.py. Coloque o runtime no PATH. Execute em ambiente isolado.

    sed '/^extension Desk {/,$d' Output.swift | sed 's/private(set) //g;s/private //g' > Feed.swift
    swiftc -suppress-warnings Feed.swift main.swift -o check
    python3 blocked.py

## Áudio

O teste anterior aceitava qualquer tom após o retorno. A bancada mede os dois flashes do corte recuperado. Na base com SRT esparso a 60 fps, observamos 159,33 e 162 ms de atraso. A faixa de silêncio começava antes do vídeo. O candidato usa o início do vídeo por segmento e preserva os tempos na concatenação. Com SRT a 2 Mb/s e 60 fps, o desvio foi 20,67 e 23,33 ms. Em ensaio esparso de diagnóstico com o mesmo ajuste de tempos, o resultado também foi 20,67 e 23,33 ms, mas foi necessário prolongar a fonte e a janela de observação. Isso não aprova o prazo original.

A 30 fps, o primeiro teste SRT de retorno falhou por ausência do tom na primeira janela. Duas repetições isoladas passaram, uma delas com a fonte mais longa. A primeira execução coincidiu parcialmente com o teste de canais. Causa não confirmada. O prazo de nove segundos para o segmento 6 e a meta de recuperação após falha são critérios diferentes. Permanecem pendentes a recuperação esparsa no prazo, a repetibilidade a 30 fps e o custo de uma sondagem por segmento. Não promover o patch.

Em uma cópia temporária da base com engine e runtime acessíveis, copie sync.py e diagnose.py para junto de engine. Use o Python do sistema com ffmpeg, ffprobe e srt-live-transmit no PATH. Compare antes e depois de aplicar audio.patch com git apply na cópia. O diagnóstico estende a fonte de 9 para 13 segundos e o prazo para 12 segundos, apenas para medir o atraso.

    RW_SPARSE_TS=1 python3 sync.py srt drop 60
    RW_SPARSE_TS=1 python3 diagnose.py srt drop 60
    python3 sync.py srt drop 60
    python3 sync.py srt drop 30
    python3 sync.py udp drop 60
    python3 sync.py udp drop 30

audio.txt contém também os ensaios de áudio contínuo, ausência, interrupção UDP e seleção simultânea de canais UDP/SRT. drop.txt preserva a falha a 30 fps.
