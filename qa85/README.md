# QA85 | Falhas da análise AAC sem esgotar o prazo

Produto de referência 27aba0d17c7b04f2c2f9321164fe7016e6d0904c. Testes auxiliares de 0e20fb7991fd7c962e111b9af7e07a9934b4bb89. Colab Linux High RAM, Python 3.13.18 e FFmpeg 6.1.1. Apenas a alteração de engine/console.py em candidate.patch se destina à main.

A análise opcional pode falhar antes do prazo de 3 s. Nessa situação o caminho alternativo preservava timestamps, mas tolerava sobreposições de 24 ms até o limiar padrão de 100 ms. A candidata reaproveita o limiar de 22 ms do QA84 para as exceções já tratadas da detecção e reconstrução opcionais quando há áudio de rede com -copyts. Uma resposta negativa normal dentro do prazo continua sem esse ajuste.

## Comparação

* As mesmas três configurações sintéticas foram usadas na base e na candidata. C de 15 s, C de 10 s com margem anterior e B de 15 s sem áudio entre 5 e 8 s. Flashes a 30 fps, 96×64, tons de 880 Hz, AAC a 48 kHz. Cortes em série. Medição no MP4 decodificado com resolução de 1 ms e limites experimentais de 1 ms no caminho normal e 3 ms na recuperação.
* Quatro falhas injetadas por configuração (erro do processo de análise, erro da reconstrução, JSON inválido e erro de E/S). Os 12 picos passaram de 98 ms a 2 ms. Os três controles normais ficaram em 0 ms. O teste também compara a assinatura do PCM contínuo de 5 s com e sem falha para cada configuração de margem e confirma que a falha da análise obrigatória se propaga.
* Regressões nas duas versões incluem QA84 (prazo e timeout), QA83 (14 cenários), reconexão, cortes rápidos e seis testes de saúde. O controle probe_error do QA84 agora também cai de 98 para 2 ms.
* A exceção pode ocorrer antes de identificar o codec. Os controles cobrem AAC sintético, sem garantia para outros codecs, irregularidades de relógio reais ou qualidade perceptiva. Não houve medição de emissão, recepção, exibição, Full HD, hardware ou plataformas nativas.

## Reprodução

Numa cópia limpa da base do produto com esta pasta qa85 e o objeto Git de testes auxiliares disponível, execute cada comando separadamente. A primeira verificação deve falhar na base com as 12 divergências. Os arquivos baseline.txt e candidate.txt registram errors. Os arquivos reg-base.txt e reg-check.txt registram regressions.

```bash
bash qa85/run.sh errors
bash qa85/run.sh regressions
git apply --check qa85/candidate.patch
git apply qa85/candidate.patch
git diff --check
bash qa85/run.sh errors
bash qa85/run.sh regressions
```
