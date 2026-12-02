"""Recolha contínua de batalhas de Ranked.

1. Semente: os melhores jogadores do ranking global e de vários países (a cada 6 h).
2. Fila: visita o battlelog de cada jogador (25 últimas batalhas) e guarda as 3v3 novas.
3. Bola de neve: todos os jogadores que aparecem em batalhas de Ranked entram na fila,
   com prioridade para quem joga em ranks mais altos.
4. Limpeza: batalhas com mais de DIAS_GUARDAR dias saem da base (os agregados ficam).
"""
import json
import time
import traceback

import base
from supercell import ErroAPI

PAISES = ["global", "pt", "br", "es", "fr", "it", "de", "gb", "us", "mx", "ar", "cl", "co", "pe",
          "tr", "pl", "ru", "ua", "jp", "kr", "id", "ph", "vn", "th", "sa", "ae", "eg", "ma", "nl", "be"]
DIAS_GUARDAR = 35
MAX_JOGADORES = 400_000


class Recolha:
    def __init__(self, db, cliente, log=print):
        self.db = db
        self.cli = cliente
        self.log = log
        self.estado = {"inicio": time.time(), "visitas": 0, "novas": 0, "novas_ranked": 0,
                       "ultimo_erro": "", "a_correr": False}
        self.parar = False

    # --- semente ---------------------------------------------------------------------------
    def semear(self):
        n = 0
        for pais in PAISES:
            try:
                r = self.cli.ranking_jogadores(pais, 200)
            except ErroAPI as e:
                self.estado["ultimo_erro"] = f"ranking {pais}: {e}"
                continue
            for i, p in enumerate(r.get("items", [])):
                self.db.execute(
                    "INSERT OR IGNORE INTO jogadores(tag,proxima,nivel,origem) VALUES(?,?,?,?)",
                    (p["tag"], 0, 0, "ranking-" + pais))
                n += 1
        self.db.commit()
        # Sem resultados (ex.: chave ainda não copiada) tenta outra vez daqui a 10 min, não 6 h
        base.chave(self.db, "ultima_semente", time.time() if n else time.time() - 6 * 3600 + 600)
        self.db.commit()
        return n

    # --- visitar um jogador ----------------------------------------------------------------
    def visitar(self, tag):
        agora = time.time()
        try:
            r = self.cli.batalhas(tag)
        except ErroAPI as e:
            if e.estado == 404:
                self.db.execute("DELETE FROM jogadores WHERE tag=?", (tag,))
            else:
                self.db.execute("UPDATE jogadores SET proxima=? WHERE tag=?", (agora + 3600, tag))
                self.estado["ultimo_erro"] = f"battlelog: {e}"
            return 0, 0
        novas = novas_ranked = 0
        vistos = {}
        amostras = base.chave(self.db, "amostras_n") or "0"
        for item in r.get("items", []):
            b = base.normalizar(item, tag)
            if not b:
                continue
            if b["ranked"]:
                for e in b["equipas"]:
                    for j in e:
                        if j["t"] != tag:
                            vistos[j["t"]] = max(vistos.get(j["t"], 0), b["nivel"] or 0)
                if int(amostras) < 40:
                    self.db.execute("INSERT INTO amostras(tempo,tipo,json) VALUES(?,?,?)",
                                    (agora, "ranked", json.dumps(item, ensure_ascii=False)))
                    amostras = str(int(amostras) + 1)
                    base.chave(self.db, "amostras_n", amostras)
            if base.guardar(self.db, b):
                novas += 1
                novas_ranked += b["ranked"]
        for t, nivel in vistos.items():
            self.db.execute(
                "INSERT INTO jogadores(tag,proxima,nivel,origem) VALUES(?,?,?,?) "
                "ON CONFLICT(tag) DO UPDATE SET nivel=max(nivel, excluded.nivel)",
                (t, agora, nivel, "ranked"))
        # Próxima visita: quem joga muito Ranked volta mais depressa
        if novas_ranked >= 5:
            prox = 2 * 3600
        elif novas_ranked > 0:
            prox = 5 * 3600
        elif novas > 0:
            prox = 18 * 3600
        else:
            prox = 36 * 3600
        self.db.execute(
            "UPDATE jogadores SET proxima=?, visitas=visitas+1, ranked_vistas=ranked_vistas+? WHERE tag=?",
            (agora + prox, novas_ranked, tag))
        return novas, novas_ranked

    def proximos(self, n=200):
        return [r[0] for r in self.db.execute(
            "SELECT tag FROM jogadores WHERE proxima<=? ORDER BY nivel DESC, proxima ASC LIMIT ?",
            (time.time(), n))]

    def limpar(self):
        limite = time.time() - DIAS_GUARDAR * 86400
        self.db.execute("DELETE FROM batalhas WHERE ts<?", (limite,))
        total = self.db.execute("SELECT count(*) FROM jogadores").fetchone()[0]
        if total > MAX_JOGADORES:
            self.db.execute(
                "DELETE FROM jogadores WHERE tag IN (SELECT tag FROM jogadores "
                "ORDER BY ranked_vistas ASC, nivel ASC LIMIT ?)", (total - MAX_JOGADORES,))
        self.db.commit()

    # --- ciclo principal -------------------------------------------------------------------
    def correr(self):
        self.estado["a_correr"] = True
        ultima_limpeza = 0
        while not self.parar:
            try:
                sem = float(base.chave(self.db, "ultima_semente") or 0)
                if time.time() - sem > 6 * 3600:
                    self.log(f"semente: {self.semear()} jogadores")
                if time.time() - ultima_limpeza > 6 * 3600:
                    self.limpar()
                    ultima_limpeza = time.time()
                fila = self.proximos()
                if not fila:
                    time.sleep(30)
                    continue
                for i, tag in enumerate(fila):
                    if self.parar:
                        break
                    n, nr = self.visitar(tag)
                    self.estado["visitas"] += 1
                    self.estado["novas"] += n
                    self.estado["novas_ranked"] += nr
                    if i % 20 == 19:
                        self.db.commit()
                self.db.commit()
            except Exception:
                self.estado["ultimo_erro"] = traceback.format_exc()[-400:]
                self.log(self.estado["ultimo_erro"])
                time.sleep(30)
        self.estado["a_correr"] = False
