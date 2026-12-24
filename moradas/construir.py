#!/usr/bin/env python3
"""
Base de moradas da PAROU: todas as moradas de Portugal numa só lista, para a pesquisa responder na hora e sem serviços de fora.

Junta três fontes, sem repetir:
  1. Base Nacional de Moradas do INE (CC BY 4.0, pela OpenAddresses): rua, número de porta, código postal e posição;
  2. OpenStreetMap (ODbL): ruas e portas que o INE não tem, e os nomes por extenso e com acentos;
  3. GeoNames (CC BY 4.0): códigos postais que as outras não têm.

Uma «rua» aqui é um conjunto de portas com o mesmo nome no mesmo concelho e seguidas no terreno: três «Rua da Igreja» no mesmo
concelho são três entradas, cada uma com a sua zona (localidade, freguesia ou lugar mais perto).

Uso: python moradas/construir.py <pasta das fontes> <moradas.db>
"""
import collections, csv, gzip, io, json, math, os, re, sqlite3, struct, sys, time, unicodedata, zipfile
from shapely import STRtree, points
from shapely.geometry import shape

T0 = time.time()
log = lambda *a: print(f'[{time.time() - T0:6.1f}s]', *a, flush=True)

# --- nomes ------------------------------------------------------------------------------------------------------------
TIPOS = {
    'R': 'Rua', 'RUA': 'Rua', 'AV': 'Avenida', 'TV': 'Travessa', 'PCT': 'Praceta', 'ESTR': 'Estrada', 'LG': 'Largo', 'URB': 'Urbanização',
    'BR': 'Bairro', 'CAM': 'Caminho', 'SIT': 'Sítio', 'SITIO': 'Sítio', 'PC': 'Praça', 'EN': 'Estrada Nacional', 'BC': 'Beco', 'QTA': 'Quinta', 'MTE': 'Monte',
    'CC': 'Calçada', 'AL': 'Alameda', 'CSL': 'Casal', 'VR': 'Vereda', 'CAN': 'Canada', 'EM': 'Estrada Municipal', 'LOTEAM': 'Loteamento',
    'AZ': 'Azinhaga', 'ER': 'Estrada Regional', 'ALDT': 'Aldeamento', 'IMP': 'Impasse', 'VLA': 'Viela', 'LAD': 'Ladeira', 'PTO': 'Pátio',
    'RAMP': 'Rampa', 'CPO': 'Campo', 'VL': 'Vila', 'ESCNH': 'Escadinhas', 'ZN': 'Zona', 'HRD': 'Herdade', 'CM': 'Caminho Municipal',
    'ROT': 'Rotunda', 'ESC': 'Escadas', 'PQ': 'Parque', 'ENT': 'Entrada', 'JRD': 'Jardim', 'TERR': 'Terreiro', 'QLHA': 'Quelha',
    'CCNH': 'Calçadinha', 'CX': 'Caixa', 'ESTRADA': 'Estrada',
}
PALAVRAS = {
    'DR': 'Doutor', 'DRA': 'Doutora', 'S': 'São', 'D': 'Dom', 'STA': 'Santa', 'STO': 'Santo', 'SRA': 'Senhora', 'SR': 'Senhor', 'NSA': 'Nossa', 'NS': 'Nosso',
    'ENG': 'Engenheiro', 'GEN': 'General', 'INF': 'Infante', 'CAP': 'Capitão', 'FR': 'Frei', 'COR': 'Coronel', 'ALM': 'Almirante',
    'TEN': 'Tenente', 'DQ': 'Duque', 'MQ': 'Marquês', 'ARQ': 'Arquiteto', 'PROF': 'Professor', 'PROFA': 'Professora', 'PE': 'Padre', 'PADRE': 'Padre',
    'SARG': 'Sargento', 'SRG': 'Sargento', 'MAJ': 'Major', 'BRIG': 'Brigadeiro', 'CMDT': 'Comandante', 'COM': 'Comandante', 'MAL': 'Marechal', 'MAR.': 'Marechal',
    'PRES': 'Presidente', 'VISC': 'Visconde', 'COND': 'Conde', 'CDE': 'Conde', 'CONS': 'Conselheiro', 'CON': 'Cónego', 'CONG': 'Cónego', 'MONS': 'Monsenhor',
    'ENGA': 'Engenheira', 'FONT': 'Fonte', 'FTE': 'Fonte', 'PQ': 'Parque', 'JRD': 'Jardim', 'QTA': 'Quinta', 'CSL': 'Casal', 'MTE': 'Monte', 'BR': 'Bairro',
    'EDF': 'Edifício', 'LT': 'Lote', 'BL': 'Bloco', 'URB': 'Urbanização', 'LG': 'Largo', 'PC': 'Praça', 'AV': 'Avenida', 'ZN': 'Zona', 'IND': 'Industrial',
}
PARTICULAS = {'de', 'da', 'do', 'das', 'dos', 'e', 'a', 'o', 'as', 'os', 'em', 'na', 'no', 'nas', 'nos', 'ao', 'à', 'aos', 'às', 'com', 'por', 'para', 'sem'}
ROMANO = re.compile(r'^(?=[IVXL]+$)(X{0,3})(IX|IV|V?I{0,3})$')
# Palavras que não contam para reconhecer uma rua: artigos (o INE tira muitos: «AV BRASIL») e títulos («Rua Dr. X» = «Rua X»)
FEMININOS = {'maria', 'leonor', 'filipa', 'isabel', 'ines', 'amelia', 'beatriz', 'teresa', 'estefania', 'luisa', 'catarina', 'joana', 'antonia', 'constanca', 'mafalda', 'brites', 'ana', 'carlota', 'branca', 'francisca', 'mariana', 'josefa', 'emilia', 'rosa', 'dulce', 'urraca', 'mecia', 'sancha', 'violante', 'berta', 'elvira', 'gertrudes', 'helena', 'julia', 'laura', 'adelaide', 'aldonca', 'antonieta', 'angelica', 'margarida', 'guiomar', 'tareja', 'palmira', 'matilde', 'virginia', 'henriqueta', 'candida', 'sofia'}
TITULOS = {'dom', 'dona', 'd', 'doutor', 'doutora', 'dr', 'dra', 'engenheiro', 'engenheira', 'eng', 'professor', 'professora', 'prof', 'arquiteto', 'arquitecto', 'arq', 'general', 'gen'}
VAZIAS = PARTICULAS | {'d'}


