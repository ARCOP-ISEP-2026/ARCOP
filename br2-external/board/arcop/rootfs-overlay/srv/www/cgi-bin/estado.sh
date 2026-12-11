#!/bin/sh
#
# estado.sh (CGI) - estado do servidor em JSON para a interface web.
#

echo "Content-Type: application/json; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

# Converte texto com varias linhas numa string JSON (sem aspas exteriores)
json_texto() {
	awk '{
		r = ""
		for (i = 1; i <= length($0); i++) {
			c = substr($0, i, 1)
			if (c == "\"") r = r "\\\""
			else if (c == "\\") r = r "\\\\"
			else r = r c
		}
		printf "%s%s", r, "\\n"
	}'
}

ativo() {
	if pidof "$1" >/dev/null 2>&1; then echo true; else echo false; fi
}

UPTIME=$(awk '{printf "%d", $1}' /proc/uptime)
MEM_TOTAL=$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)
MEM_DISP=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
set -- $(df -kP /srv/dados | awk 'NR == 2 {print $2, $3, $4}')
CARGA=$(cut -d ' ' -f 1-3 /proc/loadavg)
MDSTAT=$(cat /proc/mdstat 2>/dev/null | json_texto)

printf '{"hostname":"%s","uptime_s":%s,"carga":"%s",' "$(hostname)" "$UPTIME" "$CARGA"
printf '"memoria":{"total_kb":%s,"disponivel_kb":%s},' "$MEM_TOTAL" "$MEM_DISP"
printf '"disco":{"total_kb":%s,"usado_kb":%s,"livre_kb":%s},' "${1:-0}" "${2:-0}" "${3:-0}"
printf '"servicos":{"sshd":%s,"smbd":%s,"lighttpd":%s,"minidlnad":%s},' \
	"$(ativo sshd)" "$(ativo smbd)" "$(ativo lighttpd)" "$(ativo minidlnad)"
printf '"mdstat":"%s"}\n' "$MDSTAT"
