"""Junta a leitura do ecrã (visao.py) ao motor de draft (motor.py) para a app.

- Mantém uma cópia das imagens dos brawlers (repositório público Brawlify/CDN no GitHub, só a pasta
  brawlers), atualizada todos os dias: brawlers novos entram sozinhos.
- Guarda uma sessão por draft (o que já foi lido não se volta a ler).
- Devolve a leitura e as recomendações para o momento do draft (bans, picks para ti, para os colegas).
"""
import json
import os
import re

import builds
import equipa
import plano as plano_mod
import subprocess
import threading
import time
import traceback

ESTADO = os.environ.get("BRAWL_ESTADO", "/var/lib/brawl-srv")
CDN = os.path.join(ESTADO, "cdn")
CDN_REPO = "https://github.com/Brawlify/CDN"

estado = {"pronto": False, "erro": "", "cdn_atualizado": 0, "brawlers": 0}
_leitor = {"l": None}
_sessoes = {}
_lock = threading.Lock()


def _git(*args, cwd=None, timeout=600):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)


def atualizar_cdn():
    """Clona ou atualiza a cópia das imagens (brawlers, ranks e ícones de perfil)."""
    if not os.path.isdir(os.path.join(CDN, ".git")):
        _git("clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", CDN_REPO, CDN)
    else:
        _git("fetch", "-q", "--depth", "1", "origin", cwd=CDN)
        _git("reset", "-q", "--hard", "FETCH_HEAD", cwd=CDN)
    # retratos dos brawlers, ícones de rank e ícones de perfil (para a app)
    _git("sparse-checkout", "set", "brawlers", "ranked", "profile-icons", "gadgets", "star-powers", "gears", cwd=CDN)
    estado["cdn_atualizado"] = int(time.time())


def preparar(log=print):
    """Corre em segundo plano: imagens, calibração e leitor. Repete a atualização todos os dias."""
    import visao
    while True:
        try:
            atualizar_cdn()
            rec = visao.Recursos(CDN, os.path.join(ESTADO, "visao"))
            n = rec.preparar_tudo()
            _leitor["l"] = visao.Leitor(rec)
            estado.update(pronto=True, erro="", brawlers=len(rec.port), calibrados_agora=n)
            log(f"visão pronta: {len(rec.port)} brawlers ({n} calibrados agora)")
        except Exception:
            estado["erro"] = traceback.format_exc()[-500:]
            log(estado["erro"])
            time.sleep(600)
            continue
        time.sleep(24 * 3600)


def nomes_mapas(db):
    """Nomes e ids dos mapas que aparecem no Ranked (da base de batalhas)."""
    r = {}
    for mapa_id, mapa, modo in db.execute(
            "SELECT mapa_id, mapa, modo FROM batalhas WHERE ranked=1 AND mapa IS NOT NULL "
            "AND ts > ? GROUP BY mapa_id", (time.time() - 30 * 86400,)):
        r[mapa] = (mapa_id, modo)
    return r


def _sessao(sid):
    agora = time.time()
    with _lock:
        for k in [k for k, v in _sessoes.items() if agora - v["_visto"] > 900]:
            _sessoes.pop(k, None)
        s = _sessoes.setdefault(sid, {"_visto": agora})
        s["_visto"] = agora
        return s


def _novo_draft(s, leitura):
    """Começou outro draft? (voltou a fase de bans depois de já haver picks, ou mudou o mapa)."""
    tinha_picks = any(x.get("brawler") for x in s.get("_ultima", {}).get("nossos", []) + s.get("_ultima", {}).get("deles", []))
    if leitura.get("fase") == "ban" and tinha_picks:
        return True
    return False


def _build(motor_de, perfil, s):
    """Build para o meu pick (gadget, star power, gears), só com o que tenho desbloqueado."""
    ctx = s.get("_ctx") or {}
    eu = ctx.get("eu")
    if eu is None:
        return None
    b = ((s.get("_picks") or {}).get("nossos") or [None] * 3)[eu]
    mt = motor_de("todos") if b else None
    if not mt:
        return None
    pb = next((x for x in (perfil or {}).get("brawlers", []) if x.get("id") == b), None) if perfil else None
    r = builds.recomendar(mt.d, b, ctx.get("modo"), pb)
    if r:
        r["brawler"] = b
    return r or None


def _juntar_build(out, motor_de, perfil, s):
    bld = _build(motor_de, perfil, s)
    if bld:
        out["build"] = bld
        if out.get("plano"):
            out["plano"]["build"] = bld


def _plano_com_picks(m, s, classes):
    """Plano de jogo com o último pick lido em cada lugar da sessão. Precisa do meu pick (ou dos 3 nossos)
    e de pelo menos 1 inimigo; com menos picks lidos, o plano fica só com o que se sabe."""
    pk = s.get("_picks") or {}
    ctx = s.get("_ctx") or {}
    linhas_b = pk.get("nossos") or [None] * 3
    deles = [b for b in (pk.get("deles") or []) if b]
    eu = ctx.get("eu")
    nossos = [b for b in linhas_b if b]
    if not deles or (len(nossos) < 3 and (eu is None or not linhas_b[eu])):
        return None
    return plano_mod.plano(m, ctx.get("mapa_id"), ctx.get("modo"), nossos, deles, classes or {}, eu,
                           [i for i, b in enumerate(linhas_b) if b])


