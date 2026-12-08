"""Gadgets: o que cada um faz (texto oficial na wiki do Brawl Stars) e como o usar NESTE draft.

A descrição vem da página de cada brawler na wiki (brawlstars.fandom.com, API pública do MediaWiki), guardada em
gadgets.json e renovada uma vez por semana (gadgets novos entram sozinhos). Daí sai o tipo de efeito (salto,
escudo, cura, controlo, dano...) e, com os confrontos do draft, quando e contra quem o usar. Grau C: o efeito é o
oficial; o "quando" é a regra habitual de quem joga, ligada aos confrontos medidos deste draft.
"""
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

API = "https://brawlstars.fandom.com/api.php"
AGENTE = "TrunfoBot/1.0 (ajuda de draft; contacto no site)"
VALIDADE = 7 * 86400

_lock = threading.Lock()
_cache = {"t": 0.0, "dados": None}

# tipo de efeito pelas palavras da descrição oficial (a ordem conta: o 1.º que bater)
TIPOS = [
    ("cura", r"\bheal(?:s|ing|ed)?\b|restor\w* (?:\w+ )*health|regenerat|recover|health (?:is )?(?:fully )?restored"),
    ("escudo", r"shield|damage reduction|invulnerab|immune|immunity|reduc\w* (?:\w+ )*damage|take[s]? less damage|"
               r"can ?not fall under"),
    ("salto", r"\bdash|\bjump|\bleap|teleport|blink|\bflies|\bfly\b|movement speed|moves? faster|runs? faster|"
              r"speed boost|\bcharges? forward|\bvault|travels? to|moves? \d+% faster|invisib|untargetable|"
              r"shadow realm"),
    ("controlo", r"\bstun|\bslow|knock|\bpull|\bpush|\broot|silenc|freez|confus|\bsnare|\bbind|in the air|airborne"),
    ("visao", r"reveal|vision|\bsee\b"),
    ("invocar", r"spawn|summon|turret|\bpet\b|\bminion|\bdeploy|\bporter"),
    ("paredes", r"\bwall|barrier|obstacle|\bcover\b|sandbag|rebuild|bushes"),
    ("dano", r"damage|explod|projectile|\bammo|reload|\bshot|\battack|\brange|attack speed|home[s]? in|"
             r"super|\brage|pierce|\bfire|\bnext \w+"),
]
TIPO_PT = {"cura": "cura", "escudo": "escudo", "controlo": "controlo", "salto": "salto", "visao": "revela",
           "invocar": "invoca", "paredes": "paredes", "dano": "dano", "apoio": "reforço"}

# revistos um a um (8/12/2026) onde as palavras enganam: o efeito principal de cada um
TIPO_FIXO = {
    "LIFE PLANT": "paredes", "SUPER TOTEM": "apoio", "ASTEROID BELT": "escudo", "SALTY BARREL": "paredes",
    "CLONE PROJECTOR": "salto", "LOLLIPOP DROP": "salto", "FLYING HOOK": "salto", "SWEET DREAMS": "controlo",
    "SNEAKY SNEAKERS": "salto", "RETURN TO SENDER": "escudo", "TRANSPLANT": "apoio", "POWER SURGE": "apoio",
    "POWER SHIELD": "escudo", "NA-AH!": "controlo", "WATCHTOWER": "visao", "RESERVE BUOY": "apoio",
    "ROTTEN BANANA": "apoio", "SUGAR RUSH": "apoio", "BACKSTAGE PASS": "salto", "MULTIBALL LAUNCHER": "paredes",
    "MULTIBALL": "dano", "REVERSE POLARITY": "dano", "ACID SPRAY": "dano", "COOKIE CRUMBS": "dano",
    "GHOST TRAIN": "salto", "POISON MUSHROOM": "controlo", "ALL EYEZ ON ME": "controlo",
    "BACK TO THE FINXTURE": "salto", "NO ESCAPE": "controlo", "FLOATY TIME": "apoio", "WALL OF SOUND": "paredes",
    "GREEN GRENADE": "controlo", "PERFECT PITCH": "dano", "SERVICE BELL": "apoio", "FOR THE QUEEN!": "dano",
    "OUT OF LINE": "apoio", "CAPO-WHAT?": "apoio", "REROUTING": "apoio", "DODGY DIGGING": "apoio",
    "LONGER STRINGS": "apoio", "SNAPPY SHOOTING": "apoio", "CANDY BEANS": "apoio", "METAMOTHOSIS": "apoio",
    "COLD-BLOODED": "apoio", "ORDER: SWAP": "apoio", "ELEMENTALIST": "apoio", "NAJIA JAR": "salto",
    "PHASE SHIFTER": "salto", "T-BONE MISSILE": "dano", "PIGGY BANK": "dano", "SPEED ZONE": "apoio",
    "BREAKTHROUGH": "dano", "INSTAPOISON": "dano", "TELESCOPE TRAP": "visao",
}
PERTO = ("Tank", "Assassin")


def tipo_de(descricao, nome=None):
    if nome and nome.upper() in TIPO_FIXO:
        return TIPO_FIXO[nome.upper()]
    d = (descricao or "").lower()
    for t, rx in TIPOS:
        if re.search(rx, d):
            return t
    return None


def _titulo(nome):
    """Nome oficial (maiúsculas) -> título da página na wiki."""
    especiais = {"MR. P": "Mr. P", "8-BIT": "8-Bit", "R-T": "R-T", "LARRY & LAWRIE": "Larry & Lawrie"}
    if nome in especiais:
        return especiais[nome]
    return " ".join(w[:1].upper() + w[1:].lower() for w in nome.split(" "))


