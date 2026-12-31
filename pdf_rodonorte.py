"""Mobicab (Castelo Branco) e Urbanos de Vila Real: horários em PDF -> GTFS.

As duas redes (grupo Rodonorte, sistema da Eleven Systems) não publicam GTFS aberto. Os sites têm um PDF por linha
com o mesmo formato:

                                                       FPE     A       A       A
                     Ida
    Alcains                                [zona]     07:45   08:30   10:00   13:30
    ...                                    Dias úteis                     <- dias da tabela (célula ao alto)
    Contactos ... Épocas: A - Anual, FPE - Fora Periodo Escolar ...

Uma linha de códigos (época de cada coluna) por cima de «Ida»/«Volta»; os dias da tabela vêm numa célula à parte
(«Dias úteis», «Sábados», «Domingos ou feriados», «Terças, Quartas, Quintas, Sextas (exceto feriados)», «Dias
Mercado» — este último sem datas publicadas, fica de fora). Cada coluna passa a um código do conversor da
MobiViseuDãoLafões (época + dias, ex.: «E-U») e o GTFS é montado por pdf_vdl.construir_gtfs, com as paragens do OSM.

Épocas: A = todo o ano; PE/E/E2 = dias de aulas; FPE/FE = férias escolares; FE1 = férias escolares menos agosto;
AG/V2 = agosto; V1 = julho; V = verão (julho e agosto); I = inverno (fora de julho e agosto); AxAG = todo o ano menos
agosto.

Só usa a biblioteca padrão; o texto dos PDFs vem do `pdftotext -layout` (poppler-utils).
"""
import concurrent.futures
import gzip
import json
import datetime as dt
import html as html_mod
import os
import re
import sys
import time

import avisos_gtfs
import pdf_vdl

EPOCAS = {"A": "A", "PE": "E", "E": "E", "E2": "E", "FPE": "FE", "FE": "FE", "FE1": "FEXAGO", "AG": "AGO",
          "V2": "AGO", "V1": "JUL", "V": "VER", "I": "INV", "AXAG": "XAGO"}
DIAS_SEMANA = {"segunda": "2", "terça": "3", "terca": "3", "quarta": "4", "quinta": "5", "sexta": "6", "sábado": "7",
               "sabado": "7"}

REDES = {
    "mobicab": {"pagina": "https://mobicab.pt/horarios/", "padrao": r'https://(?:www\.)?mobicab\.pt/wp-content/uploads/[0-9/]+/(\d+)\.pdf',
                "minimo_pdfs": 15},
    "vilareal": {"pagina": "https://www.urbanosvilareal.pt/pt/horarios-pdf/",
                 "padrao": r'(?:https://www\.urbanosvilareal\.pt)?/fotos/horarios/([A-Za-z0-9]+(?:_[A-Za-z]+)*)_[0-9a-f]{20,}\.pdf',
                 "minimo_pdfs": 12},
}


def _tokens(texto):
    """[(início, fim, texto)] separados por 2+ espaços; horas e códigos colados com um espaço ficam separados."""
    out = []
    for m in re.finditer(r"\S+(?: \S+)*", texto):
        partes = m.group(0).split(" ")
        if len(partes) > 1 and all(re.match(r"^(\d{1,2}:\d{2}|-)$", p) or p.upper() in EPOCAS for p in partes):
            pos = m.start()
            for p in partes:
                out.append((pos, pos + len(p), p))
                pos += len(p) + 1
        else:
            out.append((m.start(), m.end(), m.group(0)))
    return out


def dias_da_tabela(txt):
    """Texto da célula dos dias -> sufixo do código (U, S, DF, dígitos 2–7) ou «MERC»/None."""
    t = txt.lower()
    if "mercado" in t:
        return "MERC"
    if "domingo" in t:
        return "DF"
    if "dias úteis" in t or "dias uteis" in t or "dia útil" in t or "dia util" in t:
        return "U"
    dias = sorted({v for k, v in DIAS_SEMANA.items() if k in t})
    if dias == ["7"] and "sábados" in t or t.strip() in ("sábados", "sabados"):
        return "S"
    if dias:
        return "".join(dias)
    return None


def e_linha_de_epocas(toks):
    return bool(toks) and toks[0][0] >= 30 and all(t[2].upper() in EPOCAS for t in toks)


