#!/usr/bin/env python3
"""PAROU - páginas de paragens que vão para o Google: pede ao painel privado de estatísticas as paragens com
visitas reais nos últimos 30 dias (ficar 1 s ou mais, tocar em algo, ou chegar de outro site) e grava-as em
/var/lib/parou/paragens-visitadas.json. A app (src/server/seo/paragensVisitadas.ts) dá noindex às outras e
tira-as do sitemap. Se isto falhar, o ficheiro antigo fica; ao fim de 4 dias a app volta a indexar tudo.
Uso: paragens_visitadas.py   (precisa de ESTAT_CHAVE no ambiente, vinda de /etc/estatisticas.env)"""
import json, os, re, sys, tempfile, time, urllib.request

URL = 'https://hvvvswhwcpavucwrvlsf.supabase.co/rest/v1/rpc/parou_paragens_visitadas'
APIKEY = 'sb_publishable_aGAxV-VSm1YIjgd-sXWDgQ_dJkhYFpa'
CHAVE = os.environ.get('ESTAT_CHAVE', '')
DESTINO = os.path.join(os.environ.get('PAROU_DATA_DIR', '/var/lib/parou'), 'paragens-visitadas.json')
MIN = 200  # menos do que isto = a recolha falhou; não se escreve nada


def pedir():
    req = urllib.request.Request(URL, data=json.dumps({'dias': 30}).encode(), method='POST', headers={
        'apikey': APIKEY, 'Content-Type': 'application/json', 'X-Estat-Chave': CHAVE, 'User-Agent': 'PAROU-servidor'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def main():
    if not CHAVE:
        print('sem ESTAT_CHAVE'); return 1
    for tentativa in range(3):
        try:
            lista = pedir(); break
        except Exception as e:  # noqa: BLE001
            print(f'tentativa {tentativa + 1}: {e}'); time.sleep(30 * (tentativa + 1))
    else:
        return 1
    boas = sorted({p for p in lista if isinstance(p, str) and re.fullmatch(r'[a-z0-9-]+/[a-z0-9-]+', p)})
    if len(boas) < MIN:
        print(f'só {len(boas)} paragens: não se mexe no ficheiro'); return 1
    corpo = json.dumps({'gerado': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'dias': 30, 'paragens': boas})
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(DESTINO), prefix='.paragens-visitadas-')
    with os.fdopen(fd, 'w') as f:
        f.write(corpo)
    os.chmod(tmp, 0o640)
    os.replace(tmp, DESTINO)
    print(f'{len(boas)} paragens com visitas -> {DESTINO}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
