#!/bin/sh
#
# pesquisa.sh (CGI) - pesquisa no indice de ficheiros.
#   /cgi-bin/pesquisa.sh?q=<texto>&cat=<imagem|video|audio|documento|outro>
# Devolve uma lista JSON (no maximo 200 resultados).
#

INDICE=/srv/www/indice/indice.tsv

# Descodifica texto em formato URL (%XX e '+'). O awk converte cada %XX numa
# sequencia octal (\0ooo) e o printf %b produz o byte correspondente, o que
# preserva os caracteres UTF-8 (acentos) com qualquer implementacao de awk.
url_decode() {
	printf '%b' "$(awk 'function h(c) { return index("0123456789abcdef", tolower(c)) - 1 }
	{
		s = $0; gsub(/\+/, " ", s); o = ""
		for (i = 1; i <= length(s); i++) {
			c = substr(s, i, 1)
			if (c == "%" && i + 2 <= length(s)) {
				o = o sprintf("\\0%o", h(substr(s, i + 1, 1)) * 16 + h(substr(s, i + 2, 1)))
				i += 2
			} else if (c == "\\") o = o "\\\\"
			else o = o c
		}
		print o
	}')"
}

# Extrai um parametro da QUERY_STRING
parametro() {
	echo "$QUERY_STRING" | tr '&' '\n' | sed -n "s/^$1=//p" | head -n 1 | url_decode
}

Q=$(parametro q)
CAT=$(parametro cat)

echo "Content-Type: application/json; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

if [ ! -f "$INDICE" ]; then
	echo "[]"
	exit 0
fi

awk -F'\t' -v q="$Q" -v cat="$CAT" '
	function esc(s,   r, i, c) {
		r = ""
		for (i = 1; i <= length(s); i++) {
			c = substr(s, i, 1)
			if (c == "\"") r = r "\\\""
			else if (c == "\\") r = r "\\\\"
			else r = r c
		}
		return r
	}
	BEGIN { printf "["; n = 0; q = tolower(q) }
	(cat == "" || $1 == cat) && (q == "" || index(tolower($4), q) > 0) {
		if (n >= 200) exit
		printf "%s{\"categoria\":\"%s\",\"tamanho\":%s,\"data\":\"%s\",\"caminho\":\"%s\"}", \
			(n > 0 ? "," : ""), $1, $2, $3, esc($4)
		n++
	}
	END { print "]" }' "$INDICE"
