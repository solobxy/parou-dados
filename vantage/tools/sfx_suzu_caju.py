# Sons da Suzu e do Caju, sintetizados (sem gravações nem serviços externos): sinos de bronze, badalada grande de
# templo, cascalho pisado, amuleto, pontapé em meia-lua, rasteira, areia atirada e a roda (pandeiro e berimbau).
# Uso: python3 -I tools/sfx_suzu_caju.py game/assets/sfx
#   abil_suzu_bell    sino pequeno de bronze a tocar (parciais inarmónicos, cauda de 1,8 s)
#   abil_suzu_toll    ultimate: badalada grande e grave de templo (pancada de tronco + sino com batimentos, 5 s)
#   abil_suzu_gravel  cascalho pisado a correr (grãos de ruído curtos)
#   abil_suzu_charm   amuleto pendurado: dois guizos pequenos e roçar de pano
#   abil_caju_kick    meia-lua: assobio do golpe a rodar + pancada surda
#   abil_caju_hit     rasteira a apanhar alguém: pancada no corpo + queda
#   abil_caju_slide   rasteira: deslizar no chão (raspar)
#   abil_caju_sand    areia atirada: chiado de grãos a espalhar
#   abil_caju_roda    ultimate: pandeiro em ritmo de roda e uma nota de berimbau
import os, subprocess, sys
import numpy as np

OUT = sys.argv[1]
SR = 44100
rng = np.random.default_rng(23)

def t_(d): return np.arange(int(d * SR)) / SR

def lowpass(x, fc):
    a = np.exp(-2 * np.pi * np.asarray(fc) / SR) * np.ones(len(x))
    y = np.zeros_like(x); s = 0.0
    for i in range(len(x)): s = a[i] * s + (1 - a[i]) * x[i]; y[i] = s
    return y

def highpass(x, fc): return x - lowpass(x, fc)

def bandnoise(d, f0, f1):
    n = rng.standard_normal(int(d * SR))
    return highpass(lowpass(n, f1), f0)

def rms_db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)

def norm_peak(x, p=0.89): return x / (np.abs(x).max() + 1e-9) * p

def place(y, x, at):
    i = int(at * SR); n = min(len(x), len(y) - i)
    if n > 0: y[i:i + n] += x[:n]
    return y

def enc(y, name, q=5):
    tmp = '/tmp/_sfx_sc.raw'; y.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp,
                    '-c:a', 'libvorbis', '-q:a', str(q), os.path.join(OUT, name + '.ogg')], check=True)
    print('ok', name, '%.2fs' % (len(y) / SR), 'pico %.2f' % np.abs(y).max(), 'rms %.1f dB' % rms_db(y))

def bell(d, f, parts, seed=0):
    """sino: parciais inarmónicos [(razão, amplitude, decaimento s)], cada um em dois tons muito perto (batimento)"""
    r = np.random.default_rng(seed)
    t = t_(d); y = np.zeros_like(t)
    for ratio, amp, dec in parts:
        fr = f * ratio; beat = r.uniform(0.4, 2.2)
        y += amp * np.exp(-t / dec) * (np.sin(2 * np.pi * fr * t + r.uniform(0, 6)) + 0.6 * np.sin(2 * np.pi * (fr + beat) * t + r.uniform(0, 6)))
    return y

# ---- sino pequeno (tom de 1150 Hz): pancada metálica curta + parciais
d = 1.8; t = t_(d)
b = bell(d, 1150, [(1.0, 1.0, 0.9), (2.32, 0.55, 0.45), (3.9, 0.35, 0.25), (5.25, 0.2, 0.15), (6.8, 0.12, 0.09), (0.5, 0.25, 1.2)], seed=1)
strike = bandnoise(0.02, 2500, 9000) * np.exp(-t_(0.02) * 200)
b = place(b * np.minimum(1, t / 0.002), strike * 0.8, 0.0)
enc(norm_peak(b, 0.85), 'abil_suzu_bell')

# ---- badalada grande (bonsho, ~72 Hz): tronco a bater (pancada surda) + sino grave muito longo
d = 5.0; t = t_(d)
g = bell(d, 72, [(0.5, 0.7, 3.8), (1.0, 1.0, 3.2), (1.19, 0.5, 2.4), (1.5, 0.45, 1.8), (2.0, 0.5, 1.4), (2.62, 0.3, 0.9), (3.4, 0.22, 0.6), (4.6, 0.12, 0.35)], seed=2)
g = lowpass(g, 2200) * np.minimum(1, t / 0.006)
thud = lowpass(rng.standard_normal(int(0.12 * SR)), 380) * np.exp(-t_(0.12) * 32)
sub = np.sin(2 * np.pi * 48 * t_(0.5)) * np.exp(-t_(0.5) * 7)
y = g.copy(); y = place(y, thud * 2.2, 0.0); y = place(y, sub * 0.8, 0.0)
enc(norm_peak(y, 0.92), 'abil_suzu_toll')

# ---- cascalho: ~40 grãos curtos (estalinhos filtrados) numa passada de 0,35 s
d = 0.45; t = t_(d); y = np.zeros_like(t)
for k in range(46):
    at = abs(rng.normal(0.12, 0.08)); gl = rng.uniform(0.004, 0.014)
    gr = bandnoise(gl, rng.uniform(700, 1600), rng.uniform(3000, 7000)) * np.exp(-t_(gl) * rng.uniform(250, 600))
    place(y, gr * rng.uniform(0.3, 1.0), min(at, d - 0.02))
y += bandnoise(d, 300, 2000) * np.interp(t, [0, 0.05, 0.25, 0.45], [0, 0.25, 0.1, 0])
enc(norm_peak(y, 0.8), 'abil_suzu_gravel')