def grupos_de_colunas(centros):
    """Colunas em grupos (dias úteis | sábados | …), separados por um intervalo bem maior do que o normal."""
    if not centros:
        return []
    gaps = sorted(b - a for a, b in zip(centros, centros[1:]))
    normal = gaps[len(gaps) // 2] if gaps else 8
    limite = max(12, 1.8 * normal)
    grupos, atual = [], [0]
    for j in range(1, len(centros)):
        if centros[j] - centros[j - 1] > limite:
            grupos.append(atual)
            atual = []
        atual.append(j)
    grupos.append(atual)
    return grupos


HORA = re.compile(r"^(\d{1,2}:\d{2}|-)$")


def grupo_do_rotulo(tabela, centro, inicio):
    """Grupo de colunas de uma célula de dias: o grupo onde a célula está (ou que começa logo à direita dela)."""
    vaos = []
    for g in tabela["grupos"]:
        a, b = tabela["epocas"][g[0]][1], tabela["epocas"][g[-1]][1]
        vaos.append((a, b))
    for k, (a, b) in enumerate(vaos):
        if a - 25 <= centro <= b + 5 or a - 25 <= inicio <= b + 5:
            return k
    direita = [k for k, (a, _) in enumerate(vaos) if a > centro]
    return direita[0] if direita else len(vaos) - 1


def suf_pendente(l):
    return dias_da_tabela(l.strip()) is not None


def ler_pdf(texto, linha):
    """Texto de `pdftotext -layout` -> tabela no formato de pdf_vdl.ler_pdf (sentidos com códigos e paragens).
    Os dias vêm numa célula ao alto à esquerda de cada grupo de colunas («Dias úteis» à esquerda das colunas dos
    dias úteis, «Domingos…» à esquerda das de domingo)."""
    linhas = texto.replace("\f", "\n").split("\n")
    nome_partes = []
    for l in linhas:
        toks = _tokens(l)
        if e_linha_de_epocas(toks):
            break
        for t in toks:
            if t[2].lower() != linha.lower() and not re.match(r"^\d+$", t[2]):
                nome_partes.append(t[2])
    nome = " ".join(nome_partes).strip() or f"Linha {linha}"
    out = {"linha": linha, "nome": nome, "sentidos": {}}
    tabelas = []
    atual, pendente = None, None
    sem_epocas = False  # MUV: sem linha de épocas; as colunas vêm da primeira linha de horas
    rotulos = []  # células de dias que aparecem antes da tabela começar
    sentido_titulo = "VOLTA" if re.search(r"\|\s*VOLTA", texto) else "IDA"

    def nova(sentido):
        cols = pendente
        grupos = grupos_de_colunas([c for _, c in cols])
        t = {"sentido": sentido, "epocas": cols, "grupos": grupos, "dias": [None] * len(grupos), "paragens": []}
        tabelas.append(t)
        return t

    for l in linhas:
        toks = _tokens(l)
        if not toks:
            continue
        if toks[0][2].startswith("Contactos"):
            atual, pendente = None, None
            continue
        if e_linha_de_epocas(toks):
            pendente = [(t[2].upper(), (t[0] + t[1]) / 2) for t in toks]
            atual = None
            continue
        if "NOME PARAGEM" in l:
            sem_epocas, atual, pendente = True, None, None
            continue
        if pendente is not None and atual is None and re.match(r"^(Ida|Volta|Circular)\b", toks[0][2], re.I):
            atual = nova("VOLTA" if toks[0][2].lower().startswith("volta") else "IDA")
            continue
        horas_toks = [t for t in toks if HORA.match(t[2])]
        if not horas_toks:
            if atual is not None:
                suf = dias_da_tabela(l.strip())
                if suf:
                    k = grupo_do_rotulo(atual, (toks[0][0] + toks[-1][1]) / 2, toks[0][0])
                    if atual["dias"][k] is None:
                        atual["dias"][k] = suf
            elif sem_epocas and suf_pendente(l):
                rotulos.append(l)
            continue
        if atual is None:
            if sem_epocas:
                pendente = [("A", (t[0] + t[1]) / 2) for t in horas_toks]
                atual = nova(sentido_titulo)
                for r in rotulos:
                    rt = _tokens(r)
                    k = grupo_do_rotulo(atual, (rt[0][0] + rt[-1][1]) / 2, rt[0][0])
                    if atual["dias"][k] is None:
                        atual["dias"][k] = dias_da_tabela(r.strip())
            elif pendente is None:
                continue
            else:
                atual = nova("IDA")  # linha circular sem «Ida»
        nome_toks = [t for t in toks if t not in horas_toks and t[0] < horas_toks[0][0] and not re.match(r"^(\d|ZONA \d+)$", t[2])]
        nome_p = " ".join(t[2] for t in nome_toks).strip()
        if not nome_p:
            continue
        cols = atual["epocas"]
        horas = [None] * len(cols)
        for t in horas_toks:
            centro = (t[0] + t[1]) / 2
            j = min(range(len(cols)), key=lambda j: abs(cols[j][1] - centro))
            if t[2] != "-":
                h, m = t[2].split(":")
                horas[j] = int(h) * 3600 + int(m) * 60
        atual["paragens"].append((nome_p, horas))
    for tb in tabelas:
        if not tb["paragens"]:
            continue
        suf_col = {}
        for k, g in enumerate(tb["grupos"]):
            for j in g:
                suf_col[j] = tb["dias"][k] or "U"
        codigos = [f"{EPOCAS[e]}-{suf_col[j]}" for j, (e, _) in enumerate(tb["epocas"])]
        chave, k = tb["sentido"], 1
        while chave in out["sentidos"]:
            k += 1
            chave = f"{tb['sentido']}#{k}"
        paragens, ultimo = [], [None] * len(codigos)
        for nome_p, horas in tb["paragens"]:
            hs = []
            for j, h in enumerate(horas):
                if h is not None and ultimo[j] is not None and h < ultimo[j] - 6 * 3600:
                    h += 86400  # 00:17 no fim da tabela = 24:17
                if h is not None:
                    ultimo[j] = h
                hs.append(h)
            paragens.append((nome_p, hs))
        out["sentidos"][chave] = {"codigos": codigos, "paragens": paragens}
    return out


def linha_do_ficheiro(rede, nome):
    """Número da linha a partir do nome do PDF: Mobicab «101.pdf» -> 101; Vila Real «l3_axag_…» -> L3, «1_e_…» -> 1."""
    base = nome.rsplit("/", 1)[-1]
    if rede == "vilareal":
        m = re.match(r"([A-Za-z0-9]+)_", base)
        return (m.group(1) if m else base.split(".")[0]).upper()
    return base.split(".")[0]


# PDFs conhecidos a 02/12/2026: usados quando a página de horários não responde (a de Vila Real deu 403 ao
# construtor num dia em que os PDFs estavam lá)
CONHECIDOS = {
    "vilareal": ["https://www.urbanosvilareal.pt/fotos/horarios/" + f + ".pdf" for f in (
        "103_204304577668c3239f37152", "105_93852075368c323a8f3c5d", "106_149399203868c32396338fd",
        "107_143263377968c323b206cb8", "11_82460321968c3226ed236b", "12_88314512568c322b157087",
        "13_98657111268c322937cc42", "1_ag_37663648268c323cd14371", "1_e_99938848268c322cf29cba",
        "1_fe_80428572368c322da0e920", "4_ag_36015200368c323e4181b9", "4_e_126970114068c322a6b2da5",
        "4_fe_49539642368c32306d6966", "5_201966738068c322ba010ca", "6_153954780068c322e739e96",
        "7_190195191768c322c437d9f", "l2_3462454696b0d6548521c3", "l3_ag_8813110406b0d6551b3694",
        "l3_axag_14813793216b0d653b16e08", "n_11641055168c404fd637a9")],
    "mobicab": [f"https://mobicab.pt/wp-content/uploads/2025/07/{n}.pdf" for n in
                (1, 2, 3, 4, 5, 6, 7, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114)],
}


def descobrir_pdfs(rede, log=print):
    cfg = REDES[rede]
    try:
        pagina = pdf_vdl._get(cfg["pagina"]).decode("utf-8", "replace")
    except Exception as err:  # noqa: BLE001
        time.sleep(20)
        try:
            pagina = pdf_vdl._get(cfg["pagina"]).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            log(f"  {rede}: página de horários indisponível ({err}); uso os PDFs conhecidos")
            return list(CONHECIDOS.get(rede, []))
    urls = []
    for m in re.finditer(cfg["padrao"], html_mod.unescape(pagina)):
        u = m.group(0)
        if u.startswith("/"):
            u = "https://www.urbanosvilareal.pt" + u
        if u not in urls:
            urls.append(u)
    if len(urls) < cfg["minimo_pdfs"]:
        log(f"  {rede}: só {len(urls)} PDFs na página; junto os conhecidos")
        urls += [u for u in CONHECIDOS.get(rede, []) if u not in urls]
    return urls


COPIAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "copias")


