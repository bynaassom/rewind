# QA83 | Preservação de ângulos válidos

Base do produto 4c50f11cac780ce02f42374fb6469465c790008f. Testes de regressão de ed6af5095b0958a5cab4610cd104e581de32c869.
Colab CPU High RAM, Ubuntu 24.04, Python 3.13.18, FFmpeg 6.1.1. Uso do caminho Python sem runtime instalado.

## Resultado

A mesma matriz passou em 4 de 14 casos na base e 14 de 14 após o ajuste. Na base, oito cenários perderam todos os cortes com pelo menos uma fonte válida. Dois preservaram os cortes sem avisar da câmera ausente. Consulte baseline.txt e candidate.txt.

Cada fonte sintética tem cor distinta, vídeo H.264 de 96×64 a 30 fps e silêncio AAC de 48 kHz. Há três segmentos de um segundo e um quarto para sinalizar fechamento. Os casos introduzem segmentos corrompidos ou ausência declarada da câmera. A verificação decodifica o primeiro quadro de cada MP4 e confere sua origem, nome, ID de seleção, marcador, duração no catálogo, avisos e vínculos após reabrir. Falha total deve retornar erro sem gerar clipe nem marca. O último caso injeta um aviso prévio da captura para testar a composição dos dois avisos.

Os arquivos qa83-base.txt e qa83-check.txt registram, na ordem, test_reconnect.py, test_quick_marks.py e seis testes de saúde e reconexão em ambas as versões. As três janelas de 5, 10 e 15 segundos mantiveram 150, 300 e 450 quadros.

## Repetir a partir da raiz de desenvolvimento

Use um ambiente descartável com Python, FFmpeg, ffprobe e libx264. A primeira execução da matriz deve retornar código 1 pelos dez casos de referência. A segunda deve retornar 0.

```bash
base=$(mktemp -d)
git archive 4c50f11cac780ce02f42374fb6469465c790008f engine | tar -x -C "$base"
git archive ed6af5095b0958a5cab4610cd104e581de32c869 test_reconnect.py test_quick_marks.py engine/test_health_sync.py engine/test_health_reconnect.py | tar -x -C "$base"
regressoes() (
  cd "$base" && python3 -B test_reconnect.py && python3 -B test_quick_marks.py &&
  python3 -B -m unittest discover -v -s engine -p 'test_health*.py'
)
python3 qa83/test_partial.py "$base"
regressoes
(cd "$base" && git apply -) < qa83/candidate.patch
python3 qa83/test_partial.py "$base"
regressoes
```

O patch é exclusivo do produto. A pasta qa83 fica em desenvolvimento. A comparação não cobre o planejador Rust, a interface Swift, plataformas nativas, câmeras físicas, saída, recepção ou exibição. Não mede desempenho, sincronismo AAC nem perdas Full HD.
