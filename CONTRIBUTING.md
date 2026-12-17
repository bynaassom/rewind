# Como contribuir

**Português (Brasil)** · [English](CONTRIBUTING.en.md)

Abra uma issue para descrever o problema ou propor uma mudança. Indique o modelo do Mac, versão do macOS, origem do vídeo, resolução, taxa de quadros, passos para reproduzir e resultado esperado. Para erros de captura, informe quantos canais estavam ativos e se a simulação reproduz a falha.

## Verificar uma alteração

Trabalhe em uma branch no seu fork. Compile conforme o [README](README.md) e rode os testes na raiz do projeto. Recompile após alterar o motor, pois vários testes usam a cópia dentro do app.

```bash
python3 test_reconnect.py
python3 test_engine.py
python3 test_four.py
```

- **Reconexão** verifica lacunas e recuperação com segmentos simulados.
- **Motor** testa persistência com sessão temporária.
- **Multicâmera** verifica lances de três e quatro entradas simuladas.
- **Reprodução** use `bash test.sh` em bancada com o OBS desconectado. O teste envia vídeo localmente na porta 19736 e confere fusão, corte e zoom.
- **Rede** execute `python3 test_udp.py`, `python3 test_srt.py` ou `python3 test_ndi.py` em rede isolada, conforme os componentes instalados. Mantenha NDI_INCLUDE definido para o teste NDI.
- **Interface** use `bash visual.sh` para gerar prévias locais. Confira o comportamento interativo separadamente.

No pull request, descreva a mudança, os testes realizados e o que ficou pendente. Separe medições simuladas de resultados com hardware real. Use mídia sintética ou autorizada. Não envie sessões, nomes de fontes privadas, endereços de rede, credenciais, binários ou SDKs.

## Onde ajudar

Prioridades abertas incluem testar sincronismo após reconexão USB, conferir a saída em monitor externo e medir a qualidade da câmera lenta em movimentos rápidos. Inclua um caso reproduzível por contribuição.
