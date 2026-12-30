"""Batalhas de Ranked em ficheiros compactos por dia (dias/AAAA-MM-DD.bin aberto, .npz fechado).

Porquê: a base SQLite guardava cada batalha em texto JSON (9 GB em 3 semanas) e as contas de hora a hora faziam-se
com dicionários do Python: de 12 a 22/12/2026 o processo passou os 900 MB de memória a cada ~6 min, o sistema
matava-o e as estatísticas ficaram 11 dias paradas sem ninguém dar por isso. Aqui cada batalha são 54 bytes, lidas
com numpy aos milhões por segundo. A base só fica com as últimas horas e, durante 5 dias, com o id de cada batalha (para
não contar a mesma duas vezes).
"""
import json
import os
import re
import time

import numpy as np

# ts, mapa (id da Supercell), nível médio x10, vencedor (0/1, -1 empate), brawler (id - 16000000), brawler banido por
# cada jogador (255 = nenhum), rank de cada jogador (1-22), eliminações, mortes, dano/100, duração em s
DT = np.dtype([("ts", "<u4"), ("mapa", "<u4"), ("nivel", "u1"), ("venc", "i1"), ("b", "u1", 6), ("ban", "u1", 6),
               ("rk", "u1", 6), ("k", "u1", 6), ("d", "u1", 6), ("dn", "<u2", 6), ("dur", "<u2")])
# a mesma batalha vista por quem foi visitado: o lugar dele (0-5), quantas das outras batalhas do battlelog fez com o
# mesmo brawler e quantas são. Serve para saber quanto um brawler rende a quem não o costuma jogar (pratica.py)
DTP = np.dtype(DT.descr + [("dono", "u1"), ("fam", "u1"), ("tot", "u1")])
BASE_ID = 16000000
DIAS_ABERTOS = 3        # os últimos dias ainda recebem batalhas atrasadas
DIAS_BASE = 5           # dias em que o id de cada batalha fica na base SQLite (só para não contar a mesma duas vezes)
LOTE = 50000


def _u(x, m):
    return m if x is None else max(0, min(m - 1, int(x)))


def linha(ts, mapa_id, venc, nivel, dur, equipas):
    """Uma batalha da base -> tuplo no formato DT (ou None)."""
    e = json.loads(equipas) if isinstance(equipas, str) else equipas
    j = e[0] + e[1]
    if mapa_id is None or len(j) != 6 or any(x[0] is None or not 0 <= x[0] - BASE_ID < 255 for x in j):
        return None
    return (int(ts), int(mapa_id), _u((nivel or 0) * 10, 255), -1 if venc is None else int(venc),
            [x[0] - BASE_ID for x in j], [_u(None if x[2] is None else x[2] - BASE_ID, 255) for x in j],
            [_u(x[1], 255) for x in j], [_u(x[3], 255) for x in j], [_u(x[4], 255) for x in j],
            [_u(None if x[5] is None else x[5] * 10, 65535) for x in j], _u(dur, 65535))


