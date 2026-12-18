# Saída de programa no Mac 0.4.7

18/12/2026 · Apple M1 · gravação sintética de uma câmera 1080p60 em paralelo com replay de três segundos a 50% com Rust GPU solicitado. Cada teste reproduz aproximadamente seis segundos de mídia, congela e para. Rotas locais testadas individualmente. OBS designa a recepção UDP local, sem abrir o OBS. Houve compilação concorrente em parte da bancada. Os ensaios não isolam o efeito de cada alteração.

| Perfil | Saída | R5 durante replay | 0.4.7 primeira rodada | 0.4.7 final | Atraso + fila na final | Antes de tocar na final | Quadros recebidos na final |
|---|---|---:|---:|---:|---|---:|---:|
| 720p30 | OBS | 2 | 2 | 0 | 0 + 0 | 0 | 249 |
| 720p30 | SRT | 1 | 1 | 1 | 0 + 1 | 0 | 248 |
| 720p30 | NDI | 1 | 0 | 0 | 0 + 0 | 0 | 133 |
| 1080p60 | OBS | 0 | 3 | 5 | 5 + 0 | 0 | 488 |
| 1080p60 | SRT | 46 | 3 | 1 | 1 + 0 | 0 | 491 |
| 1080p60 | NDI | 42 | 8 | 0 | 0 + 0 | 0 | 283 |

As perdas são intervalos do emissor. A primeira rodada antecede a correção do limite de aquecimento e da janela de proteção. A tentativa final NDI 1080p60 falhou na descoberta e foi repetida separadamente com o teste que permite duas buscas. A tabela mostra a repetição. Nas seis medições finais não houve perda nas primeiras escritas. A fila atingiu até quatro quadros aguardando em Full HD e dois em 720p, cerca de 67 ms nominais. Não foi medida a latência ponta a ponta.

O receptor conta quadros decodificados em MPEG-TS e quadros completos lidos em NDI, incluindo pausa e tela preta. A descoberta NDI atrasa o começo da leitura. As janelas diferem e os totais não medem imagens únicas ou exibidas. O tempo do MPEG-TS avança por quadro enviado. Descartes podem encurtar a linha de tempo em relação ao relógio real. Não há garantia de continuidade no equipamento externo.

Os testes confirmaram movimento, congelamento e preto nas três rotas. O teste de falha cobriu interrupção do leitor, bloqueio, encerramento no caminho nativo e limite de aquecimento. Faltam ensaios prolongados, medição de exibição, operação real multicâmera, validação visual do console e homologação externa.
