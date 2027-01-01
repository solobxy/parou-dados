"""Servidor do Trunfo (draft helper do Brawl Stars), 127.0.0.1:3210, atrás do Caddy em brawl.<servidor>/api/*.

Este processo só serve a app: leitura do ecrã do draft (visão), recomendações, perfis, resumo pós-jogo,
e imagens. A recolha de batalhas e as estatísticas correm noutro processo
(brawl-recolha.service, recolha.py), para a leitura do draft nunca esperar por contas pesadas.
Configuração: BRAWL_TOKEN em /etc/brawl/api.env (copiado pelo workflow servidor.yml, acao=chaves-brawl).
"""
import copy
import hashlib
import json
import os
import re
import signal
import sys
import sqlite3
import threading
import time
import traceback
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base  # noqa: E402
import leitura  # noqa: E402
import melhorias
import gadgets  # noqa: E402
import motor  # noqa: E402
import noticias  # noqa: E402
import notificacoes  # noqa: E402
import novidades  # noqa: E402
import pessoal  # noqa: E402
import resumo  # noqa: E402
from supercell import Cliente, ErroAPI, tag_limpa  # noqa: E402

PORTA = int(os.environ.get("PORT", "3210"))
ESTADO = os.environ.get("BRAWL_ESTADO", "/var/lib/brawl-srv")
DB = os.path.join(ESTADO, "batalhas.db")
DADOS = os.path.join(ESTADO, "dados.json")
MODELO = os.path.join(ESTADO, "modelo.npz")

os.makedirs(ESTADO, exist_ok=True)
cliente = Cliente()
cache = {}
cache_lock = threading.Lock()
pedidos_ip = {}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def em_cache_fundo(chave, segundos, fazer):
    """Como em_cache, mas com uma cópia velha devolve-a logo e atualiza em segundo plano: nada que esteja no
    caminho da leitura do draft pode ficar à espera da API da Supercell (a lista de brawlers, de hora a hora,
    punha ~0,4 s numa leitura)."""
    with cache_lock:
        v = cache.get(chave)
        if v and time.time() - v[0] < segundos:
            return v[1]
        if v and not _a_atualizar.get(chave):
            _a_atualizar[chave] = True

            def bg():
                try:
                    r = fazer()
                    with cache_lock:
                        cache[chave] = (time.time(), r)
                except Exception:
                    pass
                finally:
                    _a_atualizar[chave] = False
            threading.Thread(target=bg, daemon=True, name="cache-" + chave).start()
        if v:
            return v[1]
    return em_cache(chave, segundos, fazer)


_a_atualizar = {}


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


# --- estado da recolha (processo brawl-recolha) ----------------------------------------------
ESTADO_RECOLHA = os.path.join(ESTADO, "estado-recolha.json")


def estado_recolha():
    try:
        with open(ESTADO_RECOLHA) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


DADOS_VELHOS_H = 12         # as contas saem de 2 em 2 h: mais do que isto é avaria (de 11 a 22/12/2026 estiveram
                            # paradas 11 dias e só se deu por isso ao ler os registos)
_motor = {"mtime": 0, "m": {}, "meta": {}, "a_carregar": False, "falhou": (0, 0.0)}
_motor_lock = threading.Lock()
_motor_primeiro = threading.Lock()


_ultima_leitura = [0.0]     # última leitura completa de um draft (as sondas não contam)
OCIOSO_S = 25               # sem leituras há tanto tempo: ninguém está a meio de um draft


_nomes_motor = {}

def _carregar_motor(mt):
    """Lê o dados.json (~1 MB) e o modelo.npz (~3 MB) e troca os motores de uma vez (~0,1 s; antes eram 48 MB de JSON,
    que prendiam o Python durante segundos a meio de um draft)."""
    try:
        with open(DADOS) as f:
            d = json.load(f)
        with np.load(MODELO) as z:
            M = {k: z[k] for k in z.files if k != "w"}
        m = {k: motor.Motor(v, M, k) for k, v in d.get("faixas", {}).items()}
        mapas = {i["nome"]: (int(mid), i.get("modo"))
                 for mid, i in d.get("faixas", {}).get("todos", {}).get("mapas", {}).items() if i.get("nome")}
        # Só a cópia local. Nunca esperar por uma chamada de rede no draft.
        for obj in m.values():
            obj.metricas = d["faixas"].get("todos", {})
            obj.nomes = _nomes_motor
        _aquecer(m, mapas)          # o novo só entra já quente
        with _motor_lock:
            _motor.update(m=m, meta={"gerado": d.get("gerado"), "batalhas": d.get("batalhas")}, mapas=mapas, mtime=mt)
    except (OSError, ValueError, KeyError):
        log(traceback.format_exc()[-300:])
        _motor["falhou"] = (mt, time.time())      # ficheiro a meio de ser escrito: tenta daqui a 1 min
    finally:
        _motor["a_carregar"] = False


def _aquecer(motores, mapas):
    """Deixa feitas as tabelas que são iguais em todos os drafts (as combinações de 3 inimigos), para a 1.ª leitura
    não esperar por elas."""
    t0 = time.time()
    mid, modo = next(iter(mapas.values()), (None, None))
    for m in motores.values():
        for lado in ({"simultaneo": True}, {"somos_primeiros": True, "meu_slot": 1}, {"somos_primeiros": False, "meu_slot": 2}):
            m.recomendar({"mapa_id": mid, "modo": modo, "nossos": [], "deles": [], "bans": [], **lado}, 5)
    log(f"motor pronto em {time.time() - t0:.1f} s")


