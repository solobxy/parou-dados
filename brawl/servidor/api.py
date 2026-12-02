"""Servidor do draft helper do Brawl Stars (127.0.0.1:3210, atrás do Caddy em brawl.<servidor>/api/*).

Corre três coisas no mesmo processo, cada uma com a sua ligação à base:
  - a recolha contínua de batalhas de Ranked (recolha.py);
  - o cálculo das estatísticas a cada hora (estatisticas.py) -> dados.json(.gz);
  - a API HTTP que a app do telemóvel usa.
Configuração: BRAWL_TOKEN em /etc/brawl/api.env (copiado pelo workflow servidor.yml, acao=chaves-brawl).
"""
import gzip
import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base  # noqa: E402
import estatisticas  # noqa: E402
import motor  # noqa: E402
from recolha import Recolha  # noqa: E402
from supercell import Cliente, ErroAPI, tag_limpa  # noqa: E402

PORTA = int(os.environ.get("PORT", "3210"))
ESTADO = os.environ.get("BRAWL_ESTADO", "/var/lib/brawl-srv")
DB = os.path.join(ESTADO, "batalhas.db")
DADOS = os.path.join(ESTADO, "dados.json")

os.makedirs(ESTADO, exist_ok=True)
cliente = Cliente()
cache = {}
cache_lock = threading.Lock()
pedidos_ip = {}
calc_estado = {"ultimo": 0, "duracao": 0, "erro": ""}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def em_cache(chave, segundos, fazer):
    with cache_lock:
        v = cache.get(chave)
        if v and time.time() - v[0] < segundos:
            return v[1]
    r = fazer()
    with cache_lock:
        cache[chave] = (time.time(), r)
        if len(cache) > 2000:
            for k in sorted(cache, key=lambda k: cache[k][0])[:500]:
                cache.pop(k, None)
    return r


# --- trabalho em segundo plano -------------------------------------------------------------
recolha = Recolha(base.abrir(DB), cliente, log)


def ciclo_estatisticas():
    db = base.abrir(DB)
    while True:
        try:
            t0 = time.time()
            d = estatisticas.calcular(db)
            txt = json.dumps(d, separators=(",", ":")).encode()
            for nome, conteudo in ((DADOS, txt), (DADOS + ".gz", gzip.compress(txt, 6))):
                with open(nome + ".novo", "wb") as f:
                    f.write(conteudo)
                os.replace(nome + ".novo", nome)
            calc_estado.update(ultimo=int(time.time()), duracao=round(time.time() - t0, 1), erro="",
                               batalhas=d["batalhas"],
                               mapas={k: len(v["mapas"]) for k, v in d["faixas"].items()},
                               tamanho_kb=round(len(txt) / 1024))
        except Exception:
            calc_estado["erro"] = traceback.format_exc()[-400:]
            log(calc_estado["erro"])
        time.sleep(3600 if calc_estado.get("batalhas", 0) > 20000 else 600)


_motor = {"mtime": 0, "m": {}, "meta": {}}


def motor_atual(faixa="todos"):
    try:
        mt = os.path.getmtime(DADOS)
    except OSError:
        return None, {}
    if mt != _motor["mtime"]:
        with open(DADOS) as f:
            d = json.load(f)
        _motor["m"] = {k: motor.Motor(v) for k, v in d.get("faixas", {}).items()}
        _motor["meta"] = {"gerado": d.get("gerado"), "batalhas": d.get("batalhas")}
        _motor["mtime"] = mt
    m = _motor["m"].get(faixa) or _motor["m"].get("todos")
    # com poucos dados na faixa alta, usa todas
    if faixa == "alto" and m and m.glob.get("n", 0) < 3000:
        m = _motor["m"].get("todos")
    return m, _motor["meta"]


def lista_brawlers():
    r = cliente.brawlers()
    return [{"id": b["id"], "nome": b["name"], "gadgets": b.get("gadgets", []), "starPowers": b.get("starPowers", []),
             "hyperCharges": b.get("hyperCharges", []), "gears": b.get("gears", [])} for b in r.get("items", [])]


def sonda():
    """O que a API da Supercell devolve de facto (para confirmar campos como loadouts)."""
    db = base.abrir(DB)
    r = {"token": bool(cliente.token)}
    try:
        b = cliente.brawlers()
        r["brawlers"] = len(b.get("items", []))
        r["brawler_exemplo"] = (b.get("items") or [None])[0]
    except ErroAPI as e:
        r["brawlers_erro"] = str(e)
    try:
        rot = cliente.rotacao()
        r["rotacao"] = rot[:3] if isinstance(rot, list) else rot
    except ErroAPI as e:
        r["rotacao_erro"] = str(e)
    am = [json.loads(x[0]) for x in db.execute("SELECT json FROM amostras ORDER BY id LIMIT 3")]
    r["amostras_ranked"] = am
    chaves = set()
    for a in db.execute("SELECT json FROM amostras"):
        it = json.loads(a[0])
        for e in it.get("battle", {}).get("teams", []):
            for p in e:
                chaves |= set((p.get("brawler") or {}).keys())
                chaves |= {"jogador." + k for k in p.keys()}
    r["campos_brawler_em_batalha"] = sorted(chaves)
    r["tipos"] = dict(db.execute("SELECT tipo, count(*) FROM batalhas GROUP BY tipo").fetchall())
    r["niveis_ranked"] = db.execute(
        "SELECT min(nivel), avg(nivel), max(nivel) FROM batalhas WHERE ranked=1").fetchone()
    db.close()
    return r


