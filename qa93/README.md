# QA93 | Identidade do clipe na troca de replay

O mesmo número de quadro pode aparecer em clipes diferentes. A QA92 repetia um arquivo e media o intervalo até o segundo marcador. Para medir a troca de arquivo com segurança, esta bancada verifica também a origem de cada quadro recebido.

## Resultado no Colab

O FFmpeg gerou dois MP4 H.264 de três segundos, 1920 × 1080 a 60 fps, sem áudio, com a mesma configuração de codificação. X usa o padrão original. Y espelha a imagem horizontalmente antes de desenhar a faixa de teste. Os oito bits inferiores são o número do quadro, de 1 a 180. O bit de valor 256 identifica Y. Zero continua reservado ao preto.

O teste recodificou os pares em MPEG-TS com FFmpeg 6.1.1 e conferiu 16 amostras de uma faixa de cada quadro decodificado.

| Ordem | Marcadores recebidos no arquivo | Sequência esperada |
|---|---:|---|
| X depois Y | 360/360 | 1 a 180, 257 a 436 |
| Y depois X | 360/360 | 257 a 436, 1 a 180 |

O verificador rejeitou **84 entradas inválidas**. Aos 56 controles individuais e 12 controles de pares da QA92 somam-se 16 de identidade. Em cada ordem, eles invertem nomes, invertem todas as origens ou trocam isoladamente o clipe de um quadro no início, meio ou fim de cada trecho.

O teste do verificador usa em memória os tempos e repetições históricos da QA92 com os identificadores acima. O arquivo colab.txt registra somente o resultado funcional. Não há medição nova de latência, transmissão ao vivo ou exibição nesta etapa. O produto permanece inalterado.

## Reprodução em Linux

Use Python sem otimização, FFmpeg com libx264 e o histórico completo das duas branches na raiz do repositório de desenvolvimento. Os arquivos temporários de mídia são descartados ao terminar.

```sh
set -o pipefail
python3 -B qa93/check_media.py | diff -u qa93/colab.txt -
```

## Medição pendente no Mac

A sintaxe do Swift gerado passou na análise local. O Mac estava sob carga elevada e com alerta de bateria. Ainda falta compilar e executar a bancada em condições comparáveis à QA92, incluindo os controles de falha do emissor.

O ensaio usa o produto fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2 e a instrumentação da QA92. Requer Apple Silicon, porta UDP local 19736 livre e o runtime do aplicativo validado. Dois processos tocam respectivamente X/Y e Y/X com quatro gravações sintéticas contínuas. O arquivo solicitado é registrado pelo Swift. O verificador separa os comandos pelo relógio do sistema, exige a origem correta em todos os marcadores e só depois remove o bit de origem para medir continuidade, congelamento, preto e tempos.

```sh
set -e
D=$(mktemp -d)
RT="$HOME/Applications/REWIND 0.7.0 RC1.app/Contents/Resources/runtime"
python3 -B qa93/run.py "$RT" > "$D/native.json"
python3 -B qa93/verify.py "$D/native.json"
git show fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2:Output.swift > "$D/Output.swift"
git show 70513a14ad37366c78b2c255b2360dbd83cd5110:test_output_failure.py > "$D/test_output_failure.py"
(cd "$D" && python3 -B test_output_failure.py)
```

Compare o primeiro e o segundo comando dentro de cada processo e o mesmo clipe em posições diferentes entre processos. Relate separadamente preparação, escrita, chegada ao sistema e leitura, além dos contadores do emissor. A inversão reduz o efeito da escolha do arquivo. Os dois arquivos são lidos antes dos ensaios e o cache do sistema continua compartilhado. Um resultado consistente poderia indicar custo de inicialização mesmo trocando de arquivo, sem identificar sozinho a causa. Esta bancada não mede a exibição no OBS nem equipamentos físicos.