def motor_atual(faixa="todos"):
    """Motores das estatísticas. Quando o dados.json muda (de 2 em 2 horas), o novo lê-se em segundo plano e os
    pedidos continuam com o anterior. Só no arranque se espera."""
    try:
        mt = os.path.getmtime(DADOS)
    except OSError:
        return None, {}
    if mt != _motor["mtime"] and not (_motor["falhou"][0] == mt and time.time() - _motor["falhou"][1] < 60):
        if not _motor["m"]:
            with _motor_primeiro:
                if not _motor["m"]:
                    _carregar_motor(mt)
        else:
            with _motor_lock:
                comecar = not _motor["a_carregar"]
                _motor["a_carregar"] = True
            if comecar:
                threading.Thread(target=_carregar_motor, args=(mt,), daemon=True, name="motor").start()
    return _motor["m"].get(faixa) or _motor["m"].get("todos"), _motor["meta"]


def idade_dados():
    """Horas desde as últimas estatísticas (None se ainda não há)."""
    try:
        return round((time.time() - (_motor["meta"].get("gerado") or os.path.getmtime(DADOS))) / 3600, 1)
    except OSError:
        return None


def faixa_de_rank(perfil):
    r = (perfil or {}).get("rankedRank") or 0
    return "masters" if r >= 19 else "alto" if r >= 16 else "mitico" if r >= 13 else "todos"


pessoal_ = pessoal.Pessoal(ESTADO)
_perfis = {}            # tag -> (quando, perfil, a_atualizar)
_perfis_lock = threading.Lock()


def _atualizar_perfil(t):
    try:
        p = cliente.jogador(t)
        bl = None
        try:
            bl = em_cache("bl" + t, 5, lambda: cliente.batalhas(t))
        except ErroAPI:
            pass
        try:
            ev = pessoal_.mudanca_rank(t, p, bl)       # para as notificações dos amigos com o Trunfo
            if ev:
                log(f"rank: {ev['tag']} {ev['de']} -> {ev['para']}")
        except Exception:
            log(traceback.format_exc()[-300:])
        pessoal_.guardar_perfil(t, p)
        with _perfis_lock:
            _perfis[t] = (time.time(), p, False)
        try:
            novos_g = pessoal_.gratis_ver(t, p, bl)
            if novos_g:
                cache.pop("gratis", None)
        except Exception:
            log(traceback.format_exc()[-300:])
        # junta os jogos de Ranked desta pessoa ao histórico dela (para a mestria) e os colegas de equipa
        if bl:
            pessoal_.juntar(t, bl)
    except ErroAPI:
        with _perfis_lock:
            q, p, _ = _perfis.get(t, (0, None, False))
            _perfis[t] = (time.time() - 540, p, False)     # tenta outra vez daqui a ~1 min


def perfil_de(tag):
    """Conta de quem usa a app. Nunca faz esperar a leitura do draft: usa a cópia (memória ou disco) e atualiza
    em segundo plano a cada 10 min. Só na primeira vez de uma tag espera pela API."""
    if not tag:
        return None
    try:
        t = tag_limpa(tag)
    except ValueError:
        return None
    with _perfis_lock:
        q, p, a_atualizar = _perfis.get(t, (0, None, False))
        if p is None and q == 0:
            p = pessoal_.perfil_guardado(t)
            if p:
                _perfis[t] = (0.0, p, False)
        velho = time.time() - q > 600
        # atualiza em segundo plano: a cópia que já há (memória/disco) ou, depois de uma falha, tenta de novo
        if velho and not a_atualizar and (p is not None or q != 0):
            _perfis[t] = (q, p, True)
            threading.Thread(target=_atualizar_perfil, args=(t,), daemon=True, name="perfil").start()
            return p
    if p is None and q == 0:
        _atualizar_perfil(t)
        with _perfis_lock:
            p = _perfis.get(t, (0, None, False))[1]
    return p


def _juntar_historico(t):
    try:
        pessoal_.juntar(t, em_cache("bl" + t, 5, lambda: cliente.batalhas(t)))
    except Exception:
        pass


def mestria_de(tag):
    """Mestria de quem usa a app (histórico pessoal), comparada com o normal de cada brawler."""
    def f(m, mapa=None, modo=None):
        if not tag or not m:
            return {}
        try:
            t = tag_limpa(tag)
        except ValueError:
            return {}
        chave = ("mestria", t, id(m), mapa, modo)
        return em_cache(chave, 60, lambda: pessoal_.por_draft(t, m, mapa, modo))
    return f


def amigos_de(tag, gratis=None):
    """Os amigos com o Trunfo (já jogaram Ranked com esta pessoa): {tag: {"perfil", "mestria"}}. Só contas já guardadas: a
    leitura do draft nunca espera por isto."""
    def f():
        r = {}
        for t in sorted(pessoal_.amigos(tag))[:12]:
            p = pessoal_.perfil_guardado(tag_limpa(t))
            if p and p.get("name"):
                r[t] = {"perfil": dict(p, _gratis=gratis), "mestria": mestria_de(t)}
        return r
    try:
        return em_cache("amigos" + tag_limpa(tag), 120, f)
    except Exception:
        return {}


_classes = {"t": 0.0, "falhou": 0.0, "v": {}, "a_buscar": False}
_classes_lock = threading.Lock()
CLASSES_F = os.path.join(ESTADO, "classes.json")