# ---- amuleto: roçar de pano e dois guizos pequenos
d = 0.9; t = t_(d)
rustle = bandnoise(0.35, 1500, 6000) * np.interp(t_(0.35), [0, 0.08, 0.35], [0, 0.4, 0]) ** 1.2
j1 = bell(0.7, 2600, [(1.0, 1.0, 0.22), (2.7, 0.4, 0.1), (4.1, 0.2, 0.06)], seed=3)
j2 = bell(0.6, 3100, [(1.0, 1.0, 0.18), (2.6, 0.35, 0.08)], seed=4)
y = np.zeros_like(t); place(y, rustle, 0.0); place(y, j1 * 0.5, 0.12); place(y, j2 * 0.4, 0.24)
enc(norm_peak(y, 0.75), 'abil_suzu_charm')

# ---- meia-lua: assobio que sobe e desce (o pé a rodar) + pancada surda no fim
d = 0.6; t = t_(d)
fc = np.interp(t, [0, 0.18, 0.4], [400, 2400, 700])
sw = lowpass(rng.standard_normal(len(t)), fc) * np.interp(t, [0, 0.1, 0.3, 0.42], [0, 1, 0.8, 0]) ** 1.4
sw = highpass(sw, 150)
thump = lowpass(rng.standard_normal(int(0.15 * SR)), 300) * np.exp(-t_(0.15) * 30) + np.sin(2 * np.pi * 85 * t_(0.15)) * np.exp(-t_(0.15) * 25) * 0.6
y = sw * 0.9; place(y, thump * 1.4, 0.3)
enc(norm_peak(y, 0.88), 'abil_caju_kick')

# ---- rasteira a apanhar: pancada no corpo + queda no chão
d = 0.7; t = t_(d)
hit = lowpass(rng.standard_normal(int(0.1 * SR)), 900) * np.exp(-t_(0.1) * 45) + np.sin(2 * np.pi * 110 * t_(0.1)) * np.exp(-t_(0.1) * 30)
fall = lowpass(rng.standard_normal(int(0.25 * SR)), 450) * np.exp(-t_(0.25) * 14) + np.sin(2 * np.pi * 60 * t_(0.25)) * np.exp(-t_(0.25) * 12) * 0.7
dust = bandnoise(0.4, 600, 4000) * np.interp(t_(0.4), [0, 0.05, 0.4], [0, 0.3, 0])
y = np.zeros_like(t); place(y, hit * 1.3, 0.0); place(y, fall, 0.22); place(y, dust * 0.5, 0.24)
enc(norm_peak(y, 0.9), 'abil_caju_hit')

# ---- deslizar: raspar com aspereza (ruído com modulação irregular), 0,45 s
d = 0.5; t = t_(d)
sc = bandnoise(d, 250, 3500)
rough = 0.6 + 0.4 * np.abs(lowpass(rng.standard_normal(len(t)), 40)) * 4
y = sc * np.clip(rough, 0, 1.4) * np.interp(t, [0, 0.03, 0.3, 0.5], [0, 1, 0.6, 0])
enc(norm_peak(y, 0.8), 'abil_caju_slide')

# ---- areia: chiado de grãos que se espalha (agudo a descer), com estalinhos
d = 0.7; t = t_(d)
fc = np.interp(t, [0, 0.1, 0.7], [9000, 6000, 2500])
h = highpass(lowpass(rng.standard_normal(len(t)), fc), 1800) * np.interp(t, [0, 0.04, 0.25, 0.7], [0, 1, 0.5, 0]) ** 1.2
for k in range(30):
    gl = 0.003; place(h, bandnoise(gl, 3000, 10000) * rng.uniform(0.2, 0.7), rng.uniform(0.02, 0.5))
enc(norm_peak(h, 0.75), 'abil_caju_sand')

# ---- roda: pandeiro (pele + platinelas) em ritmo de roda e uma nota de berimbau com a cabaça a abrir
d = 2.2; t = t_(d); y = np.zeros_like(t)
def jingle(dur=0.25):
    return bell(dur, 5200, [(1.0, 1.0, 0.07), (1.37, 0.7, 0.05), (2.1, 0.5, 0.04)], seed=int(rng.integers(1000))) + bandnoise(dur, 4000, 12000) * np.exp(-t_(dur) * 30) * 0.6
def skin(dur=0.2):
    return np.sin(2 * np.pi * 180 * t_(dur) * (1 + 0.3 * np.exp(-t_(dur) * 40))) * np.exp(-t_(dur) * 18) + lowpass(rng.standard_normal(int(dur * SR)), 1200) * np.exp(-t_(dur) * 50) * 0.5
for at, kind in [(0.0, 's'), (0.18, 'j'), (0.36, 'j'), (0.54, 's'), (0.72, 'j'), (0.9, 's'), (1.08, 'j'), (1.26, 'j')]:
    place(y, skin() * 0.8 if kind == 's' else jingle() * 0.35, at)
# berimbau: corda metálica dedilhada (~110 Hz) com a nota a subir e a cabaça a abrir e fechar (filtro)
bt = t_(1.6)
f = 110 * (1 + 0.06 * (bt > 0.5))
ph = np.cumsum(f) / SR
st = sum(np.sin(2 * np.pi * k * ph) / k ** 0.8 for k in range(1, 12)) * np.exp(-bt * 1.6)
wah = 600 + 900 * (0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * bt))
st = lowpass(st, wah)
place(y, st * 0.9, 0.3)
enc(norm_peak(y, 0.9), 'abil_caju_roda')
