# Normal maps para as texturas do mapa a partir da luminância (altura = brilho; juntas e frestas ficam fundas).
# python3 tools/tex_normals.py paving cobble ...  -> game/assets/tex/<nome>_n.png (espaço da textura: R = +u, G = +v)
import sys, os
import numpy as np
from PIL import Image, ImageFilter
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "tex")
for n in sys.argv[1:]:
    im = Image.open(os.path.join(d, n + ".jpg")).convert("L").filter(ImageFilter.GaussianBlur(1.0))
    h = np.asarray(im).astype(np.float32) / 255.0
    # gradiente com contorno contínuo (a textura repete-se)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    k = 6.0
    nx, ny, nz = -gx * k, -gy * k, np.ones_like(h)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    out = np.stack([nx / l, ny / l, nz / l], 2) * 0.5 + 0.5
    Image.fromarray((out * 255).astype(np.uint8)).save(os.path.join(d, n + "_n.png"), optimize=True)
    print(n, "ok")