def ler(img, sid, mapas, motor_de, perfil, faixa_de_rank, classes=None, mestria_de=None):
    """img: captura (BGR). mapas: {nome: (id, modo)}. motor_de(faixa) -> Motor. perfil: dict da API ou None.
    mestria_de(motor) -> {brawler: [delta, vitórias, jogos]} do histórico de quem usa a app (opcional)."""
    l = _leitor["l"]
    if not l:
        return {"erro": "a preparar", "estado": estado}
    s = _sessao(sid)
    t0 = time.time()
    leitura = l.ler(img, list(mapas), s)
    if leitura.get("draft") and _novo_draft(s, leitura):
        s.clear()
        s["_visto"] = time.time()
        leitura = l.ler(img, list(mapas), s)
    s["_ultima"] = leitura
    out = {"leitura": leitura, "ms_leitura": round((time.time() - t0) * 1000)}
    if not leitura.get("draft"):
        # o jogo salta para o FINAL PREPARATION logo a seguir ao último pick: aí vai o plano final, feito com o
        # último pick lido em cada lugar (mesmo que o 6.º não tenha chegado a ser lido no ecrã do draft)
        if s.get("_draft_t") and time.time() - s["_draft_t"] < 120 and s.get("_ctx") and l.prep(img):
            leitura["prep"] = True
            m = motor_de(s["_ctx"]["faixa"])
            if m:
                out["plano"] = _plano_com_picks(m, s, classes)
                out["eu_linha"] = s["_ctx"]["eu"]
                _juntar_build(out, motor_de, perfil, s)
        return out
    s["_draft_t"] = time.time()
    # jogo noutra língua: o cabeçalho tem texto mas nenhuma das palavras que o Trunfo conhece (BAN, PICK, TURN)
    cab = re.sub(r"[^A-Z]", "", (leitura.get("cabecalho") or "").upper())
    s["_sem_fase"] = s.get("_sem_fase", 0) + 1 if (not leitura.get("fase") and len(cab) >= 6) else 0
    if s["_sem_fase"] >= 4:
        out["aviso"] = "lingua"
    # último brawler lido em cada lugar: tapa falhas de leitura (bolhas do quick chat por cima, animações)
    pk = s.setdefault("_picks", {"nossos": [None] * 3, "deles": [None] * 3})
    for k in ("nossos", "deles"):
        for i, x in enumerate((leitura.get(k) or [])[:3]):
            if x.get("brawler"):
                pk[k][i] = x["brawler"]
    mapa_id, modo = mapas.get(leitura.get("mapa"), (None, None))
    faixa = faixa_de_rank(perfil)
    m = motor_de(faixa)
    if not m:
        out["erro"] = "estatísticas ainda a calcular"
        return out
    picks_linhas = [x.get("brawler") for x in leitura.get("nossos", [])]
    nossos = [b for b in picks_linhas if b]
    deles = [x["brawler"] for x in leitura.get("deles", []) if x.get("brawler")]
    bans = [b for b in (leitura.get("bans_nossos") or []) + (leitura.get("bans_deles") or []) if b]
    meus = None
    if perfil:
        meus = [b["id"] for b in perfil.get("brawlers", []) if b.get("power", 0) >= 11]
    mestria = mestria_de(m) if (mestria_de and perfil) else {}
    base = {"mapa_id": mapa_id, "modo": modo, "nossos": nossos, "deles": deles, "bans": bans,
            "somos_primeiros": bool(leitura.get("somos_primeiros"))}
    # quem sou eu na equipa e quem mais está a usar o Trunfo neste draft
    nomes = leitura.get("nomes") or []
    membros, eu = equipa.ligar(sid, leitura.get("mapa"), nomes, (perfil or {}).get("name"), meus) if perfil else ([], None)
    out["eu_linha"] = eu
    s["_ctx"] = {"mapa_id": mapa_id, "modo": modo, "faixa": faixa, "eu": eu if eu is not None else s.get("_ctx", {}).get("eu")}
    if eu is not None:
        slots = [1, 4, 5] if base["somos_primeiros"] else [2, 3, 6]
        base["meu_slot"] = slots[eu]
        out["meu_slot"] = slots[eu]
    if leitura.get("fase") == "ban":
        out["banir"] = m.recomendar({**base, "fase": "ban"}, 5)
        out["os_teus_melhores"] = m.recomendar({**base, "meus": meus, "mestria": mestria}, 3) if meus else []
    else:
        # os picks que o plano de equipa dá aos amigos que escolhem antes de mim contam como já feitos
        out["equipa"] = equipa.plano_equipa(m, base, membros, picks_linhas, leitura.get("fase"), []) if len(membros) > 1 else []
        aliados = list(nossos)
        for p in out["equipa"]:
            if p.get("pick") and not p.get("feito") and p["linha"] != eu and (eu is None or p["linha"] < eu):
                aliados.append(p["pick"])
        mine = {**base, "nossos": aliados}
        out["para_ti"] = m.recomendar({**mine, "meus": meus, "mestria": mestria}, 5) if meus else m.recomendar(mine, 5)
        out["para_colegas"] = m.recomendar(mine, 3)
        if sum(1 for b in pk["nossos"] if b) == 3 and sum(1 for b in pk["deles"] if b) == 3:   # os 6 picks feitos
            out["plano"] = _plano_com_picks(m, s, classes)
        _juntar_build(out, motor_de, perfil, s)
    if leitura.get("fase") == "ban" and len(membros) > 1:
        out["equipa"] = equipa.plano_equipa(m, base, membros, picks_linhas, "ban", out["banir"])
    out["amigos"] = [x["nome"] for x in membros if x.get("sid") != sid]
    out["mapa_id"] = mapa_id
    out["faixa"] = faixa
    out["ms_total"] = round((time.time() - t0) * 1000)
    return out
