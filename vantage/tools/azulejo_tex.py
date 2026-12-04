# Texturas da skin «Azulejo» (desenho original, feito por código): azulejo de padrão pintado à mão em azul-cobalto
# sobre vidrado branco, craquelê do vidrado, cacos para o efeito de abate e o anel de azulejos no chão.
# Uso: python3 -I tools/azulejo_tex.py  (escreve em game/assets/skins e game/assets/fx)
import os, numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
SK = os.path.join(HERE, '../game/assets/skins'); FX = os.path.join(HERE, '../game/assets/fx')
rng = np.random.default_rng(1754)
N = 512

def pnoise(n, scale, seed):
    """ruído periódico (FFT): repete-se sem costura nas bordas"""
    r = np.random.default_rng(seed)
    f = np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n)[None, :] ** 2
    amp = np.exp(-f * (n / scale) ** 2 * 6.0); amp[0, 0] = 0
    z = np.real(np.fft.ifft2(np.fft.fft2(r.standard_normal((n, n))) * amp))
    return z / (np.abs(z).max() + 1e-9)

# coordenadas do azulejo em [-1, 1], com um pequeno tremido de pincel (periódico, para não haver costura)
y, x = np.mgrid[0:N, 0:N] / (N - 1) * 2 - 1
wx, wy = pnoise(N, 10, 1) * 0.012, pnoise(N, 10, 2) * 0.012
X, Y = x + wx, y + wy
R = np.hypot(X, Y); A = np.arctan2(Y, X)

def ring(r, r0, w): return np.clip(1 - np.abs(r - r0) / w, 0, 1) ** 0.6
def disk(r, r0, soft=0.012): return np.clip((r0 - r) / soft + 0.5, 0, 1)
def petal(X, Y, ang, d0, d1, wid):
    """pétala (fuso) ao longo do ângulo ang, de d0 a d1, largura máxima wid"""
    c, s = np.cos(ang), np.sin(ang)
    u = X * c + Y * s; v = -X * s + Y * c
    t = (u - d0) / (d1 - d0)
    half = wid * np.sin(np.clip(t, 0, 1) * np.pi) ** 0.8
    inside = (t > 0) & (t < 1)
    dist = np.where(inside, np.abs(v) - half, 1.0)
    return dist   # <0 dentro

fill = np.zeros((N, N)); stroke = np.zeros((N, N)); dark = np.zeros((N, N))
def add_shape(dist, sw=0.02, wash=0.72):
    global fill, stroke
    fill = np.maximum(fill, np.clip(-dist / 0.01 + 0.5, 0, 1) * wash)
    stroke = np.maximum(stroke, np.clip(1 - np.abs(dist) / sw, 0, 1) ** 0.7)

# --- centro: rosa de 8 pétalas, miolo escuro com ponto branco, anel e contas
for k in range(8):
    a = k * np.pi / 4
    add_shape(petal(X, Y, a, 0.1, 0.56, 0.15))
    add_shape(petal(X, Y, a + np.pi / 8, 0.12, 0.38, 0.07), wash=0.85)
dark = np.maximum(dark, disk(R, 0.12))
dark = np.maximum(dark, ring(R, 0.64, 0.022))
for k in range(16):
    a = k * np.pi / 8 + np.pi / 16
    dark = np.maximum(dark, disk(np.hypot(X - 0.71 * np.cos(a), Y - 0.71 * np.sin(a)), 0.022))
# --- diagonais: folhas que ligam ao canto
for k in range(4):
    a = np.pi / 4 + k * np.pi / 2
    add_shape(petal(X, Y, a, 0.68, 1.08, 0.085))
    add_shape(petal(X, Y, a + 0.32, 0.74, 0.98, 0.04), sw=0.01, wash=0.8)
    add_shape(petal(X, Y, a - 0.32, 0.74, 0.98, 0.04), sw=0.01, wash=0.8)
# --- cantos: quartos de roseta (com o vizinho formam uma roseta inteira) e meios-círculos a meio das arestas
for cx in (-1, 1):
    for cy in (-1, 1):
        rc = np.hypot(X - cx, Y - cy)
        dark = np.maximum(dark, ring(rc, 0.3, 0.024))
        fill = np.maximum(fill, disk(rc, 0.3) * 0.5)
        dark = np.maximum(dark, disk(rc, 0.13))
for (mx, my) in ((0, -1), (0, 1), (-1, 0), (1, 0)):
    rm = np.hypot(X - mx, Y - my)
    dark = np.maximum(dark, ring(rm, 0.2, 0.022))
    add_shape(rm - 0.12, wash=0.7)
    for s in (-1, 1):   # duas gavinhas a sair do meio-círculo para dentro
        a = np.arctan2(-my, -mx) + s * 0.55
        add_shape(petal(X - mx, Y - my, a, 0.2, 0.42, 0.05), sw=0.01, wash=0.65)

