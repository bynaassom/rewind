# QA73 | Preservar a marcação ao esgotar a margem
Patch isolado sobre 8d76d0d. A análise dos segmentos selecionados vem primeiro. O segmento anterior usa somente o tempo restante dos três segundos. O prazo de conversão é separado.

Em qa73, python3 validate.py aplica o patch a uma cópia da main. Requer ffmpeg e ffprobe, a sessão temporária da QA69, referência QA71 e helper instalado conforme QA72. results.json registra a injeção inicial. validation.txt registra o prazo esgotado com um processo de espera substituindo a sondagem opcional, comparação com a main sem áudio de rede e repetição da QA72.

O teste compara áudio PCM e vídeo em escala de cinza com o corte sem margem. Não reproduz travamento real do FFmpeg, SRT ao vivo, HEVC ou o aplicativo completo. A análise obrigatória ainda pode falhar.
