"""Buffs e nerfs oficiais, lidos sozinhos das notas de versão da Supercell (blog oficial do Brawl Stars).

- De 3 em 3 horas o servidor vê a lista do blog, abre as 2 notas de versão mais recentes e tira de cada
  "MAINTENANCE - <data>" (e do início da nota) as mudanças por brawler. As notas são atualizadas a cada
  manutenção, por isso cada mudança tem um id próprio e só se avisa uma vez.
- Só conta o modo normal: secções de Brawl Arena, NanoPowers, eventos e modificadores ficam de fora.
- Buff ou nerf: pelo título da secção (BUFFS / NERFS) ou, sem título, pelo sentido de cada número
  (mais vida, dano, alcance = buff; mais tempo de recarga = nerf). Na dúvida fica "mudança".
- O robots.txt da Supercell permite tudo; identifica-se como o Trunfo, poucas vezes por dia.
"""
import calendar
import hashlib
import html
import json
import os
import re
import time
import unicodedata
import urllib.request

LISTA = "https://supercell.com/en/games/brawlstars/blog/"
UA = "Trunfo/1.0 (draft helper; +https://dinissousa.pt)"
MESES = {m: i + 1 for i, m in enumerate(["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST",
                                          "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"])}
FORA = ("ARENA", "NANOPOWER", "ANGELIC", "STRANGER", "BOSS", "EVENT", "MODIFIER", "CHALLENGE", "MEGA PIG",
        "ROBO RUMBLE", "BIG GAME", "SPECIAL", "BRAWL HOCKEY", "TROPHY")
AO_CONTRARIO = ("RELOAD", "COOLDOWN", "CHARGE TIME", "SPREAD", "DELAY", "WIND", "CAST TIME", "TIME TO",
                "CHARGE UP", "SELF DAMAGE", "DURATION TO", "RECHARGE")


def _norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]+", "", t)


def _buscar(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3_000_000).decode("utf-8", "replace")