def _buscar_classes():
    req = urllib.request.Request("https://api.brawlapi.com/v1/brawlers", headers={"User-Agent": "TrunfoBot/1.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        d = json.load(r)
    out = {}
    for b in d.get("list", []):
        c = (b.get("class") or {}).get("name")
        if c and c != "Unknown":
            out[int(b["id"])] = c
    return out


# brawlers novos que a BrawlAPI ainda não tem (classe das notas da Supercell); assim que ela os tiver, manda ela
CLASSES_NOVOS = {16000111: "Artillery", 16000112: "Marksman", 16000113: "Damage Dealer"}


def _atualizar_classes():
    try:
        v = _buscar_classes()
        if v:
            _classes.update(v=v, t=time.time())
            with open(CLASSES_F + ".novo", "w") as fh:
                json.dump(v, fh)
            os.replace(CLASSES_F + ".novo", CLASSES_F)
    except Exception:
        _classes["falhou"] = time.time()
    finally:
        _classes["a_buscar"] = False


def classes_brawlers():
    """Classe de cada brawler (tanque, assassino…) a partir da BrawlAPI (Brawlify), atualizada uma vez por dia.
    Nunca atrasa a leitura do draft: usa a cópia em disco e atualiza em segundo plano (falhou: tenta 15 min depois)."""
    agora = time.time()
    with _classes_lock:
        if not _classes["v"]:
            try:
                with open(CLASSES_F) as fh:
                    _classes["v"] = {int(k): v for k, v in json.load(fh).items()}
                _classes["t"] = os.path.getmtime(CLASSES_F)
            except (OSError, ValueError):
                pass
        velho = agora - _classes["t"] > 86400
        if velho and not _classes["a_buscar"] and agora - _classes["falhou"] > 900:
            _classes["a_buscar"] = True
            threading.Thread(target=_atualizar_classes, daemon=True, name="classes").start()
    return {**CLASSES_NOVOS, **_classes["v"]}


def mapas_ranked():
    """Nomes e ids dos mapas de Ranked: vêm das estatísticas (sem tocar na base); a base só serve no arranque."""
    motor_atual()
    if _motor.get("mapas"):
        return _motor["mapas"]

    def f():
        db = base.abrir(DB)
        try:
            return leitura.nomes_mapas(db)
        finally:
            db.close()
    return em_cache("mapas", 600, f)


def lista_brawlers():
    r = cliente.brawlers()
    _nomes_motor.update({int(b["id"]): b["name"] for b in r.get("items", [])})
    cls = classes_brawlers()        # o tipo com o nome que o jogo lhe dá na lista de escolha
    return [{"id": b["id"], "nome": b["name"], "classe": cls.get(int(b["id"])), "gadgets": b.get("gadgets", []), "starPowers": b.get("starPowers", []),
             "hyperCharges": b.get("hyperCharges", []), "gears": b.get("gears", [])} for b in r.get("items", [])]


noticias_ = noticias.Noticias(ESTADO, log)
notif_ = notificacoes.Notificacoes(ESTADO)
melhorias_ = melhorias.Melhorias(os.path.join(ESTADO, "dias"), log)


def melhorias_de(t, p, nomes):
    """O que subir a seguir nesta conta, no rank dela (None se ainda não há dados)."""
    m, _ = motor_atual(faixa_de_rank(p))
    if not m or not p.get("brawlers"):
        return None
    todos, _ = motor_atual("todos")
    return em_cache("mel" + t + str(sum(b.get("power", 0) * 9 + len(b.get("hyperCharges") or []) for b in p["brawlers"])), 900,
                    lambda: melhorias_.de(m, p, nomes, classes_brawlers(), todos.d if todos else None))


def mapas_novos(p):
    """Os mapas que entraram no Ranked nos últimos dias, com os melhores desta pessoa em cada um."""
    m, _ = motor_atual(faixa_de_rank(p))
    todos, _ = motor_atual("todos")
    out = []
    for i, desde in melhorias_.mapas_novos():
        x = ((todos.d if todos else {}).get("mapas") or {}).get(str(i))
        if m and x and i in m.linha:
            out.append({"id": i, "nome": x.get("nome"), "modo": x.get("modo"), "desde": desde,
                        "teus": melhorias.melhores_no_mapa(m, p, i)})
    return out[:3]


def nomes_brawlers():
    return {int(b["id"]): b["nome"] for b in em_cache_fundo("brawlers", 3600, lista_brawlers)}


def nomes_bonitos():
    """Os nomes para pôr a meio de frases: a API escreve tudo em maiúsculas (LARRY & LAWRIE, MR. P, 8-BIT)."""
    return {i: bonito(n) for i, n in nomes_brawlers().items()}


def bonito(n):
    return " ".join("-".join(x[:1].upper() + x[1:].lower() for x in p.split("-")) for p in (n or "").split(" "))


leitura.NOMES_DE = nomes_brawlers    # nomes nos textos do plano de jogo


def ciclo_noticias():
    """Buffs e nerfs oficiais: lê as notas de versão da Supercell de 3 em 3 horas."""
    time.sleep(120)
    while True:
        try:
            n = noticias_.atualizar(nomes_brawlers())
            if n:
                log(f"noticias: {n} mudanças novas de balanço")
        except Exception:
            log(traceback.format_exc()[-300:])
        time.sleep(3 * 3600)


def ciclo_gadgets():
    """O que cada gadget faz (wiki do Brawl Stars), renovado uma vez por semana: gadgets novos entram sozinhos."""
    time.sleep(300)
    while True:
        try:
            nb = nomes_brawlers()
            if gadgets.precisa_atualizar(ESTADO) or len(gadgets.carregar(ESTADO) or {}) < len(nb):
                gadgets.atualizar(nb, ESTADO, log)
        except Exception:
            log(traceback.format_exc()[-300:])
        time.sleep(6 * 3600)


_registados = {}


def registar(tag):
    """Esta tag usa o Trunfo. Em memória a cada pedido, no disco no máximo de 10 em 10 min."""
    try:
        t = tag_limpa(tag)
    except ValueError:
        return
    if time.time() - _registados.get(t, 0) > 600:
        _registados[t] = time.time()
        try:
            pessoal_.registar(t)
        except OSError:
            pass


def ciclo_amigos():
    """Perfis de quem usa o Trunfo pedidos de 10 em 10 min, mesmo com a app fechada: as subidas e descidas de
    rank chegam aos amigos sem depender de cada um abrir a app."""
    time.sleep(180)
    # quem já recebia notificações antes deste registo existir (um ficheiro por tag e aparelho) também conta
    try:
        pasta = os.path.join(ESTADO, "notif")
        for nome in os.listdir(pasta):
            if nome.endswith(".json") and time.time() - os.path.getmtime(os.path.join(pasta, nome)) < 14 * 86400:
                registar("#" + nome[:-5].split("-")[0])
    except OSError:
        pass
    while True:
        try:
            for t in sorted(pessoal_.utilizadores(14)):
                with _perfis_lock:
                    q = _perfis.get(t, (0, None, False))[0]
                if time.time() - q > 540:
                    _atualizar_perfil(t)
        except Exception:
            log(traceback.format_exc()[-300:])
        time.sleep(600)


def notificacoes_de(tag, disp=None):
    """Notificações novas para esta pessoa (dicas sobre ela e buffs/nerfs que lhe importam)."""
    t = tag_limpa(tag)
    registar(t)
    p = perfil_de(t)
    if not p:
        return []
    bl = {}
    try:
        bl = em_cache("bl" + t, 60, lambda: cliente.batalhas(t))
        pessoal_.juntar(t, bl)
    except ErroAPI:
        pass
    m, _ = motor_atual(faixa_de_rank(p))
    dados = dict(m.d) if m else {}
    if m and "dias" not in dados:
        mt, _ = motor_atual("todos")
        dados["dias"] = (mt.d if mt else {}).get("dias", {})
    try:
        nomes = nomes_bonitos()
    except ErroAPI:
        nomes = {}
    amigos = []
    try:
        ams = pessoal_.amigos(t)
        if ams:
            amigos = [e for e in pessoal_.eventos_rank(time.time() - 2 * 86400) if e.get("tag") in ams]
    except Exception:
        log(traceback.format_exc()[-300:])
    velha = idade_dados()
    if e_dono(t) and velha and velha > DADOS_VELHOS_H:
        return [{"id": "velho" + time.strftime("%Y%m%d"), "tipo": "dica", "ts": int(time.time()),
                 "titulo": "As estatísticas do Trunfo pararam",
                 "texto": f"Os dados têm {velha:.0f} horas (deviam ter 2). As sugestões continuam, mas com dados antigos."}]
    extra = {}
    try:
        extra = {"melhorias": melhorias_de(t, p, nomes), "mapas": mapas_novos(p)}
    except Exception:
        log(traceback.format_exc()[-300:])
    return notif_.gerar(t, p, pessoal_.historico(t), bl, dados, noticias_.todas(), nomes, disp=disp, amigos=amigos, extra=extra)


def novidades_de(tag):
    """O cartão do Trunfo fora do draft: o teu Ranked de hoje, os amigos, o que mudou nos teus brawlers e as
    mesmas novidades das notificações (sem as marcar como enviadas)."""
    t = tag_limpa(tag)
    p = perfil_de(t)
    if not p:
        return []
    try:
        nomes = nomes_bonitos()
    except ErroAPI:
        nomes = {}
    itens = []
    bl = {}
    try:
        bl = em_cache("bl" + t, 60, lambda: cliente.batalhas(t))
        pessoal_.juntar(t, bl)
    except ErroAPI:
        pass
    h = novidades.item_hoje(*novidades.ranked_hoje(bl, t), nomes)
    if h:
        itens.append(h)
    mel = None
    try:
        mel = melhorias_de(t, p, nomes)
        x = ((mel or {}).get("subir") or [None])[0]
        if x:
            itens.append({"tipo": "melhoria", "brawler": x["brawler"], "titulo": f"Sobe o {x['nome']} a seguir",
                          "texto": ("Já tens o hypercharge. " if x["hyper"] else "") + x["porque"]})
        for y in mapas_novos(p)[:1]:
            itens.append({"tipo": "mapa", "brawler": (y["teus"] or [None])[0], "titulo": f"Mapa novo: {y['nome']}",
                          "texto": "Os teus melhores lá: " + ", ".join(nomes.get(b, "?") for b in y["teus"]) + "."})
    except Exception:
        log(traceback.format_exc()[-300:])
    try:
        for f in sorted(pessoal_.amigos(t))[:4]:
            pf = perfil_de(f)
            if not pf:
                continue
            try:
                blf = em_cache("bl" + f.lstrip("#"), 300, lambda f=f: cliente.batalhas(f))
            except ErroAPI:
                blf = {}
            v, d, _ = novidades.ranked_hoje(blf, f)
            a = novidades.item_amigo(pf.get("name") or f, pf, v, d)
            if a:
                itens.append(a)
    except Exception:
        log(traceback.format_exc()[-300:])
    try:
        itens += novidades.mudancas_brawlers(os.path.join(ESTADO, "brawlers_vistos"), t, p, nomes)[:4]
    except Exception:
        log(traceback.format_exc()[-300:])
    try:
        m, _ = motor_atual(faixa_de_rank(p))
        dados = dict(m.d) if m else {}
        if m and "dias" not in dados:
            mt, _ = motor_atual("todos")
            dados["dias"] = (mt.d if mt else {}).get("dias", {})
        st = copy.deepcopy(notif_._estado(t) or {})
        st["ult"] = {}
        cand = notif_._candidatas(t, p, pessoal_.historico(t), bl, dados, noticias_.todas(), nomes, st,
                                  time.time(), False, mel)
        vistos = {i["titulo"] for i in itens}
        for c in cand:
            if c.get("titulo") in vistos or c.get("tipo") == "rank":
                continue
            itens.append({"tipo": c.get("tipo"), "titulo": c.get("titulo"), "texto": c.get("texto"),
                          "brawler": c.get("brawler")})
    except Exception:
        log(traceback.format_exc()[-300:])
    return itens[:10]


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

    def _limite(self, por_minuto, tipo=""):
        """Limite por IP e por tipo de pedido. A leitura do draft conta por sessão: amigos na mesma rede
        (o mesmo IP) a usar o modo equipa não se bloqueiam uns aos outros."""
        ip = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[0].strip()
        chave = f"{ip}|{tipo}"
        agora = time.time()
        lst = [t for t in pedidos_ip.get(chave, []) if agora - t < 60]
        lst.append(agora)
        pedidos_ip[chave] = lst
        if len(pedidos_ip) > 5000:
            pedidos_ip.clear()
        return len(lst) <= por_minuto

    def do_GET(self):
        caminho = self.path.split("?")[0].rstrip("/")
        try:
            if caminho in ("/api/saude", "/saude"):
                er = estado_recolha()
                recolha_viva = time.time() - er.get("t", 0) < 120
                return self._json({
                    "ok": True, **er, "recolha_viva": recolha_viva,
                    "visao": leitura.estado, "dados_ha_h": idade_dados(),
                    "dados_velhos": (idade_dados() or 0) > DADOS_VELHOS_H, "noticias": noticias_.estado,
                    "api_pedidos_supercell": cliente.pedidos, "api_erros_supercell": cliente.erros})
            if caminho.startswith("/api/notificacoes/"):
                if not self._limite(20, "notif"):
                    return self._json({"erro": "muitos pedidos"}, 429)
                try:
                    tag = tag_limpa(caminho.rsplit("/", 1)[1].replace("%23", ""))
                except ValueError:
                    return self._json({"erro": "tag inválida"}, 400)
                try:
                    disp = (self.headers.get("X-Disp") or "").lower()[:40] or None
                    return self._json({"notificacoes": notificacoes_de(tag, disp)})
                except Exception:
                    log(traceback.format_exc()[-400:])
                    return self._json({"notificacoes": []})
            if caminho.startswith("/api/melhorias/"):
                if not self._limite(20, "melho"):
                    return self._json({"erro": "muitos pedidos"}, 429)
                try:
                    tag = tag_limpa(caminho.rsplit("/", 1)[1].replace("%23", ""))
                except ValueError:
                    return self._json({"erro": "tag inválida"}, 400)
                try:
                    p = perfil_de(tag)
                    r = melhorias_de(tag, p, nomes_bonitos()) if p else None
                    return self._json({k: v for k, v in (r or {}).items() if k != "em100"} or {"erro": "sem dados"})
                except Exception:
                    log(traceback.format_exc()[-400:])
                    return self._json({"erro": "sem dados"})
            if caminho.startswith("/api/novidades/"):
                if not self._limite(20, "novid"):
                    return self._json({"erro": "muitos pedidos"}, 429)
                try:
                    tag = tag_limpa(caminho.rsplit("/", 1)[1].replace("%23", ""))
                except ValueError:
                    return self._json({"erro": "tag inválida"}, 400)
                try:
                    return self._json({"itens": novidades_de(tag)})
                except Exception:
                    log(traceback.format_exc()[-400:])
                    return self._json({"itens": []})
            if caminho == "/api/balanco":
                return self._json({"mudancas": noticias_.todas()[-80:], "estado": noticias_.estado})
            if caminho.startswith("/api/resumo/"):
                if not self._limite(90, "resumo"):
                    return self._json({"erro": "muitos pedidos"}, 429)
                try:
                    tag = tag_limpa(caminho.rsplit("/", 1)[1].replace("%23", ""))
                except ValueError:
                    return self._json({"erro": "tag inválida"}, 400)
                q = dict(x.split("=", 1) for x in (self.path.split("?", 1)[1] if "?" in self.path else "").split("&") if "=" in x)
                try:
                    desde = float(q.get("desde") or 0)
                    eu = int(q["eu"]) if q.get("eu") else None
                    prev = float(q["prev"]) if q.get("prev") else None
                except ValueError:
                    desde, eu, prev = 0.0, None, None
                try:
                    # o battlelog só mostra o jogo ~1 min depois do fim (medido: 7 a 140 s): pede-se com frequência
                    log_b = em_cache("bl" + tag, 5, lambda: cliente.batalhas(tag))
                except ErroAPI as e:
                    return self._json({"erro": e.motivo or "erro", "estado": e.estado}, 404 if e.estado == 404 else 502)
                registar(tag)
                try:
                    pessoal_.juntar(tag, log_b)       # o histórico de cada pessoa cresce enquanto usa a app
                except Exception:
                    log(traceback.format_exc()[-300:])
                m, _ = motor_atual("todos")
                desemp = (m.d.get("desempenho") if m else None) or {}
                try:
                    r = resumo.resumir(log_b, tag, desde, desemp, classes_brawlers(), eu, prev)
                except Exception:
                    log(traceback.format_exc()[-400:])
                    r = {"pronto": False}          # uma batalha estranha nunca deixa a app sem resposta
                if r.get("pronto") and r.get("mapa"):
                    try:
                        leitura.aprender_mapa(tag, r["mapa"])   # nome do mapa no draft (noutra língua) = este
                    except Exception:
                        log(traceback.format_exc()[-300:])
                if r.get("pronto"):
                    try:
                        # os 6 brawlers do jogo: um retrato do draft que ficou por reconhecer (skin) aprende-se
                        n_ap = leitura.aprender_picks(tag, [p.get("brawler") for p in r.get("nossos") or []],
                                                      [p.get("brawler") for p in r.get("deles") or []], r.get("tempo"))
                        if n_ap:
                            log(f"aprendidos {n_ap} retratos novos (skins) com o jogo de {tag[:4]}")
                    except Exception:
                        log(traceback.format_exc()[-300:])
                return self._json(r)
            if caminho == "/api/sonda":
                return self._json(em_cache("sonda", 60, sonda))
            if caminho == "/api/brawlers":
                return self._json(em_cache("brawlers", 3600, lista_brawlers), cache_s=3600)
            if caminho.startswith("/api/jogador/"):
                if not self._limite(30, "jogador"):
                    return self._json({"erro": "muitos pedidos"}, 429)
                try:
                    tag = tag_limpa(caminho.rsplit("/", 1)[1].replace("%23", ""))
                except ValueError:
                    return self._json({"erro": "tag inválida"}, 400)
                try:
                    p = em_cache("j" + tag, 120, lambda: cliente.jogador(tag))
                    pessoal_.guardar_perfil(tag, p)
                    with _perfis_lock:
                        _perfis[tag] = (time.time(), p, False)
                    threading.Thread(target=lambda: _juntar_historico(tag), daemon=True).start()
                    return self._json(p, cache_s=60)
                except ErroAPI as e:
                    guardado = pessoal_.perfil_guardado(tag) if e.estado != 404 else None
                    if guardado:
                        return self._json({**guardado, "copia": True})   # a API falhou: a última cópia da conta
                    return self._json({"erro": e.motivo or "erro", "estado": e.estado},
                                      404 if e.estado == 404 else 502)
            if caminho.startswith("/api/procurar"):
                # procurar o perfil pelo nome (índice dos nomes vistos nas batalhas de Ranked)
                if not self._limite(40, "procurar"):
                    return self._json({"erro": "muitos pedidos"}, 429)
                q = urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "").get("q", [""])[0][:40]
                try:
                    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
                    try:
                        return self._json({"resultados": base.procurar_nomes(db, q)})
                    finally:
                        db.close()
                except sqlite3.Error:
                    return self._json({"resultados": []})
            if caminho.startswith(("/api/img/", "/api/rank/", "/api/icone/", "/api/item/")):
                # imagens da cópia local do CDN público da Brawlify: retrato do brawler, ícone do rank (1-22),
                # ícone de perfil
                bid = caminho.rsplit("/", 1)[1].split(".")[0]
                if not bid.isdigit():
                    return self._json({"erro": "id inválido"}, 400)
                if caminho.startswith("/api/rank/"):
                    f = os.path.join(leitura.CDN, "ranked", "tiered", str(58000000 + max(0, min(21, int(bid) - 1))) + ".png")
                elif caminho.startswith("/api/icone/"):
                    f = os.path.join(leitura.CDN, "profile-icons", "regular", bid + ".png")
                elif caminho.startswith("/api/item/"):
                    # gadget, star power ou gear, pelo id
                    # (com a moldura do jogo; as versões sem moldura não existem para os brawlers mais novos)
                    f = next((c for c in (os.path.join(leitura.CDN, "gadgets", "regular", bid + ".png"),
                                          os.path.join(leitura.CDN, "star-powers", "regular", bid + ".png"),
                                          os.path.join(leitura.CDN, "gadgets", "borderless", bid + ".png"),
                                          os.path.join(leitura.CDN, "star-powers", "borderless", bid + ".png"),
                                          os.path.join(leitura.CDN, "gears", "regular", bid + ".png")) if os.path.isfile(c)), "")
                else:
                    f = os.path.join(leitura.CDN, "brawlers", "borderless", bid + ".png")
                if not os.path.isfile(f):
                    return self._json({"erro": "não existe"}, 404)
                with open(f, "rb") as fh:
                    corpo = fh.read()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "max-age=604800")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)
                return
            if caminho == "/api/dados":
                if not os.path.exists(DADOS):
                    return self._json({"erro": "ainda a calcular"}, 503)
                with open(DADOS, "rb") as f:
                    corpo = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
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
        if caminho == "/api/ler":
            return self._ler()
        try:
            if caminho != "/api/recomendar":
                return self._json({"erro": "não existe"}, 404)
            if not self._limite(120, "recomendar"):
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


