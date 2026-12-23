#!/usr/bin/env python3
"""Cópia privada dos dados que só a PAROU tem, e limpeza do servidor. Corre no GitHub (copia-privada.yml), uma vez por dia.

1. Copia para a release «copia-privada-ANO», já cifrados, todos os dias gravados que ainda lá não estão (não só o de ontem: se
   uma noite falhar, a seguinte apanha-o).
2. Apaga do servidor a gravação em bruto com mais de 45 dias (15 se o disco estiver a acabar), mas só depois de descarregar a
   cópia desse dia, abri-la e comparar cada ficheiro (SHA-256) com o do servidor. Se alguma coisa não bater certo, volta a
   copiar; se continuar a não bater, não apaga nada desse dia e a execução falha (o GitHub avisa por email).
3. Abre todos os dias uma cópia antiga ao acaso, das que já só existem na release.

Cada cópia abre com duas chaves: a chave SSH do servidor (servidor/chave-ssh.enc, que precisa do HCLOUD_TOKEN) e a chave de
recuperação, que só o Dinis tem (a parte pública está em servidor/copia-recuperacao.pub):
    age -d -i chave-de-recuperacao.txt bruto-AAAA-MM-DD.tar.age | tar xf -
"""
import hashlib
import os
import random
import re
import subprocess
import sys
import tarfile
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

RAIZ = "/var/lib/parou-pontualidade"
DIA = re.compile(r"^20\d\d-\d\d-\d\d$")
MANTER, MANTER_DISCO_CHEIO, DISCO_CHEIO_GB = 45, 15, 5
AQUI = os.path.dirname(os.path.abspath(__file__))
CHAVE = os.path.expanduser("~/.ssh/id_ed25519")


class Servidor:
    def __init__(self, ip):
        self.ssh = ["ssh", f"root@{ip}"]

    def correr(self, comando):
        return subprocess.run(self.ssh + [comando], check=True, capture_output=True, text=True).stdout

    def dias(self):
        return sorted(d for d in self.correr(f"ls {RAIZ}/bruto").split() if DIA.match(d))

    def por_comprimir(self, dia):
        return bool(self.correr(f"find {RAIZ}/bruto/{dia} -type f ! -name '*.gz'").strip())

    def somas(self, dia):
        """{nome: sha256} dos ficheiros em bruto desse dia"""
        t = self.correr(f"cd {RAIZ}/bruto/{dia} && find . -type f -print0 | sort -z | xargs -0 -r sha256sum")
        return {n.removeprefix("./"): s for s, n in (l.split(maxsplit=1) for l in t.splitlines() if l.strip())}

    def tem_resumo(self, dia):
        return self.correr(f"test -s {RAIZ}/dias/{dia}.json && echo sim || true").strip() == "sim"

    def livres_gb(self):
        return int(self.correr("df --output=avail -B1 / | tail -1")) / 1024 ** 3

    def tar(self, dia):
        return self.ssh + [f"cd {RAIZ} && nice -n 19 tar -cf - bruto/{dia} $(ls dias/{dia}.json 2>/dev/null)"]

    def apagar(self, dia):
        assert DIA.match(dia)
        self.correr(f"rm -rf -- {RAIZ}/bruto/{dia}")


class Releases:
    """As cópias de cada ano ficam na release desse ano (a do dia 31 de dezembro também, mesmo copiada a 1 de janeiro)"""
    def __init__(self):
        self.repo = os.environ["GITHUB_REPOSITORY"]

    @staticmethod
    def nome(dia):
        return f"copia-privada-{dia[:4]}"

    def _gh(self, *a, **k):
        return subprocess.run(["gh", *a], check=True, capture_output=True, text=True, **k).stdout

    def _todas(self):
        t = self._gh("api", "--paginate", f"repos/{self.repo}/releases?per_page=100", "--jq", '.[]|"\\(.tag_name) \\(.id)"')
        return dict(l.split() for l in t.splitlines() if l.startswith("copia-privada-"))

    def dias(self):
        r = set()
        for _, i in self._todas().items():
            t = self._gh("api", "--paginate", f"repos/{self.repo}/releases/{i}/assets?per_page=100", "--jq",
                         '.[]|select(.state=="uploaded" and .size>0)|.name')
            r |= {m[1] for m in (re.match(r"^bruto-(20\d\d-\d\d-\d\d)\.tar\.age$", n) for n in t.splitlines()) if m}
        return r

    def enviar(self, dia, ficheiro):
        if self.nome(dia) not in self._todas():
            self._gh("release", "create", self.nome(dia), "--title", f"Cópia privada {dia[:4]} (cifrada)",
                     "--notes", "Dados da PAROU cifrados com age. Sem a chave não se abrem.")
        self._gh("release", "upload", self.nome(dia), ficheiro, "--clobber")

    def baixar(self, dia, pasta):
        self._gh("release", "download", self.nome(dia), "-p", f"bruto-{dia}.tar.age", "-D", pasta, "--clobber")
        return os.path.join(pasta, f"bruto-{dia}.tar.age")


def destinatarios():
    r = []
    for f in ("chave-ssh.pub", "copia-recuperacao.pub"):
        r += ["-R", os.path.join(AQUI, f)]
    return r


