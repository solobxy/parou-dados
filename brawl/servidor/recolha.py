"""Recolha contínua de batalhas de Ranked.

1. Semente: os melhores jogadores do ranking global e de vários países (a cada 6 h).
2. Fila: visita o battlelog de cada jogador (25 últimas batalhas) e guarda as 3v3 novas.
3. Bola de neve: todos os jogadores que aparecem em batalhas de Ranked entram na fila,
   com prioridade para quem joga em ranks mais altos.
4. Limpeza: batalhas com mais de DIAS_GUARDAR dias saem da base (os agregados ficam).
"""
import gzip
import json
import os
import shutil
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base  # noqa: E402
from supercell import ErroAPI  # noqa: E402

PAISES = ["global", "pt", "br", "es", "fr", "it", "de", "gb", "us", "mx", "ar", "cl", "co", "pe",
          "tr", "pl", "ru", "ua", "jp", "kr", "id", "ph", "vn", "th", "sa", "ae", "eg", "ma", "nl", "be"]
DIAS_GUARDAR = 30
MAX_JOGADORES = 400_000
THREADS = 8      # pedidos à Supercell ao mesmo tempo (o cliente continua a respeitar o ritmo máximo)
LOTE = 32
# 13/12/2026: o -wal chegou aos 9 GB (uma leitura presa desde a véspera não deixava o checkpoint voltar ao início)
# e encheu o disco do servidor: a PAROU ficou sem bases de dados. Daí os dois travões abaixo.
WAL_MAX = 1536 * 1024 * 1024       # -wal acima disto: checkpoint forçado; se não der, o processo reinicia (systemd)
DISCO_MIN = 4 * 1024 ** 3          # menos de 4 GB livres no disco: a recolha pára de escrever até haver espaço


