#!/usr/bin/env python3
"""Lê sozinho, todos os dias, os avisos de horário dos dias festivos nos sites oficiais e tira deles regras para `festivos.py`.

O Dinis não pode andar atrás disto: em 25/12/2026 quatro cidades tinham o dia 31 errado porque os operadores só o dizem num
aviso. Aqui procura-se em cada site a ligação que fala de Natal, Ano Novo, Páscoa, Carnaval ou feriado, lê-se o texto (página
ou PDF) e tiram-se só as regras escritas sem margem para dúvida:
  «não se realiza qualquer serviço»            -> base nenhum
  «horários de sábado / domingo / dia útil»     -> base
  «interrompida / suspenso / termina a partir das 19h» -> fecha      «até às 17h30», «últimas partidas … 18h00» -> ultima
  «iniciamos a partir das 10h»                  -> abre
  «apenas … as linhas 18 e 36»                  -> so_linhas
Um aviso que fale de horários destes dias e de onde não se tire nenhuma regra fica em «por_ler»: o manifesto e o email
automático dizem-no. As regras conferidas à mão em festivos.json ganham sempre a estas (têm as tabelas por linha).

Uso: python festivos_leitor.py        (mostra o que leu)"""
import datetime
import html as htmllib
import json
import os
import re
import subprocess
import tempfile
import time
import unicodedata
import urllib.parse

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")
PAUSA_PEDIDOS_S = 1.2
TENTATIVAS_PEDIDO = 5
_ultimo_pedido = 0.0

# Página de avisos de cada operador (oficial). O segundo campo limita o texto quando a página junta avisos de várias redes.
SITES = [
    {"feeds": ["tuba_barcelos"], "pagina": "https://www.transdev.pt/avisos", "blocos": r"tuba (urbano|linhas municipais)"},
    {"feeds": ["mov_cavado", "transdev_cavado"], "pagina": "https://aitc.cimcavado.pt/", "ligacao": r"cavado.mobilidade"},
    {"feeds": ["busway_aveiro"], "pagina": "https://busway-cira.pt/avisos/"},
    {"feeds": ["tcb_barreiro"], "pagina": "https://tcbarreiro.pt/noticias-tcb/"},
    {"feeds": ["smtuc"], "pagina": "https://www.smtuc.pt/category/avisos/"},
    {"feeds": ["mobilis_leiria"], "pagina": "https://www.mobilis.pt/"},
    {"feeds": ["guimabus"], "pagina": "https://guimabus.pt/category/avisos/"},
    {"feeds": ["vamus"], "pagina": "https://vamus.pt/noticias/"},
    {"feeds": ["fertagus"], "pagina": "https://www.fertagus.pt/Fertagus-pt/Viajar/Comunicados-e-Campanhas"},
    {"feeds": ["transtejo_soflusa"], "pagina": "https://ttsl.pt/avisos/"},
    {"feeds": ["horarios_funchal"], "pagina": "https://www.horariosdofunchal.pt/index.php/institucional/noticias"},
    # a página dos TUViana traz o aviso no próprio texto («Informações Atualizadas»)
    {"feeds": ["tuviana"], "pagina": "https://www.cm-viana-castelo.pt/areas-de-atividade/ordenamento-do-territorio-e-mobilidade/mobilidade/transportes/tuviana", "propria": True},
]
# A UNIR só publica no Facebook; este site de transportes copia o anúncio dela, lote a lote (confere com o da Câmara de Gaia)
UNIR_PAGINA = "https://www.transportes-online.info/{ano}/{mes:02d}/"
UNIR_ZONAS = {"1": "Matosinhos, Maia e Trofa", "2": "Gondomar, Valongo, Paredes e Santo Tirso", "3": "Póvoa de Varzim e Vila do Conde", "4": "Gaia e Espinho",
              "5": "Santa Maria da Feira, São João da Madeira, Oliveira de Azeméis, Arouca e Vale de Cambra"}
UNIR_LOTES = {"1": "KJTOU", "2": "1H6XC", "3": "OP1VZ", "4": "VZAS3", "5": "8NDX4"}

