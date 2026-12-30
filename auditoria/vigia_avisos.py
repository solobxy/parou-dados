#!/usr/bin/env python3
"""Avisos dos operadores que a PAROU mostra fora do prazo escrito no próprio aviso. Lê o texto com regras suas (não usa código da app):
se o leitor de datas da app falhar, isto apanha-o.

30/12/2026: cortes da Carris de um só dia (2, 5, 9 e 12 de dezembro) apareciam ativos até março, por causa de «a partir da R. Belém» no percurso.

Uso: vigia_avisos.py [site]"""
import datetime, json, re, sys, time, unicodedata, urllib.request

MESES = ['janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
M = '|'.join(MESES)


def norm(s):
    s = unicodedata.normalize('NFD', str(s or ''))
    return re.sub(r'\s+', ' ', ''.join(c for c in s if unicodedata.category(c) != 'Mn')).lower().strip()


def data(dia, mes, ano, ref):
    """A data escrita, no ano mais perto da publicação"""
    m = MESES.index(mes) + 1
    if ano:
        return datetime.date(int(ano), m, int(dia))
    cand = []
    for a in (ref.year - 1, ref.year, ref.year + 1):
        try:
            cand.append(datetime.date(a, m, int(dia)))
        except ValueError:
            pass
    return min(cand, key=lambda d: abs((d - ref).days)) if cand else None


def ultimo_dia(titulo, texto, ref):
    """O último dia em que o aviso pode valer, quando o texto o diz sem dúvidas; None quando não diz"""
    t = norm(texto)[:700]
    if re.search(r'a partir d(?:e|o|a|os|as|est[ae])?\s+(?:de\s+)?(?:(?:manha|noite|tarde|inicio)\s+d[eoa]\s+)?(?:dia|proxim|segunda|terca|quarta|quinta|sexta|sabado|domingo|\d{1,2} de|\d.? ?feira|' + M + ')', t):
        m = re.search(r'\bate (?:ao? )?(?:(inicio|meados|final|fim) d[eo] )?(' + M + r')\b(?: de (20\d\d))?', t)
        if m:
            d = data(1, m[2], m[3], ref)
            if d and d < ref.replace(day=1):
                d = d.replace(year=d.year + 1)
            return (d.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1) if d else None
        return None
    # «No dia 12 de dezembro, entre as 8h e as 20h, …»: um só dia, na primeira frase
    m = re.match(r'(?:[^.|]{0,60}[|.]\s*){0,3}no dia (\d{1,2}) de (' + M + r')(?: de (20\d\d))?', t)
    if not m or re.search(r'\bate\b.{0,25}\b\d{1,2} de (?:' + M + ')', t[:400]):
        return None
    dias = [data(x[0], x[1], x[2], ref) for x in re.findall(r'\b(\d{1,2}) de (' + M + r')(?: de (20\d\d))?', t)]
    dias = [d for d in dias if d and abs((d - ref).days) < 60]
    return max(dias) if dias else None


def fora_do_prazo(alertas, agora):
    maus = []
    for a in alertas:
        if a.get('tipo') == 'greve' or a.get('status') not in ('Ativo', 'Futuro') or 'oficiais' not in norm(a.get('source')):
            continue
        try:
            ref = datetime.date.fromisoformat(str(a.get('published_datetime') or a['start_datetime'])[:10])
        except ValueError:
            continue
        fim = ultimo_dia(a.get('título'), a.get('descrição'), ref)
        if fim and (agora.date() - fim).days > 2:
            maus.append(f"{a.get('operador')} · {a.get('título')} ({', '.join((a.get('linhas') or [])[:6])}): o aviso acabou a {fim:%d/%m} e a app mostra-o até {str(a.get('end_datetime'))[:10]}")
    return maus


def main(site):
    ultimo = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(f'{site}/api/central-alerts', timeout=60) as r:
                d = json.load(r)
            break
        except Exception as e:  # noqa: BLE001 — servidor a reiniciar
            ultimo = e
            time.sleep(30)
    else:
        sys.exit(f'O servidor não respondeu: {ultimo}')
    alertas = d['alerts']
    if len(alertas) < 20:
        sys.exit(f'Só {len(alertas)} avisos: a leitura das fontes falhou')
    maus = fora_do_prazo(alertas, datetime.datetime.now())
    for m in maus:
        print('FORA DO PRAZO', m)
    print(f'{len(alertas)} avisos, {len(maus)} fora do prazo')
    if maus:
        sys.exit('A PAROU mostra avisos que já acabaram: ' + '; '.join(maus)[:900])


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'https://parou.pt')
