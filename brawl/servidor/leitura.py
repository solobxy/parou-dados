"""Junta a leitura do ecrã (visao.py) ao motor de draft (motor.py) para a app.

- Mantém uma cópia das imagens dos brawlers (repositório público Brawlify/CDN no GitHub, só a pasta
  brawlers), atualizada todos os dias: brawlers novos entram sozinhos.
- Guarda uma sessão por draft (o que já foi lido não se volta a ler).
- Devolve a leitura e as recomendações para o momento do draft (bans, picks para ti, para os colegas).
"""
import copy
import difflib
import json
import os
import pickle
import re
import unicodedata

import builds
import motor as motor_draft
import comentario
import ecra
import equipa
import compacto
import ordem
import plano as plano_mod
import gadgets as gadgets_mod
import subprocess
import threading
import time
import traceback

ESTADO = os.environ.get("BRAWL_ESTADO", "/var/lib/brawl-srv")
CDN = os.path.join(ESTADO, "cdn")
CDN_REPO = "https://github.com/Brawlify/CDN"

MODOS_NOME = {"gemGrab": "Gem Grab", "brawlBall": "Brawl Ball", "heist": "Heist", "bounty": "Bounty",
              "hotZone": "Hot Zone", "knockout": "Knockout"}

estado = {"pronto": False, "erro": "", "cdn_atualizado": 0, "brawlers": 0}
_leitor = {"l": None}
_sessoes = {}
_lock = threading.Lock()
_lock_sessao = {}      # uma leitura de cada vez por sessão (se a app desistir e reenviar, não se pisam)
_geo_tag = {}          # tag -> posição do "VS" no último draft lido desse aparelho (escala, sítio, altura, hora)
_ultimo = {}           # tag -> retratos dos picks confirmados no último draft e o que se leu (para aprender skins)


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
    _git("sparse-checkout", "set", "brawlers", "ranked", "profile-icons", "gadgets", "star-powers", "gears",
         "game-modes", cwd=CDN)
    estado["cdn_atualizado"] = int(time.time())


def preparar(log=print):
    """Corre em segundo plano: imagens, calibração e leitor. Repete a atualização todos os dias."""
    import visao
    primeira = os.path.isdir(os.path.join(CDN, "brawlers"))      # já há imagens: lê-se já com elas e atualiza-se a seguir
    while True:
        try:
            if not primeira:
                atualizar_cdn()
            rec = visao.Recursos(CDN, os.path.join(ESTADO, "visao"))
            n = rec.preparar_tudo()
            lt = visao.Leitor(rec)
            aquecidos = lt.aquecer()          # antes de entrar ao serviço: o 1.º draft já é rápido
            _leitor["l"] = lt
            estado.update(pronto=True, erro="", brawlers=len(rec.port), calibrados_agora=n, aquecidos=aquecidos)
            log(f"visão pronta: {len(rec.port)} brawlers ({n} calibrados agora)")
        except Exception:
            estado["erro"] = traceback.format_exc()[-500:]
            log(estado["erro"])
            primeira = False
            time.sleep(600)
            continue
        if primeira:
            # (o servidor acabou de arrancar e há quem esteja a meio de um draft: esperar pela rede eram 5 a 15 s sem ler)
            primeira = False
            time.sleep(60)
            continue
        time.sleep(24 * 3600)


def nomes_mapas(db):
    """Nomes e ids dos mapas que aparecem no Ranked (dos ficheiros compactos e da base de batalhas)."""
    r = {n: (i, modo) for i, (n, modo) in compacto.Dias(os.path.join(ESTADO, "dias")).mapas().items() if n}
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
            lk = _lock_sessao.get(k)
            if lk is not None and not lk.locked():
                _lock_sessao.pop(k, None)
        s = _sessoes.setdefault(sid, {"_visto": agora})
        s["_visto"] = agora
        return s


# --- funcionar em qualquer língua -----------------------------------------------------------------
# O nome do mapa aparece traduzido no draft. O Trunfo aprende sozinho: guarda o texto lido no draft e, quando a
# análise pós-jogo encontra a partida no battlelog (sempre em inglês), junta os dois. Até lá usa o modo (ícone).
TRAD_F = os.path.join(ESTADO, "mapas_traduzidos.json")
_trad = {"d": None}
_pendentes = {}          # tag -> {"txt": texto do mapa no draft, "modo": modo pelo ícone, "t": hora}
_trad_lock = threading.Lock()


def _norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]+", " ", t).strip()


def traducoes():
    if _trad["d"] is None:
        try:
            with open(TRAD_F) as f:
                _trad["d"] = json.load(f)
        except (OSError, ValueError):
            _trad["d"] = {}
    return _trad["d"]


def mapa_traduzido(texto, mapas, modo=None):
    """Mapa (nome em inglês) para um nome lido noutra língua, se já foi aprendido. modo: confirma pelo ícone."""
    k = _norm(texto)
    if len(k) < 4:
        return None
    d = traducoes()
    nome = d.get(k)
    if not nome:
        r = difflib.get_close_matches(k, list(d), n=1, cutoff=0.8)
        nome = d[r[0]] if r else None
    if not nome or nome not in mapas:
        return None
    if modo and mapas[nome][1] and mapas[nome][1] != modo:
        return None
    return nome


def aprender_mapa(tag, mapa_nome, ts_jogo=None):
    """Chamado pela análise pós-jogo: o jogo a seguir ao draft foi neste mapa (nome do battlelog)."""
    p = _pendentes.get(tag)
    if not p or not mapa_nome or time.time() - p["t"] > 1800:
        return False
    if ts_jogo and ts_jogo < p["t"] - 60:
        return False
    k = p["txt"]
    if len(k) < 4 or difflib.SequenceMatcher(None, k, _norm(mapa_nome)).ratio() >= 0.8:
        return False                      # já estava em inglês (com um ou outro erro de leitura)
    with _trad_lock:
        d = traducoes()
        if d.get(k) == mapa_nome:
            return False
        d[k] = mapa_nome
        if len(d) > 3000:
            for x in list(d)[:500]:
                d.pop(x, None)
        try:
            tmp = TRAD_F + ".novo"
            with open(tmp, "w") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(tmp, TRAD_F)
        except OSError:
            pass
    return True


def _parece_outro(l, recorte, alvo, verdade):
    """O retrato bate claramente (0,6+) com o retrato normal de outro brawler da mesma equipa e mais do que com o
    do brawler que se ia aprender? Então houve uma troca de leitura e aprender estragava as referências."""
    try:
        import visao
        o = (recorte.shape[0] - visao.S_QUAD) // 2
        c = recorte
        sc = {}
        for b in verdade:
            t = l.rec.quad.get(str(b))
            if t is not None:
                sc[b] = visao._ncc_max(c, t, l.rec.mask_quad)[0]
        if not sc:
            return False
        melhor = max(sc, key=sc.get)
        return melhor != alvo and sc[melhor] >= 0.6 and o >= 0
    except Exception:
        return False


def aprender_picks(tag, nossos, deles, ts_jogo=None):
    """Chamado pela análise pós-jogo com os 6 brawlers do battlelog. Um pick confirmado que ficou por reconhecer
    (ou foi lido como outro brawler) e é o único que falta numa equipa só pode ser o brawler que sobra: o retrato
    dele (normalmente uma skin) passa a ser mais uma imagem de referência. Com 2+ por reconhecer na mesma equipa
    não se adivinha. Devolve quantos aprendeu."""
    u = _ultimo.get(tag)
    l = _leitor["l"]
    if not u or u.get("feito") or not l or not hasattr(getattr(l, "rec", None), "aprender"):
        return 0
    if time.time() - u["t"] > 1800 or (ts_jogo and ts_jogo < u["t"] - 120):
        return 0                          # jogo de antes deste draft, ou draft antigo
    u["feito"] = True
    n = 0
    for verdade, lidos, pref, tipo in ((deles, u["lidos_d"], "e", "quad"), (nossos, u["lidos_n"], "n", "linha")):
        v = [int(b) for b in (verdade or []) if b]
        if len(v) != 3 or len(set(v)) != 3:
            continue
        certos = [b for b in lidos if b in v]
        if len(set(certos)) != len(certos):
            continue
        falta = [b for b in v if b not in certos]
        maus = [i for i in range(3) if lidos[i] not in v and f"{pref}{i}" in u["recortes"]]
        if len(falta) == 1 and len(maus) == 1:
            rc = u["recortes"][f"{pref}{maus[0]}"]
            if tipo == "quad" and _parece_outro(l, rc, falta[0], v):
                continue          # o retrato parece claramente outro dos 3: algo se leu mal, não se aprende nada
            try:
                l.rec.aprender(tipo, falta[0], rc)
                n += 1
            except Exception:
                traceback.print_exc()
    return n


def slots_de(somos_primeiros):
    """N.º de pick de cada linha nossa e de cada quadrado deles (ordem 1, 2, 3, 4, 5, 6; nós 1-4-5 ou 2-3-6)."""
    return ([1, 4, 5], [2, 3, 6]) if somos_primeiros else ([2, 3, 6], [1, 4, 5])


def fase_visual(tran_nos, tran_deles, somos_primeiros, eu, bans_revelados, slots=None):
    """Fase do draft só pelo que se vê (vistos verdes e bans), sem ler texto: 'ban', 'minha_vez', 'pick' ou None.
    Os picks são um de cada vez (confirmado nas capturas: o 2.º e o 3.º não são ao mesmo tempo).
    slots: número do pick de cada linha nossa, lido no ecrã (os colegas podem trocar a ordem no início do draft);
    sem ele, a ordem normal (de cima para baixo). Os picks de cada equipa saem pela ordem dos números, por isso
    contam-se os vistos de cada equipa em vez de ver qual linha os tem."""
    tn, td = list(tran_nos or [False] * 3), list(tran_deles or [False] * 3)
    if not any(tn) and not any(td) and not bans_revelados:
        return "ban"
    if not slots:
        if somos_primeiros is None:
            return None
        slots = slots_de(somos_primeiros)[0]
    sn = sorted(slots)
    sd = [x for x in range(1, 7) if x not in sn]
    feitos = set(sn[:sum(1 for x in tn if x)]) | set(sd[:sum(1 for x in td if x)])
    agora = next((x for x in range(1, 7) if x not in feitos), None)
    if agora is None:
        return None                       # os 6 confirmados
    if agora in sd:
        return "pick"                     # é a vez da outra equipa
    if eu is None or eu >= len(slots):
        return None                       # vez da nossa equipa, mas não sei qual linha é a minha
    return "minha_vez" if slots[eu] == agora else "pick"


def _n_trancados(leitura):
    return sum(1 for x in (leitura.get("trancados_nos") or []) + (leitura.get("trancados_deles") or []) if x)


# ecrã tapado a meio do draft: quanto tempo fica o que se mostrava (uma fase dura ~20 s; o ban e logo a seguir a
# minha vez, com a lista aberta o tempo todo, deu 23 s a 3/12)
LIMIAR_SEGURO = 0.80     # leitura de um pick que vale logo, sem esperar pela 2.ª igual
SEGURAR_S = 35
SEGURAR_ULTIMO_S = 25
SEGURAR_OUTROS_S = 12


EXP_MAX = 0.08   # no máximo ~2 pontos percentuais: reordena escolhas parecidas, não esconde um brawler forte


