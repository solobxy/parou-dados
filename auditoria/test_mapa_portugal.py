"""O mapa das estradas vem da Geofabrik e, quando ela falha, da última cópia guardada. Corre sem rede (ficheiros locais)."""
import os, pathlib, subprocess, tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def corre(origem, copia):
    d = pathlib.Path(tempfile.mkdtemp())
    amb = {k: v for k, v in os.environ.items() if k != 'GH_TOKEN'}
    script = (RAIZ / 'osrm/mapa_portugal.sh').read_text().replace('--retry 5 --retry-delay 30', '').replace('--retry 3 --retry-delay 10', '')
    (d / 's.sh').write_text(script)
    r = subprocess.run(['bash', str(d / 's.sh'), str(d / 'm.pbf')], capture_output=True, text=True, env={**amb, 'MAPA_ORIGEM': origem, 'MAPA_COPIA': copia, 'MAPA_MINIMO': '40'})
    return r.returncode, (d / 'm.pbf').read_bytes() if (d / 'm.pbf').exists() else b'', r.stdout


d = pathlib.Path(tempfile.mkdtemp())
(d / 'novo').write_bytes(b'\0\0\0\r\n\tOSMHeader' + b'N' * 60)
(d / 'velho').write_bytes(b'\0\0\0\r\n\tOSMHeader' + b'V' * 60)
(d / 'pagina').write_bytes(b'<html>' + b'x' * 90)
u = lambda n: (d / n).as_uri()
c, b, _ = corre(u('novo'), u('velho')); assert c == 0 and b.endswith(b'N'), (c, b)
c, b, o = corre(u('falta'), u('velho')); assert c == 0 and b.endswith(b'V') and 'última cópia' in o, (c, b, o)
c, b, _ = corre(u('pagina'), u('velho')); assert c == 0 and b.endswith(b'V'), (c, b)  # uma página de erro não é um mapa
c, b, _ = corre(u('falta'), u('falta')); assert c == 1
print('ok: mapa da Geofabrik, cópia quando ela falha, e erro só sem as duas')