def norm(t):
    t = unicodedata.normalize('NFD', t.lower())
    t = ''.join(c for c in t if unicodedata.category(c) != 'Mn').replace('º', ' ').replace('ª', ' ')
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()


def por_extenso(s):
    """«R DR MÁRIO LIMA» -> «Rua Doutor Mário Lima»"""
    ps = s.replace('.', ' ').split()
    out = []
    for i, p in enumerate(ps):
        u = p.upper()
        if i == 0 and u in TIPOS and len(ps) > 1:
            out.append(TIPOS[u]); continue
        if u == 'NSA' or (u == 'N' and i + 1 < len(ps) and ps[i + 1].upper() in ('SRA', 'S')):
            out.append('Nossa'); continue
        if u == 'D' and i > 0 and i + 1 < len(ps):
            seg, ant = norm(ps[i + 1]), ps[i - 1].upper()
            if ant == 'RAINHA' or seg in FEMININOS: out.append('Dona'); continue
            # «CARLOS TORRE D ASSUNCAO» é d'Assunção; «R D MANUEL», «INF D HENRIQUE» é Dom
            if i > 1 and ant not in TIPOS and ant not in PALAVRAS and ant not in ('REI', 'INFANTE', 'BISPO', 'ARCEBISPO', 'CARDEAL', 'FREI', 'PRINCIPE', 'PRÍNCIPE') and seg[:1] in 'aeiou':
                out.append("d'"); continue
            out.append('Dom'); continue
        if i > 0 and u in PALAVRAS and i + 1 < len(ps):
            out.append(PALAVRAS[u]); continue
        l = p.lower()
        if i > 0 and l in PARTICULAS: out.append(l); continue
        if ROMANO.match(u) and i > 0: out.append(u); continue
        out.append(com_hifen(p))
    t = ' '.join(out).replace("d' ", "d'")
    return t[:1].upper() + t[1:]


def com_hifen(w):
    """«CONDEIXA-A-VELHA» -> «Condeixa-a-Velha», «A-DOS-PRETOS» -> «A-dos-Pretos»"""
    return '-'.join(x.lower() if i and x.lower() in PARTICULAS else x[:1].upper() + x[1:].lower() for i, x in enumerate(w.split('-')))


def abrir_abreviaturas(nome):
    """No mapa há «Av. S. Sebastião» e «Tv. da Raseira»: ficam por extenso, como as outras"""
    ps = nome.split()
    if not ps or not (any(p.endswith('.') and len(p) > 1 for p in ps) or (ps[0].upper() in ('R', 'AV', 'TV', 'LG', 'PCT') and len(ps) > 1)): return nome
    out = []
    for i, p in enumerate(ps):
        u = p.rstrip('.').upper()
        if i == 0 and u in TIPOS and len(ps) > 1 and len(u) <= 5: out.append(TIPOS[u])
        elif p.endswith('.') and i + 1 < len(ps) and u in PALAVRAS and not (u in ('S', 'D') and i > 1): out.append(PALAVRAS[u])
        else: out.append(p)
    return ' '.join(out)


def titulo(s):
    return ' '.join(w.lower() if w.lower() in PARTICULAS and i else com_hifen(w) for i, w in enumerate(s.split()))