def _wikitext(titulo):
    q = urllib.parse.urlencode({"action": "parse", "page": titulo, "prop": "wikitext", "format": "json",
                                "redirects": 1})
    req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    return ((d.get("parse") or {}).get("wikitext") or {}).get("*")


def _pesquisa(texto):
    q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": texto, "srlimit": 5, "format": "json"})
    req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    for x in (d.get("query") or {}).get("search") or []:
        if x.get("title", "").lower().startswith(texto.lower()):
            return x["title"]
    return None


def extrair(wikitext):
    """{nome do gadget em maiúsculas: descrição oficial curta} da secção ==Gadgets==."""
    if not wikitext:
        return {}
    m0 = re.search(r"(?m)^==\s*Gadgets?\s*==\s*$", wikitext)     # "==Gadgets==" ou "== Gadgets ==" (Cosmo)
    if not m0:
        return {}
    i = m0.end()
    m = re.search(r"\n==[^=]", wikitext[i:])      # a secção seguinte do mesmo nível (não as ===sub===)
    sec = wikitext[i:i + m.start()] if m else wikitext[i:]
    out = {}
    for m in re.finditer(r"===\s*([^=\n]+?)\s*===\s*\n\s*\{\{Quote\|(.+?)\}\}", sec, re.S):
        nome = re.sub(r"\[\[|\]\]", "", m.group(1)).strip().upper()
        txt = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", m.group(2)).strip()
        out[nome] = txt
    return out


def atualizar(nomes_brawlers, pasta, log=print, pausa=1.0):
    """Vai buscar a secção de gadgets de cada brawler (1 pedido por segundo). nomes_brawlers: {id: NOME}."""
    f = os.path.join(pasta, "gadgets.json")
    dados = carregar(pasta) or {}
    novos = 0
    for b, nome in sorted(nomes_brawlers.items()):
        try:
            g = extrair(_wikitext(_titulo(nome)))
            if not g:
                # página com outro nome (ex.: um brawler com o nome de outra coisa): a 1.ª da pesquisa
                time.sleep(pausa)
                t2 = _pesquisa(_titulo(nome))
                if t2:
                    time.sleep(pausa)
                    g = extrair(_wikitext(t2))
        except Exception as e:
            log(f"gadgets: {nome}: {e}")
            g = {}
        if g:
            dados[str(b)] = g
            novos += 1
        time.sleep(pausa)
    if novos:
        with open(f + ".novo", "w") as fh:
            json.dump({"t": time.time(), "gadgets": dados}, fh, ensure_ascii=False)
        os.replace(f + ".novo", f)
        with _lock:
            _cache.update(t=time.time(), dados=dados)
    log(f"gadgets: {novos} brawlers com descrição")
    return novos


def carregar(pasta):
    with _lock:
        if _cache["dados"] is not None:
            return _cache["dados"]
    try:
        with open(os.path.join(pasta, "gadgets.json")) as fh:
            d = json.load(fh)
        with _lock:
            _cache.update(t=d.get("t", 0), dados=d.get("gadgets") or {})
        return _cache["dados"]
    except Exception:
        return None


def precisa_atualizar(pasta):
    try:
        with open(os.path.join(pasta, "gadgets.json")) as fh:
            return time.time() - json.load(fh).get("t", 0) > VALIDADE
    except Exception:
        return True


def dica(tipo, eu_classe, nome, procura=None, evita=None, foco=None, perto_deles=None):
    """Quando e contra quem usar um gadget deste tipo, com os nomes deste draft. Devolve texto ou None."""
    alvo = procura or foco
    if tipo == "salto":
        if eu_classe in PERTO and alvo:
            return f"Gadget {nome} (salto): usa-o para chegar ao {alvo} e acabá-lo; não o gastes para fugir."
        if evita:
            return f"Gadget {nome} (salto): guarda-o para fugir quando o {evita} te apanhar."
        return f"Gadget {nome} (salto): guarda-o para fugir, não para entrar."
    if tipo in ("escudo", "cura"):
        quem = evita or alvo
        return (f"Gadget {nome} ({TIPO_PT[tipo]}): usa-o a meio da troca com o {quem}, quando já levaste dano, "
                "e não antes.") if quem else f"Gadget {nome} ({TIPO_PT[tipo]}): usa-o a meio de uma troca, não antes."
    if tipo == "controlo":
        quem = (perto_deles or [None])[0] or evita or alvo
        return (f"Gadget {nome} (controlo): guarda-o para parar o {quem} quando entrar."
                if quem else f"Gadget {nome} (controlo): guarda-o para quem entrar em cima de ti.")
    if tipo == "dano":
        return (f"Gadget {nome} (dano): usa-o para acabar o {alvo} quando estiver com pouca vida."
                if alvo else f"Gadget {nome} (dano): usa-o para acabar quem estiver com pouca vida.")
    if tipo == "visao":
        return f"Gadget {nome} (revela): usa-o antes de entrar nos arbustos onde eles se escondem."
    if tipo == "invocar":
        return (f"Gadget {nome} (invoca): põe-no entre ti e o {evita} quando ele vier."
                if evita else f"Gadget {nome} (invoca): usa-o para segurar a tua lane.")
    if tipo == "apoio":
        return (f"Gadget {nome} (reforço): usa-o mesmo antes de entrares na luta com o {alvo}, não depois."
                if alvo else f"Gadget {nome} (reforço): usa-o mesmo antes de uma luta, não depois.")
    if tipo == "paredes":
        return f"Gadget {nome} (paredes): usa-o para te tapares quando trocam tiros em campo aberto."
    return None
