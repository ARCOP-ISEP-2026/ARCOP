#!/bin/sh
#
# estatisticas.sh - recolhe as estatisticas pedidas no relatorio:
# utilizacao de RAM (global e por processo) e ocupacao do armazenamento.
#

echo "===== Memoria RAM (free -k) ====="
free -k
echo
echo "===== /proc/meminfo (resumo) ====="
grep -E '^(MemTotal|MemFree|MemAvailable|Buffers|Cached|Shmem|Slab):' /proc/meminfo
echo
echo "===== Memoria residente (VmRSS) por processo, em kB ====="
for p in /proc/[0-9]*; do
	nome=$(cat "$p/comm" 2>/dev/null) || continue
	rss=$(awk '/^VmRSS:/ {print $2}' "$p/status" 2>/dev/null)
	[ -n "$rss" ] && printf '%8s  %s\n' "$rss" "$nome"
done | sort -rn | head -n 20
echo
echo "===== Sistemas de ficheiros (df -h) ====="
df -h
echo
echo "===== Ocupacao por diretorio da raiz (du, kB) ====="
du -sk /bin /sbin /lib /lib64 /usr /etc /var /root /home /srv/www 2>/dev/null | sort -rn
echo
echo "===== Detalhe de /usr (du, kB) ====="
du -sk /usr/* 2>/dev/null | sort -rn
echo
echo "===== Maiores diretorios em /usr/lib (du, kB) ====="
du -sk /usr/lib/* 2>/dev/null | sort -rn | head -n 15
echo
echo "===== Estado do RAID ====="
cat /proc/mdstat
