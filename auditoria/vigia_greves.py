"""Vigia independente das greves: compara o que os jornais anunciam com o que a PAROU mostra.

Lê o Google Notícias por operador (não usa nada do código da app), junta as greves anunciadas com data escrita («31 de dezembro»)
para os próximos 30 dias e exige 3 jornais diferentes. Se a app não tiver essa greve, falha (o GitHub manda email).
Também vê o contrário: greves que a app tirou de uma notícia num dia que a notícia não diz (a_mais).
Porquê: a 25/12/2026 a greve do Metro do Porto da passagem de ano tinha desaparecido da app e ninguém foi avisado.
"""
import json, re, sys, time, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

MESES = ['janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
OPERADORES = {
    'Metro do Porto': (['metro do porto'], '"Metro do Porto"'),
    'Metro de Lisboa': (['metro de lisboa', 'metropolitano de lisboa'], '"Metro de Lisboa"'),
    'CP': (['cp', 'comboios de portugal'], 'CP comboios'),
    'Metro Sul do Tejo': (['metro sul do tejo', 'metro transportes do sul', 'metro sul'], '"Metro Transportes do Sul"'),
    'STCP': (['stcp'], 'STCP'), 'Carris': (['carris'], 'Carris'), 'Fertagus': (['fertagus'], 'Fertagus'),
    'Transtejo Soflusa': (['transtejo', 'soflusa'], 'Transtejo OR Soflusa'), 'UNIR': (['unir'], '"rede UNIR" autocarros'),
    'SMTUC': (['smtuc'], 'SMTUC'), 'TUB': (['tub', 'transportes urbanos de braga'], 'TUB Braga'), 'Horários do Funchal': (['horarios do funchal'], '"Horários do Funchal"'),
}
MINIMO = 3
ANULADA = re.compile(r'desconvoc|suspens[ao]|cancelad[ao]|adiad[ao]|acordo (poe fim|evita)|sem greve')


def norm(s):
    return re.sub(r'\s+', ' ', ''.join(c for c in unicodedata.normalize('NFD', (s or '').lower()) if not unicodedata.combining(c))).strip()


def datas(titulo, publicada):
    """Datas de início escritas com o mês («31 de dezembro», «27 e 28 de novembro»); «até 9 de janeiro» é um fim e não conta."""
    t, out = norm(titulo), set()
    for m in re.finditer(r'((?:\b\d{1,2}\s*(?:,|e)\s*)*\b\d{1,2}) de (' + '|'.join(MESES) + ')', t):
        if re.search(r'\b(ate|desde|(?:' + '|'.join(MESES) + r') (?:a|e as \d+h\d* de))(?: ao?)?(?: dia)?\s*$', t[:m.start()]):
            continue
        for n in re.findall(r'\d{1,2}', m[1]):
            for ano in (publicada.year, publicada.year + 1):
                try:
                    d = date(ano, MESES.index(m[2]) + 1, int(n))
                except ValueError:
                    continue
                if publicada - timedelta(days=1) <= d <= publicada + timedelta(days=45):
                    out.add(d)
    if re.search(r'\bpassagem (de|do) ano\b', t):
        d = date(publicada.year, 12, 31)
        if publicada <= d <= publicada + timedelta(days=45):
            out.add(d)
    return out


def anunciadas(noticias, hoje):
    """noticias: [(titulo, jornal, date)] -> {(operador, dia): {jornais}} só com greves por acabar, sem as desconvocadas depois"""
    votos, fora = {}, {}
    for titulo, jornal, pub in noticias:
        t = norm(titulo)
        if not re.search(r'\bgreves?\b|\bparalisac', t):
            continue
        for op, (nomes, _) in OPERADORES.items():
            if not any(re.search(r'\b' + re.escape(n) + r'\b', t) for n in nomes) or (op == 'Carris' and 'carris metropolitana' in t):
                continue
            if ANULADA.search(t):
                fora[op] = max(fora.get(op, pub), pub)
                continue
            for d in datas(titulo, pub):
                if hoje <= d <= hoje + timedelta(days=30):
                    votos.setdefault((op, d), {}).setdefault(jornal, pub)
    return {k: set(v) for k, v in votos.items() if len(v) >= MINIMO and not (k[0] in fora and fora[k[0]] >= max(v.values()))}


def tem_na_app(alertas, op, dia):
    nomes = OPERADORES[op][0] + [norm(op)]
    for a in alertas:
        if a.get('tipo') != 'greve' or a.get('status') not in ('Ativo', 'Futuro') or norm(a.get('operador')) not in nomes:
            continue
        ini = datetime.fromisoformat(a['start_datetime'].replace('Z', '+00:00')) - timedelta(hours=1)
        fim = datetime.fromisoformat((a.get('end_datetime') or a['start_datetime']).replace('Z', '+00:00')) + timedelta(hours=2)
        if ini.date() <= dia <= fim.date() or str(dia) in (a.get('dias_perturbacao') or []):
            return True
    return False


def a_mais(alertas):
    """Greves tiradas de notícias com um dia que a notícia não diz: a 30/12/2026 «a greve que entre os dias 17 e 23 deste mês…» pôs na
    app greves da CP a 17 e a 23 de janeiro, e um fim às 4h de 9 de janeiro virou uma greve só dessa madrugada."""
    maus = []
    for a in alertas:
        if a.get('tipo') != 'greve' or a.get('status') not in ('Ativo', 'Futuro') or not norm(a.get('source')).startswith('noticia'):
            continue
        ini = datetime.fromisoformat(a['start_datetime'].replace('Z', '+00:00'))
        fim = datetime.fromisoformat((a.get('end_datetime') or a['start_datetime']).replace('Z', '+00:00'))
        pub = datetime.fromisoformat((a.get('published_datetime') or a['start_datetime']).replace('Z', '+00:00'))
        t = norm(f"{a.get('título')}. {a.get('descrição')}")
        escrito = re.search(rf'\b0?{ini.day}\b[^.;]{{0,25}}\bde {MESES[ini.month - 1]}\b', t)
        festa = (ini.month, ini.day) in ((12, 24), (12, 25), (12, 31), (1, 1)) and re.search(r'passagem d[eo] ano|ano novo|natal|consoada', t)
        intervalo = any(date(ini.year, MESES.index(m[2]) + 1, int(m[1])) >= ini.date() for m in re.finditer(r'\bate (?:ao? )?(?:dia )?(\d{1,2}) de (' + '|'.join(MESES) + r')', t) if int(m[1]) <= 28)
        so_madrugada = ini.hour == 0 and ini.minute == 0 and fim - ini <= timedelta(hours=6)
        if so_madrugada or not (escrito or festa or intervalo or (ini.date() - pub.date()).days <= 7):
            maus.append(f"{a.get('operador')} {ini.date()} ({a.get('source')})")
    return maus


def pedir(url, tentativas=3):
    erro = None
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'PAROU.PT/vigia (+https://parou.pt)'}), timeout=40) as r:
                return r.read()
        except Exception as e:
            erro = e
            time.sleep(15 * (i + 1))
    raise erro


