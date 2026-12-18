# Console Windows inicial

Abra Console.cmd na pasta extraída. Para uma cópia manual, coloque Console.ps1 ao lado de RWND.exe e GPU-Check.exe do mesmo pacote, com as dependências do motor preservadas. Execute em Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile -STA -File .\Console.ps1
```

Respeite a política de execução da máquina. Nenhum componente é instalado.

- Abrir / treinar: selecione de um a quatro vídeos locais na mesma janela de abertura. Confira os nomes A–D antes de marcar. Cada vídeo tem uma prévia em repetição sem áudio, com transporte e barra de navegação do Windows Media Player. Não inicia captura. Codecs dependem do Windows; MKV/MXF/TS podem não tocar. Windows N pode não ter o player. Exportações continuam disponíveis quando a prévia falha.
- Use Tocar todos, Pausar todos e Parar todos para controlar a grade. Para alinhar, selecione o ângulo de referência na lista, navegue até uma posição dentro de todos os arquivos, clique em Alinhar pelo ativo e depois em Tocar todos. Os tempos são aproximados. Cada arquivo reinicia de forma independente. Não há correção de diferença de início ou deriva entre os relógios.
- A lista de ângulos escolhe o arquivo de marcação e exportação. Clicar no vídeo não muda essa seleção. Só o ângulo selecionado é exportado.
- Original / GPU: contratos existentes `RWND.exe <arquivo>` e `RWND.exe --gpu <arquivo>`, últimos 5 segundos a 50%. GPU experimental para fontes de 30 fps, produz imagens sintéticas. O motor escolhe o destino e recusa destino existente; não há sobrescrita pelo console.
- Marcar 5 s · GPU 30 fps usa os cinco segundos anteriores à posição da prévia (mínimo 5 s), gera arquivo independente com posição em milissegundos. A marca é aproximada e depende do relógio do player. CLI `RWND.exe --gpu-at video.mp4 5500`.
- GPU · 1080p60 usa os últimos 5 s de um arquivo de 60 fps com interpolação 2× (CLI `--gpu-hd`). Os demais botões continuam com saída 720p.
- Diagnóstico: GPU-Check.exe sem argumentos, resultado apresentado pelo próprio executável.
- Captura: RWND.exe sem argumentos abre o assistente existente, que permite câmera ou simulação, até 60 segundos sem áudio. A captura continua limitada a uma fonte.
- Uma tarefa do motor por vez. Fechar é bloqueado enquanto ela roda; conclua/cancele no assistente do motor. O console não mata capturas.

Segurança: executáveis adjacentes, argumentos em ProcessStartInfo sem shell, sem Invoke-Expression, sem concatenação de comandos. Caminhos com aspas ou barra final recusados. Não há downloads nem instalação.

Validação neste Mac: contratos conferidos no código Rust (main.rs, lib.rs e motion.rs); análise estática de sintaxe com Tree-sitter. Não há PowerShell/WinForms no ambiente: COM, codecs e execução Windows ainda precisam ser testados em Windows. Não foi aberta GUI nem usada mídia real.
