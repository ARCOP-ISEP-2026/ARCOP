#!/usr/bin/env python3
"""Ensaio automatico do servidor ARCOP: arranca a VM pelo scripts/arrancar-qemu.sh,
conduz a consola serie (login, criacao do RAID, reinicio) e testa os servicos a
partir do anfitriao.

Uso: python3 scripts/ensaio-automatico.py [pasta-das-imagens]
     (por omissao: ../buildroot/output/images)

Trabalha sobre uma COPIA das imagens e com discos RAID temporarios em
/tmp/arcop-ensaio, pelo que nao altera o sistema nem os dados do utilizador.
Requisitos no anfitriao: python3, qemu, ssh/sftp (OpenSSH >= 8.4) e curl."""
import os, re, shutil, subprocess, sys, threading, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGEM = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(REPO, "..", "buildroot", "output", "images")
TMP = "/tmp/arcop-ensaio"
IMGS = os.path.join(TMP, "images")
DISCOS = os.path.join(TMP, "discos")
LOG = os.path.join(TMP, "consola.log")
RES = []

def resultado(nome, ok, info=""):
    RES.append((nome, ok, info))
    print(("[OK]   " if ok else "[FALHA]") + " " + nome + ("  -> " + info if info else ""), flush=True)

class VM:
    def __init__(self):
        self.p = subprocess.Popen(["sh", "scripts/arrancar-qemu.sh", IMGS], cwd=REPO,
                                  env=dict(os.environ, DISCOS=DISCOS),
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, bufsize=0)
        self.buf = bytearray(); self.pos = 0; self.lock = threading.Lock(); self.n = 0
        self.log = open(LOG, "ab")
        threading.Thread(target=self._ler, daemon=True).start()

    def _ler(self):
        while True:
            b = os.read(self.p.stdout.fileno(), 4096)
            if not b:
                break
            with self.lock:
                self.buf.extend(b)
            self.log.write(b); self.log.flush()

    def esperar(self, padrao, t=120):
        rx = re.compile(padrao.encode() if isinstance(padrao, str) else padrao)
        fim = time.time() + t
        while time.time() < fim:
            with self.lock:
                m = rx.search(self.buf, self.pos)
                if m:
                    txt = bytes(self.buf[self.pos:m.end()]).decode("utf-8", "replace")
                    self.pos = m.end()
                    return txt, m
            if self.p.poll() is not None:
                break
            time.sleep(0.2)
        with self.lock:
            resto = bytes(self.buf[self.pos:]).decode("utf-8", "replace")
        raise TimeoutError(f"sem '{padrao}' ; ultimo texto: {resto[-800:]}")

    def enviar(self, s):
        self.p.stdin.write(s.encode()); self.p.stdin.flush()

    def login(self, t=300):
        txt, _ = self.esperar(r"login: ", t)
        self.enviar("root\n"); self.esperar(r"Password: ", 30)
        self.enviar("arcop\n"); self.esperar(r"# ", 30)
        self.enviar("stty -echo; export PS1='# '\n"); time.sleep(1)
        return txt

    def cmd(self, c, t=120):
        self.n += 1
        self.enviar(f"{c}; echo \"@@$(({self.n}+0))@@ $?\"\n")
        txt, m = self.esperar(rf"@@{self.n}@@ (\d+)", t)
        saida = txt[:txt.rfind(f"@@{self.n}@@")]
        return int(m.group(1)), saida.strip()

    def desligar(self):
        try:
            self.enviar("poweroff\n")
            self.p.wait(120)
        except Exception:
            self.p.kill()

def anfitriao(cmd, t=60, env=None):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t,
                       stdin=subprocess.DEVNULL, env=e)
    return r.returncode, (r.stdout + r.stderr).strip()

def askpass(senha):
    f = f"/tmp/arcop-ensaio/askpass-{senha}.sh"
    with open(f, "w") as fh:
        fh.write(f"#!/bin/sh\necho {senha}\n")
    os.chmod(f, 0o755)
    return {"SSH_ASKPASS": f, "SSH_ASKPASS_REQUIRE": "force", "DISPLAY": ":0"}

SSHOPT = "-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"