DIAG = os.path.join(ESTADO, "diag")


def _cab_sem_nomes(t):
    """Cabeçalho do draft com as palavras do jogo e o tempo; tudo o resto (nomes de jogadores) passa a "*"."""
    if not t:
        return None
    out = []
    for w in re.sub(r"[^A-Z0-9 ]", " ", t.upper()).split():
        jogo = re.fullmatch(r"(?:BAN|A|BRAWLER|YOUR|PICK|TURN|TIME|TO)+", w)
        out.append(w if (jogo or w.isdigit() or re.fullmatch(r"\d{1,3}S", w)) else "*")
    return " ".join(out)[:40]
# capturas do ecrã só de quem é dono do Trunfo: as dos amigos (com os nomes deles e dos colegas) não ficam
# guardadas; deles fica só a linha de texto (fase, ids dos brawlers, tempos), sem imagem
DONOS_CAPTURAS = {t.strip().upper() for t in os.environ.get("BRAWL_DONOS", "").split(",") if t.strip()}
DONO_RESUMO = "c243cfcb42882296566492eb5be487a0a3747f15e35d1544adf6a016c69d9d36"      # o resumo da tag do dono (este repositório é público)


def e_dono(tag):
    t = "#" + (tag or "").strip().lstrip("#").upper()
    return t in DONOS_CAPTURAS or hashlib.sha256(t.encode()).hexdigest() == DONO_RESUMO


