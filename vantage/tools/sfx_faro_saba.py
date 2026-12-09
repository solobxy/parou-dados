# Sons do Faro e da Saba, sintetizados (sem gravações nem serviços externos): enxame de abelhas, picada, colmeia a
# abrir, corte da rainha, buzina de nevoeiro do vendaval, rajada de vento e farol a acender.
# Uso: python3 -I tools/sfx_faro_saba.py game/assets/sfx
#   abil_saba_swarm_loop  enxame (loop sem costura, -25 dBFS RMS como os outros contínuos)
#   abil_saba_sting       enxame a picar: zumbido que acelera + estalo seco
#   abil_saba_release     colmeia a soltar o enxame: tampa de madeira + zumbido a subir
#   abil_saba_queen       ultimate: zumbido grave a crescer, várias vozes
#   abil_faro_horn        ultimate: buzina de nevoeiro (dois tons graves) por cima de vento
#   abil_faro_gust        o vendaval a passar: ruído filtrado que varre do grave ao agudo
#   abil_faro_lamp        farol a acender: estalo de interruptor + zumbido elétrico curto
import os, subprocess, sys
import numpy as np

OUT = sys.argv[1]
SR = 44100
rng = np.random.default_rng(11)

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

def saw(phase): return 2.0 * (phase % 1.0) - 1.0

def buzz(d, f, voices=10, jitter=0.06, seed=0):
    """abelhas: dentes de serra com vibrato rápido e irregular, cada voz com o seu tom e volume a flutuar"""
    r = np.random.default_rng(seed)
    t = t_(d); y = np.zeros_like(t)
    for v in range(voices):
        fv = f * (1 + r.uniform(-0.18, 0.18))
        vib = 1 + jitter * np.sin(2 * np.pi * r.uniform(5, 11) * t + r.uniform(0, 6)) + 0.02 * r.standard_normal(len(t)).cumsum() / np.sqrt(np.arange(1, len(t) + 1))
        ph = np.cumsum(fv * vib) / SR
        amp = 0.6 + 0.4 * np.sin(2 * np.pi * r.uniform(0.3, 1.7) * t + r.uniform(0, 6))
        y += saw(ph + r.uniform()) * amp
    y = lowpass(y, 2600) - lowpass(y, 160)
    return y / (np.abs(y).max() + 1e-9)

def env(n, a, r, curve=2.0):
    e = np.ones(n); ai = max(1, int(a * SR)); ri = max(1, int(r * SR))
    e[:ai] = np.linspace(0, 1, ai) ** curve
    e[-ri:] *= np.linspace(1, 0, ri) ** curve
    return e

def rms_db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)

def norm_peak(x, p=0.89): return x / (np.abs(x).max() + 1e-9) * p

def enc(y, name, q=5):
    tmp = '/tmp/_sfx_fs.raw'; y.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp,
                    '-c:a', 'libvorbis', '-q:a', str(q), os.path.join(OUT, name + '.ogg')], check=True)
    print('ok', name, '%.2fs' % (len(y) / SR), 'pico %.2f' % np.abs(y).max(), 'rms %.1f dB' % rms_db(y))

# ---- enxame em loop: 4 s, as duas pontas cruzadas para não haver estalo na volta
L = 4.0; X = 0.5
b = buzz(L + X, 215, voices=14, seed=1)
n = int(L * SR); xn = int(X * SR)
loop = b[:n].copy()
w = np.linspace(0, 1, xn)
loop[:xn] = b[n:n + xn] * (1 - w) + b[:xn] * w
loop *= 10 ** ((-25 - rms_db(loop)) / 20)
enc(loop, 'abil_saba_swarm_loop')

# ---- picada: zumbido a acelerar (0,35 s) + estalo
d = 0.55; t = t_(d)
z = buzz(d, 260, voices=6, seed=2) * env(len(t), 0.05, 0.12)
z *= np.interp(t, [0, 0.3, 0.55], [0.4, 1.0, 0.3])
hit = bandnoise(0.06, 900, 5000) * np.exp(-t_(0.06) * 70)
y = z.copy(); i0 = int(0.33 * SR); y[i0:i0 + len(hit)] += hit * 1.6
enc(norm_peak(y, 0.85), 'abil_saba_sting')

# ---- colmeia a soltar: estalo de madeira + zumbido a subir de tom
d = 0.9; t = t_(d)
knock = bandnoise(0.08, 200, 1800) * np.exp(-t_(0.08) * 45)
rise = buzz(d, 180, voices=10, seed=3)
rise *= np.interp(t, [0, 0.08, 0.5, 0.9], [0, 0.9, 1.0, 0]) ** 1.2
y = rise * 0.8; y[:len(knock)] += knock * 1.4
enc(norm_peak(y, 0.85), 'abil_saba_release')

# ---- corte da rainha: grave e cheio, a crescer durante 1,8 s
d = 2.2; t = t_(d)
q = buzz(d, 140, voices=18, seed=4) * 0.7 + buzz(d, 290, voices=10, seed=5) * 0.4
q *= np.interp(t, [0, 1.4, 1.8, 2.2], [0.05, 1.0, 0.9, 0]) ** 1.5
sub = np.sin(2 * np.pi * 70 * t) * np.interp(t, [0, 1.6, 2.2], [0, 0.35, 0])
enc(norm_peak(q + sub, 0.88), 'abil_saba_queen')

# ---- buzina de nevoeiro: dois tons graves (diafone), ataque suave, com vento por baixo
d = 2.4; t = t_(d)
def horn(f, d0, d1):
    m = (t >= d0) & (t < d1)
    e = np.zeros_like(t); tt = t[m] - d0; L = d1 - d0
    e[m] = np.minimum(1, tt / 0.12) * np.minimum(1, (L - tt) / 0.25)
    ph = np.cumsum(np.full_like(t, f) * (1 + 0.004 * np.sin(2 * np.pi * 4 * t))) / SR
    s = sum(np.sin(2 * np.pi * k * ph) / k ** 1.1 for k in range(1, 9))
    return s * e
hn = horn(98, 0.0, 1.0) + horn(82, 1.0, 2.2)
hn = lowpass(hn, 1400)
wind = bandnoise(d, 120, 900) * np.interp(t, [0, 0.6, 2.4], [0.2, 0.6, 0.0])
enc(norm_peak(hn + wind * 0.5, 0.9), 'abil_faro_horn')

# ---- rajada: ruído com filtro a varrer do grave ao agudo e de volta, 1,3 s
d = 1.3; t = t_(d)
fc = np.interp(t, [0, 0.35, 1.3], [250, 2600, 500])
g = lowpass(rng.standard_normal(len(t)), fc)
g = highpass(g, 90) * np.interp(t, [0, 0.25, 0.6, 1.3], [0, 1, 0.7, 0]) ** 1.3
enc(norm_peak(g, 0.85), 'abil_faro_gust')

# ---- farol a acender: clique + zumbido de 120 Hz com harmónicos que se instala
d = 0.8; t = t_(d)
click = bandnoise(0.025, 1500, 8000) * np.exp(-t_(0.025) * 160)
hum = sum(np.sin(2 * np.pi * 120 * k * t) / k for k in range(1, 6))
hum = lowpass(hum, 1600) * np.interp(t, [0, 0.05, 0.4, 0.8], [0, 0.8, 0.5, 0])
y = hum * 0.6; y[:len(click)] += click * 1.5
y2 = np.concatenate([np.zeros(int(0.09 * SR)), click * 0.8])
y[:len(y2)] += y2
enc(norm_peak(y, 0.8), 'abil_faro_lamp')
