# QA84 | Atraso AAC quando a análise opcional excede o prazo

Base do produto e4076a88a684b3cd5b49e1f785afe17fc18598a1. Testes anteriores de 9d138316e07f1b042b560967593abf914d6e7522. Colab Linux CPU High RAM, Python 3.13.18, FFmpeg 6.1.1. Apenas candidate.patch se destina ao produto.

## Resultados

* sync.py gera quatro fontes sintéticas de 96×64 a 30 fps com flashes e tons de 48 kHz. Executa capture em série. Cada MP4 tem 450 quadros e áudio declarado de 15 s. A decodificação pode incluir o preenchimento final de menos de um quadro AAC. A começa sem áudio e usa outro caminho, sem disparar o detector. B perde a faixa entre 5 e 8 s. C e D têm áudio em todos os segmentos.
* Sem falha, os tons ficaram alinhados aos flashes na resolução de 1 ms em ambas as versões. Com o processo de análise substituído por um processo lento e interrompido após 50 ms em B, C e D, o pico caiu de 98 para 2 ms. O mesmo ocorreu em C ao esgotar o orçamento real de 3 s com o processo substituto. A duração de capture inclui a montagem posterior. Não há garantia de entrega em 3 s.
* Uma sobreposição de 24 ms pode se acumular até o limiar padrão de 100 ms. O ajuste usa 22 ms só no caminho alternativo com timestamps preservados após timeout. Critério experimental de até 3 ms nesse caminho, pois 47 quadros AAC de 1024 amostras excedem 1 s em 128 amostras a 48 kHz. Na exploração inicial com limiar de 1 ms ainda havia 2 ms residuais. O critério de até 1 ms permanece para o caminho normal. Os registros finais comparam base e candidata com o mesmo teste.
* No controle AAC contínuo de 5 s os resumos do áudio decodificado coincidiram com e sem timeout, para cada configuração de margem. edges.py verifica 10 s com margem, incluindo relógio simulado antes da análise e antes da reconstrução e exceção de timeout na reconstrução. Pico de 98 para 2 ms nesses três casos. O erro de processo sem timeout é controle de escopo e mantém 98 ms nas duas versões.
* reg-base e reg-check registram os 14 cenários multicâmera, reconexão, cortes rápidos e seis testes de saúde nas duas versões.

## Reprodução

Use uma cópia descartável do produto na base indicada com esta pasta qa84 e os dois commits disponíveis no Git. Execute os comandos abaixo antes e depois de aplicar o patch com git apply qa84/candidate.patch. Na base, sync.py e edges.py devem falhar nas asserções finais. Execute cada teste mesmo se o anterior falhar.

```bash
python3 -B qa84/sync.py
python3 -B qa84/edges.py
set -eu
dev=9d138316e07f1b042b560967593abf914d6e7522
tmp=$(mktemp -d)
cp -R engine "$tmp/"
git archive "$dev" qa83/test_partial.py test_reconnect.py test_quick_marks.py engine/test_health_sync.py engine/test_health_reconnect.py | tar -x -C "$tmp"
(cd "$tmp"; python3 -B qa83/test_partial.py . && python3 -B test_reconnect.py && python3 -B test_quick_marks.py && python3 -B -m unittest discover -v -s engine -p 'test_health*.py')
```

Os testes não avaliam falha da análise obrigatória, qualidade perceptiva, áudio real, perda Full HD, emissão, recepção, exibição, interfaces nativas ou hardware. A comparação trata de sincronismo do arquivo gerado. Não mede ganho de velocidade.