COLADO = {'casa', 'casas', 'lote', 'lotes', 'lt', 'bloco', 'bl', 'edificio', 'edf', 'ed', 'predio', 'frente', 'habitacao', 'hab', 'apartamento', 'apt', 'loja', 'vivenda', 'viv', 'moradia', 'quinta', 'urb', 'urbanizacao', 'aldeamento', 'aldeamentos', 'loteamento', 'letra', 'traseiras', 'anexo', 'garagem', 'porta', 'entrada', 'n', 'nr', 'fracao', 'andar', 'moradias', 'lasa'}
VIAS = {'rua', 'avenida', 'travessa', 'praceta', 'largo', 'praca', 'estrada', 'alameda', 'calcada', 'beco', 'rotunda', 'caminho', 'azinhaga', 'viela', 'vereda', 'canada', 'ladeira', 'escadas', 'escadinhas', 'urbanizacao', 'bairro', 'impasse', 'rampa', 'quelha', 'patio'}


def limpar_cidade(raw, cods):
    """«PEREIRA BCL» -> «Pereira» (código do concelho dos CTT); «V FRESCAINHA (S PEDRO)» -> «Vila Frescainha (São Pedro)»"""
    ps = raw.split()
    if len(ps) > 1 and ps[-1] in cods: ps = ps[:-1]
    out = []
    for i, w in enumerate(ps):
        m = re.match(r'^(\(?)(.*?)(\)?)$', w); u = m[2].upper()
        sub = {'S': 'São', 'STA': 'Santa', 'STO': 'Santo', 'V': 'Vila', 'SRA': 'Senhora', 'NSA': 'Nossa', 'D': 'Dom', 'VL': 'Vila'}.get(u) if i + 1 < len(ps) else None
        out.append(m[1] + (sub or (u.lower() if u.lower() in PARTICULAS and i else com_hifen(u))) + (m[3] or ''))
    return ' '.join(out)


def canon(p):
    """Uma palavra já normalizada, sem as diferenças de grafia: «baptista» = «batista», «victor» = «vitor», «assunção» = «asuncao».
    Tem de ser igual a canon() em src/server/moradas.ts da app (tests/moradas.test.ts compara as duas com a tabela canon.json)."""
    if len(p) < 3 or re.search(r'\d', p) or re.match(r'^[ivxlcdm]+$', p): return p
    p = p.replace('ph', 'f').replace('th', 't').replace('y', 'i').replace('ct', 't').replace('pt', 't')
    p = re.sub(r'([bcdfglmnprst])\1', r'\1', p)
    return p[:-1] + 's' if p.endswith('z') else p


def fichas(nome):
    return [canon(p) for p in norm(nome).split()]


MESES = {'janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'}
UNID = ['', 'um', 'dois', 'tres', 'quatro', 'cinco', 'seis', 'sete', 'oito', 'nove', 'dez', 'onze', 'doze', 'treze', 'catorze', 'quinze', 'dezasseis', 'dezassete', 'dezoito', 'dezanove']
NUM = {canon(w): i for i, w in enumerate(UNID) if w} | {'primeiro': 1, 'vinte': 20, 'trinta': 30}


def datas(ps):
    """«Rua Cinco de Outubro» também se encontra por «5 de outubro», e ao contrário"""
    m = next((i for i, p in enumerate(ps) if p in MESES), None)
    if not m: return []
    antes = [p for p in ps[:m] if p not in VAZIAS][-2:]
    if antes and antes[-1].isdigit():
        n = int(antes[-1])
        if n == 1: return ['primeiro', 'um']
        if n < 20: return [canon(UNID[n])]
        if n < 32: return [('vinte' if n < 30 else 'trinta')] + ([canon(UNID[n % 10])] if n % 10 else [])
        return []
    ns = [NUM[p] for p in antes if p in NUM]
    if not ns: return []
    return [str(sum(ns) if len(ns) == 2 and ns[0] >= 20 and ns[1] < 10 else ns[-1])]


def chave(nome):
    """A mesma rua escrita de outra maneira dá a mesma chave"""
    ps = [p for p in fichas(nome) if p not in VAZIAS and p not in TITULOS]
    d = datas(fichas(nome))
    if d and d[0].isdigit(): ps = [d[0] if p in NUM and str(NUM[p]) == d[0] else p for p in ps if p not in NUM or str(NUM[p]) == d[0] or len(d) != 1]
    return ' '.join(ps)


RE_PORTA = re.compile(r'(\d+)\s*[-/]?\s*([A-Z]{0,2})\b')


def porta(h):
    """«145», «12 A», «N 9», «3-5» -> (145,''), (12,'A'), (9,''), (3,''); None se não houver número"""
    m = RE_PORTA.search((h or '').upper())
    if not m or len(m[1]) > 5: return None
    n = int(m[1])
    return (n, m[2]) if 0 < n < 60000 else None


