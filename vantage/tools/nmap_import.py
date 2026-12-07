# Importação das texturas das armas (game/assets/weapons/*_n.png, *_a.png, *_orm.png): comprimidas para a GPU, com mipmaps
# (o mapa de normais como mapa de normais). Correr depois do 1.º `godot --import` que cria os .import, e importar de novo.
import glob, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(HERE, '..', 'game', 'assets', 'weapons')
def patch(p, normal):
    s = open(p).read()
    for k, v in (('compress/mode', '2'), ('compress/normal_map', '1' if normal else '0'), ('mipmaps/generate', 'true'), ('detect_3d/compress_to', '0')):
        s = re.sub(r'^%s=.*$' % re.escape(k), '%s=%s' % (k, v), s, flags=re.M)
    open(p, 'w').write(s)
    print(os.path.basename(p))
for p in glob.glob(os.path.join(W, '*_n.png.import')): patch(p, True)
for p in glob.glob(os.path.join(W, '*_a.png.import')) + glob.glob(os.path.join(W, '*_orm.png.import')): patch(p, False)

# personagens com texturas próprias (agentes do Meshy: nyx, kovac, ...)
C = os.path.join(HERE, '..', 'game', 'assets', 'chars')
for p in glob.glob(os.path.join(C, '*_n.png.import')): patch(p, True)
for p in glob.glob(os.path.join(C, '*_a.png.import')) + glob.glob(os.path.join(C, '*_orm.png.import')): patch(p, False)
