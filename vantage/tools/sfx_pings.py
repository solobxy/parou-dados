# Sons das marcações da equipa (pings), gravações reais CC0 do freesound.org, cortadas como em sfx_build.py.
# Uso: python3 -I tools/sfx_pings.py <pasta com ping_tri.ogg e ping_clang.ogg> game/assets/sfx
#   ping_tri.ogg   = 349504 "Triangle_Open_04" (cabled_mess) — marcação de local: um toque de triângulo curto
#   ping_clang.ogg = 202641 "Clang & Ping" (CS279) — inimigo: dois toques metálicos seguidos, mais urgente
import sys, os, subprocess, numpy as np
SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100
def load(n):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', os.path.join(SRC, n + '.ogg'), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).copy()
    a = np.exp(-2 * np.pi * 60 / SR); y = np.zeros_like(x); px = py = 0.0
    for i in range(len(x)): py = a * (py + x[i] - px); px = x[i]; y[i] = py
    return y
def cut(x, a, b, fade_out=0.04, pre=0.006, peak=0.89):
    i0 = max(0, int((a - pre) * SR)); i1 = min(len(x), int(b * SR)); y = x[i0:i1].copy()
    fi = int(0.004 * SR); y[:fi] *= np.linspace(0, 1, fi)
    fo = min(len(y) // 2, int(fade_out * SR)); y[-fo:] *= np.linspace(1, 0, fo) ** 1.5
    return y / (np.abs(y).max() + 1e-9) * peak
def enc(y, name, af=None):
    tmp = '/tmp/_sfx.raw'; y.astype(np.float32).tofile(tmp)
    cmd = ['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp]
    if af: cmd += ['-af', af]
    subprocess.run(cmd + ['-c:a', 'libvorbis', '-q:a', '5', os.path.join(OUT, name + '.ogg')], check=True)
    print('ok', name, '%.2fs' % (len(y) / SR))
t = load('ping_tri')
enc(cut(t, 0.0, 0.75, 0.45, peak=0.7), 'ping_loc', af='highpass=f=900')
c = cut(load('ping_clang'), 0.0, 0.2, 0.08, peak=0.8)
gap = np.zeros(int(0.085 * SR), dtype=np.float32)
two = np.concatenate([c * 0.85, gap, c])[: int(0.5 * SR)]
enc(two / (np.abs(two).max() + 1e-9) * 0.85, 'ping_enemy')
