# REWIND

**Português (Brasil)** · [English](README.en.md)

**Every angle. Every moment.** Replay multicâmera para esportes de combate no macOS.

Marque um golpe enquanto a gravação continua, reveja o mesmo intervalo de até quatro câmeras e monte uma sequência em câmera lenta. O operador escolhe os cortes na prévia e envia a fila para a saída de programa.

**0.3.9 · experimental · Apple Silicon** | [Manual do operador](docs/OPERACAO.md) | [Como contribuir](CONTRIBUTING.md) | [Licença MIT](LICENSE)

![Console do REWIND com lances à esquerda, prévia ao centro, programa à direita e montagem na faixa inferior](docs/console.png)

*Renderização de bancada com dados simulados. A versão pública contém o código-fonte. Ainda falta validar capturadoras físicas, saída HDMI, recepção no OBS e estabilidade em eventos.*

## Compilar no Mac

Instale [Rust e Cargo](https://rustup.rs/) antes de compilar. Veja o [replay em Rust e o protótipo Windows](replay-core/README.md).

Ambiente de referência: Mac M1, ferramentas de linha de comando do Xcode, Homebrew em `/opt/homebrew`, Python 3.15 e FFmpeg com ffprobe e libx264. O empacotador depende da estrutura do Python do Homebrew. Use uma pasta limpa.

Se as ferramentas da Apple ainda não estiverem instaladas, execute `xcode-select --install` e aguarde a instalação. Com o [Homebrew](https://brew.sh/) disponível, execute:

```bash
brew install python ffmpeg
git clone https://github.com/bynaassom/rewind.git
cd rewind
bash build.sh
open REWIND.app
```

O script gera e verifica uma assinatura local. Para recompilar, feche e mova o app gerado para fora da pasta. Se o empacotamento falhar, confira `/opt/homebrew/bin/python3 --version`, `which ffprobe` e `ffmpeg -encoders | grep libx264`. Um app gerado parcialmente também precisa ser movido antes de repetir.

## Primeiro replay sem câmera

1. Em **Entradas**, selecione **Simulação** para A e B. Deixe C e D desligadas e confirme.
2. Selecione 30 fps, um intervalo de 3 segundos e clique em **Gravar**. Aguarde pelo menos cinco segundos.
3. Com o perfil Shuttle desligado, pressione **P** para marcar um ponto de interesse (POI). Confira se apareceu um lance por ângulo.
4. Selecione um lance, marque entrada e saída com **I** e **O**, escolha a velocidade e clique em **+ Fila**. Repita para o segundo ângulo.
5. Use **Tocar fila** para conferir a sequência. Pare a captura ao terminar.

Para analisar contato, escolha **Original**. Fusão e Metal geram imagens intermediárias que podem distorcer golpes rápidos. A captura de câmeras é experimental e sem áudio externo.

## Entradas e saídas

| Caminho | O que esperar |
| --- | --- |
| USB / HDMI | Capturadora reconhecida pelo macOS por ângulo. O sinal de programa de uma ATEM contém os cortes da mesa. Multiview serve para monitorar. |
| Arquivos | Importação e acompanhamento de até quatro fontes. Gravações abertas precisam permitir leitura e busca. |
| MPEG-TS por UDP | Incluído na compilação básica. Use uma rede isolada e confiável. |
| SRT e NDI | Opcionais, ensaiados em rede local. As opções continuam visíveis sem os componentes. |
| Programa | Janela de saída limpa, envio local experimental ao OBS e exportação MP4 em 720p60. |

### Componentes opcionais

Configure as variáveis desejadas **antes** de rodar `bash build.sh`. A compilação básica funciona sem elas.

- **SRT**: compile ou instale [SRT](https://github.com/Haivision/srt) com o utilitário `srt-live-transmit`. Defina `SRT_BIN` com o caminho absoluto desse executável. O empacotador aceita bibliotecas do sistema e dependências com caminhos absolutos sob `/opt/homebrew`. Use uma rede isolada, pois este modo não configura senha.
- **NDI**: obtenha o [SDK do NDI](https://ndi.video/for-developers/ndi-sdk/) separadamente e instale o runtime em `/usr/local/lib/libndi.dylib`. Defina `NDI_INCLUDE` com o diretório que contém `Processing.NDI.Lib.h`. O runtime continua externo ao app.

## Estrutura

`Rewind.swift` e `Inputs.swift` controlam a interface. O aplicativo troca comandos JSON com `engine/main.py` por entrada e saída padrão. O motor coordena gravadores FFmpeg, salva segmentos por câmera e registra lances no SQLite. `Motion.swift` implementa a interpolação Metal e `Output.swift` cuida da saída.

A sessão fica em `~/Library/Application Support/REWIND/sessao`. Use uma instância por vez. Faça uma cópia da sessão com o app fechado antes de testar mudanças no catálogo.

## Licença e dependências

O código próprio está sob a [licença MIT](LICENSE). O repositório não inclui vídeos das lutas, SDKs ou executáveis de terceiros. O build local copia [Python](https://docs.python.org/3/license.html), [FFmpeg](https://ffmpeg.org/legal.html) e suas bibliotecas. Verifique as licenças desses componentes e das integrações opcionais antes de distribuir um app compilado.
