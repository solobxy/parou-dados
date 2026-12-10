# Sons de acerto feitos aqui (síntese própria, sem gravações): o «tique» seco quando acertamos num corpo ou numa
# habilidade que se parte, o «tim» metálico do tiro na cabeça e o impacto surdo de levar uma bala (sem voz).
# Uso: python3 -I tools/sfx_hits.py game/assets/sfx
import sys, os, subprocess, numpy as np
OUT = sys.argv[1]
SR = 44100
rng = np.random.default_rng(11)

def t(d): return np.arange(int(d * SR)) / SR
def env(d, k): return np.exp(-t(d) * k)
def bp(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, len(x))
def fade(y, fi=0.0015, fo=0.012):
    a = int(fi * SR); b = int(fo * SR)
    y[:a] *= np.linspace(0, 1, a); y[-b:] *= np.linspace(1, 0, b)
    return y
def enc(y, name, peak=0.9):
    y = y / (np.abs(y).max() + 1e-9) * peak
    tmp = '/tmp/_hit.raw'; y.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp,
                    '-c:a', 'libvorbis', '-q:a', '6', os.path.join(OUT, name + '.ogg')], check=True)
    print('ok', name, '%.3fs' % (len(y) / SR))

# 1) acerto no corpo: estalo curto e seco (clique filtrado + tom curto que desce), ~70 ms; 4 variações ligeiras
for i in range(4):
    d = 0.075
    f0 = 1550 * (1 + 0.04 * (i - 1.5))
    ph = 2 * np.pi * np.cumsum(f0 * (1 - 0.35 * t(d) / d)) / SR
    tone = np.sin(ph) * env(d, 70)
    click = bp(rng.standard_normal(len(t(d))), 2500, 9000) * env(d, 420) * 0.9
    thump = np.sin(2 * np.pi * 190 * t(d)) * env(d, 55) * 0.35
    enc(fade(tone * 0.8 + click + thump), 'hitmark_body%d' % i, 0.8)

# 2) tiro na cabeça: «tim» metálico, brilhante e curto (parciais inarmónicos com decaimento rápido), ~0,22 s
for i in range(2):
    d = 0.24
    base = 2350 * (1 + 0.025 * i)
    parts = [(1.0, 1.0, 22), (2.76, 0.55, 30), (4.07, 0.35, 38), (5.93, 0.18, 48)]
    y = sum(a * np.sin(2 * np.pi * base * r * t(d) + rng.uniform(0, 6)) * env(d, k) for r, a, k in parts)
    y += bp(rng.standard_normal(len(t(d))), 3000, 12000) * env(d, 300) * 0.8
    enc(fade(y, fo=0.03), 'hitmark_head%d' % i, 0.85)

# 3) acerto numa habilidade (barreira, farol, etc.): tique mais oco e plástico, ~60 ms
d = 0.06
y = np.sin(2 * np.pi * 980 * t(d)) * env(d, 80) + np.sin(2 * np.pi * 1960 * t(d)) * env(d, 140) * 0.4
y += bp(rng.standard_normal(len(t(d))), 1500, 6000) * env(d, 350) * 0.6
enc(fade(y), 'hitmark_abil', 0.75)

# 4) levar uma bala (eu): impacto surdo no corpo — golpe grave que desce de tom + estalo abafado, ~0,16 s
for i in range(3):
    d = 0.17
    f = 115 * (1 + 0.06 * (i - 1))
    ph = 2 * np.pi * np.cumsum(f * (1 - 0.45 * t(d) / d)) / SR
    low = np.sin(ph) * env(d, 26)
    slap = bp(rng.standard_normal(len(t(d))), 350, 2200) * env(d, 95) * 0.9
    crack = bp(rng.standard_normal(len(t(d))), 2500, 7000) * env(d, 500) * 0.35
    y = np.tanh((low * 1.2 + slap + crack) * 1.6)
    enc(fade(y, fo=0.04), 'hurt_hit%d' % i, 0.9)