def _experiencia(perfil, meus):
    """{brawler: desconto em log-odds} para os brawlers com que a pessoa quase não jogou: troféus (o máximo que já
    teve, que não desce no reset) abaixo de metade da mediana dos outros brawlers dela que pode usar. Suave de
    propósito: a zero troféus desconta EXP_MAX; a metade da mediana ou mais, nada. A 8/12 o Trunfo sugeriu o Mr. P
    em 1.º logo a seguir a ter subido de nível, sem nunca o ter jogado (e nos jogos competitivos as primeiras
    partidas com uma personagem ganham menos, grau C)."""
    meus = set(meus or [])
    tr = {}
    for b in (perfil or {}).get("brawlers") or []:
        if b.get("id") in meus:
            tr[b["id"]] = max(b.get("highestTrophies") or 0, b.get("trophies") or 0)
    if len(tr) < 5:
        return {}
    med = sorted(tr.values())[len(tr) // 2]
    if med <= 0:
        return {}
    return {b: round(-EXP_MAX * (1 - (t / med) / 0.5), 3) for b, t in tr.items() if t / med < 0.5}


def _relogio_subiu(s, leitura, agora):
    """Nos bans o relógio só desce (20 s seguidos). Se voltou a subir, alguém saiu e isto já é outro draft, mesmo que o
    mapa seja o mesmo e ainda ninguém tivesse escolhido. Em 73 drafts gravados até 25/12 só dispara no que foi mesmo
    trocado. Uma leitura solta mal lida não conta: só 2 seguidas que batam certo uma com a outra."""
    x = leitura.get("tempo")
    if leitura.get("fase") != "ban" or not isinstance(x, (int, float)) or _n_trancados(leitura):
        return False
    r = s.setdefault("_relogio", {})
    certo = lambda q: q is not None and abs(x - (q[1] - (agora - q[0]))) <= 2
    ref, cand = r.get("ref"), r.get("cand")
    if certo(ref):
        r["ref"], r["cand"] = (agora, x), None
    elif certo(cand):
        r["ref"], r["cand"] = (agora, x), None
        return ref is not None and x > ref[1] - (agora - ref[0]) + 4
    else:
        r["cand"] = (agora, x)
    return False


def _segurar(s, agora):
    """O draft continua por baixo de outro ecrã? No telemóvel, a lista de brawlers aberta para banir ou escolher
    tapa o draft inteiro (sem "VS" e sem o painel vermelho). Medido a 3/12: 4 a 23 s de cada vez, em quase todos os
    drafts de um amigo. Antes, 2 leituras assim davam o draft por cancelado e o Trunfo apagava as sugestões
    precisamente enquanto se escolhia (e a sessão recomeçava do zero). Fica o que se mostrava.
    Não segura com os 6 picks feitos, nem a faltar só o último deles (é o fim do draft: vem o ecrã de preparação).
    Com 5 feitos e o último a ser nosso, segura só se for o meu (sou eu que tenho a lista aberta)."""
    if not s.get("_draft_t") or not s.get("_out_ant") or s.get("_prep_visto"):
        return False
    ult = s.get("_ultima") or {}
    # picks confirmados em qualquer leitura do draft (na animação de um pick o visto some numa leitura: a 3/12 um
    # draft acabou com 5 confirmados e a última leitura só mostrava 4)
    tn_l = s.get("_tr_nos") or ult.get("trancados_nos") or [False] * 3
    tn = sum(1 for x in tn_l if x)
    td = sum(1 for x in s.get("_tr_deles") or ult.get("trancados_deles") or [] if x)
    passou = agora - s["_draft_t"]
    limite = SEGURAR_S
    if tn + td == 0 and ult.get("fase") == "ban" and s.get("f") and s.get("altura") and s["f"] * 1159 / s["altura"] < 0.92:
        # tablet: a lista de brawlers está ao lado do draft, não o tapa. Se nos bans ele desaparece, alguém saiu: não
        # ficam os bans do draft que já não existe
        limite = 4
    tempo = ult.get("tempo")
    if s["_out_ant"].get("simultaneo") and ult.get("fase") in ("pick", "minha_vez") and isinstance(tempo, (int, float)):
        # Diamante: os picks são todos ao mesmo tempo e o draft acaba quando o relógio chega a 0
        limite = min(limite, tempo + 3)
    if tn == 3 and td == 0:
        # os nossos 3 trancados e nenhum deles: picks ao mesmo tempo (os deles só se veem no fim). O draft acabou;
        # segurar aqui deixava "À espera dos outros" 35 s em cima da partida e dava-o por cancelado (10/12, tablet)
        return False
    if s["_out_ant"].get("simultaneo") and ult.get("fase") in ("pick", "minha_vez"):
        # a lista de brawlers só tapa o draft a quem ainda está a escolher: com o meu confirmado, se o draft sumiu é
        # porque acabou (o último visto nunca se chega a ver). A 21/12 quatro drafts ficaram 35 s a dizer "À espera
        # dos outros" por cima do ecrã de carregar e do início da partida, e contaram como cancelados
        eu = (s.get("_ctx") or {}).get("eu")
        if (eu is not None and eu < len(tn_l) and tn_l[eu]) or (eu is None and tn >= 2):
            return False
        fim = s.get("_fim_picks")
        if fim:
            return agora < fim + 3
        return passou < min(limite, 15)
    if tn + td <= 4:
        # (só quando não dá para ver se o draft está por baixo: ver _por_baixo. Se afinal continua, volta inteiro)
        if ult.get("fase") == "pick":
            limite = min(limite, SEGURAR_OUTROS_S)
        elif isinstance(tempo, (int, float)) and 1 <= tempo <= 30:
            limite = min(limite, tempo + 6)
        return passou < limite
    if tn + td == 5 and tn == 2:
        eu = (s.get("_ctx") or {}).get("eu")
        return eu is not None and eu < len(tn_l) and not tn_l[eu] and passou < min(limite, SEGURAR_ULTIMO_S)
    return False


FORA_S = 2.5            # outro ecrã, de certeza, há este tempo: o draft acabou (a escolher, com uma lista aberta: FORA_ESCOLHER_S)
FORA_ESCOLHER_S = 8
GUARDAR_S = 150         # um draft perdido volta inteiro se aparecer outra vez dentro deste tempo
_guardados = {}         # tag -> cópia da sessão do último draft que deixou de se ver


def _por_baixo(s, img, agora):
    """O draft está por baixo do que se vê agora? True, False ou None (não dá para dizer). Ver ecra.py."""
    ant, onde = s.get("_tira") or (None, None)
    r, v = ecra.e_o_draft(ant, ecra.marca(img), onde, s.get("_tapa"), ecra.ALTURA / max(1, img.shape[0])) \
        if ant is not None and img is not None else (None, None)
    s["_igual"] = v
    if r is False:
        s.setdefault("_fora_t", agora)
        s["_fora_n"] = s.get("_fora_n", 0) + 1
    else:
        s.pop("_fora_t", None)
        s.pop("_fora_n", None)
    return r


def _acabou_fora(s, agora):
    """Está à vista outro ecrã (não é o draft tapado). Já passou tempo que chegue para dizer que o draft acabou?"""
    if s.get("_prep_visto"):
        return True
    n, passou = s.get("_fora_n", 0), agora - s.get("_fora_t", agora)
    ult, out = s.get("_ultima") or {}, s.get("_out_ant") or {}
    tn = s.get("_tr_nos") or [False] * 3
    tr = max(s.get("_trancados", 0), sum(map(bool, tn)) + sum(map(bool, s.get("_tr_deles") or [])))
    eu = (s.get("_ctx") or {}).get("eu")
    meu = eu is not None and eu < len(tn) and tn[eu]
    if not out:
        return True
    if tr >= 6:
        return n >= 1
    if out.get("simultaneo") and ult.get("bans_revelados"):
        # Diamante: acaba quando o relógio chega a 0, ou quando todos confirmam
        fim = s.get("_fim_picks")
        return n >= 2 and (meu or sum(map(bool, tn)) >= 2 or passou >= (FORA_ESCOLHER_S if not fim else max(0.0, min(FORA_ESCOLHER_S, fim - agora + passou))))
    if tr == 5:
        return n >= 2 and passou >= 0.7
    escolher = not meu and ult.get("fase") in ("minha_vez", "ban")
    return n >= 3 and passou >= (FORA_ESCOLHER_S if escolher else FORA_S)


def _guardar(tag, s):
    if tag and s.get("_draft_t", 0) > 1 and s.get("_ctx"):
        _guardados[tag] = dict(s)
        if len(_guardados) > 500:
            _guardados.pop(next(iter(_guardados)), None)


def _recuperar(s, sid, tag, agora):
    """Sessão sem draft e este aparelho perdeu um há pouco (cancelado por engano, a app ou o servidor recomeçaram): experimenta
    continuar o que havia. Se afinal for outro draft, o _novo_draft e o mapa dão por isso e recomeça."""
    if not tag or s.get("_draft_t"):
        return None
    g = _guardados.get(tag)
    for k, v in list(_sessoes.items()):          # ou ficou noutra sessão (a app recomeçou a meio do draft)
        if k != sid and v.get("_tag") == tag and v.get("_draft_t", 0) > 1 and v.get("_ctx") and \
                (not g or v["_draft_t"] > g.get("_draft_t", 0)):
            g = v
    if not g or not 0 <= agora - g.get("_draft_t", 0) <= GUARDAR_S:
        return None
    return dict(g)


def _e_o_mesmo(g, leitura, agora):
    """O draft à vista é o que se tinha guardado? Um draft novo começa sempre nos bans, sem nada escolhido."""
    passou = agora - g["_draft_t"]
    n, tinha = _n_trancados(leitura), g.get("_trancados_max", 0)
    nos_picks = bool(leitura.get("bans_revelados")) or n > 0
    estava = bool((g.get("_ultima") or {}).get("bans_revelados")) or tinha > 0
    if leitura.get("mapa") and g.get("mapa") and leitura["mapa"] != g["mapa"]:
        return False
    if nos_picks:
        # (até chegar outra vez aos picks um draft novo demora mais do que isto: procurar jogo, sortear e 20 s de bans)
        return n >= tinha - 1 and (passou <= 25 or bool(leitura.get("mapa")) and leitura["mapa"] == g.get("mapa"))
    if estava:
        return False
    a, b = (g.get("_ultima") or {}).get("tempo"), leitura.get("tempo")
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return b <= a - passou + 3
    return passou <= 8


def guardar_sessoes(caminho):
    """O servidor vai reiniciar: os drafts a decorrer ficam guardados e continuam onde estavam."""
    agora, r = time.time(), {}
    for sid, s in list(_sessoes.items()):
        if agora - (s.get("_draft_t") or 0) > GUARDAR_S:
            continue
        d = {}
        for k, v in list(s.items()):
            try:
                pickle.dumps(v)
                d[k] = v
            except Exception:
                continue
        r[sid] = d
    with open(caminho + ".novo", "wb") as f:
        pickle.dump(r, f)
    os.replace(caminho + ".novo", caminho)
    return len(r)


def repor_sessoes(caminho):
    try:
        with open(caminho, "rb") as f:
            r = pickle.load(f)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError):
        return 0
    finally:
        try:
            os.remove(caminho)           # tem nomes de jogadores: só existe durante o reinício
        except OSError:
            pass
    agora, n = time.time(), 0
    for sid, s in r.items():
        if agora - (s.get("_draft_t") or 0) <= GUARDAR_S:
            _sessoes.setdefault(sid, dict(s, _visto=agora))
            n += 1
    return n


