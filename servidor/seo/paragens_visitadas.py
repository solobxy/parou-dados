#!/usr/bin/env python3
"""PAROU - páginas de paragens que vão para o Google: pede ao painel privado de estatísticas as paragens com
visitas reais nos últimos 30 dias (ficar 1 s ou mais, tocar em algo, ou chegar de outro site) e grava-as em
/var/lib/parou/paragens-visitadas.json. A app (src/server/seo/paragensVisitadas.ts) dá noindex às outras e
tira-as do sitemap. Se isto falhar, o ficheiro antigo fica; ao fim de 4 dias a app volta a indexar tudo.
Uso: paragens_visitadas.py   (precisa de ESTAT_CHAVE no ambiente, vinda de /etc/estatisticas.env)"""
import datetime, json, os, re, sys, tempfile, time, urllib.request

URL = 'https://hvvvswhwcpavucwrvlsf.supabase.co/rest/v1/rpc/parou_paragens_visitadas'
APIKEY = 'sb_publishable_aGAxV-VSm1YIjgd-sXWDgQ_dJkhYFpa'
CHAVE = os.environ.get('ESTAT_CHAVE', '')
DESTINO = os.path.join(os.environ.get('PAROU_DATA_DIR', '/var/lib/parou'), 'paragens-visitadas.json')
DIAS = 30
MIN = 200  # menos do que isto = a recolha falhou; não se escreve nada


def pedir(dia):
    """Um dia de cada vez: o pedido aos 30 dias de uma só vez passava o limite de 3 s do painel."""
    req = urllib.request.Request(URL, data=json.dumps({'dia': dia}).encode(), method='POST', headers={
        'apikey': APIKEY, 'Content-Type': 'application/json', 'X-Estat-Chave': CHAVE, 'User-Agent': 'PAROU-servidor'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def dia_com_tentativas(dia):
    for tentativa in range(3):
        try:
            return pedir(dia)
        except Exception as e:  # noqa: BLE001
            print(f'{dia} tentativa {tentativa + 1}: {e}')
            time.sleep(5 * (tentativa + 1))
    return None


def main():
    if not CHAVE:
        print('sem ESTAT_CHAVE'); return 1
    hoje = datetime.date.today()
    lista, falhados = [], 0
    for i in range(DIAS + 1):  # hoje (até agora) e os 30 dias antes
        r = dia_com_tentativas((hoje - datetime.timedelta(days=i)).isoformat())
        if r is None:
            falhados += 1
        else:
            lista.extend(r)
    if falhados > 3:
        print(f'{falhados} dias falharam: não se mexe no ficheiro'); return 1
    boas = sorted({p for p in lista if isinstance(p, str) and re.fullmatch(r'[a-z0-9-]+/[a-z0-9-]+', p)})
    if len(boas) < MIN:
        print(f'só {len(boas)} paragens: não se mexe no ficheiro'); return 1
    corpo = json.dumps({'gerado': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'dias': DIAS, 'paragens': boas})
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(DESTINO), prefix='.paragens-visitadas-')
    with os.fdopen(fd, 'w') as f:
        f.write(corpo)
    os.chmod(tmp, 0o640)
    os.replace(tmp, DESTINO)
    print(f'{len(boas)} paragens com visitas -> {DESTINO}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