_diag = {"n": {}, "limpo": 0}


def _so_o_draft(lt, jpeg):
    """O painel do draft recortado da captura, ou None se esta imagem não for, com certeza, o draft do jogo à vista (o
    "VS", o painel e o relógio lidos nela). O resto do ecrã nunca se guarda: a 24/12 uma captura feita ao sair do jogo
    apanhou uma conversa aberta por cima."""
    geo = lt.get("geo")
    if not (lt.get("draft") and geo and len(geo) == 3 and lt.get("tempo") is not None and (lt.get("ancora") or 0) >= 0.8) \
            or lt.get("oculto") or lt.get("coberto") or lt.get("prep"):
        return None
    import cv2
    import numpy as np
    from visao import VS_REF
    img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    f = float(geo[0])
    x, y = geo[1] - VS_REF[0] * f, geo[2] - VS_REF[1] * f
    p = img[max(0, int(y)):max(0, int(y + 1159 * f)), max(0, int(x)):max(0, int(x + 925 * f))]
    if p.size == 0:
        return None
    return cv2.imencode(".jpg", p, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def diagnostico(sid, tag, r, jpeg, medida=None):
    """Registo de cada leitura do draft (para ver depois o que a app leu se algo falhar). Guarda 1 em cada 10
    capturas do draft, só o painel. Apaga tudo ao fim de 3 dias."""
    lt = r.get("leitura") or {}
    os.makedirs(DIAG, exist_ok=True)
    agora = time.time()
    if not (lt.get("draft") or lt.get("prep")):
        # leitura inteira que não deu draft (a sonda achou que sim): só números, para ver noutros telemóveis se a
        # âncora do "VS" fica abaixo do limite (a app depois espaça as sondas e o draft fica quase sem leituras)
        with open(os.path.join(DIAG, time.strftime("%Y%m%d") + ".jsonl"), "a") as f:
            f.write(json.dumps({"t": int(agora), "s": sid[:8], "tag": (tag or "")[:12], "draft": False,
                                "ancora": lt.get("ancora"), "painel": lt.get("painel"), "ms": r.get("ms_leitura"),
                                "fim": r.get("fim"), "rec": r.get("recuperado"), "erro": r.get("erro"), "cartao": r.get("cartao")}) + "\n")
        return
    linha = {"t": int(agora), "s": sid[:8], "tag": (tag or "")[:12], "fase": lt.get("fase"), "mapa": lt.get("mapa"),
             "prep": bool(lt.get("prep")), "nossos": [x.get("brawler") for x in lt.get("nossos") or []],
             "deles": [x.get("brawler") for x in lt.get("deles") or []], "eu": r.get("eu_linha"),
             "plano": bool(r.get("plano")), "falta": r.get("falta"),
             "banir": [x.get("brawler") for x in (r.get("banir") or [])[:3]], "tempo": lt.get("tempo"), "para_ti": [x.get("brawler") for x in (r.get("para_ti") or [])[:2]],
             "notas": [x.get("avaliacao") for x in (r.get("para_ti") or [])[:3]],
             "ms": r.get("ms_total") or r.get("ms_leitura"), "erro": r.get("erro"), "ancora": lt.get("ancora"),
             "simultaneo": bool(r.get("simultaneo")), "amigos": len(r.get("amigos") or []),
             "equipa": len(r.get("equipa") or []),
             # para perceber falhas noutros telemóveis sem guardar imagens: cabeçalho só com as palavras do jogo (os
             # nomes dos jogadores ficam "*"), números dos picks, vistos, painel e "VS" tapado
             "cab": _cab_sem_nomes(lt.get("cabecalho")), "nums": lt.get("numeros"), "slots": lt.get("slots_nos"),
             "sp": lt.get("somos_primeiros"), "tn": sum(1 for x in lt.get("trancados_nos") or [] if x),
             "td": sum(1 for x in lt.get("trancados_deles") or [] if x), "br": bool(lt.get("bans_revelados")),
             "oculto": bool(lt.get("oculto")), "painel": lt.get("painel"), "fv": bool(lt.get("fase_visual")),
             "cartao": r.get("cartao"), "coberto": bool(lt.get("coberto")), "igual": lt.get("igual"), "rec": r.get("recuperado"), "geo": lt.get("geo"),
             "w": lt.get("largura"), "nb": lt.get("nome_bate"), "tap": lt.get("tapados"), "pede": bool(r.get("espreitar"))}
    # o que a leitura anterior custou do lado do telemóvel, em ms: preparar a imagem, ida e volta, servidor e, quando
    # começou a minha vez, desde que ela se viu até a sugestão ficar pronta (só números)
    if re.fullmatch(r"-?\d{1,6}(,-?\d{1,6}){3}", medida or ""):
        linha["tel"] = [int(x) for x in medida.split(",")]
    if not lt.get("mapa"):
        # mapa por ler: o texto lido no sítio do título e o ícone do modo (nada de pessoal: só o título do mapa)
        linha.update(mt=(lt.get("mapa_texto") or "")[:24], mi=lt.get("modo_icone"))
    with open(os.path.join(DIAG, time.strftime("%Y%m%d") + ".jsonl"), "a") as f:
        f.write(json.dumps(linha) + "\n")
    n = _diag["n"].get(sid, 0) + 1
    _diag["n"][sid] = n
    dono = e_dono(tag)
    if dono and n % 10 == 1:
        painel = _so_o_draft(lt, jpeg)
        if painel is not None:
            with open(os.path.join(DIAG, f"{time.strftime('%Y%m%d-%H%M%S')}-{sid[:8]}-{n}.jpg"), "wb") as f:
                f.write(painel)
    if agora - _diag["limpo"] > 3600:
        _diag["limpo"] = agora
        if len(_diag["n"]) > 500:
            _diag["n"].clear()
        for nome in os.listdir(DIAG):
            c = os.path.join(DIAG, nome)
            if agora - os.path.getmtime(c) > 3 * 86400:
                os.remove(c)


def diagnostico_sonda(sid, mov, v):
    """1 em cada 15 sondas: as diferenças de movimento que a app mediu (para afinar o "ecrã parado")."""
    n = _diag["n"].get("m" + sid, 0) + 1
    _diag["n"]["m" + sid] = n
    if n % 15 != 1:
        return
    os.makedirs(DIAG, exist_ok=True)
    with open(os.path.join(DIAG, time.strftime("%Y%m%d") + ".jsonl"), "a") as f:
        f.write(json.dumps({"t": int(time.time()), "s": sid[:8], "mov": mov, "ancora": round(v, 2)}) + "\n")


def _inteiro(t):
    return int(t) if t and re.fullmatch(r"\d{1,15}", t) else None


def _ler_pedido(self):
    """POST /api/ler: corpo = captura JPEG; cabeçalhos X-Sessao (id do draft na app) e X-Tag."""
    try:
        import cv2
        import numpy as np
        if not self._limite(240, "ler|" + (self.headers.get("X-Sessao") or "anon")[:64]):
            return self._json({"erro": "muitos pedidos"}, 429)
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 2_000_000:
            return self._json({"erro": "imagem inválida"}, 400)
        dados = self.rfile.read(n)
        img = cv2.imdecode(np.frombuffer(dados, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return self._json({"erro": "imagem inválida"}, 400)
        sonda = self.headers.get("X-Sonda")
        if not sonda:
            _ultima_leitura[0] = time.time()
            # a app manda 540 px de altura e só a parte esquerda; uma imagem maior (outra versão, outro aparelho)
            # é reduzida e cortada aqui, para uma leitura nunca demorar segundos
            h, w = img.shape[:2]
            if h > 800:
                img = cv2.resize(img, (max(1, int(w * 540 / h)), 540), interpolation=cv2.INTER_AREA)
                h, w = img.shape[:2]
            if w > int(h * 1.4):
                img = img[:, :int(h * 1.32)]
        if sonda:
            # fora do draft a app só manda a zona do "VS" em pequeno (~5 KB): poupa dados móveis
            l = leitura._leitor["l"]
            if not l:
                return self._json({"leitura": {"draft": False, "sonda": True}, "erro": "a preparar"})
            try:
                alt = float(sonda)
            except ValueError:
                return self._json({"erro": "sonda inválida"}, 400)
            if not (50 <= alt <= 4000) or img.shape[0] > 3000 or img.shape[1] > 3000:
                return self._json({"erro": "sonda inválida"}, 400)
            v = l.sonda(img, alt)
            mov = (self.headers.get("X-Mov") or "")[:40]
            if mov:
                diagnostico_sonda(self.headers.get("X-Sessao") or "", mov, v)
            # 0,74: nos ecrãs fora do draft a sonda chega a 0,6-0,7 e no draft dá 0,8-1,0 (medido a 8/12 em 327 sondas).
            # Com 0,62, um ecrã do lobby passava por draft, a leitura inteira dizia que não e a app esperava até 80 s
            # antes de voltar a confirmar: o draft seguinte só se começava a ler a meio dos picks
            return self._json({"leitura": {"draft": v >= 0.74, "sonda": True, "ancora": round(v, 2)}})
        sid = (self.headers.get("X-Sessao") or "anon")[:64]
        if self.headers.get("X-Tag"):
            registar(self.headers.get("X-Tag"))
        perfil = perfil_de(self.headers.get("X-Tag"))
        if perfil:
            # os brawlers grátis do Ranked desta temporada também são teus (nível máximo para todos)
            gratis = em_cache("gratis", 300, pessoal_.gratis)
            perfil = dict(perfil, _gratis=gratis, _amigos=amigos_de(self.headers.get("X-Tag"), gratis))
        cartao = None
        try:
            cartao = [int(x) for x in (self.headers.get("X-Cartao") or "").split(",")[:4]]
            cartao = cartao if len(cartao) == 4 else None
        except ValueError:
            cartao = None
        # o cartão nas medidas desta imagem (apps desde a 1.0.54): o que ele tapa não se lê, e pede-se para espreitar por baixo
        try:
            tapa = [int(x) for x in (self.headers.get("X-Tapa") or "").split(",")[:4]]
            tapa = tapa if len(tapa) == 4 and tapa[2] > 0 and tapa[3] > 0 else None
        except ValueError:
            tapa = None
        r = leitura.ler(img, sid, mapas_ranked(), lambda fx: motor_atual(fx)[0], perfil, faixa_de_rank, classes_brawlers(),
                        mestria_de(self.headers.get("X-Tag")), cartao, tapa,
                        self.headers.get("X-Toque") == "1", self.headers.get("X-Espreita") == "1", _inteiro(self.headers.get("X-Quadro")))
        if isinstance(r, dict) and _motor["meta"].get("batalhas"):
            r = dict(r, batalhas=_motor["meta"]["batalhas"])
        try:
            diagnostico(sid, self.headers.get("X-Tag"), r, dados, self.headers.get("X-Medida"))
        except Exception:
            log(traceback.format_exc()[-300:])
        return self._json(r)
    except Exception:
        log(traceback.format_exc())
        return self._json({"erro": "interno"}, 500)


H._ler = _ler_pedido


SESSOES_F = os.path.join(ESTADO, "sessoes.bin")


def _parar(*_):
    """O servidor vai reiniciar (uma atualização): os drafts a meio continuam onde estavam quando voltar."""
    try:
        n = leitura.guardar_sessoes(SESSOES_F)
        log(f"a reiniciar: {n} drafts guardados")
    except Exception:
        log(traceback.format_exc()[-300:])
    os._exit(0)


def main():
    signal.signal(signal.SIGTERM, _parar)
    n = leitura.repor_sessoes(SESSOES_F)
    if n:
        log(f"{n} drafts a continuar depois do reinício")
    threading.Thread(target=leitura.preparar, args=(log,), daemon=True, name="visao").start()
    threading.Thread(target=ciclo_noticias, daemon=True, name="noticias").start()
    threading.Thread(target=ciclo_gadgets, daemon=True, name="gadgets").start()
    threading.Thread(target=ciclo_amigos, daemon=True, name="amigos").start()
    classes_brawlers()      # começa a buscar as classes em segundo plano
    threading.Thread(target=motor_atual, daemon=True, name="motor").start()      # pronto antes do 1.º draft
    srv = ThreadingHTTPServer(("127.0.0.1", PORTA), H)
    srv.daemon_threads = True
    log(f"brawl-srv na porta {PORTA}; token={'sim' if cliente.token else 'NÃO'}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