def descarregar_e_converter(rede, log=print, hoje=None, dias=17):
    """Lê os PDFs do site. Se o site não responder, usa a última leitura guardada em copias/<rede>.json.gz (o de Vila Real recusa
    os servidores do GitHub; a cópia faz-se num computador normal com `python pdf_rodonorte.py guardar vilareal`)."""
    hoje = hoje or dt.date.today()
    copia = os.path.join(COPIAS, f"{rede}.json.gz")
    try:
        tabelas = ler_site(rede, log)
    except Exception as err:  # noqa: BLE001
        if not os.path.exists(copia):
            raise
        with gzip.open(copia, "rt", encoding="utf-8") as f:
            d = json.load(f)
        log(f"  {rede}: site indisponível ({str(err)[:120]}); uso a leitura de {d['lido_em']}")
        tabelas = d["tabelas"]
    corpo, rel = pdf_vdl.construir_gtfs(tabelas, pdf_vdl.carregar_osm(), hoje, dias, log=log, rede=rede,
                                        lugares=pdf_vdl.carregar_lugares(), percursos=pdf_vdl.carregar_percursos(rede))
    if rel["paragens_encaixadas"] < rel["paragens_pdf"] * 0.6:
        raise ValueError(f"poucas paragens com coordenadas ({rel['paragens_encaixadas']}/{rel['paragens_pdf']})")
    return avisos_gtfs.aplicar(corpo, rede, log=log)