def texto(pagina):
    """HTML -> linhas de texto (cada bloco numa linha)."""
    s = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", pagina)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)<h[1-6][^>]*>", "\n## ", s)          # títulos marcados: acabam o bloco anterior
    s = re.sub(r"(?i)</?(p|li|ul|ol|h[1-6]|div|section|article|tr|td|blockquote)[^>]*>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = html.unescape(s)
    linhas = []
    for ln in s.split("\n"):
        ln = re.sub(r"[ \t ]+", " ", ln).strip()
        if ln and ln != "##":
            linhas.append(ln)
    return linhas


def links_notas(pagina):
    """Endereços das notas de versão na lista do blog, pela ordem em que aparecem (as mais novas primeiro)."""
    vistos, out = set(), []
    for m in re.finditer(r'href="([^"]+)"', pagina):
        u = html.unescape(m.group(1))
        if u.startswith("/"):
            u = "https://supercell.com" + u
        if "brawlstars" not in u or "/blog/" not in u:
            continue
        slug = u.rstrip("/").rsplit("/", 1)[-1].lower()
        if not re.search(r"release-notes|update|balance|patch", slug):
            continue
        if u not in vistos:
            vistos.add(u)
            out.append(u)
    return out


def _data(linha, ano):
    m = re.search(r"(JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\s+(\d{1,2})"
                  r"(?:,?\s+(\d{4}))?", linha.upper())
    if not m:
        return None
    a = int(m.group(3) or ano)
    try:
        return calendar.timegm((a, MESES[m.group(1)], int(m.group(2)), 12, 0, 0))
    except (ValueError, OverflowError):
        return None


def _sentido_linha(ln):
    u = ln.upper()
    nums = re.findall(r"(-?\d+(?:[.,]\d+)?)\s*%?\s*(?:→|->|➡|➜|=>|>|TO)\s*(-?\d+(?:[.,]\d+)?)", u)
    sentido = 0
    if nums:
        a, b = (float(x.replace(",", ".")) for x in nums[0])
        sentido = 1 if b > a else -1 if b < a else 0
    elif re.search(r"\bINCREASED\b|\bMORE\b|\bFASTER\b|\bLONGER\b", u):
        sentido = 1
    elif re.search(r"\bREDUCED\b|\bDECREASED\b|\bLESS\b|\bSLOWER\b|\bSHORTER\b", u):
        sentido = -1
    if sentido and any(k in u for k in AO_CONTRARIO):
        sentido = -sentido
    return sentido


def _linhas_partidas(linhas):
    """Mudanças escritas em linha ("SPIKE ... • Dano: 1200 → 1100 • Super: ...") passam a uma por linha."""
    out = []
    for ln in linhas:
        partes = [x.strip() for x in ln.split("•")]
        if partes[0]:
            out.append(partes[0])
        out += ["• " + x for x in partes[1:] if x]
    return out


# palavras que, logo a seguir a um nome, mostram que a linha é uma mudança e não o título do brawler
# ("Max Health: 3000 → 3200" não é o bloco do Max)
_STATS = ("HEALTH", "DAMAGE", "SPEED", "MOVEMENT", "RELOAD", "RANGE", "SUPER", "ATTACK", "HYPERCHARGE", "GADGET",
          "STAR", "SHIELD", "DURATION", "COOLDOWN", "PROJECTILE", "CHARGE", "AMMO", "SPREAD", "WIDTH", "RADIUS",
          "HEAL", "HEALING", "HP", "DPS")


def _padrao_nome(nm):
    """O nome no início da linha, letra a letra (aceita "8-BIT", "8 BIT", "MR. P"), e a palavra acabada:
    antes, "Bo" apanhava "Bonus damage..." e "Max" apanhava "Max Health...", e partiam o bloco do brawler certo."""
    return re.compile(r"^\W*" + r"\W*".join(re.escape(c) for c in nm) + r"(?![A-Z0-9])(?! (?:%s)\b)" % "|".join(_STATS))


def analisar(linhas, nomes, url="", ano=None):
    """linhas da nota -> [{"id", "data", "brawler", "tipo", "linhas", "fonte"}]. nomes: {id: nome}."""
    por_nome = sorted(((_norm(n), int(i), (n or "").upper(), _padrao_nome(_norm(n))) for i, n in nomes.items() if _norm(n)),
                      key=lambda x: -len(x[0]))
    ano = ano or time.gmtime().tm_year
    m = re.search(r"(20\d\d)", url)
    if m:
        ano = int(m.group(1))
    linhas = _linhas_partidas(linhas)
    data = None
    for ln in linhas[:60]:
        data = _data(ln, ano)
        if data:
            break
    data = data or time.time()
    out = []
    est = {"atual": None, "ctx": None, "fora": False, "balanco": False}

    def fecha():
        atual = est["atual"]
        est["atual"] = None
        if atual and atual["linhas"]:
            sent = [_sentido_linha(x) for x in atual["linhas"]]
            tipo = atual["ctx"]
            if not tipo:
                tipo = "buff" if all(x > 0 for x in sent) else "nerf" if all(x < 0 for x in sent) else "mudanca"
            chave = f"{url}|{atual['data']}|{atual['b']}|{'|'.join(atual['linhas'])}"
            out.append({"id": hashlib.sha1(chave.encode()).hexdigest()[:12], "data": int(atual["data"]),
                        "brawler": atual["b"], "tipo": tipo, "linhas": atual["linhas"][:4], "fonte": url})

    for ln in linhas:
        titulo = ln.startswith("## ")
        ln = ln[3:].strip() if titulo else ln
        u = ln.upper()
        n0 = _norm(ln)
        curta = len(ln) <= 48
        marcador = bool(re.match(r"^\s*[•\-\*·]", ln))
        mudanca = marcador or any(x in ln for x in ("→", "->", "➡", "➜")) or bool(re.search(r"\b(INCREASED|REDUCED|DECREASED)\b", u))
        if re.match(r"^\W*(MAINTENANCE|MANUTEN)", u):
            fecha()
            data = _data(ln, ano) or data
            est.update(ctx=None, fora=False, balanco=False)
            continue
        b = None
        if not marcador:
            ua = unicodedata.normalize("NFKD", ln).encode("ascii", "ignore").decode().upper()
            for nm, i, maius, padrao in por_nome:
                if n0.startswith(nm) and padrao.match(ua) and \
                        (curta or re.match(r"^[^:•\-]{1,30}[:\-–]", ln) or ln.startswith(maius + " ")):
                    b = i
                    break
        if b is None and curta and not mudanca:
            if any(k in u for k in FORA):
                fecha()
                est.update(fora=True, balanco=False)
                continue
            if "BUFF" in u or "NERF" in u or "BALANCE" in u or re.search(r"\bCHANGES?\b|ADJUST|REWORK|TUNING", u):
                fecha()
                ctx = "buff" if "BUFF" in u and "NERF" not in u else "nerf" if "NERF" in u and "BUFF" not in u else None
                # "Buffs"/"Nerfs" dentro de um bloco de Brawl Arena continuam fora; um "Balance changes" novo não
                fora = est["fora"] and not ("BALANCE" in u or re.search(r"\bCHANGES?\b", u))
                est.update(fora=fora, balanco=True, ctx=ctx)
                continue
            if titulo or (ln == u and re.search(r"[A-Z]{3}", ln)):
                fecha()                    # outro título (BUG FIXES, NEW SKINS...): acabou o balanço
                est.update(balanco=False)
                continue
        if est["fora"] or not est["balanco"]:
            continue
        if b is not None:
            fecha()
            ctx = est["ctx"]
            if re.search(r"\bBUFF", u) and "NERF" not in u:
                ctx = "buff"
            elif re.search(r"\bNERF", u) and "BUFF" not in u:
                ctx = "nerf"
            est["atual"] = {"b": b, "data": data, "linhas": [], "ctx": ctx}
            # "Bo: Super charge increased" — a mudança vem na mesma linha do nome
            resto = ln.split(":", 1)[1].strip() if ":" in ln else ""
            if resto and mudanca:
                est["atual"]["linhas"].append(resto[:140])
            continue
        if est["atual"] is not None and mudanca and len(est["atual"]["linhas"]) < 8:
            est["atual"]["linhas"].append(re.sub(r"^\s*[•\-\*·]\s*", "", ln)[:140])
    fecha()
    return out


class Noticias:
    def __init__(self, pasta, log=print):
        self.f = os.path.join(pasta, "balanco.json")
        self.log = log
        self.estado = {"ultimo": 0, "erro": "", "n": 0}

    def todas(self):
        try:
            with open(self.f) as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return []

    def atualizar(self, nomes, buscar=_buscar):
        """Lê o blog e junta as mudanças novas. Devolve quantas eram novas."""
        try:
            lista = buscar(LISTA)
            urls = links_notas(lista)[:2]
            velhas = self.todas()
            visto = {x["id"]: x.get("visto") for x in velhas}
            novas, mudou = [], False
            for u in urls:
                frescas = analisar(texto(buscar(u)), nomes, u)
                if not frescas:
                    continue
                # a nota lida agora substitui o que se tinha tirado dela antes: se a leitura melhorar (ou a
                # Supercell corrigir a nota), as entradas antigas e erradas saem em vez de ficarem ao lado
                antes = {x["id"] for x in velhas if x.get("fonte") == u}
                agora = {x["id"] for x in frescas}
                if antes - agora:
                    mudou = True
                velhas = [x for x in velhas if x.get("fonte") != u]
                for x in frescas:
                    x["visto"] = visto.get(x["id"]) or int(time.time())
                    if x["id"] not in visto:
                        novas.append(x)
                    else:
                        velhas.append(x)
            if novas or mudou:
                limite = time.time() - 120 * 86400
                tudo = [x for x in velhas + novas if x.get("data", 0) >= limite]
                with open(self.f + ".novo", "w") as fh:
                    json.dump(tudo, fh, ensure_ascii=False)
                os.replace(self.f + ".novo", self.f)
            self.estado.update(ultimo=int(time.time()), erro="", n=len(velhas) + len(novas), notas=len(urls))
            return len(novas)
        except Exception as e:
            self.estado.update(ultimo=int(time.time()), erro=repr(e)[:200])
            self.log(f"noticias: {e!r}")
            return 0
