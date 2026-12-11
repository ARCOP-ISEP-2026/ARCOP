#!/bin/sh
#
# indexar.sh - cria um indice dos ficheiros guardados no servidor.
#
# Gera em $DESTINO:
#   indice.tsv   - uma linha por ficheiro: categoria, tamanho, data, caminho
#   resumo.json  - numero de ficheiros e espaco ocupado por categoria
#

DADOS=${DADOS:-/srv/dados}
DESTINO=${DESTINO:-/srv/www/indice}

mkdir -p "$DESTINO"
TMP="$DESTINO/.indice.$$"

categoria() {
	ext=$(echo "${1##*.}" | tr 'A-Z' 'a-z')
	case "$ext" in
		jpg|jpeg|png|gif|bmp|webp|svg)       echo imagem ;;
		mp4|mkv|avi|mov|webm|m4v)            echo video ;;
		mp3|flac|ogg|wav|m4a|aac|opus)       echo audio ;;
		pdf|txt|md|tex|doc|docx|odt|xls|xlsx|ods|ppt|pptx|odp|csv) echo documento ;;
		*)                                   echo outro ;;
	esac
}

find "$DADOS" -type f ! -path '*/.*' ! -path '*/lost+found/*' 2>/dev/null | sort | \
while IFS= read -r f; do
	rel=${f#"$DADOS"/}
	tam=$(stat -c %s "$f")
	data=$(date -d "@$(stat -c %Y "$f")" '+%Y-%m-%d %H:%M')
	printf '%s\t%s\t%s\t%s\n' "$(categoria "$f")" "$tam" "$data" "$rel"
done > "$TMP"
mv -f "$TMP" "$DESTINO/indice.tsv"

# Resumo por categoria em JSON
awk -F'\t' -v gerado="$(date '+%Y-%m-%d %H:%M:%S')" '
	{ n[$1]++; b[$1] += $2; N++; B += $2 }
	END {
		printf "{\"gerado\":\"%s\",\"total\":%d,\"bytes\":%.0f,\"categorias\":{", gerado, N, B
		s = ""
		for (c in n) { printf "%s\"%s\":{\"n\":%d,\"bytes\":%.0f}", s, c, n[c], b[c]; s = "," }
		printf "}}\n"
	}' "$DESTINO/indice.tsv" > "$DESTINO/.resumo.$$"
mv -f "$DESTINO/.resumo.$$" "$DESTINO/resumo.json"
