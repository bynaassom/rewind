# QA69 | Sondagem em lote

Experimento H.264 progressivo sem quadros B e AAC. Aplicar candidate.patch após qa67/audio.patch sobre 8d76d0d apenas em cópia isolada. Controle com o primeiro patch. O limite de três segundos cobre somente a sondagem. Conversão mantém 30 s. Não promover sem avaliar reordenação e recuperação.

Uma tomada sequencial por caso sobre os mesmos arquivos. Controle e candidato produziram vídeo em cinza e áudio mono decodificados idênticos nos três pares. SRT30 com dois segmentos levou 328 e 249 ms. Dois segmentos leves distintos levaram 275 e 230 ms. Trinta distintos levaram 1470 e 547 ms. Não há comparação direta com main. IDs 119 a 178 contíguos no corte SRT.

events.py lê o primeiro corte de cada lista de tempos. Flashes nos quadros 0 e 30. Tons acima de 500 nas amostras 46592 a 48639 e 94720 a 95999 a 48 kHz. O mesmo tom atravessa o limite de 1 s. Os valores 970,67 e 0 ms do log não medem dois pares independentes. O início mais próximo do segundo flash o antecede em 29,33 ms. Associação por evento e origem do silêncio inicial pendentes.

Scripts de bancada dependem de mídia local não incluída. Em pasta nova com engine candidato, control/engine de controle, ffmpeg, ffprobe e srt-live-transmit no PATH, usar sync.py srt drop 30 e 30 segmentos leves numerados em segments. Executar compare.py control e compare.py candidate, depois verify.py e events.py dali. Os caminhos nos JSON registram a execução original.