def ler_site(rede, log=print):
    cfg = REDES[rede]
    urls = descobrir_pdfs(rede, log)
    if len(urls) < cfg["minimo_pdfs"]:
        raise ValueError(f"só {len(urls)} PDFs na página de horários (esperava pelo menos {cfg['minimo_pdfs']})")
    log(f"  {rede}: {len(urls)} PDFs de linhas")
    tabelas, falhas = [], []

    def um(u):
        return ler_pdf(pdf_vdl.pdf_para_texto(pdf_vdl._get(u)), linha_do_ficheiro(rede, u))

    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        futs = {ex.submit(um, u): u for u in urls}
        for f in concurrent.futures.as_completed(futs):
            try:
                tabelas.append(f.result())
            except Exception as err:  # noqa: BLE001
                falhas.append(f"{futs[f]}: {err}")
    if falhas:
        log(f"  {rede}: {len(falhas)} PDFs não lidos (ex.: {falhas[0][:200]})")
    if len(falhas) > len(urls) * 0.15:
        raise ValueError(f"demasiados PDFs não lidos ({len(falhas)}/{len(urls)})")
    return juntar_por_linha(tabelas)


def juntar_por_linha(tabelas):
    """Vários PDFs da mesma linha (Vila Real: um por época) ficam numa só, com as tabelas todas."""
    por_linha = {}
    for t in tabelas:
        alvo = por_linha.get(t["linha"])
        if alvo is None:
            por_linha[t["linha"]] = {"linha": t["linha"], "nome": t["nome"], "sentidos": dict(t["sentidos"])}
            continue
        for chave, s in t["sentidos"].items():
            base, k, nova = chave.split("#")[0], 1, chave
            while nova in alvo["sentidos"]:
                k += 1
                nova = f"{base}#{k}"
            alvo["sentidos"][nova] = s
    return sorted(por_linha.values(), key=lambda t: (len(t["linha"]), t["linha"]))


if __name__ == "__main__" and sys.argv[1] == "guardar":
    os.makedirs(COPIAS, exist_ok=True)
    dados = {"lido_em": dt.date.today().isoformat(), "tabelas": ler_site(sys.argv[2])}
    with open(os.path.join(COPIAS, f"{sys.argv[2]}.json.gz"), "wb") as f:
        f.write(gzip.compress(json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
elif __name__ == "__main__":
    # Ensaio local: python3 pdf_rodonorte.py rede pasta prefixo paragens-osm.json saida.zip [AAAA-MM-DD]
    rede, pasta, prefixo, osm, saida = sys.argv[1:6]
    hoje = dt.date.fromisoformat(sys.argv[6]) if len(sys.argv) > 6 else dt.date.today()
    tabs = []
    for nome in sorted(os.listdir(pasta)):
        if nome.startswith(prefixo) and nome.endswith(".pdf"):
            try:
                tabs.append(ler_pdf(pdf_vdl.pdf_para_texto(open(os.path.join(pasta, nome), "rb").read()),
                                    linha_do_ficheiro(rede, nome[len(prefixo):])))
            except Exception as err:  # noqa: BLE001
                print("FALHOU", nome, err)
    corpo, rel = pdf_vdl.construir_gtfs(juntar_por_linha(tabs), pdf_vdl.carregar_osm(osm), hoje, 17, rede=rede,
                                        lugares=pdf_vdl.carregar_lugares(os.environ.get("LUGARES")))
    open(saida, "wb").write(corpo)
