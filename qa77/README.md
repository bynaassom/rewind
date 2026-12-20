# QA77 | Sincronismo AAC na marcação de replay

Base acd57ac. Em diretórios temporários novos, disponibilizar engine da base em /tmp/rewind-qa77/engine e segmentos C e D da QA74 em /tmp/rewind-qa74. Executar check.py e depois verify.py no diretório /tmp/rewind-qa77 com Python 3 e FFmpeg. Os nomes dos arquivos gerados variam.

Sinal sintético 96×64 a 30 fps, AAC 48 kHz. Medição do tom em blocos de 1 ms contra o tempo real do primeiro quadro branco de cada evento. Pixels YUV decodificados iguais entre entrada e saída nos quatro cortes. Para comparar somente pixels, a leitura bruta usa uma sequência regular de tempos. Os tempos dos flashes vêm do arquivo original de saída.

Em 5 s o maior atraso foi 10 ms com AAC contínuo e 96 ms com reinício por segmento. C e D chegaram a 98 ms em 15 s, com recuos periódicos. Os eventos locais dos segmentos reiniciados começam aos 21 ms, mas o primeiro intervalo entre inícios de vídeo é 978,667 ms contra 1 s no controle. O teste evidencia interação entre segmentação e corte, sem isolar uma causa única. Sem rede real, hardware ou OBS.