def copiar(srv, rel, dia):
    f = f"bruto-{dia}.tar.age"
    try:
        with open(f, "wb") as saida:
            t = subprocess.Popen(srv.tar(dia), stdout=subprocess.PIPE)
            a = subprocess.run(["age", *destinatarios()], stdin=t.stdout, stdout=saida)
            t.stdout.close()
            if t.wait() != 0 or a.returncode != 0:
                raise RuntimeError("a cópia do servidor falhou a meio")
        rel.enviar(dia, f)
        print(f"{dia}: copiado ({os.path.getsize(f) / 1e6:.0f} MB)")
    finally:
        if os.path.exists(f):
            os.remove(f)


def somas_da_copia(rel, dia, chave=None, abrir_gz=False):
    """Descarrega e abre a cópia; {nome: sha256}. Rebenta se não abrir ou estiver cortada."""
    f = rel.baixar(dia, ".")
    try:
        p = subprocess.Popen(["age", "-d", "-i", chave or CHAVE, f], stdout=subprocess.PIPE)
        r = {}
        with tarfile.open(fileobj=p.stdout, mode="r|") as t:
            for m in t:
                if not m.isfile() or not m.name.startswith(f"bruto/{dia}/"):
                    continue
                h, x = hashlib.sha256(), t.extractfile(m)
                gz = subprocess.Popen(["gzip", "-t"], stdin=subprocess.PIPE) if abrir_gz and m.name.endswith(".gz") else None
                while b := x.read(1 << 20):
                    h.update(b)
                    if gz:
                        gz.stdin.write(b)
                if gz:
                    gz.stdin.close()
                    if gz.wait() != 0:
                        raise RuntimeError(f"{m.name} está estragado")
                r[m.name.removeprefix(f"bruto/{dia}/")] = h.hexdigest()
        while p.stdout.read(1 << 20):
            pass
        if p.wait() != 0:
            raise RuntimeError("a cópia não abre até ao fim")
        return r
    finally:
        os.remove(f)


def confere(srv, rel, dia, chave=None):
    """A cópia deste dia tem exatamente o que está no servidor?"""
    try:
        la = somas_da_copia(rel, dia, chave)
    except Exception as e:  # noqa: BLE001
        print(f"{dia}: a cópia não abre ({type(e).__name__})")
        return False
    return bool(la) and la == srv.somas(dia)


def correr(srv, rel, hoje, refazer=False, chave=None):
    """Devolve a lista de problemas (vazia = tudo bem)"""
    erros = []
    no_servidor = [d for d in srv.dias() if d < hoje]
    ontem = (datetime.fromisoformat(hoje) - timedelta(days=1)).strftime("%Y-%m-%d")
    feitos = rel.dias()
    for d in no_servidor:
        if d in feitos and not refazer:
            continue
        # o dia de ontem só depois do resumo (00:40), que comprime os ficheiros
        if srv.por_comprimir(d):
            print(f"{d}: ainda por comprimir")
            if d < ontem:
                erros.append(f"{d}: por comprimir há mais de um dia")
            continue
        try:
            copiar(srv, rel, d)
            feitos.add(d)
        except Exception as e:  # noqa: BLE001
            erros.append(f"{d}: não consegui copiar ({type(e).__name__})")
    livres = srv.livres_gb()
    manter = MANTER_DISCO_CHEIO if livres < DISCO_CHEIO_GB else MANTER
    limite = (datetime.fromisoformat(hoje) - timedelta(days=manter)).strftime("%Y-%m-%d")
    velhos = [d for d in no_servidor if d < limite]
    print(f"disco com {livres:.0f} GB livres: ficam {manter} dias no servidor; {len(velhos)} para apagar")
    apagados = set()
    for d in velhos:
        if d not in feitos:
            erros.append(f"{d}: sem cópia, não apaguei")
            continue
        if not srv.tem_resumo(d):
            erros.append(f"{d}: sem resumo desse dia, não apaguei")
            continue
        certo = confere(srv, rel, d, chave)
        if not certo:
            try:
                copiar(srv, rel, d)
                certo = confere(srv, rel, d, chave)
            except Exception as e:  # noqa: BLE001
                print(f"{d}: segunda cópia falhou ({type(e).__name__})")
        if not certo:
            erros.append(f"{d}: a cópia não bate certo com o servidor, não apaguei")
            continue
        srv.apagar(d)
        apagados.add(d)
        print(f"{d}: cópia conferida, apagado do servidor")
    # uma cópia ao acaso das que já não estão no servidor; se ainda estão todas, confere a última com o original
    so_la = sorted(feitos - (set(no_servidor) - apagados))
    if so_la:
        d = random.choice(so_la)
        try:
            n = len(somas_da_copia(rel, d, chave, abrir_gz=True))
            print(f"{d}: a cópia antiga abre ({n} ficheiros)")
            if not n:
                erros.append(f"{d}: a cópia está vazia")
        except Exception as e:  # noqa: BLE001
            erros.append(f"{d}: a cópia antiga não abre ({type(e).__name__})")
    ultimos = [d for d in no_servidor if d in feitos and d not in apagados]
    if ultimos and not confere(srv, rel, ultimos[-1], chave):
        erros.append(f"{ultimos[-1]}: a cópia mais recente não bate certo com o servidor")
    elif ultimos:
        print(f"{ultimos[-1]}: a cópia mais recente é igual ao servidor")
    return erros


if __name__ == "__main__":
    problemas = correr(Servidor(os.environ["IP"]), Releases(), datetime.now(ZoneInfo("Europe/Lisbon")).strftime("%Y-%m-%d"),
                       refazer="--refazer" in sys.argv)
    for x in problemas:
        print(f"::error::{x}")
    sys.exit(1 if problemas else 0)
