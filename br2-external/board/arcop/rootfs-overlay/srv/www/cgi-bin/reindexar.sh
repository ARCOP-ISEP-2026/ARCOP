#!/bin/sh
#
# reindexar.sh (CGI) - atualiza o indice a pedido da interface web.
#

echo "Content-Type: application/json; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

if [ "$REQUEST_METHOD" != "POST" ]; then
	echo '{"erro":"usar POST"}'
	exit 0
fi

/bin/sh /usr/bin/indexar.sh >/dev/null 2>&1
cat /srv/www/indice/resumo.json 2>/dev/null || echo '{}'