def _novo_draft(s, leitura):
    """Começou outro draft na mesma sessão? (ex.: alguém saiu, o draft foi cancelado e começou outra ranked)
    - passou tempo sem draft (um draft não para mais de uns segundos entre leituras);
    - voltou a fase de bans (texto, ou nenhum pick confirmado e bans escondidos) depois de já haver picks."""
    if not s.get("_draft_t"):
        return False
    # (mais do que o tempo que se segura com o ecrã tapado: ao fechar a lista de brawlers é o mesmo draft)
    if time.time() - s["_draft_t"] > SEGURAR_S + 5:
        return True
    ult = s.get("_ultima") or {}
    # um retrato lido sem visto só conta se já se estava nos picks: na fase de bans uma linha pode dar um
    # brawler (o que o jogador tem à mostra) e cada leitura apagava a sessão (nomes, mapa, bans dos colegas)
    tinha_picks = s.get("_trancados_max", 0) > 0 or (
        ult.get("fase") in ("pick", "minha_vez")
        and any(x.get("brawler") for x in ult.get("nossos", []) + ult.get("deles", [])))
    if not tinha_picks and not (ult.get("bans_revelados") and ult.get("fase") in ("pick", "minha_vez")):
        return False
    # o texto "ban" só conta com o ecrã a condizer (nenhum pick confirmado e bans escondidos): a meio dos picks o
    # cabeçalho às vezes lê-se "ban" numa leitura e a sessão era apagada (perdia-se a tua linha até ao fim do draft;
    # visto num draft real a 3/12, às 20:24 e às 20:25)
    sem_picks = _n_trancados(leitura) == 0 and not leitura.get("bans_revelados")
    novo = sem_picks and (leitura.get("fase") == "ban" or s.get("_trancados_max", 0) >= 2)
    if not novo:
        s["_novo_pend"] = 0
        return False
    # só à 2.ª leitura seguida: quando um pick é confirmado o jogo faz uma animação e, numa leitura, deixam de se
    # ver os vistos e os bans (parecia um draft novo e a sessão era apagada a meio; visto em 2 drafts reais a 3/12)
    s["_novo_pend"] = s.get("_novo_pend", 0) + 1
    return True if s["_novo_pend"] >= 2 else "pendente"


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


def _juntar_build(out, motor_de, perfil, s, classes=None):
    bld = _build(motor_de, perfil, s)
    if bld:
        out["build"] = bld
        if out.get("plano"):
            out["plano"]["build"] = bld
            try:
                _dica_gadget(out["plano"], bld, classes or {}, s)
            except Exception:
                pass      # a dica do gadget nunca pode estragar o plano


def _dica_gadget(plano, bld, classes, s):
    """No FAZ do meu plano: o gadget recomendado, o que faz e quando/contra quem o usar neste draft."""
    g = ((bld.get("gadget") or {}).get("itens") or [None])[0]
    eu = next((ln for ln in plano.get("linhas") or [] if ln.get("eu")), None)
    if not g or not eu:
        return
    desc = (gadgets_mod.carregar(ESTADO) or {}).get(str(bld.get("brawler")), {})
    nome_g = (g.get("nome") or "").upper()
    texto = desc.get(nome_g) or next((v for k, v in desc.items() if k.replace(" ", "") == nome_g.replace(" ", "")), None)
    tipo = gadgets_mod.tipo_de(texto, nome_g)
    if not tipo:
        return
    deles = [b for b in ((s.get("_picks") or {}).get("deles") or []) if b]
    perto = [_nome_b(e) for e in deles if classes.get(e) in gadgets_mod.PERTO]
    d = gadgets_mod.dica(tipo, classes.get(eu["brawler"]), g.get("nome") or nome_g.title(),
                         procura=_nome_b(eu["procura"][0]) if eu.get("procura") else None,
                         evita=_nome_b(eu["evita"][0]) if eu.get("evita") else None,
                         foco=_nome_b(plano["foco"][0]) if plano.get("foco") else None, perto_deles=perto)
    if d:
        eu["faz"] = (eu.get("faz") or "").rstrip() + " " + d


NOMES_DE = None   # api.nomes_brawlers (id -> nome oficial), posto pela api ao arrancar


def _nome_b(b):
    try:
        n = (NOMES_DE() if NOMES_DE else {}).get(int(b))
    except Exception:
        n = None
    return n.title() if n else "{b%d}" % b


def _plano_com_picks(m, s, classes):
    """Plano de jogo com o último pick lido em cada lugar da sessão. Precisa do meu pick (ou dos 3 nossos)
    e de pelo menos 1 inimigo; com menos picks lidos, o plano fica só com o que se sabe."""
    pk = s.get("_picks") or {}
    ctx = s.get("_ctx") or {}
    linhas_b = pk.get("nossos") or [None] * 3
    deles = [b for b in (pk.get("deles") or []) if b]
    eu = ctx.get("eu")
    nossos = [b for b in linhas_b if b]
    if not nossos or (len(nossos) < 3 and (eu is None or not linhas_b[eu])):
        return None
    cego = bool(ctx.get("cego") and len(deles) < 3)
    todos = nossos + deles
    if (len(set(nossos)) != len(nossos) or len(set(deles)) != len(deles)
            or (not ctx.get("cego") and set(nossos).intersection(deles))
            or set(todos).intersection(ctx.get("bans") or [])
            or len(motor_draft.Motor._ix(todos)) != len(todos)):
        return None
    # Guardar a estimativa da composição separada do ajuste de experiência.
    ajustes = s.get("_ajustes_linha") or {}
    ajuste = sum(ajustes.get(i, {}).get(b, 0.) for i, b in enumerate(linhas_b) if b)
    if cego:
        # todos escolhem ao mesmo tempo e os picks deles nunca chegam a ver-se: plano com o que é provável
        est = {"mapa_id": ctx.get("mapa_id"), "modo": ctx.get("modo"), "nossos": nossos, "deles": deles,
               "bans": ctx.get("bans") or [], "simultaneo": True}
        est["ajuste_plano"] = ajuste
        chave = json.dumps(est, sort_keys=True)
        if (s.get("_plano_cego") or (None,))[0] != chave:
            s["_plano_cego"] = (chave, plano_mod.plano_cego(m, est, classes or {}, eu,
                                                            [i for i, b in enumerate(linhas_b) if b], nome=_nome_b))
        p = copy.deepcopy(s["_plano_cego"][1])
    elif deles:
        p = plano_mod.plano(m, ctx.get("mapa_id"), ctx.get("modo"), nossos, deles, classes or {}, eu,
                            [i for i, b in enumerate(linhas_b) if b], nome=_nome_b)
    else:
        return None
    if p:
        total = 3 if cego else 6
        lidos = len(nossos) if cego else len(todos)
        vistos = list(s.get("_tr_nos") or []) + ([] if cego else list(s.get("_tr_deles") or []))
        incompleto = any(vistos) and sum(bool(x) for x in vistos) < total
        p.update(lidos=lidos, esperados=total, parcial=lidos != total or bool(s.get("_pk_duv")) or incompleto,
                 sem_mapa=ctx.get("mapa_id") not in getattr(m, "linha", {}))
        if not cego and ajuste:
            niveis = m._niveis(ctx.get("mapa_id"), ctx.get("modo"))
            margem = m._margem(niveis, m._ix(nossos), m._ix(deles))
            p["previsao_base"] = p["previsao"]
            p["previsao"] = round(motor_draft.sigm(margem + ajuste), 3)
        p["personalizado"] = bool(ajuste)
        p["mapa_id"] = ctx.get("mapa_id")
        p["rivais_lidos"] = deles
        p["grupo"] = s.get("_grupo", 1)
        # os amigos com o Trunfo aparecem pelo nome no plano (os desconhecidos ficam "colega")
        nomes = s.get("_nomes_amigos") or {}
        for ln in p.get("linhas") or []:
            if ln.get("linha") in nomes and not ln.get("eu"):
                ln["nome"] = nomes[ln["linha"]]
    if p and not p.get("cego") and (ctx.get("serie") or ctx.get("faixa") in ("mitico", "alto", "masters")):
        # draft completo (Mítico ou acima no lobby): série à melhor de 3, e os brawlers e bans ficam os mesmos nos
        # 3 jogos (medido). Um Diamante num lobby com Míticos também joga à melhor de 3
        p["serie"] = True
        p["objetivo"] = ((p.get("objetivo") or "") + " " + (p.get("plano_b") or
                         "Melhor de 3 com estes brawlers: se perderem o 1.º jogo, mudem as rotas e quem segura o meio.")
                         ).strip()
    return p


def ler(img, sid, mapas, motor_de, perfil, faixa_de_rank, classes=None, mestria_de=None, cartao=None, tapa=None, toque=False, espreita=False,
        quadro=None):
    """Lê uma captura. Duas leituras da mesma sessão nunca correm ao mesmo tempo: a sessão guarda conjuntos e
    listas que uma mexe enquanto a outra percorre (acontecia quando o servidor demorava mais do que o tempo de
    espera da app e ela reenviava)."""
    with _lock:
        lk = _lock_sessao.setdefault(sid, threading.Lock())
    if not lk.acquire(timeout=20):
        return {"erro": "ocupado"}
    try:
        s = _sessao(sid)
        if quadro is not None:
            # a rede encravou e a app já mandou uma captura mais nova: esta chegou atrasada e não pode desfazer o que se leu depois
            if quadro < s.get("_n_quadro", -1):
                return {"erro": "atrasada"}
            s["_n_quadro"] = quadro
        s["_tapa"], s["_espreita"] = None if espreita else tapa, espreita
        out = _ler(img, sid, mapas, motor_de, perfil, faixa_de_rank, classes, mestria_de)
        if isinstance(out, dict) and (tapa or espreita):
            out = dict(out)
            out.pop("espreitar", None)
            if _espreitar(_sessao(sid), out, toque, espreita, time.time()):
                out["espreitar"] = True
        if cartao and isinstance(out, dict) and (out.get("leitura") or {}).get("draft") is not None:
            try:
                tapa = _cartao_tapa(_sessao(sid), cartao)
                if tapa:
                    out["cartao"] = tapa
            except Exception:
                pass
        return out
    finally:
        lk.release()


# no máximo isto à espera de uma leitura em falta: depois diz-se o que há. A ordem dos picks muitas vezes só se vê antes de
# o relógio dos bans andar: se escapou, não vale a pena esperar por ela
ESPERA_BAN_S, ESPERA_VEZ_S = {"mapa": 2.0, "equipa": 0.9, "ordem": 0.35}, 1.0
ESPERA_PICK_S = 1.0                    # um pick confirmado há mais do que isto e ainda por reconhecer não segura a sugestão


def _falta_ler(s, leitura, eu, com_perfil, com_ordem, mapa_id, pk, agora):
    """O que ainda falta ler para o conselho não mudar a seguir: "mapa", "equipa", "ordem", "bans", "picks" ou None (já se pode
    mostrar). Quem carrega no brawler sugerido e o vê trocar logo a seguir perde a confiança: até 24/12, enquanto o jogo
    abria o draft (2 a 5 s sem nome do mapa no ecrã), a app já mostrava bans pelas estatísticas gerais e trocava-os.
    Uma vez mostrado, não volta atrás nessa fase."""
    fase = leitura.get("fase")
    if fase == "ban":
        s.setdefault("_ban_i", agora)
        t = leitura.get("tempo")
        if "BAN" in (leitura.get("cabecalho") or "").upper() or (isinstance(t, (int, float)) and t < 18):
            s.setdefault("_ban_t", agora)              # os bans já começaram (antes disso o mapa nem está no ecrã)
        if s.get("_ban_ok"):
            return None
        falta = "mapa" if mapa_id is None else \
            "equipa" if com_perfil and (eu is None or not any(leitura.get("nomes") or [])) else \
            "ordem" if com_ordem and not leitura.get("slots_nos") else None      # quem abre conta: não se bane o que é dele
        urgente = isinstance(t, (int, float)) and 0 < t <= 4
        if falta and not urgente and agora - s.get("_ban_t", agora) < ESPERA_BAN_S[falta] and agora - s["_ban_i"] < 6:
            return falta
        s["_ban_ok"] = True
    tn, td = leitura.get("trancados_nos") or [], leitura.get("trancados_deles") or []
    if fase in ("pick", "minha_vez"):
        # desde quando cada pick confirmado está por reconhecer (um retrato que já se tentou ler não se vai ler melhor)
        pt = s.setdefault("_por_ler_t", {})
        por_ler = False
        for lado, vistos in (("deles", td), ("nossos", tn)):
            for i, v in enumerate(vistos[:3]):
                if v and not pk[lado][i] and not (lado == "nossos" and i == eu) \
                        and agora - pt.setdefault((lado, i), agora) < ESPERA_PICK_S:
                    por_ler = True
    if fase == "minha_vez":
        s["_vez_visto"] = agora
        s.setdefault("_vez_t", agora)
        if s.get("_vez_ok"):
            return None
        falta = "mapa" if mapa_id is None else "bans" if leitura.get("bans_por_ler") else "picks" if por_ler else None
        limite = 0.25 if 0 < (leitura.get("tempo") or 0) <= 4 else ESPERA_VEZ_S
        if falta and agora - s["_vez_t"] < limite:
            return falta
        s["_vez_ok"] = True
    elif fase != "ban" and agora - s.get("_vez_visto", agora) > 4:
        # só ao fim de 4 s fora da minha vez: a 24/12 uma leitura solta a dizer que a vez já tinha passado recomeçava a
        # espera de cada vez, e o "espera um segundo" ficou até faltarem 3 s
        for k in ("_vez_t", "_vez_ok"):
            s.pop(k, None)
    return None