def main():
    fase = "tudo"
    # Copia das imagens e discos novos, para um ensaio limpo e sem efeitos laterais
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(IMGS)
    for f in ("bzImage", "rootfs.ext2"):
        subprocess.run(["cp", "--sparse=always", os.path.join(ORIGEM, f), IMGS], check=True)
    open(LOG, "w").close()
    print(f"Imagens: {ORIGEM}\nConsola da VM gravada em {LOG}\n", flush=True)
    if fase in ("tudo", "raid"):
        vm = VM()
        t0 = time.time()
        arranque = vm.login()
        resultado("1.o arranque ate ao login", True, f"{time.time()-t0:.0f}s")
        for s in ["Starting sshd: OK", "Starting lighttpd: OK", "Starting SMB services: OK",
                  "Starting minidlna: OK", "Indexador iniciado"]:
            resultado(f"consola: '{s}'", s in arranque)
        rc, out = vm.cmd("cat /proc/mdstat"); resultado("kernel com RAID (Personalities)", "raid1" in out, out.splitlines()[0] if out else "")
        rc, out = vm.cmd("yes | mdadm --create /dev/md0 --level=1 --raid-devices=2 --metadata=1.2 /dev/vdb /dev/vdc 2>&1", 60)
        resultado("mdadm --create", rc == 0, out.splitlines()[-1] if out else "")
        rc, out = vm.cmd("mkfs.ext4 -q -L dados /dev/md0 2>&1", 120); resultado("mkfs.ext4", rc == 0, out[-200:])
        rc, out = vm.cmd("mdadm --detail --scan > /etc/mdadm.conf; cat /etc/mdadm.conf"); resultado("mdadm.conf", "ARRAY" in out, out)
        vm.desligar()
    if fase in ("tudo", "servicos"):
        vm = VM()
        arranque = vm.login()
        resultado("RAID montado no arranque", "montado em /srv/dados" in arranque,
                  next((l for l in arranque.splitlines() if l.startswith("RAID")), ""))
        rc, out = vm.cmd("mount | grep /srv/dados; ls -l /srv/dados"); resultado("pastas de dados", "musica" in out and "md" in out, out.replace("\n", " | ")[:300])
        rc, out = vm.cmd("ps | grep -E 'sshd|smbd|nmbd|lighttpd|minidlnad' | grep -v grep")
        for s in ["sshd", "smbd", "nmbd", "lighttpd", "minidlnad"]:
            resultado(f"processo {s}", s in out)
        rc, out = vm.cmd("testparm -s 2>&1 | tail -n 25"); resultado("testparm", rc == 0 and "[dados]" in out, "")
        rc, out = vm.cmd("pdbedit -L"); resultado("utilizador Samba aluno", "aluno:" in out, out)
        rc, out = vm.cmd("smbclient -L localhost -U aluno%arcop 2>&1 | head -n 12"); resultado("smbclient -L (na VM)", "dados" in out and "publico" in out, out.replace("\n", " | ")[:300])
        rc, out = vm.cmd("echo ola > /tmp/s.txt; cd /tmp; smbclient //localhost/dados -U aluno%arcop -c 'cd documentos; put s.txt samba.txt; ls' 2>&1; cd /; ls -l /srv/dados/documentos")
        resultado("Samba: escrita como aluno", "samba.txt" in out, out.replace("\n", " | ")[-300:])
        rc, out = vm.cmd("cd /tmp; smbclient //localhost/publico -N -c 'put s.txt x.txt' 2>&1; cd /")
        resultado("Samba: publico recusa escrita", "NT_STATUS_ACCESS_DENIED" in out or "NT_STATUS_MEDIA_WRITE_PROTECTED" in out, out.replace("\n", " | ")[-200:])
        rc, out = vm.cmd("cd /tmp; smbclient //localhost/publico -N -c 'ls documentos/*' 2>&1; cd /")
        resultado("Samba: publico permite leitura", "samba.txt" in out, out.replace("\n", " | ")[-200:])
        # Ficheiros de teste multimedia
        vm.cmd("dd if=/dev/urandom of=/srv/dados/videos/exemplo.mp4 bs=1k count=300 2>/dev/null; "
               "printf 'P6 1 1 255 abc' > '/srv/dados/imagens/Férias praia.jpg'; chown -R aluno:aluno /srv/dados/*")

        # --- testes a partir do anfitriao ---
        # Porta Samba reencaminhada
        rc, out = anfitriao("timeout 5 bash -c 'exec 3<>/dev/tcp/127.0.0.1/4450' && echo aberta")
        resultado("anfitriao: porta 4450 (Samba) aberta", "aberta" in out)
        # SSH
        rc, out = anfitriao(f"ssh {SSHOPT} -p 2222 aluno@localhost 'id; uname -r; df -h /srv/dados'", env=askpass("arcop"))
        resultado("SSH: aluno", rc == 0 and "aluno" in out, out.replace("\n", " | ")[:300])
        rc, out = anfitriao(f"ssh {SSHOPT} -o NumberOfPasswordPrompts=1 -p 2222 root@localhost true", env=askpass("arcop"))
        resultado("SSH: root recusado", rc != 0, out[-120:])
        # SFTP aluno (escrita)
        open("/tmp/arcop-ensaio/sftp-teste.txt", "w").write("teste sftp\n")
        rc, out = anfitriao(f"printf 'cd /srv/dados/documentos\\nput /tmp/arcop-ensaio/sftp-teste.txt\\nls -l\\n' | sftp {SSHOPT} -P 2222 aluno@localhost", env=askpass("arcop"))
        resultado("SFTP: aluno envia ficheiro", "sftp-teste.txt" in out, out.replace("\n", " | ")[-300:])
        # SFTP convidado (leitura, chroot)
        rc, out = anfitriao(f"printf 'pwd\\nls\\nget documentos/sftp-teste.txt /tmp/arcop-ensaio/sftp-convidado.txt\\nput /tmp/arcop-ensaio/sftp-teste.txt documentos/x.txt\\n' | sftp {SSHOPT} -P 2222 convidado@localhost", env=askpass("convidado"))
        resultado("SFTP: convidado em chroot (ve as pastas)", "musica" in out and "videos" in out, out.replace("\n", " | ")[-400:])
        resultado("SFTP: convidado consegue ler", os.path.exists("/tmp/arcop-ensaio/sftp-convidado.txt"))
        resultado("SFTP: convidado nao consegue escrever", "denied" in out.lower() or "read-only" in out.lower() or "failure" in out.lower(), "")
        rc, out = anfitriao(f"ssh {SSHOPT} -p 2222 convidado@localhost id", env=askpass("convidado"))
        resultado("SSH: convidado sem consola", "uid=" not in out, out[-150:])
        # HTTP
        rc, out = anfitriao("curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/")
        resultado("HTTP sem autenticacao -> 401", out == "401", out)
        rc, out = anfitriao("curl -s -u aluno:arcop -o /dev/null -w '%{http_code}' http://localhost:8080/")
        resultado("HTTP interface -> 200", out == "200", out)
        rc, out = anfitriao("curl -s -u aluno:arcop http://localhost:8080/cgi-bin/estado.sh | python3 -m json.tool")
        resultado("CGI estado.sh (JSON valido)", rc == 0 and "mdstat" in out, out.replace("\n", " ")[:400])
        rc, out = anfitriao("curl -s -u aluno:arcop -d '' http://localhost:8080/cgi-bin/reindexar.sh | python3 -m json.tool")
        resultado("CGI reindexar.sh", rc == 0 and "categorias" in out, out.replace("\n", " ")[:300])
        rc, out = anfitriao("curl -s -u aluno:arcop 'http://localhost:8080/cgi-bin/pesquisa.sh?q=f%C3%A9rias&cat=' | python3 -m json.tool")
        resultado("CGI pesquisa.sh (acentos)", "praia" in out, out.replace("\n", " ")[:300])
        rc, out = anfitriao("curl -s -u aluno:arcop -r 0-1023 -o /dev/null -w '%{http_code} %{size_download}' http://localhost:8080/ficheiros/videos/exemplo.mp4")
        resultado("Streaming HTTP: pedido parcial -> 206", out.startswith("206"), out)
        rc, out = anfitriao("curl -s -u aluno:arcop http://localhost:8080/ficheiros/ | grep -o 'musica\\|videos' | sort -u | tr '\\n' ' '")
        resultado("Listagem de pastas /ficheiros/", "videos" in out, out)
        rc, out = anfitriao("curl -s http://127.0.0.1:8200/ | sed 's/<[^>]*>/ /g' | tr -s ' ' | head -c 400")
        resultado("MiniDLNA pagina de estado", "Media" in out or "MiniDLNA" in out, out[:300])
        # RAID: falha e recuperacao
        rc, out = vm.cmd("mdadm /dev/md0 --fail /dev/vdc 2>&1; sleep 1; cat /proc/mdstat")
        resultado("RAID degradado [U_]", "[U_]" in out, "")
        rc, out = vm.cmd("ls /srv/dados/videos"); resultado("dados acessiveis com RAID degradado", "exemplo.mp4" in out)
        rc, out = vm.cmd("mdadm /dev/md0 --remove /dev/vdc 2>&1; mdadm /dev/md0 --add /dev/vdc 2>&1; sleep 2; cat /proc/mdstat")
        resultado("RAID em recuperacao", "recovery" in out or "[UU]" in out, "")
        rc, out = vm.cmd("mdadm --wait /dev/md0; cat /proc/mdstat", 600)
        resultado("RAID reconstruido [UU]", "[UU]" in out, "")
        # Estatisticas
        rc, out = vm.cmd("estatisticas.sh 2>&1", 120)
        open("/tmp/arcop-ensaio/estatisticas.txt", "w").write(out)
        resultado("estatisticas.sh", rc == 0, "guardado em /tmp/arcop-ensaio/estatisticas.txt")
        rc, out = vm.cmd("ls /etc/init.d"); open("/tmp/arcop-ensaio/initd.txt", "w").write(out)
        vm.desligar()
    falhas = [r for r in RES if not r[1]]
    print(f"\n==== {len(RES)-len(falhas)}/{len(RES)} ensaios OK ====")
    for f in falhas:
        print("FALHA:", f[0], "->", f[2])

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERRO:", e)
        subprocess.run("pkill -f qemu-system-x86_64", shell=True)
        sys.exit(1)
