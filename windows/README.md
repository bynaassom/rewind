# REWIND Windows x64 · 0.6.9 RC1 experimental

Extraia a pasta inteira. Para exportar, coloque uma cópia confiável de `ffmpeg.exe` com libx264 ao lado de `RWND.exe`. FFmpeg é uma dependência externa e não acompanha o ZIP. Use uma pasta gravável em NTFS para os vídeos.

1. Abra Console.cmd e escolha os vídeos. Selecione o ângulo e avance até o fim do lance.
2. Escolha 25%, 50% ou 100% e marque com Alt+1, Alt+2 ou Alt+3 (5, 10 ou 15 segundos). A fila guarda até 12 lances na ordem marcada, inclusive de arquivos diferentes. Ela se perde ao fechar.
3. Confira em Ver fila. Escolha 720p ou 1080p e corte direto ou passagem pelo preto de 0,2 ou 0,4 s. Exporte a fila para MP4 sem áudio a 60 fps ao lado do primeiro vídeo. A câmera lenta da fila repete quadros. A velocidade fica definida na marcação.
4. Para testar sem câmera, abra o Windows PowerShell na pasta e execute `powershell.exe -NoProfile -File .\Test-Montagem.ps1`. Ele analisa a sintaxe do console, usa uma cópia temporária de Amostra.mp4, verifica 900 quadros e limpa a pasta de teste. Para testar a GPU uma vez, use Testar-GPU.cmd.

## Outros controles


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
- GPU · 1080p60 usa os últimos 5 s de um arquivo de 60 fps com interpolação 2× (CLI `--gpu-hd`). Os outros modos individuais usam 720p.
- Diagnóstico: GPU-Check.exe sem argumentos, resultado apresentado pelo próprio executável.
- Captura: RWND.exe sem argumentos abre o assistente existente, que permite câmera ou simulação, até 60 segundos sem áudio. A captura continua limitada a uma fonte.
- Uma tarefa do motor por vez. Fechar é bloqueado enquanto ela roda; conclua/cancele no assistente do motor. O console não mata capturas.

Segurança: executáveis adjacentes, argumentos em ProcessStartInfo sem shell, sem Invoke-Expression, sem concatenação de comandos. Caminhos com aspas ou barra final recusados. Não há downloads nem instalação.

Validação neste Mac: contratos conferidos no código Rust (main.rs, lib.rs e motion.rs); análise estática de sintaxe com Tree-sitter. Não há PowerShell/WinForms no ambiente: COM, codecs e execução Windows ainda precisam ser testados em Windows. Não foi aberta GUI nem usada mídia real.

## 0.5.0-rc1: teste Windows acionável

Botão **Teste GPU · 1 ciclo** executa o diagnóstico curto padrão. Para estabilidade prolongada, use explicitamente `powershell.exe -NoProfile -File .\Test-Hardware.ps1 -Iterations 10`.
Cada ciclo executa GPU-Check real: valida pixels sintéticos em 720p/1080p e mede 120 quadros por resolução. Falha ou timeout interrompe a sequência com código 1. O timeout encerra somente o processo de teste criado pelo script. Relatórios exclusivos ficam em `%LOCALAPPDATA%\REWIND\Diagnostics` com adaptadores/drivers, stdout, stderr e resultados por ciclo. Erros de inventário também interrompem o teste.

Confirme nos logs que o adaptador é a GPU física esperada: execução em software/CPU não comprova hardware. Compare p95 com o orçamento exibido de 16,67 ms. Dez ciclos bem-sucedidos são evidência limitada de estabilidade sintética, não homologação de captura, encoder, áudio ou operação ao vivo. Teste os fluxos reais separadamente em bancada no Windows.

Para pacote completo, forneça uma pasta exclusiva de distribuição do motor com RWND.exe, GPU-Check.exe, rwnd.dll, Amostra.mp4 e todas as dependências: `powershell.exe -NoProfile -File .\Package.ps1 -EngineDirectory C:\dist\engine`. Cria pasta/ZIP exclusivos e hashes SHA256 sem sobrescrever pacotes anteriores. O ZIP de fontes criado no Mac não contém executáveis e não é operacional sozinho.

## Pré-verificação e avisos

O console verifica a presença de RWND.exe, GPU-Check.exe, rwnd.dll e ffmpeg.exe ao abrir; exportações exigem rwnd.dll e ffmpeg.exe adjacentes. A presença não garante compatibilidade, codecs ou libx264: confira a janela do motor em caso de falha. Não há download automático.

Test-Hardware.ps1 usa um ciclo por padrão; -Iterations 10 continua disponível. Falhas de criação da prévia aparecem na grade e no rodapé. Falhas posteriores de codec podem ser indicadas pelo próprio Windows Media Player; marcações exigem prévia funcional. Código de saída diferente de zero gera aviso de falha no console, com orientação para FFmpeg, permissões e espaço. Nenhum teste Windows ou homologação foi realizado no Mac.