# --- pintura: densidade do pigmento varia (pincelada), o traço escuro e a aguada clara; ligeira difusão no vidrado
dens = 0.85 + 0.15 * pnoise(N, 24, 3)
paint = np.clip(np.maximum(np.maximum(stroke, dark), fill) , 0, 1)
paint = ndimage.gaussian_filter(paint, 0.8, mode='wrap')
strong = ndimage.gaussian_filter(np.maximum(stroke, dark), 0.7, mode='wrap')
glaze = np.array([0.955, 0.948, 0.925])
cob_d = np.array([0.055, 0.12, 0.42]); cob_m = np.array([0.13, 0.27, 0.66]); cob_w = np.array([0.42, 0.55, 0.85])
base = glaze[None, None, :] * (1 - 0.025 * (pnoise(N, 40, 4) * 0.5 + 0.5))[..., None]
spk = (rng.random((N, N)) > 0.9985).astype(float); spk = ndimage.gaussian_filter(spk, 0.6) * 4
base = base - spk[..., None] * 0.15
washc = cob_w * (1 - fill[..., None]) + cob_m * fill[..., None]
col = base * (1 - fill[..., None] * dens[..., None]) + washc * fill[..., None] * dens[..., None]
col = col * (1 - strong[..., None] * dens[..., None]) + cob_d * strong[..., None] * dens[..., None]
img = np.dstack([np.clip(col, 0, 1), np.clip(paint * dens, 0, 1)])
Image.fromarray((img * 255).astype(np.uint8), 'RGBA').save(os.path.join(SK, 'azulejo.png'))

# --- craquelê do vidrado: rede de fissuras (Voronoi no toro) com fissuras finas secundárias
def cracks(n, cells, seed, width):
    r = np.random.default_rng(seed)
    md = n / np.sqrt(cells) * 0.55; pts = []
    while len(pts) < cells:   # sementes afastadas (no toro): sem células finíssimas nem manchas
        p = r.random(2) * n
        if all(np.hypot(*((np.abs(p - q) + n / 2) % n - n / 2)) > md for q in pts): pts.append(p)
    pts = np.array(pts)
    P = np.concatenate([pts + [dx * n, dy * n] for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    yy, xx = np.mgrid[0:n, 0:n]
    q = np.stack([xx.ravel(), yy.ravel()], 1).astype(float)
    from scipy.spatial import cKDTree
    d, _ = cKDTree(P).query(q, k=2)
    e = (d[:, 1] - d[:, 0]).reshape(n, n)
    return np.clip(1 - e / width, 0, 1)
cw = pnoise(N, 16, 5) * 6
c1 = cracks(N, 60, 6, 2.2); c2 = cracks(N, 220, 7, 1.3) * 0.55
cr = np.maximum(c1, c2)
cr = ndimage.map_coordinates(cr, [np.mgrid[0:N, 0:N][0] + cw, np.mgrid[0:N, 0:N][1] - cw], order=1, mode='wrap')
Image.fromarray(((1 - cr * 0.85) * 255).astype(np.uint8), 'L').save(os.path.join(SK, 'crackle.png'))

# --- cacos (atlas 2x2): quatro silhuetas irregulares com um pedaço do azulejo, bordas com espessura clara
tile = np.asarray(Image.open(os.path.join(SK, 'azulejo.png')).convert('RGB')).astype(float) / 255
S = 128; atlas = np.zeros((S * 2, S * 2, 4))
for i in range(4):
    r = np.random.default_rng(40 + i)
    k = r.integers(5, 8); ang = np.sort(r.random(k) * 2 * np.pi); rad = 0.55 + r.random(k) * 0.4
    yy, xx = np.mgrid[0:S, 0:S] / (S - 1) * 2 - 1
    from matplotlib.path import Path
    poly = Path(np.stack([np.cos(ang) * rad, np.sin(ang) * rad], 1) * 0.92)
    inside = poly.contains_points(np.stack([xx.ravel(), yy.ravel()], 1)).reshape(S, S).astype(float)
    inside = ndimage.gaussian_filter(inside, 0.7)
    ox, oy = r.integers(0, N - S * 2, 2)
    piece = tile[oy:oy + S * 2:2, ox:ox + S * 2:2]
    edge = np.clip(inside * (1 - ndimage.binary_erosion(inside > 0.5, iterations=4)), 0, 1)
    rgb = piece * (1 - edge[..., None] * 0.6) + np.array([0.98, 0.97, 0.94]) * edge[..., None] * 0.6
    atlas[(i // 2) * S:(i // 2 + 1) * S, (i % 2) * S:(i % 2 + 1) * S] = np.dstack([rgb, inside])
Image.fromarray((np.clip(atlas, 0, 1) * 255).astype(np.uint8), 'RGBA').save(os.path.join(FX, 'shards_azulejo.png'))

# --- anel de azulejos para o chão: grelha de azulejos num disco com borda irregular a desfazer-se
G = 512; t4 = np.asarray(Image.open(os.path.join(SK, 'azulejo.png')).convert('RGB').resize((G // 4, G // 4), Image.LANCZOS)).astype(float) / 255
grid = np.tile(t4, (4, 4, 1))
yy, xx = np.mgrid[0:G, 0:G] / (G - 1) * 2 - 1
rr = np.hypot(xx, yy)
cell = (np.floor((xx + 1) * 2).clip(0, 3) * 4 + np.floor((yy + 1) * 2).clip(0, 3)).astype(int)
jit = np.random.default_rng(9).random(16)[cell] * 0.12
grout = (np.minimum(np.abs(((xx + 1) * 2) % 1 - 0.5), np.abs(((yy + 1) * 2) % 1 - 0.5)) > 0.47).astype(float)
alpha = np.clip((0.95 - jit - rr) / 0.05, 0, 1) * (1 - grout * 0.7)
rgb = grid * (1 - grout[..., None] * 0.5)
Image.fromarray((np.dstack([rgb, alpha]) * 255).clip(0, 255).astype(np.uint8), 'RGBA').save(os.path.join(FX, 'azulejo_ring.png'))
print('ok', paint.mean().round(3), cr.mean().round(3))