# --- fontes -----------------------------------------------------------------------------------------------------------
def linhas(caminho):
    with gzip.open(caminho, 'rt', encoding='utf-8') as f:
        for l in f:
            try: yield json.loads(l)
            except ValueError: pass


def centro(g):
    c = g['coordinates']
    while isinstance(c[0], list) and isinstance(c[0][0], list): c = c[0]
    if isinstance(c[0], list):
        if g['type'] == 'LineString': return tuple(c[len(c) // 2])
        return sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
    return c[0], c[1]


class Limites:
    def __init__(self, caminho):
        self.niv = {}
        por = collections.defaultdict(list)
        for f in linhas(caminho):
            p = f['properties']
            if p.get('name') and p.get('admin_level') in ('4', '6', '7', '8'):
                g = shape(f['geometry'])
                por[p['admin_level']].append((p['name'], g if g.is_valid else g.buffer(0)))
        for n, l in por.items(): self.niv[n] = ([a for a, _ in l], STRtree([g for _, g in l]))
        log('limites', {n: len(l) for n, l in por.items()})

    def nomes(self, nivel, lls):
        nomes, arv = self.niv[nivel]
        out = [''] * len(lls)
        i, j = arv.query(points(lls), predicate='intersects')
        for a, b in zip(i, j): out[a] = nomes[b]
        falta = [k for k, x in enumerate(out) if not x]
        if falta:  # no mar ou em cima da linha: o mais perto
            perto = arv.nearest(points([lls[k] for k in falta]))
            for k, b in zip(falta, perto): out[k] = nomes[b]
        return out


FREG = re.compile(r'^União das [Ff]reguesias d[eao]s? ')


def main(fontes, destino):
    lim = Limites(f'{fontes}/limites.geojsonseq.gz')

    # 1. INE: uma porta por (rua, número, código postal)
    ine, cps = {}, {}
    z = zipfile.ZipFile(f'{fontes}/ine.zip')
    r = csv.reader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.endswith('.csv') and 'MACOSX' not in n)), encoding='utf-8'))
    cab = next(r); ix = {n: i for i, n in enumerate(cab)}
    iS, iH, iP, iC, iX, iY = (ix[k] for k in ('street', 'house', 'postcode', 'city', 'lon', 'lat'))
    lidas = 0
    for x in r:
        lidas += 1
        cp, rua, cid = x[iP], x[iS].strip(), x[iC].strip()
        try: lo, la = float(x[iX]), float(x[iY])
        except ValueError: continue
        d = cps.get(cp)
        if d is None: d = cps[cp] = [0, 0.0, 0.0, collections.Counter(), collections.Counter()]
        d[0] += 1; d[1] += lo; d[2] += la; d[3][cid] += 1
        if rua:
            d[4][rua] += 1
            k = (rua, x[iH], cp)
            if k not in ine: ine[k] = (lo, la)
    log('INE', lidas, 'casas,', len(ine), 'portas,', len(cps), 'códigos postais')

    cods = sorted(cps)
    cen = [(cps[c][1] / cps[c][0], cps[c][2] / cps[c][0]) for c in cods]
    conc = dict(zip(cods, lim.nomes('7', cen)))
    log('concelhos dos códigos postais')

    # Os CTT acabam alguns nomes com o código do concelho («PEREIRA BCL»): palavras de 3 letras que só aparecem num concelho
    fim = collections.defaultdict(collections.Counter)
    for c_, d in cps.items():
        for cid in d[3]:
            ps = cid.split()
            if len(ps) > 1 and len(ps[-1]) == 3 and ps[-1].isalpha(): fim[ps[-1]][conc[c_]] += 1
    cods_ctt = {w for w, x in fim.items() if x.most_common(1)[0][1] >= 0.9 * sum(x.values()) and w not in ('MAR', 'SUL', 'RIO', 'SOL', 'LUZ', 'FOZ', 'REI', 'VEZ', 'NIZ', 'MOR', 'VAU', 'CHÃ', 'ANA', 'GIL', 'EIL')}
    log('códigos CTT', len(cods_ctt), sorted(cods_ctt)[:200])
    cidade = {cid: limpar_cidade(cid, cods_ctt) for d in cps.values() for cid in d[3]}

    # rua (chave, concelho) -> pontos: [lon, lat, nº, letra, cp, cidade, nome cru, fonte]
    grupos = collections.defaultdict(list)
    ext = {}
    for (rua, h, cp), (lo, la) in ine.items():
        n = ext.get(rua)
        if n is None: n = ext[rua] = (por_extenso(rua),); n = ext[rua] = (n[0], chave(n[0]))
        if not n[1]: continue
        grupos[(n[1], conc[cp])].append((lo, la, porta(h), cp, cidade[cps[cp][3].most_common(1)[0][0]], n[0], 0))
    del ine
    # «R 5 DE OUTUBRO CASA 12», «R X LT 4», «AV Y PREDIO SANTA FE»: é a Rua 5 de Outubro com o nome da casa colado
    mudou = 0
    for (k, c) in [g for g in grupos if len(grupos[g]) <= 12]:
        ps = k.split()
        for i in range(2, len(ps)):
            if ps[i] in COLADO or (len(ps[i]) <= 2 and not ROMANO.match(ps[i].upper()) and i == len(ps) - 1 and not ps[i].isdigit()):
                pai = grupos.get((' '.join(ps[:i]), c))
                if pai and len(pai) >= 5:
                    nome_pai = collections.Counter(p[5] for p in pai).most_common(1)[0][0]
                    meus = grupos[(k, c)]
                    if all(min((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 for q in pai) < 0.004 ** 2 for p in meus):
                        pai += [p[:5] + (nome_pai,) + p[6:] for p in meus]; del grupos[(k, c)]; mudou += 1
                break
    log('nomes com a casa colada', mudou)
    log('INE agrupado', len(grupos))

    # 2. OpenStreetMap: portas e ruas com nome
    casas = []
    for f in linhas(f'{fontes}/casas.geojsonseq.gz'):
        p = f['properties']; nome = p.get('addr:street') or p.get('addr:place')
        if not nome or len(nome) > 90: continue
        nome = abrir_abreviaturas(nome.split(';')[0].strip())
        casas.append((centro(f['geometry']), nome, p.get('addr:housenumber'), p.get('addr:postcode') or '', p.get('addr:city') or ''))
    cc = lim.nomes('7', [c[0] for c in casas])
    for (ll, nome, h, cp, cid), c in zip(casas, cc):
        k = chave(nome)
        if k: grupos[(k, c)].append((ll[0], ll[1], porta(h), cp if re.match(r'^\d{4}-\d{3}$', cp) else '', titulo(cid), nome, 1))
    log('OSM portas', len(casas)); del casas
    ruas = []
    for f in linhas(f'{fontes}/ruas.geojsonseq.gz'):
        p = f['properties']
        if p.get('name') and len(p['name']) <= 90 and not p.get('public_transport') and not p.get('bus') and p.get('highway') not in ('bus_stop', 'motorway_junction', 'platform', 'traffic_signals', 'construction', 'proposed', 'services', 'rest_area', 'elevator', 'raceway', 'bus_guideway', 'crossing'):
            g = f['geometry']; ruas.append((centro(g), abrir_abreviaturas(p['name'].split(';')[0].strip()), p.get('alt_name') or p.get('old_name') or ''))
    cc = lim.nomes('7', [c[0] for c in ruas])
    outros = collections.defaultdict(set)
    for (ll, nome, alt), c in zip(ruas, cc):
        k = chave(nome)
        if k:
            grupos[(k, c)].append((ll[0], ll[1], None, '', '', nome, 2))
            if alt: outros[(k, c)].add(alt)
    # O INE tira os «de», «da», «do»: aprende-se com o mapa do país inteiro como se escreve cada nome («Cangostas» -> «das Cangostas»)
    aprende = collections.defaultdict(collections.Counter)
    for ll, nome, alt in ruas:
        t, _, resto = nome.partition(' ')
        if resto and norm(t) in VIAS and not nome.isupper(): aprende[chave('rua ' + resto)[4:]][resto] += 1
    como = {}
    for k, x in aprende.items():
        r_, n_ = x.most_common(1)[0]
        if n_ >= 2 and n_ >= 0.5 * sum(x.values()): como[k] = r_
    log('OSM ruas', len(ruas), 'grupos', len(grupos), 'nomes aprendidos', len(como)); del ruas, aprende

    # 3. Partir cada grupo em ruas diferentes. Cada código postal do INE é um troço; juntam-se os troços seguidos (até ~600 m), a não
    #    ser que os números se repitam longe uns dos outros: aí são ruas com o mesmo nome em aldeias vizinhas («Rua Principal»).
    ent = []
    CEL = 0.003
    VIZ = [(a, b) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)]
    cela = lambda p: (int(p[0] / CEL * 0.76), int(p[1] / CEL))
    d2 = lambda p, q: ((p[0] - q[0]) * 0.76) ** 2 + (p[1] - q[1]) ** 2
    LONGE = (250 / 111195) ** 2
    PERTO = (150 / 111195) ** 2

    def repetem(A, B):
        if len(A) > len(B): A, B = B, A
        com = mal = 0
        for n, p in A.items():
            q = B.get(n)
            if q: com += 1; mal += d2(p, q) > LONGE
        return mal > 1 and mal > 0.1 * len(A)

    def manchas(ps):
        cel = collections.defaultdict(list)
        for p in ps: cel[cela(p)].append(p)
        vis = set()
        for s in cel:
            if s in vis: continue
            vis.add(s); pilha = [s]; junto = []
            while pilha:
                a, b = pilha.pop(); junto += cel[(a, b)]
                for da, db in VIZ:
                    q = (a + da, b + db)
                    if q in cel and q not in vis: vis.add(q); pilha.append(q)
            yield junto

    for (k, c), ps in grupos.items():
        alt = '|'.join(sorted(outros.get((k, c), ()))[:3])
        un = collections.defaultdict(list)
        for p in ps:
            if p[6] == 0: un[p[3]].append(p)
        # um código postal de aldeia pode ter a mesma rua em dois sítios
        un = [m for l in un.values() for m in (manchas(l) if len(l) > 1 else [l])]
        if len(un) > 1:
            pai = list(range(len(un)))
            def raiz(i):
                while pai[i] != i: pai[i] = pai[pai[i]]; i = pai[i]
                return i
            nums = [{p[2]: p for p in u if p[2]} for u in un]
            dono = collections.defaultdict(set)
            for i, u in enumerate(un):
                for p in u: dono[cela(p)].add(i)
            pares = {}
            for (a, b), li in dono.items():
                for da, db in VIZ:
                    for j in dono.get((a + da, b + db), ()):
                        for i in li:
                            if i < j: pares[(i, j)] = min(pares.get((i, j), 9), max(abs(da), abs(db)))
            for (i, j), _ in sorted(pares.items(), key=lambda x: x[1]):
                a, b = raiz(i), raiz(j)
                if a != b and not repetem(nums[a], nums[b]):
                    pai[b] = a; nums[a] = {**nums[b], **nums[a]}
            jj = collections.defaultdict(list)
            for i, u in enumerate(un): jj[raiz(i)] += u
            un = list(jj.values())
        resto = [p for p in ps if p[6]]
        if un and resto:
            dono = collections.defaultdict(list)
            for i, u in enumerate(un):
                for p in u: dono[cela(p)].append((p, i))
            sobra = []
            for p in resto:
                a, b = cela(p); m = None
                for r in (0, 1, 2):
                    for da in range(-r, r + 1):
                        for db in range(-r, r + 1):
                            if max(abs(da), abs(db)) == r:
                                for q, i in dono.get((a + da, b + db), ()):
                                    d = d2(p, q)
                                    if m is None or d < m[0]: m = (d, i)
                    if m: break
                if m: un[m[1]].append(p)
                else: sobra.append(p)
            resto = sobra
        for u in un: ent.append((k, c, u, alt))
        if resto:
            for u in manchas(resto): ent.append((k, c, u, alt))
    log('ruas', len(ent)); del grupos

    linhas_r, blobs = [], []
    meio = []
    for k, c, ps, alt in ent:
        # O nome da rua no mapa vem por extenso e com acentos; o que as pessoas põem nas portas vale menos; o INE vem abreviado
        no = collections.Counter()
        for p in ps:
            if p[6]: no[p[5]] += 5 if p[6] == 2 else 1
        if no:
            topo = no.most_common(1)[0][1]
            nome = max((x for x, q in no.items() if q >= 0.25 * topo and not x.isupper()), key=lambda x: (min(len(x.split()), 9) if sum(c in 'áàâãéêíóôõúçÁÉÍÓÚÂÊÔ' for c in x) >= 0 else 0, sum(ord(c) > 127 for c in x), no[x]), default=no.most_common(1)[0][0])
        else:
            nome = collections.Counter(p[5] for p in ps).most_common(1)[0][0]
            t, _, resto = nome.partition(' ')
            if norm(t) in VIAS and (ap := como.get(chave('rua ' + resto)[4:])): nome = f'{t} {ap}'
        nome = re.sub(r'\s+', ' ', nome).strip()
        if nome.isupper() or nome.islower(): nome = por_extenso(nome)
        portas = {}
        for lo, la, n, cp, cid, _, fonte in ps:
            if not n: continue
            l = portas.setdefault(n, [])
            i = next((i for i, v in enumerate(l) if d2(v, (lo, la)) < PERTO), None)
            # o mesmo número duas vezes na rua, longe um do outro: ficam os dois, cada um com o seu código postal
            if i is None: l.append((lo, la, cp))
            elif cp and not l[i][2]: l[i] = (l[i][0], l[i][1], cp)
        m = sorted((p[0], p[1]) for p in ps)
        xs = sorted(p[0] for p in ps); ys = sorted(p[1] for p in ps)
        mx, my = xs[len(xs) // 2], ys[len(ys) // 2]
        real = min(ps, key=lambda p: ((p[0] - mx) * 0.76) ** 2 + (p[1] - my) ** 2)  # um ponto da própria rua
        cid = collections.Counter(p[4] for p in ps if p[4] and p[6] == 0) or collections.Counter(p[4] for p in ps if p[4])
        cpc = collections.Counter(p[3] for p in ps if p[3])
        meio.append((real[0], real[1]))
        linhas_r.append([nome, k, c, [x for x, _ in cid.most_common(3)], cpc, portas, alt, len(ps)])
    del ent
    freg = lim.nomes('8', meio)
    dist = lim.nomes('6', meio)
    log('freguesias')

    # Ruas que só o mapa tem: a localidade é a do código postal mais perto (até ~1 km)
    arc = STRtree(points(cen))
    qi, qd = arc.query_nearest(points(meio), return_distance=True, all_matches=False)
    junto_cp = {a: cods[b] for a, b, d_ in zip(qi[0].tolist(), qi[1].tolist(), qd.tolist()) if d_ < 0.01 and conc[cods[b]] == linhas_r[a][2]}
    for i, l in enumerate(linhas_r):
        if not l[3] and i in junto_cp: l[3] = [cidade[cps[junto_cp[i]][3].most_common(1)[0][0]]]

    # Lugar com nome mais perto (aldeia, bairro): distingue ruas iguais na mesma localidade
    lug = []
    for f in linhas(f'{fontes}/lugares.geojsonseq.gz'):
        p = f['properties']
        if p.get('name') and p.get('place') in ('hamlet', 'village', 'town', 'suburb', 'neighbourhood', 'quarter', 'isolated_dwelling', 'locality', 'city'):
            lug.append((centro(f['geometry']), p['name'], p['place']))
    arv = STRtree(points([l[0] for l in lug]))
    perto = arv.nearest(points(meio))
    # Os lugares à volta (até ~2 km, no máximo 6) também servem para procurar: «rua da praia, praia de esmoriz»
    volta = collections.defaultdict(list)
    ii, jj = arv.query(points(meio), predicate='dwithin', distance=0.02)
    for a, b in zip(ii.tolist(), jj.tolist()): volta[a].append((((lug[b][0][0] - meio[a][0]) * 0.76) ** 2 + (lug[b][0][1] - meio[a][1]) ** 2, b))
    log('lugares', len(lug), 'ligações', len(ii)); del ii, jj

    repet = collections.Counter()
    for i, l in enumerate(linhas_r):
        repet[(l[1], l[2], norm(l[3][0] if l[3] else freg[i]))] += 1

    con = sqlite3.connect(destino + '.novo')
    con.executescript('''PRAGMA page_size=4096; PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
      DROP TABLE IF EXISTS ruas; DROP TABLE IF EXISTS ruas_fts; DROP TABLE IF EXISTS cps; DROP TABLE IF EXISTS meta; DROP TABLE IF EXISTS lugares;
      CREATE TABLE ruas (id INTEGER PRIMARY KEY, nome TEXT NOT NULL, zona TEXT NOT NULL, freguesia TEXT NOT NULL, concelho TEXT NOT NULL, lugar TEXT NOT NULL,
        distrito TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, n INTEGER NOT NULL, cp TEXT NOT NULL, alt TEXT NOT NULL, portas BLOB);
      CREATE VIRTUAL TABLE ruas_fts USING fts5(nome, sitio, content='', columnsize=0, detail='column', prefix='1 2 3', tokenize="ascii");
      CREATE TABLE lugares (chave TEXT NOT NULL, nome TEXT NOT NULL, concelho TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, peso INTEGER NOT NULL);
      CREATE TABLE cps (cp TEXT PRIMARY KEY, lat REAL NOT NULL, lon REAL NOT NULL, sitio TEXT NOT NULL, ruas TEXT NOT NULL) WITHOUT ROWID;
      CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT);''')
    ordem = sorted(range(len(linhas_r)), key=lambda i: -linhas_r[i][7])  # rowid = ordem de importância (mais portas primeiro)
    total_portas = 0
    fts, rows, lugar_ine = [], [], {}
    for rid, i in enumerate(ordem, 1):
        nome, k, c, cid, cpc, portas, alt, n = linhas_r[i]
        fr = FREG.sub('', freg[i]); lu = lug[perto[i]]
        cids, cid = cid, cid[0] if cid else ''
        # «Beja (Santiago Maior e São João Baptista)»: no concelho de Beja basta «Beja»
        if norm(fr.split(' (')[0]) == norm(c): fr = c
        zona = cid or fr
        lugar = lu[1] if norm(lu[1]) not in (norm(zona), norm(c)) else (fr if norm(fr) != norm(zona) else '')
        # portas: por ordem, [n uint16][letra 2 bytes][dlat int32 1e-6][dlon int32 1e-6][cp uint32]
        lo0, la0 = meio[i]
        cpm = cpc.most_common(1)[0][0] if cpc else ''
        b = b''.join(struct.pack('<H2siiI', pn, pl.encode()[:2].ljust(2), round((v[1] - la0) * 1e6), round((v[0] - lo0) * 1e6), int((v[2] or cpm or '0').replace('-', '')))
                     for (pn, pl), l in sorted(portas.items()) for v in l)
        total_portas += sum(map(len, portas.values()))
        rows.append((rid, nome, zona, fr, c, lugar if repet[(k, c, norm(cid or freg[i]))] > 1 else '', dist[i], round(la0, 6), round(lo0, 6), n, cpm, alt, b or None))
        fn = fichas(nome)
        tn = ' '.join(dict.fromkeys(fn + k.split() + fichas(alt) + datas(fn)))
        sit = [c, freg[i], dist[i], lu[1]] + cids + [lug[b][1] for _, b in sorted(volta.get(i, ()))[:6]]
        cel = f'zq{math.floor(la0 * 10)}y{math.floor(-lo0 * 10)}'
        ts = ' '.join(dict.fromkeys([x for y in sit for x in fichas(y)] + [cel] + [f'cp{x}' for x in {q[:4] for q in cpc}]))
        fts.append((rid, tn, ts))
        ls = lugar_ine.setdefault((norm(zona), c), [zona, 0.0, 0.0, 0])
        ls[1] += la0 * n; ls[2] += lo0 * n; ls[3] += n
    con.executemany('INSERT INTO ruas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', rows)
    con.executemany('INSERT INTO ruas_fts (rowid, nome, sitio) VALUES (?,?,?)', fts)
    con.execute("INSERT INTO ruas_fts (ruas_fts) VALUES ('optimize')")
    log('base: ruas', len(rows), 'portas', total_portas)

    # Terras com nome (localidades dos CTT, freguesias, lugares do mapa): onde procurar quando a rua não diz o mesmo sítio que a pessoa
    lc = lim.nomes('7', [l[0] for l in lug])
    PESO = {'city': 100000, 'town': 20000, 'village': 3000, 'suburb': 2000, 'quarter': 800, 'neighbourhood': 300, 'hamlet': 200}
    ter = [(' '.join(fichas(v[0])), v[0], c, v[1] / v[3], v[2] / v[3], v[3]) for (_, c), v in lugar_ine.items()]
    ter += [(' '.join(fichas(l[1])), l[1], c, l[0][1], l[0][0], PESO.get(l[2], 50)) for l, c in zip(lug, lc)]
    con.executemany('INSERT INTO lugares VALUES (?,?,?,?,?,?)', sorted(ter, key=lambda t: (t[0], -t[5])))
    con.execute('CREATE INDEX lugares_chave ON lugares (chave)')
    out = {}
    for c_, (lo, la) in zip(cods, cen):
        d = cps[c_]
        ruas_cp = '|'.join(ext[x][0] for x, _ in d[4].most_common(3) if x in ext)
        cid = cidade[d[3].most_common(1)[0][0]]
        out[c_] = (c_, round(la, 6), round(lo, 6), cid + (f', {conc[c_]}' if norm(conc[c_]) != norm(cid) else ''), ruas_cp)
    antes = len(out)
    geo = collections.defaultdict(list)
    with zipfile.ZipFile(f'{fontes}/PT.zip') as zz, zz.open('PT.txt') as f:
        for l in io.TextIOWrapper(f, encoding='utf-8'):
            x = l.rstrip('\n').split('\t')
            if len(x) > 10 and re.match(r'^\d{4}-\d{3}$', x[1]) and x[1] not in out:
                try: geo[x[1]].append((float(x[9]), float(x[10]), x[2].strip(), x[5].strip()))
                except ValueError: pass
    for c_, l in geo.items():
        la, lo = sum(a[0] for a in l) / len(l), sum(a[1] for a in l) / len(l)
        out[c_] = (c_, round(la, 5), round(lo, 5), l[0][2] + (f', {l[0][3]}' if l[0][3] and l[0][3] != l[0][2] else ''), '')
    con.executemany('INSERT INTO cps VALUES (?,?,?,?,?)', out.values())
    log('códigos postais', len(out), 'só do GeoNames', len(out) - antes)
    con.execute('CREATE VIRTUAL TABLE vocab USING fts5vocab(ruas_fts, col)')
    con.execute('CREATE TABLE palavras (p TEXT PRIMARY KEY, n INTEGER) WITHOUT ROWID')
    con.execute("INSERT INTO palavras SELECT term, sum(doc) FROM vocab WHERE length(term) >= 4 AND term NOT GLOB 'zq*' AND term NOT GLOB '*[0-9]*' GROUP BY term")
    con.execute('DROP TABLE vocab')
    con.executemany('INSERT INTO meta VALUES (?,?)', [('criado', time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime())), ('ruas', str(len(rows))), ('portas', str(total_portas)), ('cps', str(len(out)))])
    con.commit(); con.execute('VACUUM'); con.close()
    os.replace(destino + '.novo', destino)
    log('feito', os.path.getsize(destino) // 1000000, 'MB')


if __name__ == '__main__':
    main(*sys.argv[1:3])
