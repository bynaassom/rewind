# QA98 — orçamento hipotético de antecedência

Incremento de análise sobre os registros sintéticos QA94/95 e QA97, na base de produto `fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2`. Não altera nem recaptura dados. Reutiliza os validadores QA96 e a comparação same-slot QA97; o ID2 bruto é conferido como oráculo independente.

## Lacuna e leitura

QA97 mediu o custo de B até prontidão fora do caminho de reprodução; ambos os braços tiveram janela artificial de aproximadamente 1 s. Assim, custo e ganho até ID2 no leitor desde plano são medidos separadamente, mas a antecedência não foi medida. A espera tem limite de 250 ms.

`report.txt` mostra por posição e conjunto o delta plano A−B e o custo B medido. O modelo otimista hipotético é G líquido = delta plano − max(0, custo B − antecedência), para antecedências 0/50/100/250 ms. Uma única função de ganho sustenta valores, contagens e testes. Delta maior que custo é positivo em zero; igualdade é empate. Cálculos e contagens são anteriores ao arredondamento.

Reduzir a janela pode mudar resposta, cache e preparo. A simulação não representa custo total, remoção, CPU, emissão, exibição ou homologação. Não há recomendação de produto baseada nela; foco apenas na decisão de ensaio seguinte.

## Reprodução e testes

Da raiz da árvore com qa94–qa98, execute `python3 -B qa98/budget.py` e compare a saída byte a byte com `qa98/report.txt`. Os caminhos de insumos são relativos à árvore, sem depender de `/tmp/qa98-input`.

`python3 -B qa98/budget.py --self-test` compara QA97 por bytes, valida custos inválidos no B real (ABBA posição 2), sinal e pareamento. Também exige que dois renders QA98 sejam idênticos ao relatório versionado em bytes e testa o próprio render/gain com quatro casos sintéticos: positividade que arredonda a 0.000, empate em zero, sinal negativo e saturação, incluindo as contagens esperadas.
