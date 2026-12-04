#!/usr/bin/env python3
"""Texturas de ruído dos efeitos (sem licença de terceiros: geradas aqui).

assets/fx/vfx_noise.png, 256x256, repete sem costura em todas as direções (tudo é periódico):
  R = ruído suave (nuvens, fumo, fogo)
  G = ruído fino (detalhe, faíscas)
  B = células (Worley F2-F1: 0 nas arestas, 1 no meio; cristal, escudos)
  A = linhas (ruído em crista: fissuras, eletricidade)
Uso: python3 -I tools/vfx_noise.py game/assets/fx/vfx_noise.png
"""
import sys
import numpy as np
from PIL import Image

N = 256
rng = np.random.default_rng(20261204)


def fbm(slope, lo, hi):
    """Ruído periódico: ruído branco filtrado no domínio da frequência (1/f^slope entre lo e hi)."""
    w = rng.standard_normal((N, N))
    f = np.fft.fft2(w)
    fx = np.fft.fftfreq(N)[:, None] * N
    fy = np.fft.fftfreq(N)[None, :] * N
    r = np.sqrt(fx * fx + fy * fy)
    r[0, 0] = 1.0
    amp = 1.0 / r ** slope
    amp[(r < lo) | (r > hi)] = 0.0
    out = np.real(np.fft.ifft2(f * amp))
    out -= out.min()
    out /= out.max()
    return out


def contrast(x, k):
    x = (x - x.mean()) * k + 0.5
    return np.clip(x, 0.0, 1.0)


def worley(cells):
    """Células periódicas: distância às 2 sementes mais próximas, com a grelha a dar a volta."""
    step = N / cells
    pts = (np.stack(np.meshgrid(np.arange(cells), np.arange(cells), indexing="ij"), -1) + rng.random((cells, cells, 2))) * step
    pts = pts.reshape(-1, 2)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float64)
    d1 = np.full((N, N), 1e9)
    d2 = np.full((N, N), 1e9)
    for p in pts:
        dx = np.abs(xx - p[1]); dx = np.minimum(dx, N - dx)
        dy = np.abs(yy - p[0]); dy = np.minimum(dy, N - dy)
        d = np.sqrt(dx * dx + dy * dy)
        nd1 = np.minimum(d1, d)
        d2 = np.where(d < d1, d1, np.minimum(d2, d))
        d1 = nd1
    e = d2 - d1
    e /= np.percentile(e, 99)
    return np.clip(e, 0.0, 1.0)


def main():
    out = sys.argv[1]
    r = contrast(fbm(1.6, 1, 24), 1.25)
    g = contrast(fbm(1.0, 6, 90), 1.3)
    b = worley(10)
    ridge = 1.0 - np.abs(fbm(1.9, 2, 22) * 2.0 - 1.0)
    a = np.clip((ridge - 0.62) / 0.38, 0.0, 1.0) ** 1.6
    img = np.stack([r, g, b, a], -1)
    Image.fromarray((img * 255.0 + 0.5).astype(np.uint8), "RGBA").save(out)
    print("ok", out, [round(float(c.mean()), 3) for c in (r, g, b, a)])


if __name__ == "__main__":
    main()