MESES = {m: i + 1 for i, m in enumerate("janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split())}
MESES.update({m[:3]: n for m, n in list(MESES.items())})
RE_FESTIVO = re.compile(r"natal|ano novo|fim de ano|final de ano|passagem de ano|festiv|pascoa|carnaval|feriado|sexta.feira santa")
RE_NAO_E_HORARIO = re.compile(r"bilheteir|lojas?\b|postos? de venda|estacionamento|atendimento|iluminac|pai natal|passatempo|campanha|tarif|bilhetica|solidari")


def sem_acentos(t):
    t = unicodedata.normalize("NFD", t or "")
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


def texto_de(html):
    h = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header|form)\b.*?</\1>", " ", html)
    h = re.sub(r"(?i)</(p|h\d|li|div|tr|figure)>|<br\s*/?>", "\n", h)
    h = htmllib.unescape(re.sub(r"<[^>]+>", " ", h)).replace("\xa0", " ")
    return re.sub(r"(\s*\n\s*)+", "\n", re.sub(r"[ \t]+", " ", h)).strip()


_MES = r"(janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\b"
_RE_DATAS = re.compile(
    r"(?:\b(?:dias?|feriados?)\s+(?:de\s+)?)?\b(\d{1,2}(?:\s*(?:,|e)\s*\d{1,2})*)\s*(?:de\s+|/)?" + _MES + r"(?:\s*(?:de\s+)?(20\d\d))?|\b(\d{1,2})/(\d{1,2})/(20\d\d)\b")
_RE_NOMES = re.compile(r"\bvespera de natal\b|\bvespera (?:de|do) ano novo\b|\bdia de natal\b|\bdia de ano novo\b")


def _dia(ref, d, m, ano=None):
    """O dia mais perto da data de referência quando o aviso não diz o ano."""
    try:
        if ano:
            return datetime.date(int(ano), m, d)
        return min((datetime.date(ref.year + k, m, d) for k in (-1, 0, 1)), key=lambda x: abs((x - ref).days))
    except ValueError:
        return None


def _datas(frase, ref):
    """[(início, fim, [dias])] das datas escritas. Um período («entre 21 e 31 de dezembro», «de 21 a 31») não é um dia festivo."""
    out = []
    for m in _RE_DATAS.finditer(frase):
        antes = frase[max(0, m.start() - 12):m.start()]
        if re.search(r"(entre( os dias)?|\bde|\ba|ate( ao)?( dia)?|desde)\s*$", antes) and not re.search(r"\bdias?\s*$", antes):
            continue
        if m.group(4):
            d = _dia(ref, int(m.group(4)), int(m.group(5)), m.group(6))
            dias = [d] if d else []
        else:
            dias = [_dia(ref, int(x), MESES[m.group(2)], m.group(3)) for x in re.findall(r"\d+", m.group(1))]
        out.append((m.start(), m.end(), [d for d in dias if d]))
    nomes = {"vespera de natal": (24, 12), "dia de natal": (25, 12), "vespera de ano novo": (31, 12), "vespera do ano novo": (31, 12), "dia de ano novo": (1, 1)}
    for m in _RE_NOMES.finditer(frase):
        d = _dia(ref, *nomes[m.group(0)])
        out.append((m.start(), m.end(), [d]))
    return sorted(out, key=lambda x: x[0])


def _hora(h, m):
    h, m = int(h), int(m or 0)
    return f"{h:02d}:{m:02d}" if h < 24 and m < 60 else None


_H = r"(\d{1,2})\s*(?:h|:|horas?)\s*(\d{2})?"
_RE_NENHUM = re.compile(r"nao (?:havera|ha|vai haver|existira|terao?|teremos)\s+(?:quaisquer |qualquer )?(?:servicos?|viagens|circulacao|autocarros|transporte)"
                        r"|nao (?:se )?(?:serao |sera |sao )?(?:realiza\w*|efetua\w*|efectua\w*)\s+(?:quaisquer |qualquer )?(?:os )?(?:servicos?|viagens|circulac)"
                        r"|nao serao realizados (?:quaisquer )?servicos|os autocarros nao circulam|sem (?:qualquer )?servico\b|nao se efetuam viagens")
_RE_BASE = re.compile(r"(?:horarios?|servicos?|oferta)[^.;\n]{0,40}?\b(sabados?|domingos?|dias? ute?is)\b")
_RE_FECHA = re.compile(r"(?:interromp\w*|interrompid\w*|suspens\w*|encerra\w*|termina\w*|cess\w*)[^.;\n]{0,40}?a partir das?\s+" + _H)
_RE_ULTIMA = re.compile(r"(?:(?:servicos?|autocarros|transportes|circula\w*|realiza\w*|funciona\w*|operac\w*|partidas)[^.;\n]{0,60}?\bate (?:as|cerca das)\s+|ultimas? (?:partidas?|viagens|circulac\w*|servicos?)[^.;\n]{0,25}?(?:as|pelas|das)\s+"
                        r"|termina[mr]?\w*(?: mais cedo)?[^.;\n]{0,30}?(?:as|pelas)\s+|encerramento da operacao as\s+)" + _H)
_RE_ABRE = re.compile(r"(?:inici\w*|retom\w*|comeca\w*|arranca\w*|primeiras? (?:partidas?|circulac\w*|viagens))[^.;\n]{0,40}?(?:a partir das?|as|pelas)\s+" + _H)
_RE_SO_LINHAS = re.compile(r"\b(?:apenas|so)\b[^.;\n]{0,40}?\b(?:as )?(?:linhas?|carreiras?)\s+((?:\d{1,4}[a-z]?(?:\s*(?:,|e)\s*)?)+)")
_RE_PARTE = re.compile(r"\b(?:linhas?|carreiras?)\s+\d|seguintes linhas|algumas linhas|nem todos|nao se realizarao todos|com excec|ultimo servico a realizar por linha")


def regras_do_texto(texto, ref):
    """{dia: {base, abre, fecha, ultima, so_linhas, parte}}; parte=True: o aviso tem também pormenores por linha."""
    t = sem_acentos(texto)
    t = re.sub(r"(?<=\d)\s*\n\s*(?=(?:de )?" + _MES + ")", " ", t)
    out, corrente = {}, []
    for frase in re.split(r"[\n;]|\.(?=\s|$)", t):
        if not frase.strip():
            continue
        datas = _datas(frase, ref)
        if not datas:
            troços = [(corrente, frase)]
        else:
            # datas seguidas («25 de dezembro de 2026 e 1 de janeiro de 2027», «24 de dezembro (véspera de Natal)») são um grupo
            grupos = []
            for ini, fim, dias in datas:
                if grupos and re.fullmatch(r"[\s,()\-–—:]*(?:e|ou)?[\s,()\-–—]*(?:nos? )?(?:dias? )?(?:na )?(?:de )?", frase[grupos[-1][1]:ini]):
                    grupos[-1][1] = fim
                    grupos[-1][2] += dias
                else:
                    grupos.append([ini, fim, list(dias)])
            if len(grupos) == 1:
                troços = [(grupos[0][2], frase)]
            else:
                troços = [(g[2], frase[(0 if n == 0 else g[0]):(grupos[n + 1][0] if n + 1 < len(grupos) else len(frase))]) for n, g in enumerate(grupos)]
            corrente = grupos[-1][2]
        for dias, s in troços:
            if not dias or RE_NAO_E_HORARIO.search(s):
                continue
            r = {}
            nenhum = _RE_NENHUM.search(s)
            por_linha = _RE_PARTE.search(s)
            so = _RE_SO_LINHAS.search(s)
            if nenhum and not por_linha:
                r["base"] = "nenhum"
            else:
                b = _RE_BASE.search(s)
                if b:
                    r["base"] = "sabado" if b.group(1).startswith("sab") else "domingo" if b.group(1).startswith("dom") else "dia"
                for nome, exp in (("fecha", _RE_FECHA), ("ultima", _RE_ULTIMA), ("abre", _RE_ABRE)):
                    m = exp.search(s)
                    # uma hora dita só para uma linha («a circulação da Carreira 6 … às 21h01») não é da rede toda
                    if m and not re.search(r"\b(?:linha|carreira)\s+\d", s[:m.start() + 1]) and _hora(m.group(1), m.group(2)) and not (nome == "ultima" and "fecha" in r):
                        r[nome] = _hora(m.group(1), m.group(2))
                if so:
                    r["so_linhas"] = re.findall(r"\d{1,4}[a-z]?", so.group(1).upper().lower())
            for d in dias:
                x = out.setdefault(d, {})
                for k, v in r.items():
                    x.setdefault(k, v)
                if por_linha:
                    x["parte"] = True
    for d, x in out.items():
        # quem fecha a uma hora não «abre» a outra na mesma noite: abrir depois de fechar é o dia seguinte mal lido
        if x.get("abre") and (x.get("fecha") or x.get("ultima")) and x["abre"] >= (x.get("fecha") or x["ultima"]):
            x.pop("abre")
        # «sem serviço» e uma hora ao mesmo tempo é um texto mal percebido: não se aplica nada, fica para conferir
        if x.get("base") == "nenhum" and any(k in x for k in ("abre", "fecha", "ultima", "so_linhas")):
            x.clear()
            x["parte"] = True
    return {d: x for d, x in out.items() if x}


def regras_da_unir(texto, ref):
    """{lote: {dia: regra}} de um texto por lotes («Lote 1 – Matosinhos, Maia e Trofa … termina às 18h00 no dia 24…»)."""
    partes = re.split(r"(?i)\blote\s+([1-5])\s*[–—:-]", texto)
    out = {}
    for n in range(1, len(partes) - 1, 2):
        corpo = re.split(r"(?i)\n(?:a unir recomenda|as principais|publicado por|\S*canal)", partes[n + 1])[0]
        r = {d: {k: v for k, v in x.items() if k != "parte"} for d, x in regras_do_texto(corpo, ref).items()}
        r = {d: x for d, x in r.items() if x}
        if r:
            out.setdefault(partes[n], {}).update(r)
    return out


def ligacoes(html, pagina, filtro=None):
    host = urllib.parse.urlparse(pagina).netloc.replace("www.", "")
    out = []
    for m in re.finditer(r"(?is)<a\b[^>]*href=[\"']([^\"'#]+)[\"'][^>]*>(.{0,1500}?)</a>", re.sub(r"(?is)<svg\b.*?</svg>", " ", html)):
        url = urllib.parse.urljoin(pagina, htmllib.unescape(m.group(1)))
        alvo = sem_acentos(texto_de(m.group(2)) + " " + urllib.parse.unquote(url))
        plano = re.sub(r"[-_/]+", " ", alvo)
        if not RE_FESTIVO.search(plano) or RE_NAO_E_HORARIO.search(plano) or (filtro and not re.search(filtro, plano)):
            continue
        if urllib.parse.urlparse(url).netloc.replace("www.", "") == host and url not in out and url.rstrip("/") != pagina.rstrip("/"):
            out.append(url)
    return out[:6]


def _pedir(url, dormir=time.sleep):
    """GET educado: User-Agent de browser, pausa entre pedidos e nova tentativa em 429/5xx."""
    global _ultimo_pedido
    ultimo = None
    for tentativa in range(TENTATIVAS_PEDIDO):
        espera = PAUSA_PEDIDOS_S - (time.monotonic() - _ultimo_pedido)
        if espera > 0:
            dormir(espera)
        _ultimo_pedido = time.monotonic()
        r = subprocess.run(["curl", "-sSL", "--max-time", "30", "-A", UA, "-w", "\n%{http_code}", url],
                           capture_output=True, timeout=45)
        corpo, _, estado = r.stdout.rpartition(b"\n")
        codigo = estado.decode(errors="replace")
        if not r.returncode and codigo == "200":
            return corpo
        ultimo = f"HTTP {codigo or r.stderr.decode(errors='replace')[:80]}"
        if codigo in ("429", "500", "502", "503", "504") and tentativa + 1 < TENTATIVAS_PEDIDO:
            dormir(2 ** tentativa)
            continue
        break
    raise RuntimeError(ultimo)


def _texto_da_ligacao(url, pedir):
    corpo = pedir(url)
    if corpo[:4] == b"%PDF":
        with tempfile.TemporaryDirectory() as pasta:
            f = os.path.join(pasta, "a.pdf")
            with open(f, "wb") as g:
                g.write(corpo)
            return subprocess.run(["pdftotext", "-layout", "-l", "2", f, "-"], capture_output=True, timeout=30).stdout.decode("utf-8", "replace")
    return texto_de(corpo.decode("utf-8", "replace"))


def ler(hoje, pedir=_pedir, log=print, dias=30):
    """(regras no formato de festivos.json, avisos por ler, sites sem resposta)"""
    regras, por_ler, falhas = [], [], []
    perto = lambda d: hoje - datetime.timedelta(days=1) <= d <= hoje + datetime.timedelta(days=dias)
    def juntar(feeds, dia, r, url, **extra):
        r = dict(r)
        parte = r.pop("parte", False)
        # «ao domingo, horário de domingo» não é uma regra
        if (r.get("base"), dia.weekday()) in (("domingo", 6), ("sabado", 5)):
            r.pop("base")
        if r:
            regras.append({"feeds": feeds, "dias": [dia.isoformat()], **extra, **r, "resumo": resumo(r), "fonte": url, "lida": True})
        if parte and dia >= hoje:
            por_ler.append({"feeds": feeds, "dia": dia.isoformat(), "fonte": url, "tem_regra": bool(r)})
    for site in SITES:
        try:
            html = pedir(site["pagina"]).decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{site['pagina']}: {str(e)[:80]}")
            continue
        paginas = []
        if site.get("propria"):
            paginas.append((site["pagina"], texto_de(html)))
        elif site.get("blocos"):
            # vários avisos na mesma página: cada um acaba na despedida
            for bloco in re.split(r"(?i)estimado\(?a?\)? ?\(?o?\)? ?cliente", texto_de(html)):
                if re.search(site["blocos"], sem_acentos(bloco)):
                    paginas.append((site["pagina"], re.split(r"(?i)agradecemos a sua", bloco)[0]))
        else:
            for url in ligacoes(html, site["pagina"], site.get("ligacao")):
                try:
                    paginas.append((url, _texto_da_ligacao(url, pedir)))
                except Exception as e:  # noqa: BLE001
                    falhas.append(f"{url}: {str(e)[:80]}")
        dias_do_site = {}
        for url, txt in paginas:
            for d, r in regras_do_texto(txt, hoje).items():
                if perto(d) and d not in dias_do_site:
                    dias_do_site[d] = (r, url)
        for d, (r, url) in sorted(dias_do_site.items()):
            juntar(site["feeds"], d, r, url)
    vistos = {}
    for m in {(hoje.year, hoje.month), ((hoje + datetime.timedelta(days=6)).year, (hoje + datetime.timedelta(days=6)).month)}:
        url = UNIR_PAGINA.format(ano=m[0], mes=m[1])
        try:
            txt = texto_de(pedir(url).decode("utf-8", "replace"))
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{url}: {str(e)[:80]}")
            continue
        for lote, x in regras_da_unir(txt, hoje).items():
            for d, r in x.items():
                if perto(d):
                    vistos.setdefault((lote, d), (r, url))
    for (lote, d), (r, url) in sorted(vistos.items()):
        n = len(regras)
        juntar(["unirh"], d, r, url, operadores=[UNIR_LOTES[lote]])
        if len(regras) > n:
            t = regras[-1]["resumo"]
            regras[-1]["resumo"] = f"{UNIR_ZONAS[lote]}: {t[:1].lower()}{t[1:]}"
    for f in falhas:
        log(f"  AVISO festivos: {f}")
    return regras, por_ler, falhas


def resumo(r):
    if r.get("base") == "nenhum":
        return "Não há serviço"
    p = []
    if r.get("so_linhas"):
        p.append("só andam as linhas " + ", ".join(r["so_linhas"]))
    if r.get("base") in ("sabado", "domingo"):
        p.append(f"horário de {'sábado' if r['base'] == 'sabado' else 'domingo'}")
    h = lambda x: x.replace(":", "h")
    if r.get("abre"):
        p.append(f"começa às {h(r['abre'])}")
    if r.get("fecha") or r.get("ultima"):
        p.append(f"termina às {h(r.get('fecha') or r['ultima'])}")
    t = "; ".join(p)
    return t[:1].upper() + t[1:]


def combinar(conferidas, lidas):
    """As conferidas ganham, exceto nos dias «previstos» (hora do ano anterior): aí manda o que o operador publicou agora."""
    def chaves(r):
        return {(f, d, o) for f in r["feeds"] for d in r["dias"] for o in (r.get("operadores") or [None])}
    firmes = set()
    for r in conferidas:
        if "desde" in r:
            continue  # uma mudança que fica não é a regra de um dia especial
        firmes |= {k for k in chaves(r) if k[1] not in (r.get("previsto") or [])}
    novas = [r for r in lidas if not (chaves(r) & firmes)]
    cobertas = set().union(*(chaves(r) for r in novas), set())
    out = []
    for r in conferidas:
        ops, dias = r.get("operadores"), r["dias"]
        if not ops or not r.get("previsto"):
            out.append(r)
            continue
        for d in dias:
            restam = [o for o in ops if d not in r["previsto"] or not any((f, d, o) in cobertas for f in r["feeds"])]
            if restam:
                out.append({**r, "dias": [d], "operadores": restam, "previsto": [x for x in r["previsto"] if x == d]})
    return out + novas


if __name__ == "__main__":
    lidas, por_ler, falhas = ler(datetime.date.today())
    print(json.dumps({"regras": lidas, "por_ler": por_ler, "falhas": falhas}, ensure_ascii=False, indent=1))
