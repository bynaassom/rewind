# QA68 | Recuperação SRT30 após perda AAC

Ensaio local com 40 pacotes de áudio descartados. Base 8d76d0d e mesma base com qa67/audio.patch. As capturas se sobrepuseram brevemente. Ambas recuperaram os IDs 119 a 178 em ordem. Atrasos som menos flash de 174,06 e 102,67 ms na base e 4,00 e 6,67 ms no candidato. O OK dos logs indica contagem, sem exigir o limite de 50 ms na recuperação. A ausência do tom da QA67 não se repetiu nesta amostra. PCM decodificado isoladamente não preserva os tempos originais.

Medição sequencial de capture sobre o mesmo par da base. Dois segmentos levaram 0,252 e 0,237 s. Repetir o par 15 vezes levou 0,555 e 1,609 s. A repetição serve apenas para custo. Há deriva observada e falta validar uma sequência contínua longa e impulsos nas bordas. Ajuste retido fora da main.

Para repetir em pasta temporária nova, execute na raiz da branch de testes com ffmpeg, ffprobe e srt-live-transmit no PATH. O roteiro usa capturas sequenciais para reduzir interferência.

```sh
set -eu
d=$(mktemp -d)
for mode in base patched; do
  mkdir "$d/$mode"
  git archive 8d76d0d engine | tar -x -C "$d/$mode"
  cp qa68/sync.py "$d/$mode/"
done
(cd "$d/patched" && patch -p1) < qa67/audio.patch
cp qa68/analyze.py qa68/bench.py "$d/"
cd "$d"
for mode in base patched; do python3 "$mode/sync.py" srt drop 30; done
python3 analyze.py
for mode in base patched; do python3 bench.py "$mode"; done
```
