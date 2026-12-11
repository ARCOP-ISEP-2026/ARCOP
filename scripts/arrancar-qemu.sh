#!/bin/sh
#
# arrancar-qemu.sh - arranca o servidor de ficheiros ARCOP no QEMU.
#
# Uso: scripts/arrancar-qemu.sh [diretorio-das-imagens]
#      (por omissao: ../buildroot/output/images)
#
# Portas reencaminhadas do anfitriao para a maquina virtual:
#   2222 -> 22  (SSH / SFTP)
#   4450 -> 445 (Samba)
#   8080 -> 80  (interface web / streaming HTTP)
#   8200 -> 8200 (MiniDLNA)
#

set -e
IMAGENS=${1:-../buildroot/output/images}
DISCOS=${DISCOS:-discos}
TAMANHO=${TAMANHO:-1G}

mkdir -p "$DISCOS"
# Dois discos virtuais para o RAID 1 (criados apenas na primeira execucao)
for d in disco1 disco2; do
	[ -f "$DISCOS/$d.img" ] || qemu-img create -f raw "$DISCOS/$d.img" "$TAMANHO"
done

# Usa KVM se estiver disponivel (muito mais rapido)
ACEL=""
[ -w /dev/kvm ] && ACEL="-enable-kvm -cpu host"

exec qemu-system-x86_64 -M pc -m 512 -smp 2 $ACEL \
	-kernel "$IMAGENS/bzImage" \
	-append "rootwait root=/dev/vda console=ttyS0" \
	-drive file="$IMAGENS/rootfs.ext2",if=virtio,format=raw \
	-drive file="$DISCOS/disco1.img",if=virtio,format=raw \
	-drive file="$DISCOS/disco2.img",if=virtio,format=raw \
	-netdev user,id=rede0,hostfwd=tcp::2222-:22,hostfwd=tcp::4450-:445,hostfwd=tcp::8080-:80,hostfwd=tcp::8200-:8200 \
	-device virtio-net-pci,netdev=rede0 \
	-nographic
