"""Passa a base do Brawl do formato antigo (5 dias de batalhas em texto, 8 GB) para o novo: o id de cada batalha, as
últimas batalhas inteiras e o resto igual. Corre-se UMA vez, com brawl-recolha e brawl-srv parados:

    python3 encolher.py /var/lib/brawl-srv

Faz uma base nova ao lado, confere-a tabela a tabela e só depois a troca; a antiga fica em batalhas.db.antiga.
"""
import os
import shutil
import sqlite3
import sys
import time

import base
import compacto
import recolha

IGUAIS = ("jogadores", "amostras", "chaves", "itens", "itens_nomes", "nomes")


def encolher(pasta, log=print, livre_min=None):
    velha, nova = os.path.join(pasta, "batalhas.db"), os.path.join(pasta, "batalhas.db.nova")
    for s in ("", "-wal", "-shm", "-journal"):
        if os.path.exists(nova + s):
            os.remove(nova + s)
    a = sqlite3.connect(velha, timeout=60)
    if a.execute("SELECT valor FROM chaves WHERE nome='vistas'").fetchone():
        log("já está no formato novo")
        return False
    if a.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
        raise SystemExit("a base está em uso: pára primeiro os serviços")
    if livre_min is None:
        livre_min = os.path.getsize(velha) // 2
    if shutil.disk_usage(pasta).free < livre_min:
        raise SystemExit(f"faltam {livre_min >> 20} MB livres no disco")
    marca = compacto._ler_json(os.path.join(pasta, "dias", "marca.json"), {"rowid": 0})
    topo = a.execute("SELECT max(rowid) FROM batalhas").fetchone()[0] or 0
    desde = min(int(marca["rowid"]), topo - recolha.RESERVA)         # tudo o que ainda não passou para os ficheiros, e a reserva
    limite = time.time() - recolha.DIAS_GUARDAR * 86400
    a.close()

    n = sqlite3.connect(nova, isolation_level=None)
    n.executescript(base.ESQUEMA)
    n.execute("PRAGMA journal_mode=OFF")
    n.execute("PRAGMA synchronous=OFF")
    n.execute("PRAGMA cache_size=-65536")
    n.create_function("binario", 1, bytes.fromhex, deterministic=True)
    n.execute("ATTACH ? AS v", (velha,))
    n.execute("BEGIN")
    n.execute("INSERT INTO main.vistas(id,ts) SELECT binario(id), CAST(ts AS INTEGER) FROM v.batalhas WHERE ts>=? ORDER BY 1", (limite,))
    log("ids passados")
    cols = "id,tempo,ts,ranked,tipo,modo,mapa,mapa_id,vencedor,duracao,nivel,equipas"
    n.execute(f"INSERT INTO main.batalhas(rowid,{cols}) SELECT rowid,{cols} FROM v.batalhas WHERE rowid>? ORDER BY rowid", (desde,))
    for t in IGUAIS:
        c = ",".join(r[1] for r in n.execute(f"PRAGMA main.table_info({t})"))
        n.execute(f"INSERT INTO main.{t}({c}) SELECT {c} FROM v.{t}")
        log(f"{t} passada")
    base.chave(n, "vistas", 1)
    n.execute("COMMIT")

    # conferir
    q = lambda s, *p: n.execute(s, p).fetchone()[0]
    ver = [("vistas", q("SELECT count(*) FROM main.vistas"), q("SELECT count(*) FROM v.batalhas WHERE ts>=?", limite)),
           ("batalhas", q("SELECT count(*) FROM main.batalhas"), q("SELECT count(*) FROM v.batalhas WHERE rowid>?", desde)),
           ("rowid", q("SELECT max(rowid) FROM main.batalhas"), topo)]
    ver += [(t, q(f"SELECT count(*) FROM main.{t}") - (t == "chaves"), q(f"SELECT count(*) FROM v.{t}")) for t in IGUAIS]
    n.execute("DETACH v")
    ver.append(("íntegra", q("PRAGMA quick_check"), "ok"))
    n.execute("PRAGMA journal_mode=WAL")
    n.close()
    for nome, tem, devia in ver:
        log(f"{nome}: {tem} de {devia}")
    if any(x != y for _, x, y in ver):
        raise SystemExit("a base nova não bate certo: fica tudo como estava")
    dono = os.stat(velha)
    if os.geteuid() == 0:
        os.chown(nova, dono.st_uid, dono.st_gid)
    os.chmod(nova, dono.st_mode & 0o777)
    with open(nova, "rb") as f:
        os.fsync(f.fileno())
    for s in ("-wal", "-shm"):
        for b in (velha, nova):
            if os.path.exists(b + s):
                os.remove(b + s)
    os.rename(velha, velha + ".antiga")
    os.rename(nova, velha)
    log(f"de {os.path.getsize(velha + '.antiga') >> 20} MB para {os.path.getsize(velha) >> 20} MB")
    return True


if __name__ == "__main__":
    encolher(sys.argv[1])