def main(site):
    hoje = datetime.now(timezone.utc).date()
    noticias, lidas = [], 0
    for op, (_, q) in OPERADORES.items():
        u = 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': f'greve {q} when:30d', 'hl': 'pt-PT', 'gl': 'PT', 'ceid': 'PT:pt-150'})
        try:
            raiz = ET.fromstring(pedir(u))
        except Exception as e:
            print(f'aviso: sem notícias de {op}: {e}')
            continue
        lidas += 1
        for it in raiz.iter('item'):
            titulo, _, jornal = (it.findtext('title') or '').rpartition(' - ')
            if titulo and not re.match(r'(facebook|instagram|x|youtube|tiktok|linkedin)(\.com)?$', jornal, re.I):
                noticias.append((titulo, norm(jornal), parsedate_to_datetime(it.findtext('pubDate')).date()))
        time.sleep(2)
    alertas = json.loads(pedir(f'{site}/api/central-alerts'))['alerts']
    esperadas = anunciadas(set(noticias), hoje)
    faltam = []
    for (op, d), jornais in sorted(esperadas.items(), key=lambda x: (x[0][1], x[0][0])):
        ok = tem_na_app(alertas, op, d)
        print(f"{'OK    ' if ok else 'FALTA '} {op} {d} ({len(jornais)} jornais)")
        if not ok:
            faltam.append(f'{op} {d}')
    print(f'{len(noticias)} notícias de {lidas} pesquisas; {len(esperadas)} greves anunciadas')
    if lidas < len(OPERADORES) / 2:
        sys.exit('Menos de metade das pesquisas respondeu: não se pode dizer que está tudo bem')
    maus = a_mais(alertas)
    for m in maus:
        print(f'A MAIS {m}')
    if maus:
        sys.exit('A PAROU mostra greves num dia que a notícia não diz: ' + '; '.join(maus))
    if faltam:
        sys.exit('A PAROU não mostra greves anunciadas por 3 ou mais jornais: ' + '; '.join(faltam))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'https://parou.pt')
