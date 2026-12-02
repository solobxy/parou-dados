"""Base de dados (SQLite) das batalhas recolhidas e da fila de jogadores a visitar."""
import calendar
import hashlib
import json
import sqlite3
import time

ESQUEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
CREATE TABLE IF NOT EXISTS batalhas(
  id TEXT PRIMARY KEY,
  tempo TEXT NOT NULL,        -- battleTime da Supercell (UTC), ex.: 20261202T201500.000Z
  ts REAL NOT NULL,           -- o mesmo em segundos (para contas)
  ranked INTEGER NOT NULL,    -- 1 = Ranked (soloRanked/teamRanked)
  tipo TEXT, modo TEXT, mapa TEXT, mapa_id INTEGER,
  vencedor INTEGER,           -- 0 ou 1 (índice da equipa), NULL = empate
  duracao INTEGER,
  nivel REAL,                 -- média do campo trophies dos brawlers (no Ranked indica o rank)
  equipas TEXT NOT NULL       -- [[[brawler, rank, ban, kills, deaths, dano/1000] x3], [...]]
);
CREATE INDEX IF NOT EXISTS b_ranked_ts ON batalhas(ranked, ts);
CREATE INDEX IF NOT EXISTS b_mapa ON batalhas(mapa_id, ts);
CREATE TABLE IF NOT EXISTS jogadores(
  tag TEXT PRIMARY KEY,
  proxima REAL NOT NULL DEFAULT 0,  -- quando voltar a ver o battlelog
  visitas INTEGER NOT NULL DEFAULT 0,
  ranked_vistas INTEGER NOT NULL DEFAULT 0,
  nivel REAL NOT NULL DEFAULT 0,
  origem TEXT
);
CREATE INDEX IF NOT EXISTS j_proxima ON jogadores(proxima);
CREATE TABLE IF NOT EXISTS amostras(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tempo REAL, tipo TEXT, json TEXT
);
CREATE TABLE IF NOT EXISTS chaves(nome TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS agregados(      -- contagens sem peso de um dia UTC, por faixa de rank e mapa
  dia TEXT, faixa TEXT, mapa_id INTEGER, mapa TEXT, modo TEXT, dados TEXT,
  PRIMARY KEY(dia, faixa, mapa_id)
);
CREATE TABLE IF NOT EXISTS bases(          -- soma com peso dos dias fechados, calculada uma vez por dia
  faixa TEXT, mapa_id INTEGER, mapa TEXT, modo TEXT, t0 REAL, dados TEXT,
  PRIMARY KEY(faixa, mapa_id)
);
"""

FORMATO = "2"


def abrir(caminho):
    db = sqlite3.connect(caminho, timeout=60, check_same_thread=False)
    db.executescript(ESQUEMA)
    if chave(db, "formato") != FORMATO:
        # formato antigo das batalhas (só existiu nos primeiros minutos): recomeça
        db.execute("DELETE FROM batalhas")
        db.execute("DELETE FROM agregados")
        db.execute("DELETE FROM bases")
        chave(db, "formato", FORMATO)
        db.commit()
    return db


def tempo_para_ts(t):
    # "20261202T201500.000Z"
    try:
        return float(calendar.timegm(time.strptime(t[:15], "%Y%m%dT%H%M%S")))
    except (ValueError, TypeError):
        return 0.0


def _jogador(p):
    """Jogador compacto: [brawler, rank, ban, kills, deaths, dano/1000] (o nível é sempre 11 no Ranked)."""
    b = p.get("brawler") or {}
    ban = (p.get("bannedBrawler") or {}).get("id")
    st = p.get("stats") or {}
    return [b.get("id"), b.get("trophies"), ban, st.get("kills"), st.get("deaths"),
            round(st["damageDealt"] / 1000, 1) if isinstance(st.get("damageDealt"), (int, float)) else None]


RANKED = ("soloRanked", "teamRanked")


def normalizar(item, tag_dono):
    """Converte uma entrada do battlelog numa batalha de Ranked 3v3 normalizada (ou None se não interessar)."""
    bt = item.get("battle") or {}
    ev = item.get("event") or {}
    equipas = bt.get("teams")
    if bt.get("type", "") not in RANKED:
        return None
    if not equipas or len(equipas) != 2 or any(len(e) != 3 for e in equipas):
        return None
    eq = [[_jogador(p) for p in e] for e in equipas]
    if any(j[0] is None for e in eq for j in e):
        return None
    dono = None
    for i, e in enumerate(equipas):
        if any(p.get("tag") == tag_dono for p in e):
            dono = i
    if dono is None:
        return None
    res = bt.get("result")
    if res == "victory":
        vencedor = dono
    elif res == "defeat":
        vencedor = 1 - dono
    else:
        vencedor = None
    tempo = item.get("battleTime", "")
    tags = sorted(p.get("tag", "") for e in equipas for p in e)
    bid = hashlib.sha1((tempo + "|" + ",".join(tags)).encode()).hexdigest()[:20]
    rs = [j[1] for e in eq for j in e if isinstance(j[1], (int, float))]
    return {
        "id": bid, "tempo": tempo, "ts": tempo_para_ts(tempo), "ranked": 1,
        "tipo": bt.get("type"), "modo": ev.get("mode") or bt.get("mode"), "mapa": ev.get("map"),
        "mapa_id": ev.get("id"), "vencedor": vencedor, "duracao": bt.get("duration"),
        "nivel": (sum(rs) / len(rs)) if rs else None, "equipas": eq, "tags": tags,
    }


def guardar(db, b):
    """Insere a batalha; devolve True se for nova."""
    cur = db.execute(
        "INSERT OR IGNORE INTO batalhas(id,tempo,ts,ranked,tipo,modo,mapa,mapa_id,vencedor,duracao,nivel,equipas)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (b["id"], b["tempo"], b["ts"], b["ranked"], b["tipo"], b["modo"], b["mapa"], b["mapa_id"],
         b["vencedor"], b["duracao"], b["nivel"], json.dumps(b["equipas"], separators=(",", ":"))))
    return cur.rowcount == 1


def chave(db, nome, valor=None):
    if valor is None:
        r = db.execute("SELECT valor FROM chaves WHERE nome=?", (nome,)).fetchone()
        return r[0] if r else None
    db.execute("INSERT OR REPLACE INTO chaves(nome,valor) VALUES(?,?)", (nome, str(valor)))
    return valor