def juntar_pratica(pasta, linhas, agora=None, guardar=4):
    """Acrescenta ao ficheiro do dia (um por dia de recolha); os com mais de 4 dias saem (~165 MB por dia)."""
    if not linhas:
        return
    os.makedirs(pasta, exist_ok=True)
    dia = nome_dia((agora or time.time()) // 86400)
    c = os.path.join(pasta, dia + ".bin")
    novo = not os.path.exists(c)
    with open(c, "ab") as f:
        resto = f.tell() % DTP.itemsize
        if resto:                                   # escrita cortada a meio: alinha outra vez
            f.truncate(f.tell() - resto)
        f.write(np.array(linhas, DTP).tobytes())
    if novo:
        velho = nome_dia((agora or time.time()) // 86400 - guardar)
        for n in os.listdir(pasta):
            if n.endswith(".bin") and n[:10] < velho:
                os.remove(os.path.join(pasta, n))


def ler_pratica(pasta):
    fs = sorted(f for f in (os.listdir(pasta) if os.path.isdir(pasta) else []) if f.endswith(".bin"))
    p = []
    for f in fs:
        c = os.path.join(pasta, f)
        p.append(np.fromfile(c, DTP, count=os.path.getsize(c) // DTP.itemsize))
    return np.concatenate(p) if p else np.zeros(0, DTP)


def nome_dia(d):
    return time.strftime("%Y-%m-%d", time.gmtime(int(d) * 86400))


def _ler_json(c, padrao):
    try:
        with open(c) as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def _escrever_json(c, o):
    with open(c + ".novo", "w") as f:
        json.dump(o, f, ensure_ascii=False)
    os.replace(c + ".novo", c)


class Dias:
    def __init__(self, pasta):
        self.pasta = pasta
        os.makedirs(pasta, exist_ok=True)
        self.mapas_f = os.path.join(pasta, "mapas.json")          # {id: [nome, modo]}
        self.marca_f = os.path.join(pasta, "marca.json")          # {"rowid": n, "tamanhos": {dia: registos}}

    def mapas(self):
        return {int(k): v for k, v in _ler_json(self.mapas_f, {}).items()}

    def _bin(self, dia):
        return os.path.join(self.pasta, dia + ".bin")

    def _npz(self, dia):
        return os.path.join(self.pasta, dia + ".npz")

    def dias(self):
        r = set()
        for f in os.listdir(self.pasta):
            m = re.fullmatch(r"(\d{4}-\d\d-\d\d)\.(bin|npz)", f)
            if m:
                r.add(m.group(1))
        return sorted(r)

    def ler(self, dia, campos=None):
        """Batalhas de um dia: dicionário de colunas."""
        out = {}
        campos = campos or DT.names
        partes = {c: [] for c in campos}
        if os.path.exists(self._npz(dia)):
            with np.load(self._npz(dia)) as z:
                for c in campos:
                    partes[c].append(z[c])
        if os.path.exists(self._bin(dia)):
            a = np.fromfile(self._bin(dia), DT)
            for c in campos:
                partes[c].append(a[c].copy())
        for c in campos:
            out[c] = np.concatenate(partes[c]) if len(partes[c]) > 1 else (partes[c][0] if partes[c]
                                                                           else np.zeros(0, DT[c]))
        return out

    def juntar(self, db, log=lambda *a: None):
        """Passa para os ficheiros as batalhas que entraram na base desde a última vez (pelo rowid). Se o processo
        morrer a meio, os ficheiros voltam ao tamanho anotado na marca: nenhuma batalha conta duas vezes."""
        marca = _ler_json(self.marca_f, None)
        if marca is None:
            marca = {"rowid": 0, "tamanhos": {}}
            abertos = [d for d in self.dias() if os.path.exists(self._bin(d))]
            if abertos:
                # perdeu-se a marca: o que está nos ficheiros vale (a base já não o tem todo) e recomeça-se daqui
                marca = {"rowid": db.execute("SELECT max(rowid) FROM batalhas").fetchone()[0] or 0,
                         "tamanhos": {d: os.path.getsize(self._bin(d)) // DT.itemsize for d in abertos}}
                _escrever_json(self.marca_f, marca)
        for dia in self.dias():
            c = self._bin(dia)
            if os.path.exists(c):
                certo = marca["tamanhos"].get(dia, 0) * DT.itemsize
                if os.path.getsize(c) > certo:
                    with open(c, "r+b") as f:
                        f.truncate(certo)
        topo = db.execute("SELECT max(rowid) FROM batalhas").fetchone()[0] or 0
        if marca["rowid"] > topo:
            marca["rowid"] = topo           # a base foi refeita
        mapas = self.mapas()
        n0, novos = len(mapas), 0
        r = marca["rowid"]
        futuro = time.time() + 86400
        while r < topo:
            ate = min(topo, r + LOTE)
            # um lote de cada vez e sem deixar a leitura aberta: uma leitura longa não deixa o -wal encolher
            linhas = db.execute("SELECT ts,mapa_id,vencedor,nivel,duracao,equipas,mapa,modo FROM batalhas "
                                "WHERE rowid>? AND rowid<=? AND ranked=1", (r, ate)).fetchall()
            tup = []
            for ts, mid, venc, niv, dur, eq, mapa, modo in linhas:
                if ts > futuro:
                    continue
                t = linha(ts, mid, venc, niv, dur, eq)
                if t:
                    tup.append(t)
                    if mid not in mapas and mapa:
                        mapas[mid] = [mapa, modo]
            if tup:
                a = np.array(tup, DT)
                dd = a["ts"] // 86400
                for d in np.unique(dd):
                    dia = nome_dia(d)
                    p = a[dd == d]
                    with open(self._bin(dia), "ab") as f:
                        f.write(p.tobytes())
                    marca["tamanhos"][dia] = marca["tamanhos"].get(dia, 0) + len(p)
                novos += len(tup)
            r = ate
            marca["rowid"] = r
            if len(mapas) != n0:
                _escrever_json(self.mapas_f, mapas)
                n0 = len(mapas)
            _escrever_json(self.marca_f, marca)
        return novos

    def fechar(self, agora=None, guardar=30):          # as contas usam 28 (estatisticas.JANELA_DIAS)
        """Comprime os dias acabados e apaga os que saíram da janela."""
        agora = agora or time.time()
        limite = nome_dia(agora // 86400 - DIAS_ABERTOS)
        apagar = nome_dia(agora // 86400 - guardar)
        marca = _ler_json(self.marca_f, {"rowid": 0, "tamanhos": {}})
        n = 0
        for dia in self.dias():
            if dia < apagar:
                for c in (self._bin(dia), self._npz(dia)):
                    if os.path.exists(c):
                        os.remove(c)
                marca["tamanhos"].pop(dia, None)
            elif dia < limite and os.path.exists(self._bin(dia)):
                d = self.ler(dia)
                tmp = self._npz(dia) + ".novo.npz"
                np.savez_compressed(tmp, **d)
                marca["tamanhos"].pop(dia, None)     # o .bin vai desaparecer: atrasadas começam outro de zero
                os.replace(tmp, self._npz(dia))
                _escrever_json(self.marca_f, marca)
                os.remove(self._bin(dia))
                n += 1
        _escrever_json(self.marca_f, marca)
        return n