# --- HTTP ----------------------------------------------------------------------------------
class H(BaseHTTPRequestHandler):
    server_version = "brawl"
    sys_version = ""

    def log_message(self, *a):
        pass

    def _json(self, obj, estado=200, cache_s=0):
        corpo = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", f"max-age={cache_s}" if cache_s else "no-store")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _limite(self, por_minuto):
        ip = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[0].strip()
        agora = time.time()
        lst = [t for t in pedidos_ip.get(ip, []) if agora - t < 60]
        lst.append(agora)
        pedidos_ip[ip] = lst
        if len(pedidos_ip) > 5000:
            pedidos_ip.clear()
        return len(lst) <= por_minuto

    def do_GET(self):
        caminho = self.path.split("?")[0].rstrip("/")
        try:
            if caminho in ("/api/saude", "/saude"):
                db = base.abrir(DB)
                n = db.execute("SELECT count(*), sum(ranked) FROM batalhas").fetchone()
                j = db.execute("SELECT count(*) FROM jogadores").fetchone()[0]
                db.close()
                return self._json({
                    "ok": True, "batalhas": n[0], "ranked": n[1] or 0, "jogadores_na_fila": j,
                    "recolha": recolha.estado, "pedidos_supercell": cliente.pedidos,
                    "ritmo": round(cliente.ritmo, 2), "erros_supercell": cliente.erros,
                    "ultimo_erro_supercell": cliente.ultimo_erro, "estatisticas": calc_estado})
            if caminho == "/api/sonda":
                return self._json(em_cache("sonda", 60, sonda))
            if caminho == "/api/brawlers":
                return self._json(em_cache("brawlers", 3600, lista_brawlers), cache_s=3600)
            if caminho.startswith("/api/jogador/"):
                if not self._limite(30):
                    return self._json({"erro": "muitos pedidos"}, 429)
                try:
                    tag = tag_limpa(caminho.rsplit("/", 1)[1].replace("%23", ""))
                except ValueError:
                    return self._json({"erro": "tag inválida"}, 400)
                try:
                    return self._json(em_cache("j" + tag, 120, lambda: cliente.jogador(tag)), cache_s=60)
                except ErroAPI as e:
                    return self._json({"erro": e.motivo or "erro", "estado": e.estado},
                                      404 if e.estado == 404 else 502)
            if caminho == "/api/dados":
                gz = "gzip" in (self.headers.get("Accept-Encoding") or "")
                nome = DADOS + ".gz" if gz else DADOS
                if not os.path.exists(nome):
                    return self._json({"erro": "ainda a calcular"}, 503)
                with open(nome, "rb") as f:
                    corpo = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                if gz:
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Cache-Control", "max-age=300")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)
                return
            return self._json({"erro": "não existe"}, 404)
        except Exception:
            log(traceback.format_exc())
            return self._json({"erro": "interno"}, 500)

    def do_POST(self):
        caminho = self.path.split("?")[0].rstrip("/")
        try:
            if caminho != "/api/recomendar":
                return self._json({"erro": "não existe"}, 404)
            if not self._limite(120):
                return self._json({"erro": "muitos pedidos"}, 429)
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 20000:
                return self._json({"erro": "pedido inválido"}, 400)
            estado = json.loads(self.rfile.read(n))
            m, meta = motor_atual(estado.get("faixa", "todos"))
            if not m:
                return self._json({"erro": "ainda a calcular"}, 503)
            t0 = time.time()
            r = {"recomendados": m.recomendar(estado)}
            if estado.get("fase") != "ban" and estado.get("meus"):
                # sugestões para os colegas (sem limitar aos brawlers do Dinis)
                e2 = dict(estado)
                e2.pop("meus", None)
                r["para_colegas"] = m.recomendar(e2, 3)
            r["ms"] = round((time.time() - t0) * 1000)
            r["dados_de"] = meta.get("gerado")
            r["batalhas"] = meta.get("batalhas")
            return self._json(r)
        except (ValueError, KeyError, TypeError):
            return self._json({"erro": "pedido inválido"}, 400)
        except Exception:
            log(traceback.format_exc())
            return self._json({"erro": "interno"}, 500)


def main():
    threading.Thread(target=recolha.correr, daemon=True, name="recolha").start()
    threading.Thread(target=ciclo_estatisticas, daemon=True, name="estatisticas").start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORTA), H)
    srv.daemon_threads = True
    log(f"brawl-srv na porta {PORTA}; token={'sim' if cliente.token else 'NÃO'}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
