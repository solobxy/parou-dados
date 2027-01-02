#!/usr/bin/env python3
"""Horários de circuitos e carreiras rápidas que os operadores só publicam em folheto (imagem ou PDF desenhado), copiados à mão.

circuitos.json: {rede: {"sitios": {nome: [lat, lon]}, "folhetos": {url: sha256}, "avisos": [...], "linhas": [...]}}
Cada linha: {"linha", "nome", "cor", "dias", "sentido", "passos": [[paragem, minutos|null]], "saidas": ["07:30", …]}
         ou {"…", "grelha": [[paragem, "07:30", "-", …]]} quando os tempos mudam de viagem para viagem.
"dias": letras U (dias úteis), S (sábados), D (domingos e feriados), P (primeiro domingo do mês), N (domingos ou, se a segunda for feriado, a segunda), V (sextas, sábados e vésperas de feriado: linhas da noite) e, para dias certos, 1 a 7 (segunda a domingo, sem feriados).
"datas": só nesses dias, sem olhar a mais nada (horários de Natal e de passagem de ano).
"a_partir": "2027-01-04": só a partir desse dia (o horário normal que volta depois do de Natal).
"de"/"ate": «MM-DD», só nessa época do ano (de setembro a junho também dá: "09-10" a "06-30"). "tipo": 4 = barco. "aulas": true = só em período escolar; false = só nas férias.
Minutos a null = a hora é calculada pela distância entre as paragens vizinhas (fica marcada como aproximada). Na grelha, "?" = passa mas o folheto não diz a hora; "-" = não passa.
Avisos com datas: {"datas": […], "linhas": […]|"*", "nada": true} ou {"ultima": "14:28"} (acaba a essa hora) ou {"so": ["05:15", …]} (só estas saídas)
ou {"partidas": {"0": ["05:15", "18:30"], …}} (só as viagens que partem entre estas horas, por sentido).
"agencias": {id: nome} na rede e "agencia": id na linha: redes com mais de um operador (barcos do Algarve).
"como_domingo": ["carnaval", "segunda_pascoa"] na rede: nesses dias valem os horários de domingos e feriados.
"paginas": {url: {"padrao": regex, "links": [...]}}: páginas onde entram os folhetos novos; uma ligação que não estava lá é um aviso.
Os folhetos têm o sha256 de quando foram copiados: `python circuitos.py vigiar` diz quais mudaram."""
import datetime
import hashlib
import json
import os
import sys
import urllib.parse

import stepp

FICHEIRO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "circuitos.json")


def ler():
    with open(FICHEIRO, encoding="utf-8") as f:
        return json.load(f)


def minutos(h):
    a, b = h.split(":")
    return int(a) * 60 + int(b)


