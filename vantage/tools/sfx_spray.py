#!/usr/bin/env python3
"""Som do spray (sintetizado no código, sem gravações): duas sacudidelas da lata (a bola de metal a bater lá dentro)
e o «psssht» da tinta a sair (ruído filtrado com ataque rápido, a pressão a cair no fim).
Uso: python3 tools/sfx_spray.py  ->  game/assets/sfx/spray.ogg
"""
import os, subprocess
import numpy as np
from scipy.signal import butter, sosfilt

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'game', 'assets', 'sfx')
rng = np.random.default_rng(7)


def bp(x, lo, hi, order=4):
    return sosfilt(butter(order, [lo, hi], 'bandpass', fs=SR, output='sos'), x)


def clack(t0, n, amp):
    """bola de aço a bater na lata: estalido curto metálico (parciais inarmónicas a cair depressa)"""
    L = int(0.07 * SR)
    t = np.arange(L) / SR
    y = np.zeros(L)
    for f, a, d in [(2650, 1.0, 55), (3910, 0.6, 70), (5480, 0.35, 90), (1730, 0.4, 45)]:
        f *= 1 + rng.uniform(-0.03, 0.03)
        y += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-d * t)
    y += bp(rng.standard_normal(L), 1500, 7000) * np.exp(-140 * t) * 0.8
    out = np.zeros(n)
    i = int(t0 * SR)
    out[i:i + L] += y[: max(0, min(L, n - i))] * amp
    return out


def main():
    dur = 1.05
    n = int(dur * SR)
    x = np.zeros(n)
    # duas sacudidelas (cada uma com o eco da bola a ressaltar)
    for t0, a in [(0.0, 0.8), (0.028, 0.35), (0.13, 0.95), (0.155, 0.4)]:
        x += clack(t0, n, a)
    # psssht: ruído rosa-ish filtrado (2–9 kHz) com corpo grave leve, envelope com ataque de 25 ms e cauda
    hs0 = 0.24
    t = np.arange(n) / SR
    env = np.clip((t - hs0) / 0.025, 0, 1) * np.exp(-np.clip(t - hs0 - 0.45, 0, None) * 9.0)
    env *= (t >= hs0)
    noise = rng.standard_normal(n)
    hiss = bp(noise, 2200, 9500) * 0.9 + bp(noise, 600, 2200) * 0.25
    # a pressão oscila um pouco (o dedo no botão) e cai no fim
    wob = 1 + 0.08 * np.sin(2 * np.pi * 7.5 * t) + 0.05 * rng.standard_normal(n).cumsum() / np.sqrt(np.arange(1, n + 1))
    x += hiss * env * wob * 0.55
    # cuspidela final (a válvula a fechar)
    x += clack(hs0 + 0.62, n, 0.18)
    fo = int(0.06 * SR)
    x[-fo:] *= np.linspace(1, 0, fo)
    x = x / (np.abs(x).max() + 1e-9) * 0.85
    tmp = '/tmp/_spray.raw'
    x.astype(np.float32).tofile(tmp)
    dst = os.path.join(OUT, 'spray.ogg')
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp,
                    '-af', 'loudnorm=I=-18:TP=-2', '-ar', str(SR), '-c:a', 'libvorbis', '-q:a', '5', dst], check=True)
    print('ok spray.ogg %.2fs' % dur)


if __name__ == '__main__':
    main()