class Recolha:
    def __init__(self, db, cliente, log=print):
        self.db = db
        self.cli = cliente
        self.log = log
        self.estado = {"inicio": time.time(), "visitas": 0, "novas": 0, "novas_ranked": 0,
                       "ultimo_erro": "", "a_correr": False}
        self.parar = False
        self.pool = ThreadPoolExecutor(THREADS, thread_name_prefix="api")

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
    def buscar(self, tag):
        """Só rede (corre em várias threads ao mesmo tempo): o battlelog ou o erro."""
        try:
            return self.cli.batalhas(tag)
        except ErroAPI as e:
            return e

    def perfil(self, tag):
        try:
            return self.cli.jogador(tag)
        except Exception:       # sem conta não há build; nunca pára a recolha
            return None

    def visitar(self, tag):
        """Visita completa de um jogador (numa só thread). Devolve (novas, novas_ranked)."""
        n, nr, amostras = self.processar(tag, self.buscar(tag))
        if len(amostras) >= 2:
            self.guardar_build(self.perfil(tag), amostras)
        return n, nr

    def guardar_build(self, perfil, amostras):
        if not perfil:
            return
        try:
            base.guardar_itens(self.db, perfil, amostras)
            self.estado["perfis_build"] = self.estado.get("perfis_build", 0) + 1
        except Exception as e:      # as builds nunca podem parar a recolha
            self.estado["ultimo_erro"] = f"builds: {e!r}"[:200]

    def processar(self, tag, r):
        """Guarda na base o que veio do battlelog (só na thread principal). Devolve (novas, novas, amostras_build)."""
        agora = time.time()
        if isinstance(r, ErroAPI):
            if r.estado == 404:
                self.db.execute("DELETE FROM jogadores WHERE tag=?", (tag,))
            else:
                self.db.execute("UPDATE jogadores SET proxima=? WHERE tag=?", (agora + 3600, tag))
                self.estado["ultimo_erro"] = f"battlelog: {r}"
            return 0, 0, []
        novas = vistas = 0
        vistos = {}
        nomes = {}
        amostras_build = []     # (brawler, modo, venceu) desta pessoa nos jogos de Ranked novos
        amostras = base.chave(self.db, "amostras_n") or "0"
        for item in r.get("items", []):
            b = base.normalizar(item, tag)
            if not b:
                continue
            vistas += 1
            for t in b["tags"]:
                if t != tag:
                    vistos[t] = max(vistos.get(t, 0), b["nivel"] or 0)
            if int(amostras) < 40:
                self.db.execute("INSERT INTO amostras(tempo,tipo,json) VALUES(?,?,?)",
                                (agora, "ranked", json.dumps(item, ensure_ascii=False)))
                amostras = str(int(amostras) + 1)
                base.chave(self.db, "amostras_n", amostras)
            if base.guardar(self.db, b):
                novas += 1
                # nomes dos jogadores das batalhas novas (para a app encontrar o perfil pelo nome);
                # no Ranked o "trophies" do brawler é o rank (1-22)
                for eq in (item.get("battle") or {}).get("teams") or []:
                    for p in eq:
                        if p.get("tag") and p.get("name"):
                            rk = (p.get("brawler") or {}).get("trophies")
                            nomes[p["tag"]] = (p["name"], rk if isinstance(rk, int) and 1 <= rk <= 22 else None)
                            if p["tag"] == tag:
                                res = (item.get("battle") or {}).get("result")
                                if res in ("victory", "defeat"):
                                    amostras_build.append(((p.get("brawler") or {}).get("id"),
                                                           (item.get("event") or {}).get("mode"), res == "victory"))
        if nomes:
            base.guardar_nomes(self.db, nomes, agora)
        for t, nivel in vistos.items():
            self.db.execute(
                "INSERT INTO jogadores(tag,proxima,nivel,origem) VALUES(?,?,?,?) "
                "ON CONFLICT(tag) DO UPDATE SET nivel=max(nivel, excluded.nivel)",
                (t, agora, nivel, "ranked"))
        # Próxima visita: quem joga muito Ranked volta mais depressa
        if novas >= 5:
            prox = 2 * 3600
        elif novas > 0:
            prox = 5 * 3600
        elif vistas > 0:
            prox = 12 * 3600
        else:
            prox = 48 * 3600
        self.db.execute(
            "UPDATE jogadores SET proxima=?, visitas=visitas+1, ranked_vistas=ranked_vistas+? WHERE tag=?",
            (agora + prox, novas, tag))
        # builds: com 2+ jogos novos vale a pena ver a conta desta pessoa (que gadgets, star powers e gears tem)
        return novas, novas, amostras_build

    def proximos(self, n=200):
        return [r[0] for r in self.db.execute(
            "SELECT tag FROM jogadores WHERE proxima<=? ORDER BY nivel DESC, proxima ASC LIMIT ?",
            (time.time(), n))]

    def limpar(self):
        limite = time.time() - DIAS_GUARDAR * 86400
        self.db.execute("DELETE FROM batalhas WHERE ts<?", (limite,))
        self.db.execute("DELETE FROM nomes WHERE visto<?", (time.time() - 60 * 86400,))
        self.db.execute("DELETE FROM itens WHERE dia<?", (time.strftime("%Y-%m-%d", time.gmtime(limite)),))
        total = self.db.execute("SELECT count(*) FROM jogadores").fetchone()[0]
        if total > MAX_JOGADORES:
            self.db.execute(
                "DELETE FROM jogadores WHERE tag IN (SELECT tag FROM jogadores "
                "ORDER BY ranked_vistas ASC, nivel ASC LIMIT ?)", (total - MAX_JOGADORES,))
        self.db.commit()
        try:
            self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")    # devolve o espaço do -wal (se ninguém estiver a ler)
        except Exception:
            pass

    # --- travões do disco ------------------------------------------------------------------
    def caminho_db(self):
        r = self.db.execute("PRAGMA database_list").fetchone()
        return r[2] if r else ""

    def disco_cheio(self):
        """True se o disco tem menos de DISCO_MIN livres (a recolha espera em vez de escrever)."""
        try:
            return shutil.disk_usage(os.path.dirname(self.caminho_db()) or ".").free < DISCO_MIN
        except OSError:
            return False

    def vigiar_wal(self):
        """Devolve o -wal ao tamanho normal. Se uma leitura presa não deixar, devolve False (quem chama reinicia)."""
        wal = self.caminho_db() + "-wal"
        try:
            if os.path.getsize(wal) <= WAL_MAX:
                return True
        except OSError:
            return True
        self.db.commit()
        try:
            self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        except Exception:
            pass
        try:
            return os.path.getsize(wal) <= WAL_MAX
        except OSError:
            return True

    # --- ciclo principal -------------------------------------------------------------------
    def correr(self):
        self.estado["a_correr"] = True
        ultima_limpeza = 0
        ultima_vigia = 0
        while not self.parar:
            try:
                if time.time() - ultima_vigia > 300:
                    ultima_vigia = time.time()
                    if not self.vigiar_wal():
                        self.log("-wal acima do limite e o checkpoint não consegue: a reiniciar para largar leituras presas")
                        os._exit(3)
                if self.disco_cheio():
                    self.estado["ultimo_erro"] = "disco com pouco espaço: recolha em pausa"
                    time.sleep(60)
                    continue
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
                # a rede corre em várias threads (cada pedido demora ~0,3–1 s); a base só na thread principal
                for i in range(0, len(fila), LOTE):
                    if self.parar:
                        break
                    lote = fila[i:i + LOTE]
                    precisam = []
                    for tag, res in zip(lote, self.pool.map(self.buscar, lote)):
                        try:
                            n, nr, amostras = self.processar(tag, res)
                        except Exception:
                            # uma batalha com uma forma estranha nunca pode parar a recolha (senão o mesmo
                            # jogador voltava à frente da fila e encravava tudo): fica para daqui a 6 h
                            self.estado["ultimo_erro"] = f"{tag}: " + traceback.format_exc()[-300:]
                            self.db.execute("UPDATE jogadores SET proxima=? WHERE tag=?", (time.time() + 6 * 3600, tag))
                            continue
                        self.estado["visitas"] += 1
                        self.estado["novas"] += n
                        self.estado["novas_ranked"] += nr
                        if len(amostras) >= 2:
                            precisam.append((tag, amostras))
                    for (tag, amostras), p in zip(precisam, self.pool.map(self.perfil, [t for t, _ in precisam])):
                        self.guardar_build(p, amostras)
                    self.db.commit()
            except Exception:
                self.estado["ultimo_erro"] = traceback.format_exc()[-400:]
                self.log(self.estado["ultimo_erro"])
                time.sleep(30)
        self.estado["a_correr"] = False