def _espreitar(s, out, toque, espreita, agora):
    """O cartão do Trunfo tapa alguma coisa que falta saber? Então a app esconde-o ~0,1 s, só para uma imagem. Pede-se o
    menos possível, para não se notar: quando os bans se revelam, a cada vez nova, no início se faltar o nome ou o mapa,
    e nos bans logo a seguir a um toque no jogo (a escolher o ban) ou de 9 em 9 s. A 1/1/2027 chegava a 17 vezes num draft
    e o cartão parecia piscar: nos bans e às cegas passou a haver um máximo de 4."""
    e = s.setdefault("_esp", {"t": 0.0, "n": {}, "turno": 0, "tempo": None, "toque": 0.0})
    if espreita:
        e["t"] = agora
    if toque:
        e["toque"] = agora
    l = out.get("leitura") or {}
    if not l.get("draft") or l.get("coberto") or espreita:
        return False
    tp = set(l.get("tapados") or [])
    t = l.get("tempo")
    if t is not None:
        if e["tempo"] is not None and t > e["tempo"] + 2:
            e["turno"] += 1
        e["tempo"] = t
    if not tp:
        return False
    # Nunca voltar a esconder o cartão por um ban já lido por um colega.
    tp.difference_update(k for k, b in (s.get("bans_amigo") or {}).items() if b and l.get("bans_revelados"))
    nos_bans = l.get("fase") == "ban" and not l.get("bans_revelados")
    bans, passou = s.get("bans") or {}, agora - e["t"]
    tn, td = l.get("trancados_nos") or [False] * 3, l.get("trancados_deles") or [False] * 3
    nomes = l.get("nomes") or [None] * 3

    def sem(lado, i):                    # escolhido e por reconhecer (o retrato está por baixo do cartão)
        return i < len(lado or []) and not (lado[i] or {}).get("brawler")
    if e["n"].get("inicio", 0) < 2 and (("mapa" in tp and not l.get("mapa")) or any(f"nome{i}" in tp and not nomes[i] for i in range(3)) \
            or (any(f"v{i}" in tp for i in range(3)) and not l.get("slots_nos") and not out.get("simultaneo"))):
        chave, vezes, espera = "inicio", 2, 1.2
    elif nos_bans:
        if not any(f"nossos{i}" in tp for i in range(3)):
            return False
        depois_do_toque = e["toque"] > e["t"] and agora - e["toque"] >= 0.35 and passou >= 1.5
        chave, vezes, espera = "ban", 4, 0 if depois_do_toque else 9.0
    elif any(f"{k}{i}" in tp and not bans.get(f"{k}{i}") for k in ("nossos", "deles") for i in range(3)) \
            and e["n"].get("rev", 0) < 3:
        chave, vezes, espera = "rev", 3, 0.7
    elif any((f"n{i}" in tp or f"v{i}" in tp) and not tn[i] or f"n{i}" in tp and sem(l.get("nossos"), i)
             or f"e{i}" in tp and (not td[i] or sem(l.get("deles"), i)) for i in range(3)):
        chave, vezes, espera = ("turno", e["turno"], l.get("fase")), 4 if out.get("simultaneo") else 2, 6.0 if out.get("simultaneo") else 1.8
    else:
        return False
    n = e["n"].get(chave, 0)
    if n >= vezes or passou < (0.6 if n == 0 else espera):
        return False
    e["n"][chave] = n + 1
    e["t"] = agora                       # (conta já: se a app não conseguir, não se pede em todas as leituras)
    return True


def _cartao_tapa(s, cartao):
    """Quanto o cartão do Trunfo (x, y, largura, altura em px da captura) tapa o "VS" e o painel dos inimigos."""
    l = _leitor["l"]
    if not (l and s.get("f") and s.get("loc")):
        return None
    x, y, w, h = cartao
    f, (lx, ly) = s["f"], s["loc"]
    vh, vw = l.rec.vs.shape[:2]

    def frac(x0, y0, x1, y1):
        ix = max(0, min(x1, x + w) - max(x0, x))
        iy = max(0, min(y1, y + h) - max(y0, y))
        return round(ix * iy / max(1, (x1 - x0) * (y1 - y0)), 2)
    dx, dy = lx - 440 * f, ly - 775 * f          # VS_REF da visão
    return {"vs": frac(lx, ly, lx + vw * f, ly + vh * f),
            "painel": frac(dx, dy + 790 * f, dx + 400 * f, dy + 1150 * f),
            "linhas": frac(dx, dy + 132 * f, dx + 870 * f, dy + 784 * f)}


def _conta(perfil, mestria_de, m, mapa_id=None, modo=None):
    """Os brawlers que a pessoa tem no nível 11 (e os grátis) e quanto conta o historial dela com cada um."""
    meus = None
    if perfil:
        meus = [b["id"] for b in perfil.get("brawlers", []) if b.get("power", 0) >= 11]
        # + os grátis do Ranked desta temporada (nível máximo para todos; vistos nos jogos de quem usa o Trunfo)
        meus += [b for b in perfil.get("_gratis") or [] if b not in meus]
    mestria = mestria_de(m, mapa_id, modo) if (mestria_de and perfil) else {}
    # pouca experiência com um brawler (troféus muito abaixo dos teus outros): desce um pouco nas sugestões
    exp = _experiencia(perfil, meus) if perfil else {}
    # e o que se joga mesmo: em 126 mil jogos vistos a 23/12, quem escolhe um brawler que não usou em nenhum dos outros
    # ~24 jogos recentes ganha 6 pontos menos do que o draft fazia prever; com 1 ou 2 jogos, 1,5 menos. Conta metade
    jogos_h = sum(v[2] for v in mestria.values())
    if jogos_h >= 30:
        for b in meus or []:
            nb = (mestria.get(b) or [0, 0, 0])[2]
            d = -0.12 if nb == 0 else -0.03 if nb <= 2 else 0.0
            if d:
                exp[b] = round(min(exp.get(b, 0.0), d), 3)
    if exp:
        mestria = {int(k): list(v) for k, v in mestria.items()}
        for b, d in exp.items():
            v = mestria.get(b) or [0.0, 0, 0]
            v[0] = round(v[0] + d, 3)
            mestria[b] = v
    return meus, mestria


def _reiniciar(s, sid, tag):
    # Só a geometria pertence ao dispositivo. Tudo o resto pertence ao draft.
    equipa.desligar(sid)
    if tag and (_ultimo.get(tag) or {}).get("sid") == sid:
        _ultimo.pop(tag, None)
    manter = ("f", "loc", "fino", "g0", "geos", "medidas", "larg", "altura", "_tapa", "_espreita", "_n_quadro", "_tag")
    guardar = {k: s[k] for k in manter if k in s}
    s.clear()
    s.update(guardar, _visto=time.time())


def _inimigos(s, leitura, retratos, bans, aliados):
    """Só publicar identidades estáveis. Um resultado em cache não é outra observação."""
    confirmados = s["_picks"]["deles"]
    candidatos = s.setdefault("_candidatos_e", {})
    repetir = s["_reler_e"] = set()
    proibidos = set(bans) | set(aliados)
    for i in range(3):
        x = retratos[i] if i < len(retratos) else {}
        ch = f"e{i}"
        b = x.get("brawler")
        if confirmados[i] in proibidos:
            confirmados[i] = None
        if (not s["_tr_deles"][i] or leitura.get("oculto") or ch in (leitura.get("tapados") or [])
                or not b or b in proibidos or b in confirmados[:i] + confirmados[i+1:]
                or (x.get("conf") or 0) < .50 or (x.get("margem") or 0) < .10 or b == confirmados[i]):
            candidatos.pop(i, None)
            continue
        t = x.get("t", s["_draft_t"])
        if t != s.get("ok_t", t):
            repetir.add(ch)
            continue
        ant, quando = candidatos.get(i, (None, 0))
        if ant == b and 0 < t - quando <= 3:
            confirmados[i] = b
            candidatos.pop(i, None)
        else:
            candidatos[i] = (b, t)
            repetir.add(ch)
    leitura["deles"] = [dict(x, brawler=confirmados[i]) for i, x in enumerate(retratos[:3])]
    return [b for b in confirmados if b]


