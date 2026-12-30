"""Recolha contínua de batalhas de Ranked.

1. Semente: os melhores jogadores do ranking global e de vários países (a cada 6 h).
2. Fila: visita o battlelog de cada jogador (25 últimas batalhas) e guarda as 3v3 novas.
3. Bola de neve: todos os jogadores que aparecem em batalhas de Ranked entram na fila,
   com prioridade para quem joga em ranks mais altos.
4. Limpeza: as batalhas saem da base depois de passadas para os ficheiros compactos (30 dias); durante DIAS_GUARDAR dias
   fica só o id de cada uma, para nunca contar a mesma duas vezes.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base  # noqa: E402
import compacto  # noqa: E402
from supercell import ErroAPI  # noqa: E402

PAISES = ["global", "pt", "br", "es", "fr", "it", "de", "gb", "us", "mx", "ar", "cl", "co", "pe",
          "tr", "pl", "ru", "ua", "jp", "kr", "id", "ph", "vn", "th", "sa", "ae", "eg", "ma", "nl", "be"]
DIAS_GUARDAR = compacto.DIAS_BASE  # a base só serve para não contar a mesma batalha duas vezes; o histórico fica nos
                                   # ficheiros compactos de cada dia (compacto.py)
MAX_JOGADORES = 400_000
# Visitas por nível dos lobbies (nível médio visto, quota em cada 200). Antes ia sempre primeiro quem joga mais alto e
# dos lobbies sem Míticos (o formato às cegas, o de quem está até ao Diamante) havia 4 mil batalhas em 12,6 milhões
QUOTAS = ((0.5, 13.0, 90), (13.0, 16.0, 44), (16.0, 18.5, 38), (18.5, 99.0, 22), (0.0, 0.5, 6))
THREADS = 8      # pedidos à Supercell ao mesmo tempo (o cliente continua a respeitar o ritmo máximo)
LOTE = 32
# 13/12/2026: o -wal chegou aos 9 GB (uma leitura presa desde a véspera não deixava o checkpoint voltar ao início)
# e encheu o disco do servidor: a PAROU ficou sem bases de dados. Daí os dois travões abaixo.
WAL_MAX = 1536 * 1024 * 1024       # -wal acima disto: checkpoint forçado; se não der, o processo reinicia (systemd)
RESERVA = 300_000                  # batalhas inteiras que ficam sempre na base (~2 h de recolha)
DISCO_MIN = 4 * 1024 ** 3          # menos de 4 GB livres no disco: a recolha pára de escrever até haver espaço


class Recolha:
    def __init__(self, db, cliente, log=print):
        self.db = db
        self.cli = cliente
        self.log = log
        self.estado = {"inicio": time.time(), "visitas": 0, "novas": 0, "novas_ranked": 0,
                       "ultimo_erro": "", "a_correr": False}
        self.parar = False
        self.pratica = []           # batalhas novas vistas por quem foi visitado (compacto.DTP)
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
        antigas = agora - (DIAS_GUARDAR - 1) * 86400
        usados, total = self._brawlers_do_dono(tag, r)
        for item in r.get("items", []):
            b = base.normalizar(item, tag)
            # mais velha do que a base guarda: já pode ter sido contada e apagada, não entra outra vez
            if not b or b["ts"] < antigas:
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
                self._guardar_pratica(tag, item, b, usados, total)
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

    @staticmethod
    def _brawlers_do_dono(tag, r):
        """Com que brawlers jogou esta pessoa nas batalhas do battlelog (todos os modos): {brawler: vezes}, total."""
        c, n = {}, 0
        for item in r.get("items", []):
            bt = item.get("battle") or {}
            js = [p for e in bt.get("teams") or [] for p in e] or bt.get("players") or []
            b = next(((p.get("brawler") or {}).get("id") for p in js if p.get("tag") == tag), None)
            if b:
                c[b] = c.get(b, 0) + 1
                n += 1
        return c, n

    def _guardar_pratica(self, tag, item, b, usados, total):
        try:
            js = [p for e in item["battle"]["teams"] for p in e]
            i = next(k for k, p in enumerate(js) if p.get("tag") == tag)
            t = compacto.linha(b["ts"], b["mapa_id"], b["vencedor"], b["nivel"], b["duracao"], b["equipas"])
            if t and total > 1:
                self.pratica.append(t + (i, min(254, usados.get(js[i]["brawler"]["id"], 1) - 1), min(254, total - 1)))
            if len(self.pratica) >= 500:
                compacto.juntar_pratica(os.path.join(os.path.dirname(self.caminho_db()) or ".", "pratica"), self.pratica)
                self.pratica = []
        except (KeyError, TypeError, ValueError, StopIteration, OSError) as e:
            self.pratica = self.pratica[-500:]
            self.estado["ultimo_erro"] = f"pratica: {e!r}"[:200]

    def proximos(self, n=200):
        """Os próximos a visitar: uma parte de cada nível (QUOTAS); o que faltar enche-se com quem espera há mais."""
        agora, out = time.time(), []
        for lo, hi, q in QUOTAS:
            out += [r[0] for r in self.db.execute(
                "SELECT tag FROM jogadores WHERE proxima<=? AND nivel>=? AND nivel<? ORDER BY proxima ASC LIMIT ?",
                (agora, lo, hi, max(1, q * n // 200)))]
        if len(out) < n:
            ja = set(out)
            out += [r[0] for r in self.db.execute(
                "SELECT tag FROM jogadores WHERE proxima<=? ORDER BY proxima ASC LIMIT ?", (agora, 2 * n))
                if r[0] not in ja][:n - len(out)]
        return out

    def limpar(self):
        limite = time.time() - DIAS_GUARDAR * 86400
        # O texto de cada batalha (400 bytes, 8 GB em 5 dias) só serve até passar para os ficheiros compactos (rowid da
        # marca). Ficam as últimas RESERVA, para o rowid nunca voltar atrás e para uma falha de luz não perder nada.
        marca = compacto._ler_json(os.path.join(os.path.dirname(self.caminho_db()) or ".", "dias", "marca.json"), {})
        if base.chave(self.db, "vistas"):
            r0, topo = self.db.execute("SELECT min(rowid), max(rowid) FROM batalhas").fetchone()
            ate = min(int(marca.get("rowid", 0)), (topo or 0) - RESERVA)
            while r0 is not None and r0 <= ate:             # aos poucos, para nunca prender a base
                r0 += 20000
                self.db.execute("DELETE FROM batalhas WHERE rowid<? AND rowid<=?", (r0, ate))
                self.db.commit()
            for i in range(256):                            # uma passagem pela tabela, em 256 pedaços
                self.db.execute("DELETE FROM vistas WHERE id>=? AND id<? AND ts<?",
                                (bytes([i]), bytes([i + 1]) if i < 255 else b"\xff" * 11, limite))
                self.db.commit()
        self.db.execute("DELETE FROM nomes WHERE visto<?", (time.time() - 60 * 86400,))
        self.db.execute("DELETE FROM itens WHERE dia<?",
                        (time.strftime("%Y-%m-%d", time.gmtime(time.time() - 30 * 86400)),))
        # cada nível tem o seu máximo de jogadores (na proporção das visitas), para nenhum empurrar os outros para fora
        for lo, hi, q in QUOTAS:
            tecto = MAX_JOGADORES * q // 200
            n = self.db.execute("SELECT count(*) FROM jogadores WHERE nivel>=? AND nivel<?", (lo, hi)).fetchone()[0]
            if n > tecto:
                self.db.execute("DELETE FROM jogadores WHERE tag IN (SELECT tag FROM jogadores WHERE nivel>=? AND nivel<? "
                                "ORDER BY ranked_vistas ASC, proxima ASC LIMIT ?)", (lo, hi, n - tecto))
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
    """De 2 em 2 horas lança estatisticas.py num processo à parte: a memória volta toda ao sistema no fim. Se falhar
    (ou o sistema o matar por falta de memória), a volta seguinte é dali a 10 min com metade das batalhas no treino:
    as contas nunca mais ficam paradas sem ninguém dar por isso (de 11 a 22/12/2026 estiveram)."""
    import estatisticas
    maximo = estatisticas.MAX_TREINO
    falhas = 0
    while True:
        t0 = time.time()
        try:
            r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "estatisticas.py")],
                               env=dict(os.environ, BRAWL_MAX_TREINO=str(maximo), OPENBLAS_NUM_THREADS="1"),
                               capture_output=True, text=True, timeout=3600)
            _log((r.stdout or "").strip()[-900:])
            if r.returncode != 0:
                raise RuntimeError(f"saída {r.returncode}: {(r.stderr or '')[-400:]}")
            with open(os.path.join(ESTADO, "estatisticas.json")) as f:
                e = json.load(f)
            calc_estado.clear()
            calc_estado.update(e, ultimo=int(time.time()), duracao=round(time.time() - t0, 1), erro=e.get("erro", ""), falhas=0)
            falhas = 0
            maximo = min(estatisticas.MAX_TREINO, int(maximo * 1.25))
            time.sleep(7200 if calc_estado.get("batalhas", 0) > 20000 else 600)
        except Exception as ex:
            falhas += 1
            maximo = max(1_500_000, maximo // 2)
            calc_estado.update(erro=str(ex)[-400:], falhas=falhas)
            _log("estatísticas falharam:", str(ex)[-400:])
            time.sleep(600)


def contagens(db, cache, agora=None):
    """Contagens da base (batalhas dos últimos DIAS_GUARDAR dias; só entram as de Ranked). Contar lê a tabela toda:
    corria de 15 em 15 s, sem parar, e as leituras seguidas não deixavam o -wal voltar ao início. Agora de hora a hora."""
    agora = agora or time.time()
    if agora - cache.get("t", 0) >= 3600:
        n = db.execute("SELECT count(*), count(*) FROM vistas").fetchone()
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
