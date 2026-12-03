"""Base de dados (SQLite) das batalhas recolhidas e da fila de jogadores a visitar."""
import calendar
import hashlib
import json
import sqlite3
import time
import unicodedata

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
CREATE TABLE IF NOT EXISTS itens(          -- builds: vitórias por gadget (g), star power (s) e gear (e), por dia e modo
  dia TEXT, brawler INTEGER, tipo TEXT, item INTEGER, modo TEXT, n INTEGER, v INTEGER,
  PRIMARY KEY(dia, brawler, tipo, item, modo)
);
CREATE TABLE IF NOT EXISTS itens_nomes(item INTEGER PRIMARY KEY, tipo TEXT, nome TEXT);
CREATE TABLE IF NOT EXISTS nomes(          -- nome no jogo -> tag (para procurar o perfil pelo nome na app)
  tag TEXT PRIMARY KEY, nome TEXT, chave TEXT, rank INTEGER, visto REAL
);
CREATE INDEX IF NOT EXISTS nomes_chave ON nomes(chave);
"""

FORMATO = "2"


def abrir(caminho):
    db = sqlite3.connect(caminho, timeout=60, check_same_thread=False)
    db.executescript(ESQUEMA)
    # o ficheiro -wal crescia até centenas de MB (leituras longas das estatísticas impedem o encolher):
    # depois de cada checkpoint volta a no máximo 64 MB
    db.execute("PRAGMA journal_size_limit=67108864")
    if chave(db, "formato") != FORMATO:
        # formato antigo das batalhas (só existiu nos primeiros minutos): recomeça
        db.execute("DELETE FROM batalhas")
        db.execute("DELETE FROM agregados")
        db.execute("DELETE FROM bases")
        db.execute("DELETE FROM chaves WHERE nome IN ('agg_rowid', 'agg_formato')")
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
    """Converte uma entrada do battlelog numa batalha de Ranked 3v3 normalizada (ou None se não interessar).
    Uma entrada com uma forma inesperada é ignorada (nunca para a recolha)."""
    try:
        b = _normalizar(item, tag_dono)
    except (AttributeError, TypeError, ValueError, KeyError):
        return None
    if b and not (all(isinstance(j[0], int) for e in b["equipas"] for j in e)
                  and all(isinstance(t, str) for t in b["tags"])
                  and isinstance(b["tempo"], str)
                  and (b["mapa_id"] is None or isinstance(b["mapa_id"], int))
                  and (b["modo"] is None or isinstance(b["modo"], str))
                  and (b["mapa"] is None or isinstance(b["mapa"], str))
                  and (b["duracao"] is None or isinstance(b["duracao"], (int, float)))):
        return None
    return b


def _normalizar(item, tag_dono):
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


def chave_nome(nome):
    """Nome normalizado para procurar: minúsculas, sem acentos, só letras e números ("Maior Pai!" -> "maiorpai")."""
    t = unicodedata.normalize("NFKD", (nome or "").lower())
    return "".join(c for c in t if c.isalnum() and not unicodedata.combining(c))[:40]


def guardar_nomes(db, nomes, agora=None):
    """nomes: {tag: (nome, rank)} vistos nas batalhas de Ranked."""
    agora = agora or time.time()
    db.executemany(
        "INSERT INTO nomes(tag,nome,chave,rank,visto) VALUES(?,?,?,?,?) ON CONFLICT(tag) DO UPDATE SET "
        "nome=excluded.nome, chave=excluded.chave, rank=excluded.rank, visto=excluded.visto",
        [(t, n, chave_nome(n), r, agora) for t, (n, r) in nomes.items() if n and chave_nome(n)])


def procurar_nomes(db, q, n=8):
    """Jogadores cujo nome começa por q (e, se forem poucos, que o contêm). Os vistos há menos tempo primeiro."""
    k = chave_nome(q)
    if len(k) < 2:
        return []
    fim = k[:-1] + chr(ord(k[-1]) + 1)
    lst = db.execute("SELECT tag, nome, rank FROM nomes WHERE chave >= ? AND chave < ? ORDER BY visto DESC LIMIT ?",
                     (k, fim, n)).fetchall()
    if len(lst) < n and len(k) >= 3:
        ja = {t for t, _, _ in lst}
        mais = db.execute("SELECT tag, nome, rank FROM nomes WHERE chave LIKE ? ORDER BY visto DESC LIMIT ?",
                          (f"%{k}%", n * 2)).fetchall()
        lst += [x for x in mais if x[0] not in ja][:n - len(lst)]
    return [{"tag": t, "nome": nm, "rank": r} for t, nm, r in lst]


def guardar_itens(db, perfil, amostras, dia=None):
    """Builds medidas sem a Supercell dizer o que cada um equipa: quem só tem UM gadget (ou UMA star power) para
    aquele brawler tem de o usar; quem tem 1 ou 2 gears usa-as todas (há 2 espaços). amostras: [(brawler, modo, venceu)]
    dos jogos de Ranked novos desta pessoa. Método igual ao do Brawl Time Ninja (comparar quem tem A com quem tem B)."""
    dia = dia or time.strftime("%Y-%m-%d", time.gmtime())
    por_b = {x.get("id"): x for x in (perfil or {}).get("brawlers", [])}
    linhas, nomes = [], {}
    for bid, modo, venceu in amostras:
        pb = por_b.get(bid)
        if not pb:
            continue
        g = pb.get("gadgets") or []
        sp = pb.get("starPowers") or []
        ge = pb.get("gears") or []
        for tipo, lst in (("g", g), ("s", sp), ("e", ge)):
            for x in lst:
                nomes[x.get("id")] = (tipo, x.get("name"))
        if len(g) == 1:
            linhas.append((dia, bid, "g", g[0]["id"], modo or "", int(venceu)))
        if len(sp) == 1:
            linhas.append((dia, bid, "s", sp[0]["id"], modo or "", int(venceu)))
        if 1 <= len(ge) <= 2:
            for x in ge:
                linhas.append((dia, bid, "e", x["id"], modo or "", int(venceu)))
    db.executemany("INSERT INTO itens(dia,brawler,tipo,item,modo,n,v) VALUES(?,?,?,?,?,1,?) ON CONFLICT(dia,brawler,tipo,item,modo) "
                   "DO UPDATE SET n=n+1, v=v+excluded.v", linhas)
    db.executemany("INSERT OR REPLACE INTO itens_nomes(item,tipo,nome) VALUES(?,?,?)",
                   [(i, t, n) for i, (t, n) in nomes.items() if i and n])
    return len(linhas)
