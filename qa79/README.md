# QA79 | Detector experimental, sem aprovação para o produto

Base acd57ac com candidate.patch em /tmp/rewind-qa79/engine. Usar entradas das QA74 e QA77, executar check.py e extra.py no ambiente temporário e verify.py junto de results.json. Tempos dos scripts incluem etapas diferentes e não servem para comparação.

Sem segmento anterior, o desvio máximo medido pelos flashes foi 10 ms no controle contínuo e 0 ms nos três testes reiniciados. Resolução 1 ms. O detector ainda infere o formato por duração e sobreposição, sem confirmar codec e taxa.

Rodar python3 poi.py nesta pasta com o componente Rust instalado. Marcação de 10 s encerrada aos 15 s com segmento anterior disponível. Os quatro cortes têm 300 quadros e 480000 amostras por canal. A, C e D chegam a 98 ms de atraso. O detector fica desativado quando previous é fornecido. B recupera o tom aos 3 s. Ensaio sintético local a 30 fps, sem rede real.