def _ler(img, sid, mapas, motor_de, perfil, faixa_de_rank, classes=None, mestria_de=None):
    """img: captura (BGR). mapas: {nome: (id, modo)}. motor_de(faixa) -> Motor. perfil: dict da API ou None.
    mestria_de(motor, mapa_id, modo) -> {brawler: [delta, vitórias, jogos]} do histórico de quem usa a app (opcional)."""
    l = _leitor["l"]
    if not l:
        return {"erro": "a preparar", "estado": estado}
    s = _sessao(sid)
    t0 = time.time()
    if hasattr(getattr(l, "rec", None), "recarregar_aprendidos"):
        try:
            l.rec.recarregar_aprendidos()
        except Exception:
            pass
    tag = (perfil or {}).get("tag")
    gt = _geo_tag.get(tag) if tag else None
    if gt and "geos" not in s and t0 - gt["t"] < 3 * 86400:
        s["geos"] = dict(gt.get("tam") or {})       # ecrã inteiro, metade, janela: cada tamanho já lido neste aparelho
    if tag and "f" not in s:
        # sessão nova (draft cancelado e outro a seguir, ou a app recomeçou): a posição do "VS" neste aparelho
        # já se conhece do draft anterior. A 1.ª leitura fica rápida, e o "VS" tapado logo no início já não
        # acaba com o draft (o painel vermelho confirma que continua)
        # (vale 3 dias e só no mesmo tamanho de captura: o aparelho não muda; se mudar, a visão procura de novo)
        if gt and t0 - gt["t"] < 3 * 86400 and gt["altura"] == img.shape[0] and gt.get("largura") == img.shape[1]:
            s.update(f=gt["f"], loc=gt["loc"], altura=gt["altura"])
    if tag:
        s["_tag"] = tag
    # o draft esteve tapado mas viu-se sempre por baixo: é o mesmo, não há nada para confirmar
    guardado = _recuperar(s, sid, tag, t0)
    # o draft volta depois de uns segundos tapado (lista de brawlers aberta): o mapa lê-se outra vez. Se for outro,
    # é outro draft (alguém saiu e já começou o seguinte) e a sessão recomeça; se não se ler, fica o que havia
    if s.get("_draft_t") and s.get("mapa") and not s.get("_mapa_ant") and \
            t0 - s["_draft_t"] > (4 if s.get("_trancados_max") else 1.5):
        s["_mapa_ant"] = (s.pop("mapa"), None)
    mapa_ant, mapa_t = s.get("_mapa_ant") or (None, None)
    # os bans são os mesmos nos telemóveis dos três: o que um já leu, os outros não voltam a ler
    s["bans_amigo"], s["bf_amigo"] = {}, {}
    for a in s.get("_sid_amigos") or []:
        so = _sessoes.get(a) or {}
        if t0 - so.get("_visto", 0) < 5 and so.get("_draft_t"):
            s["bans_amigo"].update({k: v for k, v in dict(so.get("bans") or {}).items() if v})
            s["bf_amigo"].update({k: v for k, v in dict(so.get("bans_fase") or {}).items() if v})
    leitura = l.ler(img, list(mapas), s)
    if guardado and leitura.get("draft") and _e_o_mesmo(guardado, leitura, t0):
        # o draft que se tinha perdido: volta com tudo o que já se sabia (mapa, bans, picks, a tua linha, a ordem)
        geo = {k: s[k] for k in ("f", "loc", "fino", "g0", "altura", "larg", "_tapa", "_espreita", "_n_quadro") if k in s}
        for k in ("_prep_visto", "_nao_draft", "_fora_t", "_fora_n", "_mapa_ant", "_novo_pend", "_n_quadro", "_candidatos_e"):
            guardado.pop(k, None)
        if (guardado.get("altura"), guardado.get("larg")) != (s.get("altura"), s.get("larg")):
            guardado.pop("mini", None)
            guardado.pop("_tira", None)
        s.clear()
        s.update(guardado, **geo)
        s.update(_visto=t0, _draft_t=t0, _tag=tag, visto_t=t0, ok_t=t0)
        _guardados.pop(tag, None)
        s["_recuperado"] = s.get("_recuperado", 0) + 1
        s["_rec_agora"] = True
        leitura = l.ler(img, list(mapas), s)
    if s.pop("medida_nova", None):
        # a posição do draft no ecrã estava mal medida: os vistos somados até aqui podem ser de sítios errados
        for k in ("_tr_nos", "_tr_deles", "_trancados", "_trancados_max", "_candidatos_e", "_picks", "_picks_seg", "_pk_duv"):
            s.pop(k, None)
    if mapa_ant and leitura.get("draft"):
        mapa_t = mapa_t or t0
        nos_bans = leitura.get("fase") == "ban" and not s.get("_trancados_max") and not leitura.get("bans_revelados")
        if s.get("mapa"):
            s.pop("_mapa_ant")
            if s["mapa"] != mapa_ant and not s.get("_trancados_max"):
                # outro mapa ainda sem picks feitos: draft novo (o _novo_draft vê o tempo e recomeça). Com picks já
                # feitos não é preciso: um draft novo começa nos bans e o _novo_draft dá por isso; e um mapa mal lido
                # não apaga a meio dos picks o que só se lê no início (a ordem dos picks)
                s["_draft_t"] = 1
        elif nos_bans and t0 - mapa_t < 5:
            # o jogo abre o draft uns segundos antes de mostrar o nome do mapa: enquanto não aparece não se sabe se é o mesmo
            # draft. A 25/12 ficava logo o mapa de antes e os bans eram os do draft que tinha sido cancelado
            s["_mapa_ant"] = (mapa_ant, mapa_t)
            s.pop("_ban_ok", None)
            s.pop("_ban_t", None)
            s.pop("_ban_i", None)
        else:
            s.pop("_mapa_ant")
            s["mapa"] = mapa_ant
            if not leitura.get("mapa"):
                leitura["mapa"] = mapa_ant
    if leitura.get("draft") and _relogio_subiu(s, leitura, t0):
        s["_draft_t"] = 1
    novo = _novo_draft(s, leitura) if leitura.get("draft") else False
    if novo == "pendente" and s.get("_out_ant"):
        s.pop("_candidatos_e", None)
        return {k: v for k, v in s["_out_ant"].items() if k != "novo"}                 # leitura de transição: fica o que se mostrava
    if novo is True:
        _reiniciar(s, sid, tag)
        leitura = l.ler(img, list(mapas), s)
    out = {"leitura": leitura, "ms_leitura": round((time.time() - t0) * 1000)}
    if s.pop("_rec_agora", None):
        out["recuperado"] = True        # só para os registos
    if novo is True:
        out["novo"] = True              # a app também esquece o que já disse e mostrou do anterior
    if not leitura.get("draft"):
        s.pop("_candidatos_e", None)
        s.pop("_novo_pend", None)
        s["_nao_draft"] = s.get("_nao_draft", 0) + 1
        # o jogo salta para o FINAL PREPARATION logo a seguir ao último pick: aí vai o plano final, feito com o
        # último pick lido em cada lugar (mesmo que o 6.º não tenha chegado a ser lido no ecrã do draft).
        # Reconhece-se pelo título (inglês) ou, em qualquer língua, por o draft ter acabado com os picks confirmados.
        if s.get("_draft_t") and time.time() - s["_draft_t"] < 120 and s.get("_ctx"):
            tr = max(s.get("_trancados", 0), sum(s.get("_tr_nos") or []) + sum(s.get("_tr_deles") or []))
            prep = l.prep(img)
            if not prep and hasattr(l, "carregar") and (tr or (s.get("_ultima") or {}).get("bans_revelados")):
                prep = l.carregar(img)         # a partida está a carregar: já não há draft
            baixo = None if prep else _por_baixo(s, img, t0)
            if baixo:
                s["_draft_t"] = t0             # está ali, só tapado: o tempo não conta contra ele
            if not prep and (baixo or (baixo is False and not _acabou_fora(s, t0)) or (baixo is None and _segurar(s, t0))):
                # ecrã tapado a meio do draft (lista de brawlers aberta): fica o que se mostrava, para se ver a
                # sugestão enquanto se escolhe (e o cartão dos amigos continua a mostrar "a recomendar a ...")
                o = dict(s["_out_ant"])
                o["leitura"] = dict(o.get("leitura") or {}, coberto=True, igual=s.get("_igual"), ancora=leitura.get("ancora"),
                                    painel=leitura.get("painel"))
                o["ms_leitura"] = out["ms_leitura"]
                o.pop("ms_total", None)
                o.pop("novo", None)
                o.pop("recuperado", None)
                return o
            tn3 = sum(1 for x in s.get("_tr_nos") or [] if x) >= 3
            # todos ao mesmo tempo: com o meu confirmado (ou 2 dos nossos), o draft acabou mesmo
            eu_c = s["_ctx"].get("eu")
            tr_n = s.get("_tr_nos") or [False] * 3
            cego_fim = bool(s["_ctx"].get("cego")) and ((eu_c is not None and tr_n[eu_c]) or sum(tr_n) >= 2)
            fim_relogio = bool(s["_ctx"].get("cego")) and t0 >= s.get("_fim_picks", float("inf")) - 1
            if tr >= 6 or ((tr >= 5 or (tn3 and tr == 3) or cego_fim or fim_relogio) and s["_nao_draft"] >= 2) or prep:
                leitura["prep"] = True
                s["_prep_visto"] = True
            leitura["a_vista"] = bool(prep)         # a preparação (ou o carregar) está mesmo no ecrã: a app esconde o plano quando deixa de estar
            if s.get("_prep_visto"):
                out["fim"] = "completo"
            elif s["_nao_draft"] >= 2 and tr <= 4 and not cego_fim:
                # saiu do draft com metade dos picks por fazer e sem ecrã de preparação: alguém saiu e o draft foi
                # cancelado. A app volta logo a procurar o próximo (sem pausa, sem plano, sem análise)
                out["fim"] = "cancelado"
                _guardar(tag, s)                # se afinal não acabou, volta inteiro na leitura seguinte
                _reiniciar(s, sid, tag)
                return out
            m = motor_de(s["_ctx"]["faixa"])
            if m:
                out["plano"] = _plano_com_picks(m, s, classes)
                out["eu_linha"] = s["_ctx"]["eu"]
                _juntar_build(out, motor_de, perfil, s, classes)
        return out
    s["_ultima"] = leitura
    s["_nao_draft"] = 0
    s.pop("_fora_t", None)
    s.pop("_fora_n", None)
    if not leitura.get("oculto"):
        m_ = ecra.marca(img)
        if m_ is not None:
            s["_tira"] = (m_, s.get("_tapa"))
    if isinstance(leitura.get("tempo"), (int, float)) and leitura.get("bans_revelados"):
        s["_fim_picks"] = time.time() + leitura["tempo"]
    if tag and s.get("f") and s.get("loc"):
        _geo_tag[tag] = {"f": s["f"], "loc": s["loc"], "altura": s.get("altura"), "t": time.time(),
                         "largura": img.shape[1] if img is not None else None, "tam": dict(s.get("geos") or {})}
        if len(_geo_tag) > 3000:
            _geo_tag.pop(next(iter(_geo_tag)), None)
    s["_draft_t"] = time.time()
    s["_trancados"] = _n_trancados(leitura)
    s["_trancados_max"] = max(s.get("_trancados_max", 0), s["_trancados"])
    # cada lugar com o pick confirmado em alguma leitura (um pick confirmado não volta atrás)
    for k, kk in (("trancados_nos", "_tr_nos"), ("trancados_deles", "_tr_deles")):
        acc = s.setdefault(kk, [False] * 3)
        for i, v in enumerate((leitura.get(k) or [])[:3]):
            acc[i] = acc[i] or bool(v)
    # mapa noutra língua: nome aprendido de jogos anteriores; senão fica o modo (pelo ícone)
    modo_icone = leitura.get("modo_icone")
    lido = leitura.get("mapa")
    if lido and modo_icone and (mapas.get(lido) or (None, None))[1] not in (None, modo_icone):
        # o nome lido é de um mapa de outro modo (o ícone do modo é mais fiável): lê outra vez no próximo frame
        s["_mapa_mau"] = s.get("_mapa_mau", 0) + 1
        if s["_mapa_mau"] <= 12:
            s.pop("mapa", None)
        leitura["mapa"] = None
    if leitura.get("mapa_texto"):
        trad = mapa_traduzido(leitura["mapa_texto"], mapas, modo_icone)
        if trad and trad != leitura.get("mapa"):
            leitura["mapa"] = s["mapa"] = trad
        tag = (perfil or {}).get("tag")
        if tag:
            _pendentes[tag] = {"txt": _norm(leitura["mapa_texto"]), "modo": modo_icone, "t": time.time()}
            if len(_pendentes) > 5000:
                _pendentes.pop(next(iter(_pendentes)), None)
    if not leitura.get("mapa"):
        s["_sem_mapa"] = s.get("_sem_mapa", 0) + 1
        if s["_sem_mapa"] >= 3:
            out["aviso"] = "mapa"         # o modo vem do ícone; o mapa aprende-se depois do jogo
    # último brawler lido em cada lugar: tapa falhas de leitura (bolhas do quick chat por cima, animações)
    # Um brawler só entra quando a leitura é segura (confiança alta) ou se repete em 2 leituras seguidas: a
    # 10/12 uma skin da Penny por reconhecer deu "Bo" numa leitura fraca e o plano disse "Tu: Bo"
    pk = s.setdefault("_picks", {"nossos": [None] * 3, "deles": [None] * 3})
    retratos = leitura.get("deles") or []
    leitura["deles"] = [dict(x, brawler=None) for x in retratos]
    if leitura.get("oculto"):
        # outra coisa por cima do draft (notificações, teclado): os picks confirmados são os que já se sabiam e nos outros
        # lugares só conta um com o visto. A 24/12 leu "Pam" e "Edgar" num ecrã que nem era o jogo
        tk = leitura.get("trancados_nos") or [False] * 3
        for i, x in enumerate((leitura.get("nossos") or [])[:3]):
            if s["_tr_nos"][i] and pk["nossos"][i]:
                leitura["nossos"][i] = dict(x, brawler=pk["nossos"][i])
            elif not tk[i]:
                leitura["nossos"][i] = dict(x, brawler=None)
    seg = s.setdefault("_picks_seg", {"nossos": [[None, 0] for _ in range(3)]})
    for i, x in enumerate((leitura.get("nossos") or [])[:3]):
        b = x.get("brawler")
        if not b:
            continue
        c = seg["nossos"][i]
        c[1] = c[1] + 1 if c[0] == b else 1
        c[0] = b
        if c[1] >= 2 or (x.get("conf") or 0) >= LIMIAR_SEGURO:
            pk["nossos"][i] = b
            s.setdefault("_pk_duv", {}).pop(("nossos", i), None)
    # quem troca de brawler no último instante: o visto aparece com o retrato ainda por ler e o último seguro é o de antes
    # (25/12: o colega andava no Bull, trancou o Crow, e saiu "escolheu Bull"). Espera-se até 1,5 s pelo retrato a sério
    duv = s.setdefault("_pk_duv", {})
    vis, lid = leitura.get("trancados_nos") or [False] * 3, leitura.get("nossos") or []
    for i in range(3):
        if vis[i] and i < len(lid) and not lid[i].get("brawler") and pk["nossos"][i] and ("nossos", i) not in duv \
                and seg["nossos"][i][0] not in (None, pk["nossos"][i]):
            duv[("nossos", i)] = (pk["nossos"][i], t0)
            pk["nossos"][i] = None
        elif ("nossos", i) in duv and not pk["nossos"][i] and t0 - duv[("nossos", i)][1] > 1.5:
            pk["nossos"][i] = duv[("nossos", i)][0]
    mapa_id, modo = mapas.get(leitura.get("mapa"), (None, None))
    modo = modo or modo_icone
    if modo:
        leitura["modo"] = modo
        leitura["modo_nome"] = MODOS_NOME.get(modo, modo)
    faixa = faixa_de_rank(perfil)
    if faixa == "todos" and s.get("_cobra"):
        faixa = "mitico"          # um Diamante num lobby com Míticos: conta o que se joga nesses lobbies
    m = motor_de(faixa)
    if not m:
        out["erro"] = "estatísticas ainda a calcular"
        return out
    # pick confirmado que não se leu neste frame (bolha do quick chat por cima, animação): fica o último lido
    tn, td = leitura.get("trancados_nos") or [False] * 3, leitura.get("trancados_deles") or [False] * 3
    picks_linhas = [x.get("brawler") or (pk["nossos"][i] if tn[i] else None) for i, x in enumerate(leitura.get("nossos", [])[:3])]
    # só os confirmados (visto verde): o plano de equipa sai igual em todos os telemóveis
    confirmados = [picks_linhas[i] if i < len(picks_linhas) and i < len(tn) and tn[i] else None for i in range(3)]
    nossos = [b for b in picks_linhas if b]
    bans = [b for b in (leitura.get("bans_nossos") or []) + (leitura.get("bans_deles") or []) if b]
    meus, mestria = _conta(perfil, mestria_de, m, mapa_id, modo)
    # formato do draft: Mítico+ escolhe um de cada vez (1 | 2 2 | 1 1 | 1); no Diamante todos escolhem ao mesmo
    # tempo depois dos bans ("TIME TO PICK"). Pelo cabeçalho; sem ele (outra língua), pelo rank de quem usa: no
    # Diamante é simultâneo, a não ser que o cabeçalho mostre a vez de alguém (lobby com Míticos: draft completo)
    # quem sou eu na equipa e quem mais está a usar o Trunfo neste draft
    nomes = leitura.get("nomes") or []
    rank = (perfil or {}).get("rankedRank") or 0
    # se o meu nome não se ler neste frame fico na linha onde estava (antes saía da equipa dos amigos a meio do draft).
    # Nos bans, e quando o cabeçalho diz que é a minha vez, a moldura branca do jogo mostra a minha linha: vale mais do
    # que o nome (letras estranhas, janela pequena)
    certa = leitura.get("minha_linha")
    if certa is None and leitura.get("fase") == "minha_vez" and (leitura.get("moldura") or (None,))[0] == "nos":
        certa = leitura["moldura"][1]
    eu_ant = (s.get("_ctx") or {}).get("eu")
    if perfil and eu_ant is not None:
        # a minha linha só muda à 3.ª leitura seguida a dizer o mesmo. A 25/12, com o jogo numa janela, passou para a de um
        # colega na minha vez de escolher e as sugestões desapareceram
        nova = certa if certa is not None else equipa.linha_de(perfil.get("name"), nomes)
        if nova is None or nova == eu_ant:
            s.pop("_eu_nova", None)
        else:
            ant, n = s.get("_eu_nova") or (nova, 0)
            s["_eu_nova"] = (nova, n + 1 if ant == nova else 1)
            # trocaste de lugar com um colega: o teu nome passou para outra linha e já não está na de antes
            nl, eu_n = s.get("_nomes_ant") or [None] * 3, equipa.linha_de(perfil.get("name"), nomes)
            trocou = eu_n == nova and nl[eu_ant] and equipa.parecido(nl[eu_ant], nomes[nova]) and \
                not (nomes[eu_ant] and equipa.parecido(nomes[eu_ant], nl[eu_ant]))
            certa = nova if trocou or s["_eu_nova"][1] >= 3 else eu_ant
            if certa == nova:
                s.pop("_eu_nova")
                if eu_n not in (None, nova) and len(s.get("nomes") or []) == 3:
                    # o jogo diz que é a tua vez noutra linha e o nome ainda não se leu lá (tapado pelo cartão): fica a troca,
                    # senão, acabada a tua vez, voltavas para a linha de antes (26/12: "tu" no fim, com o pick já feito)
                    s["nomes"][eu_n], s["nomes"][nova] = s["nomes"][nova], s["nomes"][eu_n]
                    leitura["nomes"] = nomes = list(s["nomes"])
        if nova is not None and nova == (certa if certa is not None else eu_ant) and len(nomes) >= 3:
            s["_nomes_ant"] = list(nomes[:3])
    membros, eu = equipa.ligar(sid, leitura.get("mapa"), nomes, (perfil or {}).get("name"), meus, rank,
                               mestria, linha_ant=eu_ant, linha_certa=certa, tag=tag, ini=s.setdefault("_ini", t0),
                               slots=leitura.get("slots_nos"), amigos=perfil.get("_amigos")) if perfil else ([], certa if certa is not None else eu_ant)
    if "moldura" in leitura and s.get("_cobra") and not leitura.get("slots_nos"):
        # ordem ainda por saber neste telemóvel: vale a que um amigo no mesmo draft já leu
        for mb in membros or equipa.sessoes_do_draft(nomes, sid):
            so = _sessoes.get(mb.get("sid")) or {}
            la = ((so.get("_out_ant") or {}).get("leitura") or {}) if mb.get("sid") != sid else {}
            if la.get("slots_nos") and time.time() - so.get("_visto", 0) < 10:
                leitura["slots_nos"], leitura["somos_primeiros"] = list(la["slots_nos"]), 1 in la["slots_nos"]
                break
    if not leitura.get("mapa"):
        # mapa por ler neste telemóvel (visto a 3/12: um amigo nunca o leu, e outro uma vez), mas um amigo com o
        # Trunfo no mesmo draft já o leu (o dele passou pelo ícone do modo). Mesmo sem o meu nome lido: pelos
        # nomes dos colegas
        for mb in membros or equipa.sessoes_do_draft(nomes, sid):
            if mb.get("sid") == sid:
                continue
            so = _sessoes.get(mb.get("sid")) or {}
            mp = ((so.get("_out_ant") or {}).get("leitura") or {}).get("mapa")
            if mp and mp in mapas:
                leitura["mapa"] = s["mapa"] = mp
                mapa_id, modo = mapas[mp]
                s["modo_icone"] = modo
                leitura["modo"], leitura["modo_nome"] = modo, MODOS_NOME.get(modo, modo)
                if out.get("aviso") == "mapa":
                    out.pop("aviso")
                break
    # para perceber falhas noutros aparelhos sem guardar nomes: onde está o "VS", a largura da captura e em que
    # linhas o meu nome bate
    if s.get("f") and s.get("loc"):
        leitura["geo"] = [round(float(s["f"]), 3), int(s["loc"][0]), int(s["loc"][1])]
    if img is not None:
        leitura["largura"] = int(img.shape[1])
    nome_p = (perfil or {}).get("name")
    leitura["nome_bate"] = [bool(n and nome_p and equipa.parecido(nome_p, n)) for n in nomes[:3]]
    cab = re.sub(r"[^A-Z]", "", (leitura.get("cabecalho") or "").upper())
    if "TIMETOPICK" in cab or "TIMETOP" in cab:
        s["_simultaneo_txt"] = True
    # draft completo (um de cada vez), em qualquer língua: os números dos picks nas linhas (1-4-5 ou 2-3-6) só
    # existem nesse draft; ou um colega com o Trunfo no mesmo draft é Mítico ou acima (um Diamante com um
    # Mítico joga o formato do Mítico: melhor de 3, medido)
    if leitura.get("fase") == "minha_vez" or (leitura.get("fase") == "pick" and "TURN" in cab) or \
            leitura.get("slots_nos") or any((m.get("rank") or 0) >= 13 for m in membros):
        s["_cobra"] = True
    # Bronze a Ouro: escolha às cegas, sem bans (todos ao mesmo tempo, como no Diamante, mas sem a fase de bans)
    sem_bans = 0 < rank < 10 and not s.get("_cobra")
    simultaneo = bool(s.get("_simultaneo_txt")) or (0 < rank <= 12 and not s.get("_cobra"))
    # Mesmo modelo nos telemóveis de um grupo que mistura escalões.
    if not simultaneo and membros:
        maior = max([rank or 0] + [mb.get("rank") or 0 for mb in membros])
        comum = faixa_de_rank({"rankedRank": maior}) if maior else faixa
        if comum == "todos" and s.get("_cobra"):
            comum = "mitico"
        if comum != faixa:
            alternativo = motor_de(comum)
            if alternativo is not None:
                faixa, m = comum, alternativo
                meus, mestria = _conta(perfil, mestria_de, m, mapa_id, modo)
    if simultaneo and faixa != "todos":
        # escolhas ao mesmo tempo = lobby sem Míticos, seja qual for o rank de quem usa: contam esses jogos
        faixa = "todos"
        m = motor_de(faixa) or m
    if simultaneo:
        leitura["somos_primeiros"] = None     # não há ordem de picks
        out["simultaneo"] = True
    slm = leitura.get("slots_nos")
    if leitura.get("fase") == "minha_vez" and not simultaneo and slm and eu is not None and eu < len(slm):
        # é a minha vez: quem escolhe antes de mim já escolheu, mesmo que o visto não se tenha visto. A 25/12 só se viu 1
        # dos 3 vistos deles e as sugestões não contaram com o Mico, que estava lá à vista
        slt = [x for x in range(1, 7) if x not in slm]
        tn = [bool(v) or slm[i] < slm[eu] for i, v in enumerate((list(tn) + [False] * 3)[:3])]
        td = [bool(v) or slt[i] < slm[eu] for i, v in enumerate((list(td) + [False] * 3)[:3])]
        leitura["trancados_nos"], leitura["trancados_deles"] = tn, td
        for k, v in (("_tr_nos", tn), ("_tr_deles", td)):
            s[k] = [bool(a or b) for a, b in zip(s.get(k) or [False] * 3, v)]
        picks_linhas = [x or (pk["nossos"][i] if tn[i] else None) for i, x in enumerate(picks_linhas)]
        confirmados = [picks_linhas[i] if i < len(picks_linhas) and tn[i] else None for i in range(3)]
        nossos = [b for b in picks_linhas if b]
    deles = _inimigos(s, leitura, retratos, bans, [] if simultaneo else confirmados)
    if tag and s.get("recortes"):
        _ultimo[tag] = {"sid": sid, "t": time.time(), "recortes": dict(s["recortes"]), "lidos_d": list(pk["deles"]),
                        "lidos_n": list(pk["nossos"]), "feito": False}
        if len(_ultimo) > 2000:
            _ultimo.pop(next(iter(_ultimo)), None)
    base = {"mapa_id": mapa_id, "modo": modo, "nossos": nossos, "deles": deles, "bans": bans,
            "somos_primeiros": bool(leitura.get("somos_primeiros"))}
    if leitura.get("fase") == "ban" and not simultaneo:
        base["primeiros"] = leitura.get("somos_primeiros")       # None = ainda não se sabe quem abre
    base["solo"] = len(membros) <= 1
    grupo = tuple(sorted(mb["sid"] for mb in membros))
    if grupo != s.get("_grupo_ativo"):
        s["_grupo_ativo"] = grupo
        for chave in ("_bans_ditos", "_ban_meu", "_pt_visto"):
            s.pop(chave, None)
    if simultaneo:
        base["simultaneo"] = True
    out["eu_linha"] = eu
    if bans:
        s["_bans_vistos"] = bans
    s["_ctx"] = {"cego": simultaneo, "bans": s.get("_bans_vistos") or [], "mapa_id": mapa_id, "modo": modo, "faixa": faixa, "eu": eu if eu is not None else s.get("_ctx", {}).get("eu"),
                 "serie": not simultaneo and (bool(s.get("_cobra")) or rank >= 13)}
    s["_grupo"] = max(1, min(3, sum(not mb.get("sem_app") for mb in membros)))
    por_linha = {mb["linha"]: mb.get("mestria") or {} for mb in membros if mb.get("linha") is not None}
    if eu is not None:
        por_linha[eu] = mestria
    s["_ajustes_linha"] = {ln: {int(k): motor_draft.Motor.conforto(v) for k, v in ms.items()}
                           for ln, ms in por_linha.items()}
    if eu is not None:
        if not simultaneo:
            # número do meu pick: o que está na minha linha (os colegas podem ter trocado a ordem); sem ele, a ordem
            # normal de cima para baixo
            slots = leitura.get("slots_nos") or list(slots_de(base["somos_primeiros"])[0])
            base["meu_slot"] = slots[eu]
            out["meu_slot"] = slots[eu]
        if eu < len(picks_linhas) and picks_linhas[eu] and not (tn[eu] if eu < len(tn) else False):
            # o que eu estou a experimentar (hover) não é um colega: senão saía das sugestões assim que lhe
            # tocava e contava como "par" comigo próprio
            base["nossos"] = nossos = [b for i, b in enumerate(picks_linhas) if b and i != eu]
        if not simultaneo:
            # um colega que escolhe depois de mim e anda a experimentar brawlers não é um pick: na minha vez a
            # sugestão saltava a cada toque dele. Contam os confirmados e quem escolhe antes de mim
            antes = lambda i: slots[i] < slots[eu] if i < len(slots) else False
            base["nossos"] = nossos = [b for i, b in enumerate(picks_linhas)
                                       if b and i != eu and ((tn[i] if i < len(tn) else False) or antes(i))]
    else:
        # sem saber qual é a minha linha, só contam os picks confirmados: um brawler sem visto pode ser o meu hover,
        # e a sugestão saltava de cada vez que eu tocava na sugerida (Chuck -> Jessie -> 8-Bit, visto a 3/12). No
        # Diamante (todos ao mesmo tempo) é igual: antes o meu próprio hover contava como colega
        base["nossos"] = nossos = [b for i, b in enumerate(picks_linhas) if b and i < len(tn) and tn[i]]
    # de quem é a vez, pelos vistos verdes (qualquer língua); o texto do cabeçalho, quando se lê, tem prioridade
    tn, td = leitura.get("trancados_nos") or [], leitura.get("trancados_deles") or []
    if simultaneo:
        # Diamante: depois dos bans, todos escolhem ao mesmo tempo ("TIME TO PICK"). Não há "tua vez" nem ordem:
        # as sugestões aparecem logo e ficam até confirmares o teu
        sinais = any(tn) or any(td) or leitura.get("bans_revelados") or "TIMETOP" in cab or sem_bans
        if not sinais:
            leitura["fase"] = "ban"
        else:
            meu_ok = eu is not None and eu < len(tn) and tn[eu]
            leitura["fase"] = "pick" if (meu_ok or (len(tn) == 3 and all(tn))) else "minha_vez"
        leitura["fase_visual"] = True
    if leitura.get("fase") == "ban" and (any(tn) or any(td) or leitura.get("bans_revelados")):
        leitura["fase"] = None            # texto mal lido: com picks confirmados ou bans à vista já não há bans
    elif leitura.get("fase") == "pick" and not any(tn) and not any(td) and not leitura.get("bans_revelados") \
            and "PICK" not in (leitura.get("cabecalho") or "").upper():
        # no tablet o "BAN A BRAWLER" às vezes lê-se só "TURN": sem picks e com os bans escondidos ainda é a fase de bans
        leitura["fase"] = "ban"
        leitura["fase_visual"] = True
    fv = None if simultaneo else fase_visual(leitura.get("trancados_nos"), leitura.get("trancados_deles"),
                                             leitura.get("somos_primeiros"), s["_ctx"]["eu"], leitura.get("bans_revelados"),
                                             leitura.get("slots_nos"))
    fm = None if simultaneo else ordem.fase(leitura, s["_ctx"]["eu"])
    if fm:
        # a moldura branca do jogo diz de quem é a vez nesta captura: vale mais do que o texto e do que as contas
        if fm != leitura.get("fase"):
            leitura["fase_visual"] = True
        leitura["fase"] = fv = fm
    # escolhi: até a vez mudar (~3 s) o jogo pisca entre o visto verde e o número na minha linha, e o cartão piscava
    # com ele entre "a tua vez" e "espera". Com o visto (e sem a caixa branca) visto 2 vezes na minha vez, está feito
    eu_l, tr = s["_ctx"]["eu"], leitura.get("trancados_nos")
    if eu_l is not None and tr and not simultaneo:
        cx = leitura.get("caixas") or [False] * 3
        if tr[eu_l] and not cx[eu_l] and (leitura.get("moldura") or (None, None))[:2] == ("nos", eu_l):
            s["_meu_visto"] = s.get("_meu_visto", 0) + 1
        if s.get("_meu_visto", 0) >= 2:
            tr[eu_l] = True
            if leitura.get("fase") == "minha_vez":
                leitura["fase"] = fv = "pick"
    if fv and not leitura.get("fase"):
        leitura["fase"] = fv
        leitura["fase_visual"] = True
    elif fv == "minha_vez" and leitura.get("fase") == "pick" and "PICK" not in (leitura.get("cabecalho") or "").upper():
        # só se leu "TURN" (o nome de quem escolhe ficou por ler): os vistos dizem que é a tua vez
        leitura["fase"] = fv
        leitura["fase_visual"] = True
    # depois de os picks começarem não se volta à fase de bans: uma leitura com o cabeçalho mal lido e os vistos
    # a meio da animação dava "ban" no meio dos picks (o cartão trocava para os bans durante 1 s; visto a 3/12).
    # Um draft novo a sério apaga a sessão antes de chegar aqui (_novo_draft)
    if leitura.get("fase") in ("pick", "minha_vez"):
        s["_n_pick"] = s.get("_n_pick", 0) + 1
    elif leitura.get("fase") == "ban" and s.get("_trancados_max", 0) > 0:
        # (só depois de um pick confirmado: um draft cancelado no 1.º pick e outro logo a seguir na mesma sessão
        # tem de voltar aos bans)
        leitura["fase"] = s.get("_fase_ant") if s.get("_fase_ant") in ("pick", "minha_vez") else "pick"
        leitura["fase_corrigida"] = True
    if leitura.get("fase"):
        s["_fase_ant"] = leitura["fase"]
    falta = _falta_ler(s, leitura, eu, bool(perfil), not simultaneo, mapa_id, pk, time.time())
    out["pronto"] = falta is None
    if falta:
        out["falta"] = falta
    if leitura.get("fase") == "ban":
        # o que os colegas já estão a banir sai das sugestões (o meu próprio ban em escolha não)
        colegas = [b for i, b in enumerate(leitura.get("bans_a_escolher") or []) if b and i != eu]
        out["colegas_banem"] = colegas
        # tu e os amigos com o Trunfo: o melhor trio que as vossas contas permitem neste mapa. Esses não se banem (às
        # cegas, no Diamante, são vossos; um de cada vez, se provavelmente lá chegarem) e banem-se os que mais os
        # prejudicam. Pela ordem das linhas, para dar o mesmo em todos os telemóveis
        sl = None if simultaneo else leitura.get("slots_nos")
        eq = [{"meus": mb["meus"], "mestria": mb.get("mestria") or {}, "eu": mb.get("sid") == sid, "linha": mb["linha"],
               "slot": sl[mb["linha"]] if sl and mb["linha"] < len(sl) else None}
              for mb in sorted(membros, key=lambda mb: mb["linha"]) if mb.get("meus")]
        if meus and not any(x["eu"] for x in eq):
            eq = [{"meus": meus, "mestria": mestria, "eu": True, "linha": eu,
                   "slot": sl[eu] if sl and eu is not None and eu < len(sl) else None}] + eq
        eq = eq[:3]
        plano_b = m.plano_bans({**base, "classes": classes, "equipa": eq})
        nomes_eq = {mb.get("linha"): mb.get("nome") for mb in membros}
        if len(plano_b["trio"]) > 1:
            out["trio"] = [{"brawler": b, "nome": nomes_eq.get(x["linha"]), "eu": x["eu"], "linha": x["linha"]}
                           for x, b in zip(eq, plano_b["trio"])]
        out["guardar"] = plano_b["guardar"]
        abre = next(((x, b) for x, b in zip(eq, plano_b["trio"]) if x["slot"] == 1 and b in plano_b["guardar"]), None)
        if abre:
            out["protegido"] = {"brawler": abre[1], "nome": None if abre[0]["eu"] else nomes_eq.get(abre[0]["linha"])}
        out["banir"] = m.recomendar({**base, "bans": base["bans"] + colegas, "equipa": eq, "plano": plano_b, "fase": "ban"}, 8)
        # (na leitura em que os bans ficam prontos, só eles: isto vai na seguinte, 0,1 s depois)
        out["os_teus_melhores"] = m.recomendar({**base, "meus": meus, "mestria": mestria}, 3) \
            if meus and s.get("_bans_ditos") else []
        # o cartão diz "não banir" por cima destes: nenhum pode estar também nos bans sugeridos
        ditos = {x["brawler"] for x in out["banir"][:3]}
        out["os_teus_melhores"] = [x for x in out["os_teus_melhores"] if x["brawler"] not in ditos]
        # um colega está a banir um dos teus 2 melhores neste mapa: avisa (dá tempo de pedir outro no quick chat)
        meu_trio = [t["brawler"] for t in out.get("trio") or [] if t["eu"]]
        tirados = [b for b in meu_trio + [x["brawler"] for x in out["os_teus_melhores"][:2]] if b in colegas]
        if tirados:
            out["colega_bane_o_teu"] = tirados[0]
    else:
        # os picks que o plano de equipa dá aos amigos que escolhem antes de mim contam como já feitos
        sl = leitura.get("slots_nos")
        out["equipa"] = equipa.plano_equipa(m, {**base, "classes": classes}, membros, confirmados, leitura.get("fase"), [], sl) if len(membros) > 1 else []
        aliados = list(nossos)
        plano_meu = next((p["pick"] for p in out["equipa"] if p["linha"] == eu and p.get("pick") and not p.get("feito")), None)
        if out["equipa"]:
            # com amigos: em vez do brawler em que cada um está a mexer, conta o que o plano lhe dá
            linhas_am = {p["linha"] for p in out["equipa"]}
            aliados = [b for i, b in enumerate(picks_linhas) if b and i != eu and
                       ((i < len(tn) and tn[i]) or (i not in linhas_am and b in nossos))]
            aliados += [p["pick"] for p in out["equipa"] if p.get("pick") and not p.get("feito") and p["linha"] != eu
                        and p["pick"] not in aliados]
        aliados = aliados[:2]
        mine = {**base, "nossos": aliados}
        if len(membros) == 2:
            parceiro = next((p.get("pick") for p in out["equipa"] if p["linha"] != eu), None)
            mine.update(duo=True, parceiro=parceiro)
        meu_feito = not simultaneo and eu is not None and eu < len(tn) and tn[eu]
        # depois de mostrada, a sugestão só muda se alguém confirmar um pick (ou aparecer um ban ou o mapa): não muda
        # por um colega andar a mexer nos brawlers
        firme = (mapa_id, modo, faixa, grupo, mine.get("parceiro"), simultaneo, eu, base.get("meu_slot"), plano_meu, tuple(sorted(meus or [])), tuple(sl or []), tuple(b for i, b in enumerate(confirmados) if i != eu), tuple(sorted(
            pk["deles"][i] or 0 for i, v in enumerate(td[:3]) if v)), tuple(sorted(bans)), tuple(sorted(
                p["pick"] for p in out["equipa"] if p.get("pick") and p["linha"] != eu)))
        visto = s.get("_pt_visto") if leitura.get("fase") == "minha_vez" else None
        if visto and visto[0] == firme and not meu_feito:
            out["para_ti"] = copy.deepcopy(visto[1])
        else:
            # com o meu confirmado já não há nada a sugerir-me
            out["para_ti"] = [] if meu_feito else m.recomendar({**mine, "meus": meus, "mestria": mestria, "plano_meu": plano_meu}, 5) if meus is not None \
                else m.recomendar(mine, 5)
            if plano_meu:
                # a 1.ª sugestão é a do plano de equipa (o que os amigos veem no cartão deles para ti)
                out["para_ti"].sort(key=lambda x: x["brawler"] != plano_meu)
            if leitura.get("fase") == "minha_vez" and out["pronto"] and out["para_ti"]:
                s["_pt_dito"] = [x["brawler"] for x in out["para_ti"][:3]]
                s["_pt_estado"] = {**mine, "meus": meus, "mestria": mestria,
                                   "previstas": {x["brawler"]: x["prob"] for x in out["para_ti"] if "prob" in x}}
                s["_pt_visto"] = (firme, copy.deepcopy(out["para_ti"]))
        out["para_colegas"] = m.recomendar({**mine, "solo": False, "duo": False}, 3)
        # a jogar com desconhecidos: o que lhes pedir no quick chat (o Ranked de novembro deixa pedir uma classe):
        # a classe do melhor pick para eles agora. Só enquanto algum colega ainda não confirmou
        falta_colega = any(not (tn[i] if i < len(tn) else False) for i in range(3) if i != eu)
        if len(membros) <= 1 and falta_colega and out["para_colegas"] and classes:
            c = classes.get(out["para_colegas"][0]["brawler"])
            if c in plano_mod.CLASSE_PT:
                out["pedir_classe"] = plano_mod.CLASSE_PT[c]
        # os 6 picks feitos: com os vistos verdes, só quando os 6 estão confirmados (um colega ainda a escolher
        # não conta); sem vistos neste aparelho, quando há brawler nos 6 lugares
        picks6 = sum(1 for b in pk["nossos"] if b) == 3 and sum(1 for b in pk["deles"] if b) == 3
        if picks6 and (s.get("_trancados", 0) >= 6 or s.get("_trancados_max", 0) == 0):
            out["plano"] = _plano_com_picks(m, s, classes)
        elif simultaneo and leitura.get("fase") == "pick":
            # o meu já está confirmado e os deles não se vão ver: o plano aparece logo, enquanto se espera
            out["plano"] = _plano_com_picks(m, s, classes)
        _juntar_build(out, motor_de, perfil, s, classes)
    if leitura.get("fase") == "ban" and len(membros) > 1:
        # a divisão dos bans entre os amigos faz-se com a mesma lista em todos os telemóveis (sem tirar o que cada
        # um já está a escolher, que muda de telemóvel para telemóvel): antes, assim que alguém tocava num
        # brawler, os cartões podiam dizer bans diferentes para a mesma pessoa
        lista_eq = m.recomendar({**base, "fase": "ban", "equipa": eq, "plano": plano_b}, 8)
        # "ganha ao teu X" é sobre os meus brawlers: a lista da equipa fala dos do primeiro amigo
        do_teu = {x["brawler"]: x.get("ganha_ao_teu") for x in out["banir"]}
        lista_eq = [{**{k: v for k, v in x.items() if k != "ganha_ao_teu"},
                     **({"ganha_ao_teu": do_teu[x["brawler"]]} if do_teu.get(x["brawler"]) else {})} for x in lista_eq]
        sl = leitura.get("slots_nos")
        # o ban que cada telemóvel já mostrou ao seu dono fica com ele (um amigo que só agora se ligou leva outro)
        fixos = {mb["linha"]: (_sessoes.get(mb.get("sid")) or {}).get("_ban_meu") for mb in membros
                 if (_sessoes.get(mb.get("sid")) or {}).get("_grupo_ativo") == grupo}
        # (se um amigo que entrou depois o tem e o vai jogar, esse ban deixa de valer)
        fixos = {ln: b for ln, b in fixos.items() if b and b not in out["guardar"]}
        dado, reserva = equipa.dividir_bans(membros, [x["brawler"] for x in lista_eq], sl, leitura.get("bans_a_escolher"), fixos)
        out["equipa"] = equipa.plano_equipa(m, base, membros, confirmados, "ban", lista_eq, sl, dado)
        out["bans_equipa"] = equipa.bans_da_equipa(membros, eu, dado, reserva, {x["brawler"]: x for x in lista_eq}, sl)
        meu = next((e.get("ban") for e in out["equipa"] if e.get("linha") == eu), None)
        dos_outros = {e.get("ban") for e in out["equipa"] if e.get("linha") != eu and e.get("ban")}
        if meu:
            # o meu ban da divisão vem primeiro nas minhas sugestões; a seguir, alternativas que não sejam os bans
            # dados aos amigos (antes os 2 telemóveis mostravam os mesmos 2 bans, só por outra ordem)
            item = next((x for x in lista_eq if x["brawler"] == meu), None)
            out["banir"] = ([item] if item else []) + [x for x in out["banir"]
                                                        if x["brawler"] != meu and x["brawler"] not in dos_outros]
    if out.get("banir"):
        if len(membros) <= 1:
            # os que já se mostraram ficam pela mesma ordem, enquanto continuarem a ser bons bans
            pos = {b: i for i, b in enumerate(s.get("_bans_ditos") or [])}
            out["banir"].sort(key=lambda x: pos.get(x["brawler"], 9))
        out["banir"] = out["banir"][:5]
        if out["pronto"] and leitura.get("fase") == "ban":
            s["_bans_ditos"] = [x["brawler"] for x in out["banir"][:3]]
            s["_ban_meu"] = out["banir"][0]["brawler"]
    # amigos com o Trunfo neste draft: o nome de cada um (comentários e plano) e, quando um deles está a escolher,
    # o que o Trunfo dele lhe está a sugerir nesse momento (aparece no teu cartão: "a recomendar ao X")
    nomes_amigos, amigos_vez = {}, {}
    for mb in membros:
        if mb.get("sid") == sid or mb.get("linha") is None:
            continue
        nomes_amigos[mb["linha"]] = mb["nome"]
        so = _sessoes.get(mb["sid"]) or {}
        o = so.get("_out_ant") or {}
        # a linha dele ainda sem visto no MEU ecrã (a sessão dele pode estar meio segundo atrasada depois do pick)
        ja = tn[mb["linha"]] if mb["linha"] < len(tn) else False
        if not ja and time.time() - so.get("_visto", 0) < 5 and (o.get("leitura") or {}).get("fase") == "minha_vez" \
                and not o.get("simultaneo"):
            recs = [x["brawler"] for x in (o.get("para_ti") or [])[:3] if x.get("brawler")]
            if recs:
                amigos_vez[mb["linha"]] = (mb["nome"], recs)
    s["_nomes_amigos"] = nomes_amigos
    if amigos_vez and leitura.get("fase") == "pick":
        ln, (nm, recs) = sorted(amigos_vez.items())[0]
        out["amigo_agora"] = {"nome": nm, "linha": ln, "recs": recs}
    # comentários ao vivo (para ler enquanto esperas pela tua vez): só com picks confirmados
    def abrir():
        """Quem abre o nosso draft e o que o Trunfo lhe sugere: o mesmo que está no cartão dele."""
        sl = leitura.get("slots_nos") or []
        ln = sl.index(1) if 1 in sl else None
        if ln is None or any(leitura.get("trancados_nos") or []):
            return None
        if ln == eu:
            b = next((x["brawler"] for x in out.get("para_ti") or []), None)
            return (b, None, True) if b else None
        p = next((e for e in out.get("equipa") or [] if e.get("linha") == ln and e.get("pick")), None)
        if p:
            return p["pick"], p.get("nome") or nomes_amigos.get(ln), False
        r = m.recomendar({**base, "nossos": [], "deles": [], "meu_slot": 1}, 1)
        return (r[0]["brawler"], None, False) if r else None
    try:
        out["comentarios"], pd = comentario.atualizar(s, m, mapa_id, modo, classes, leitura, s["_ctx"]["eu"],
                                                      leitura.get("mapa"), simultaneo=simultaneo,
                                                      slots=leitura.get("slots_nos"), amigos=nomes_amigos,
                                                      amigos_vez=amigos_vez, abrir=abrir)
        final = out.get("plano")
        if final and not final.get("parcial") and not final.get("sem_mapa"):
            out["draft_pct"] = final["previsao"]
        pr = out.get("protegido")
        if pr:
            b = "{b%d}" % pr["brawler"]
            txt = (f"Não banam o {b}: {pr['nome']} abre o draft com ele." if pr.get("nome")
                   else f"Não banas o {b}: abres o draft com ele.")
            out["comentarios"] = comentario.extra(s, "protegido", {"txt": txt, "tipo": "bom", "b": pr["brawler"]})
    except Exception:
        out["comentarios"] = s.get("_coment", [])[-8:]
        traceback.print_exc()
    out["amigos"] = [x["nome"] for x in membros if x.get("sid") != sid]
    s["_sid_amigos"] = [x["sid"] for x in membros if x.get("sid") != sid]
    # picks deles confirmados que não se reconheceram (normalmente uma skin): a app diz que faltam e que o Trunfo
    # aprende o retrato no fim do jogo; as sugestões contam só com os que se leram
    # (só depois de 3 leituras seguidas assim: durante a animação do pick o retrato fica um instante por ler)
    por_ler = s.setdefault("_por_ler", [0, 0, 0])
    for i, x in enumerate((leitura.get("deles") or [])[:3]):
        falta = (td[i] if i < len(td) else False) and not x.get("brawler") and not pk["deles"][i]
        por_ler[i] = por_ler[i] + 1 if falta else 0
    out["deles_por_ler"] = sum(1 for n in por_ler if n >= 3)
    out["mapa_id"] = mapa_id
    out["faixa"] = faixa
    out["ms_total"] = round((time.time() - t0) * 1000)
    s["_out_ant"] = out
    return out