def pascoa(ano):
    a, b, c = ano % 19, ano // 100, ano % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * i) // 451
    n = h + i - 7 * m + 114
    return datetime.date(ano, n // 31, n % 31 + 1)


def com_domingos(feriado, nomes):
    """Há câmaras em que a terça de Carnaval e a segunda de Páscoa têm o horário de domingo."""
    desvio = {"carnaval": -47, "segunda_pascoa": 1}
    return (lambda d: feriado(d) or any(d == pascoa(d.year) + datetime.timedelta(days=desvio[x]) for x in nomes)) if nomes else feriado


def circula(letras, d, feriado):
    if "V" in letras:  # linhas da noite: sextas, sábados e vésperas de feriado
        return d.weekday() in (4, 5) or feriado(d + datetime.timedelta(days=1))
    if "N" in letras:  # a véspera do regresso às aulas
        amanha = d + datetime.timedelta(days=1)
        return (d.weekday() == 6 and not feriado(amanha)) or (d.weekday() == 0 and feriado(d))
    if "P" in letras and d.weekday() == 6 and d.day <= 7:  # primeiro domingo do mês
        return True
    if feriado(d) or d.weekday() == 6:
        return "D" in letras or (d.weekday() == 6 and not feriado(d) and "7" in letras)
    return str(d.weekday() + 1) in letras or ("S" if d.weekday() == 5 else "U") in letras


def na_epoca(li, d):
    if d.isoformat() < li.get("a_partir", ""):  # horário que só começa neste dia (o anterior fica com "datas")
        return False
    if "de" not in li:
        return True
    x = d.strftime("%m-%d")
    return li["de"] <= x <= li["ate"] if li["de"] <= li["ate"] else x >= li["de"] or x <= li["ate"]


def viagens(linha):
    """[[(paragem, minutos, certa)]]"""
    r = []
    if "grelha" in linha:
        for c in range(1, len(linha["grelha"][0])):
            v, ant = [], -1
            for x in linha["grelha"]:
                if x[c] in ("-", "", None):
                    continue
                if x[c] == "?":  # passa, mas o folheto não diz a hora
                    v.append((x[0], None, False))
                    continue
                t = minutos(x[c])
                if t < ant - 600:  # passou da meia-noite
                    t += 1440
                ant = t
                v.append((x[0], t, True))
            if len(v) > 1:
                r.append(v)
        return r
    for s in linha["saidas"]:
        t = minutos(s)
        r.append([(n, None if m is None else t + m, m is not None) for n, m in linha["passos"]])
    return r


def com_lugar(v, sitios):
    """[(nome, lat, lon, minutos, certa)]; quem não tem lugar conhecido fica de fora; as horas em falta calculam-se pela distância"""
    ps = [[n, *sitios[n], t, c] for n, t, c in v if n in sitios]
    while ps and ps[0][3] is None:
        ps.pop(0)
    while ps and ps[-1][3] is None:
        ps.pop()
    i = 0
    while i < len(ps):
        if ps[i][3] is None:
            j = next(k for k in range(i, len(ps)) if ps[k][3] is not None)
            pontos = ps[i - 1:j + 1]
            km = [stepp.metros(a[1:3], b[1:3]) for a, b in zip(pontos, pontos[1:])]
            tot, ac = sum(km) or 1, 0
            for k, d in enumerate(km[:-1]):
                ac += d
                ps[i + k][3] = round(pontos[0][3] + (pontos[-1][3] - pontos[0][3]) * ac / tot)
            i = j
        i += 1
    return [(p[0].split("#")[0].replace(" (volta)", "").replace("Hospital (chegada)", "Hospital de Portalegre"), *p[1:]) for p in ps]  # «Nogueira 2#5-11-29»: o que vem depois do # só distingue paragens com o mesmo nome


def juntar(m, rede, datas, feriado, agencia, aulas=None, dados=None, log=print):
    """Mete as viagens da rede num stepp.Montador. Devolve (viagens, paragens sem lugar)."""
    c = (dados or ler())[rede]
    feriado = com_domingos(feriado, c.get("como_domingo"))
    n, sem = 0, set()
    for li in c["linhas"]:
        for v in viagens(li):
            sem |= {p[0] for p in v if p[0] not in c["sitios"]}
            ps = com_lugar(v, c["sitios"])
            if len(ps) < 2:
                continue
            t0, h0 = v[0][1], f"{v[0][1] // 60 % 24:02d}:{v[0][1] % 60:02d}"
            dias = []
            for d in datas:
                if "datas" in li:  # horário só destes dias (Natal, passagem de ano…)
                    dias += [d] if d.isoformat() in li["datas"] else []
                    continue
                if not circula(li["dias"], d, feriado) or not na_epoca(li, d):
                    continue
                if "aulas" in li and aulas and aulas(d) != li["aulas"]:
                    continue
                anda = True
                for a in c.get("avisos", []):
                    if d.isoformat() not in a["datas"] or (a["linhas"] != "*" and li["linha"] not in a["linhas"]):
                        continue
                    if a.get("nada") or ("ultima" in a and v[-1][1] > minutos(a["ultima"])) or ("so" in a and h0 not in a["so"].get(str(li["sentido"]), [])):
                        anda = False
                    if "partidas" in a:
                        de, ate = a["partidas"].get(str(li["sentido"]), ("99:99", "00:00"))
                        anda = anda and de <= h0 <= ate
                if anda:
                    dias.append(d)
            rid = m.linha(li["linha"].replace(" ", "_"), li.get("curto", li["linha"]), li["nome"], li.get("agencia", agencia), li["cor"], tipo=li.get("tipo", 3))
            if m.viagem(rid, dias, ps, destino=li.get("destino") or ps[-1][0], sentido=li["sentido"]):
                n += 1
    if sem:
        log(f"  {rede}: paragens sem lugar no mapa: {sorted(sem)}")
    return n, sem


# Redes que só existem em folheto (cada uma é um feed). A Lezíria junta-se ao registo do IMT em stepp_horarios.py (urbanos do Cartaxo).
REDES = {
    "sao_jorge": {"nome": "Rumo à Natureza (São Jorge)", "pagina": "https://rumoanatureza.pt/carreiras-2/", "minimo": (5, 14)},
    "gouveia_estrelinha": {"nome": "Estrelinha (Gouveia)", "pagina": "https://www.cm-gouveia.pt/transportes-urbanos/", "minimo": (1, 11)},
    "stub_braganca": {"nome": "STUB (Bragança)", "pagina": "https://bus.cm-braganca.pt/", "minimo": (14, 60)},
    # Horário de Natal (urbanas até 3/1/2027, interurbanas até 30/12/2026); o horário normal entra quando a Câmara o publicar
    "smat_portalegre": {"nome": "SMAT (Portalegre)", "pagina": "https://www.cm-portalegre.pt/municipes/servicos-municipalizados/transportes/horarios/", "minimo": (4, 10)},
    "sines_urbano": {"nome": "Transporte urbano de Sines", "pagina": "https://www.sines.pt/pages/639", "minimo": (1, 13)},
    "elvas_urbano": {"nome": "Autocarro urbano de Elvas", "pagina": "https://cm-elvas.pt/informacao/servico-urbano-de-transporte-flexivel-autocarro-urbano/", "minimo": (1, 12)},
    "aveirobus": {"nome": "AveiroBus (Aveiro)", "pagina": "https://www.aveirobus.pt/circuito-urbano", "minimo": (14, 400)},
    "muv_viseu": {"nome": "MUV (Viseu)", "pagina": "https://www.cm-viseu.pt/pt/areas-servicos/mobilidade-urbana-estacionamento/tarifarios-e-horarios/", "minimo": (22, 600)},
    "tumg": {"nome": "TUMG (Marinha Grande)", "pagina": "https://www.tumg.pt/", "minimo": (15, 160)},
    "tus_sjm": {"nome": "TUS (São João da Madeira)", "pagina": "https://www.cm-sjm.pt/pt/transportes-urbanos", "minimo": (2, 24)},
    "tupr_regua": {"nome": "TUPR (Peso da Régua)", "pagina": "https://www.cm-pesoregua.pt/municipio/transportes-urbanos", "minimo": (2, 24)},
    "vaievem_seia": {"nome": "VaieVem (Seia)", "pagina": "https://cm-seia.pt/viver/mobilidade/vaievem/", "minimo": (1, 11)},
    "anadiasim": {"nome": "AnadiaSIM (Anadia)", "pagina": "https://www.cm-anadia.pt/pages/627", "minimo": (7, 20)},
    "vieiramob": {"nome": "VieiraMOB (Vieira do Minho)", "pagina": "https://vieiramob.pt/mapas/", "minimo": (10, 40)},
    "nonio_alcacer": {"nome": "Nónio (Alcácer do Sal)", "pagina": "https://cm-alcacerdosal.pt/loja-do-municipe/nonio/", "minimo": (3, 24)},
    "trancoso_sim": {"nome": "Trancoso SIM", "pagina": "https://www.cm-trancoso.pt/municipio/transportes-trancoso-sim/", "minimo": (7, 14)},
    "transfer_golega": {"nome": "Transfer da Golegã", "pagina": "https://www.cm-golega.pt/apoio-ao-municipe/horario-do-transfer", "minimo": (1, 9)},
    "flores_utc": {"nome": "UTC (Ilha das Flores)", "pagina": "https://utc.pt/horario-flores/", "minimo": (4, 20)},
    # Barcos (31/12/2026). Tavira: o site da Silnido deixou de abrir; ficou o horário de inverno que lá estava (desde 25/10/2026)
    "barcos_algarve": {"nome": "Barcos do Algarve", "pagina": "https://www.rioguadiana.net/", "minimo": (5, 30)},
    "barco_figueira": {"nome": "Barco da Figueira da Foz", "pagina": "https://www.cm-figfoz.pt/", "minimo": (1, 30)},
    "tua_casa_arruda": {"nome": "TUA-C.A.S.A. (Arruda dos Vinhos)", "pagina": "https://www.cm-arruda.pt/viver/outros-servicos/mobilidade-e-iluminacao-publica/tua-c-a-s-a-transportes-urbanos", "minimo": (3, 6)},
    "moimenta_sim": {"nome": "Moimenta SIM (Moimenta da Beira)", "pagina": "https://www.transdev.pt/", "minimo": (10, 24)},
    "armamar_sim": {"nome": "ArmamarSIM (Armamar)", "pagina": "https://www.transdev.pt/", "minimo": (7, 14)},
    "tarouca_municipal": {"nome": "Transportes de Tarouca", "pagina": "https://www.cm-tarouca.pt/pages/308", "minimo": (9, 9)},
    "atf_fundao": {"nome": "Auto Transportes do Fundão", "pagina": "https://atf.pt/horarios/", "minimo": (14, 100)},
    "sintra_434": {"nome": "Sintra 434 e 435 (Scotturb)", "pagina": "https://www.sintra434.com/pt", "minimo": (2, 100)},
    "flexibus_almada": {"nome": "Flexibus (Almada)", "pagina": "https://www.wemob.pt/flexibus", "minimo": (1, 8)},
    "nisa_social": {"nome": "Nisa Transporte Social (Câmara de Nisa)", "pagina": "https://www.cm-nisa.pt/index.php/areas-atividades/acaosocial/nisa-transporte-social", "minimo": (1, 6)},
    "moura_urbano": {"nome": "Transporte Urbano de Moura", "pagina": "https://www.cm-moura.pt/pages/1406?announcement_id=tu-novo-horario-do-transporte-urbano-e-transporte-para-o-centro-de-saude-de-moura", "minimo": (1, 4)},
    "melgaco_municipal": {"nome": "Carreiras de Melgaço", "pagina": "https://www.cm-melgaco.pt/", "minimo": (3, 6)},
}


def descarregar_e_converter(rede, log=print, hoje=None):
    import tuba_barcelos
    from rodest import em_aulas
    c, hoje = REDES[rede], hoje or datetime.date.today()
    datas = [hoje + datetime.timedelta(days=n) for n in range(-1, 45)]
    m = stepp.Montador(rede, [(rede, c["nome"]), *ler()[rede].get("agencias", {}).items()], c["pagina"])
    n, _ = juntar(m, rede, datas, tuba_barcelos.feriado, rede, aulas=lambda d: em_aulas(d, tuba_barcelos.dia_de_aulas, tuba_barcelos.feriado), log=log)
    linhas = len({t["route_id"] for t in m.trips})
    log(f"  {rede}: {linhas} linhas, {n} viagens, {len(m.stops)} paragens")
    if linhas < c["minimo"][0] or n < c["minimo"][1]:
        raise RuntimeError(f"{rede}: horário incompleto ({linhas} linhas, {n} viagens)")
    return m.zip("a partir dos folhetos do operador")


def a_acabar(dados, hoje, dias=14):
    """Linhas que andam por estes dias e que daqui a `dias` ficam sem horário nenhum (a época ou as datas do folheto acabam): é preciso
    ir buscar o folheto seguinte antes disso, senão a linha desaparece da app."""
    r = []
    for rede, c in dados.items():
        por = {}
        for li in c["linhas"]:
            por.setdefault(li["linha"], []).append(li)
        def ha(lis, a, b):
            ds = [hoje + datetime.timedelta(days=n) for n in range(a, b)]
            return any((d.isoformat() in li["datas"]) if "datas" in li else na_epoca(li, d) for li in lis for d in ds)
        for nome, lis in por.items():
            if ha(lis, 0, 7) and not ha(lis, dias, dias + 7):
                fim = max(d for n in range(dias + 1) for d in [hoje + datetime.timedelta(days=n)] if ha(lis, n, n + 1))
                r.append((rede, nome, fim))
    return r


def ligacoes(html, padrao):
    """Ligações de uma página que batem com o padrão (sem repetidas): um folheto novo entra quase sempre com outro nome"""
    import re
    return sorted(set(re.findall(padrao, html)))


def vigiar():
    """Compara os folhetos com os que foram lidos à mão. Devolve (mudaram, sem_resposta): um site em baixo não é um horário novo."""
    import barraqueiro_oeste as B
    mudou, falhou = [], []
    import tuviana_pdf
    for rede, c in {**ler(), "tuviana": tuviana_pdf.ler_ficheiro()}.items():
        for u, h in c["folhetos"].items():
            try:
                b = B._get(urllib.parse.quote(u, safe=":/%?=&"))
            except Exception as e:  # noqa: BLE001
                (mudou if "404" in str(e) or "410" in str(e) else falhou).append(f"{rede}: {u}: {e}")
                continue
            if hashlib.sha256(b).hexdigest() != h:
                mudou.append(f"{rede}: {u} mudou")
        for u, q in c.get("paginas", {}).items():
            try:
                novas = set(ligacoes(B._get(urllib.parse.quote(u, safe=":/%?=&")).decode("utf-8", "replace"), q["padrao"])) - set(q["links"])
            except Exception as e:  # noqa: BLE001
                falhou.append(f"{rede}: {u}: {e}")
                continue
            mudou += [f"{rede}: ligação nova em {u}: {x}" for x in sorted(novas)]
    # TUViana: um horário novo entra na página com outro nome de ficheiro
    try:
        novos = tuviana_pdf.folhetos_na_pagina(B._get(tuviana_pdf.PAGINA).decode("utf-8", "replace")) - set(tuviana_pdf.ler_ficheiro()["folhetos"])
        mudou += [f"tuviana: folheto novo {u}" for u in sorted(novos)]
    except Exception as e:  # noqa: BLE001
        falhou.append(f"tuviana: {tuviana_pdf.PAGINA}: {e}")
    return mudou, falhou


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "vigiar":
    m, f = vigiar()
    a = a_acabar(ler(), datetime.date.today())
    print("\n".join(["Sem resposta: " + x for x in f] + ["MUDOU: " + x for x in m]
                    + [f"A ACABAR: {rede} linha {n} só tem horário até {fim:%d/%m/%Y}" for rede, n, fim in a]) or "Folhetos iguais")
    sys.exit(1 if m or a else 0)