# --------------------------------------------------------------------------------------------------
# Processo próprio (brawl-recolha.service): recolha contínua + estatísticas a cada hora.
# Fica separado da API para a leitura do draft nunca esperar por contas pesadas.
# --------------------------------------------------------------------------------------------------
ESTADO = os.environ.get("BRAWL_ESTADO", "/var/lib/brawl-srv")
DB = os.path.join(ESTADO, "batalhas.db")
DADOS = os.path.join(ESTADO, "dados.json")
ESTADO_F = os.path.join(ESTADO, "estado-recolha.json")
calc_estado = {"ultimo": 0, "duracao": 0, "erro": ""}


def _log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def _escrever_json(caminho, conteudo_bytes):
    with open(caminho + ".novo", "wb") as f:
        f.write(conteudo_bytes)
    os.replace(caminho + ".novo", caminho)


def ciclo_estatisticas():
    import estatisticas
    while True:
        # ligação nova a cada volta e fechada no fim: entre cálculos (1 h) nada fica a segurar uma leitura da base
        db = base.abrir(DB)
        try:
            t0 = time.time()
            # cada faixa já vem em texto (assim a memória de uma faixa é libertada antes de fazer a seguinte)
            d = estatisticas.calcular(db, serializar=True)
            cab = {k: v for k, v in d.items() if k not in ("faixas", "n_mapas")}
            txt = (json.dumps(cab, separators=(",", ":"))[:-1] + ',"faixas":{' +
                   ",".join(json.dumps(k) + ":" + v for k, v in d["faixas"].items()) + "}}").encode()
            _escrever_json(DADOS, txt)
            _escrever_json(DADOS + ".gz", gzip.compress(txt, 6))
            calc_estado.update(ultimo=int(time.time()), duracao=round(time.time() - t0, 1), erro="",
                               batalhas=d["batalhas"],
                               mapas=d["n_mapas"],
                               tamanho_kb=round(len(txt) / 1024), tempos=d.get("tempos"))
        except Exception:
            calc_estado["erro"] = traceback.format_exc()[-400:]
            _log(calc_estado["erro"])
        finally:
            try:
                db.commit()
                db.close()
            except Exception:
                pass
        time.sleep(3600 if calc_estado.get("batalhas", 0) > 20000 else 600)


def contagens(db, cache, agora=None):
    """Contagens da base. O count(*) às batalhas lê os 8 GB inteiros: corria de 15 em 15 s, sem parar, e as
    leituras seguidas não deixavam o -wal voltar ao início. Agora só de 10 em 10 minutos."""
    agora = agora or time.time()
    if agora - cache.get("t", 0) >= 600:
        n = db.execute("SELECT count(*), sum(ranked) FROM batalhas").fetchone()
        j = db.execute("SELECT count(*) FROM jogadores").fetchone()[0]
        cache.update(t=agora, n=(n[0], n[1]), j=j)
    return cache["n"], cache["j"]


def ciclo_estado(rec, cli):
    db = base.abrir(DB)
    cache = {}
    while True:
        try:
            n, j = contagens(db, cache)
            e = {"t": int(time.time()), "batalhas": n[0], "ranked": n[1] or 0, "jogadores_na_fila": j,
                 "recolha": rec.estado, "pedidos_supercell": cli.pedidos, "ritmo": round(cli.ritmo, 2),
                 "erros_supercell": {str(k): v for k, v in cli.erros.items()}, "ultimo_erro_supercell": cli.ultimo_erro,
                 "estatisticas": calc_estado}
            _escrever_json(ESTADO_F, json.dumps(e).encode())
        except Exception:
            _log(traceback.format_exc()[-300:])
        time.sleep(15)


def main():
    from supercell import Cliente
    os.makedirs(ESTADO, exist_ok=True)
    cli = Cliente()
    rec = Recolha(base.abrir(DB), cli, _log)
    threading.Thread(target=ciclo_estatisticas, daemon=True, name="estatisticas").start()
    threading.Thread(target=ciclo_estado, args=(rec, cli), daemon=True, name="estado").start()
    _log(f"brawl-recolha a arrancar; token={'sim' if cli.token else 'NÃO'}")
    rec.correr()


if __name__ == "__main__":
    main()
