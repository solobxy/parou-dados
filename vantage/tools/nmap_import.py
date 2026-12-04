# Importação dos mapas de normais das armas (game/assets/weapons/*_n.png): comprimidos para a GPU como mapa de
# normais, com mipmaps. Correr depois do 1.º `godot --import` que cria os .import, e importar de novo.
import glob, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
for p in glob.glob(os.path.join(HERE, '..', 'game', 'assets', 'weapons', '*_n.png.import')):
    s = open(p).read()
    for k, v in (('compress/mode', '2'), ('compress/normal_map', '1'), ('mipmaps/generate', 'true'), ('detect_3d/compress_to', '0')):
        s = re.sub(r'^%s=.*$' % re.escape(k), '%s=%s' % (k, v), s, flags=re.M)
    open(p, 'w').write(s)
    print(os.path.basename(p))
