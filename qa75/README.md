# QA75 | Áudio tardio e falha de marcação
Candidato sobre b0b2885, bloqueado para promoção. Com a bancada QA74 preservada, aplicar candidate.patch à cópia da main em /tmp/rewind-qa75 e executar python3 check.py e python3 integrated.py neste diretório. Dependências da QA74 mantidas.

No POI de 15 s a câmera A recupera 13 tons a partir de 2000 ms. Antes do primeiro tom, RMS de 0 e 0,5 nas duas janelas de um segundo, sem exigir zeros digitais após compressão. B/C/D mantêm as medições anteriores, incluindo atrasos de até 98 ms. Os IDs individuais foram medidos apenas na fixture separada de 4 s.

Prazo já expirado injetado na entrada da função de recuperação tardia da câmera A. A marcação não salva nenhum dos quatro clipes. Não mede a frequência desse cenário em operação normal. Falta preservar o corte quando a recuperação falha.
