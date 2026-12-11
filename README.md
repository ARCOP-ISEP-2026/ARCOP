# ARCOP – Servidor de ficheiros (Buildroot + QEMU)

Arquitetura de Computadores 2026/2027 – MEEC – ISEP

| Aluno            | Número  |
|------------------|---------|
| Vitória Azevedo  | 1222532 |
| Guilherme Braga  | 1221026 |

Configuração de um sistema Linux dedicado, gerado com o Buildroot e executado no
QEMU, que funciona como servidor de ficheiros com **Samba**, **SFTP** e
**consola SSH**, **RAID 1**, **streaming** (HTTP e DLNA), **indexação de
ficheiros** e uma **interface web**.

O passo a passo completo está no relatório entregue; este repositório tem apenas
os ficheiros necessários para gerar e arrancar o sistema.

## Conteúdo

```
br2-external/              árvore externa do Buildroot (configuração do sistema)
  configs/arcop.fragment           opções do Buildroot
  board/arcop/linux.fragment       opções do kernel (RAID)
  board/arcop/busybox.fragment     opções do BusyBox
  board/arcop/utilizadores.txt     utilizadores do sistema
  board/arcop/permissoes.txt       permissões dos ficheiros
  board/arcop/rootfs-overlay/      ficheiros copiados para o sistema final
scripts/arrancar-qemu.sh   arranca a máquina virtual
scripts/ensaio-automatico.py   ensaio automático dos serviços (44 testes)
```

## Gerar e arrancar o sistema

Num Linux (ou no Ubuntu do WSL), instalar primeiro as dependências do Buildroot e o QEMU:

```sh
sudo apt update
sudo apt install -y build-essential libncurses-dev bc rsync cpio unzip \
     file wget git python3 perl patch gawk xz-utils \
     qemu-system-x86 qemu-utils openssh-client smbclient cifs-utils curl
```

Depois, obter o projeto e o Buildroot, compilar e arrancar:

```sh
mkdir -p ~/arcop && cd ~/arcop
git clone https://github.com/ARCOP-ISEP-2026/ARCOP.git
wget https://buildroot.org/downloads/buildroot-2026.02.3.tar.xz
tar -xf buildroot-2026.02.3.tar.xz && mv buildroot-2026.02.3 buildroot

cd buildroot
make BR2_EXTERNAL=../ARCOP/br2-external qemu_x86_64_defconfig
support/kconfig/merge_config.sh -m .config ../ARCOP/br2-external/configs/arcop.fragment
make olddefconfig
make

cd ../ARCOP
sh scripts/arrancar-qemu.sh ../buildroot/output/images
```

As contas do sistema (`root`, `aluno`, `convidado`) usam senhas de teste,
indicadas no relatório; servem apenas para a máquina virtual de demonstração.
