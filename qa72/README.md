# QA72 | Marcação com margem de áudio
Patch experimental sobre QA71. No diretório qa72, executar python3 integrated.py com ffmpeg e ffprobe no PATH, fixtures temporárias QA69, motores QA71 e QA72 em /tmp/rewind-qaNN/engine e helper da RC1 instalado. O script usa uma cópia temporária e o comando --plan. results.json e verification.json registram a rodada Python. integrated.txt registra a repetição com Rust.

Seis marcações de 3 s preservaram os mesmos pacotes de vídeo, IDs 119 a 208 e 144000 amostras por saída. A margem recuperou as primeiras 1536 amostras no caso válido. Interrupção, troca de round e manifesto inválido excluíram o impulso inicial. Sem faixa selecionada, silêncio. Sem áudio de rede, comparação com QA71.

Limite de marcação de 15 s com fonte sintética contínua, 450 quadros e 720000 amostras. Tom em cada janela de 100 ms, sem medir fase ou sincronismo absoluto. Os 30 s da QA71 são de exportação direta. Sem teste do aplicativo completo, hardware, concorrência ou OBS.
