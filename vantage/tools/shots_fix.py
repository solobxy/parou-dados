# Corrige os tiros que soavam a «vários tiros»: (1) as versões ao longe tinham ecos distintos (70 e 190 ms) da
# gravação a meia distância; passam a ser feitas a partir do tiro de perto, filtradas, com uma cauda difusa
# (ruído com decaimento exponencial, sem repetições); (2) nos tiros de perto, um segundo estalo depois de 60 ms
# é cortado e trocado pela mesma cauda difusa. Uso: python3 -I tools/shots_fix.py <pasta sfx>
import sys, os, glob, subprocess, numpy as np
D = sys.argv[1]; SR = 44100
rng = np.random.default_rng(11)
def load(p):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()
def enc(y, p, af=None):
    tmp = '/tmp/_fix.raw'; y.astype(np.float32).tofile(tmp)
    cmd = ['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp]
    if af: cmd += ['-af', af]
    subprocess.run(cmd + ['-c:a', 'libvorbis', '-q:a', '5', p], check=True)
def env_db(x, ms=5):
    n = int(SR * ms / 1000); m = len(x) // n
    e = np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(1) + 1e-12)
    return 20 * np.log10(e / e.max()), n
def second_hit(x):
    db, n = env_db(x)
    start = int(np.argmax(db > -6))
    for i in range(start + 12, len(db)):          # a partir de 60 ms depois do estalo
        if db[i] > -20 and db[i] - db[max(0, i - 3):i].min() > 10: return i * n
    return None
def tail(x, secs, decay):
    t = np.arange(int(secs * SR)) / SR
    ir = rng.standard_normal(len(t)) * np.exp(-t / decay)
    ir[:int(0.008 * SR)] = 0                       # sem eco cedo (sem «slap»)
    ir /= np.abs(ir).sum() ** 0.5 * 18
    return np.convolve(x, ir)[:len(x) + len(t)]
fixed = []
for p in sorted(glob.glob(os.path.join(D, 'shot_*.ogg'))):
    if p.endswith('_far.ogg'): continue
    k = os.path.basename(p)[5:-4]
    x = load(p)
    h = second_hit(x)
    if h is not None:
        f = int(0.03 * SR); y = x[:h].copy(); y[-f:] *= np.linspace(1, 0, f) ** 2
        w = tail(y, 0.6, 0.18)
        out = np.zeros(max(len(x), len(w))); out[:len(w)] += w * 0.55; out[:len(y)] += y
        out = out / (np.abs(out).max() + 1e-9) * 0.89
        enc(out, p); fixed.append(k); x = out
    # ao longe: o tiro de perto, sem graves nem agudos, com cauda difusa mais longa e sem ecos distintos
    # ao longe só se ouve o estalo (os cliques mecânicos depois dele soavam a outro tiro): primeiros 120 ms
    st = int(np.argmax(np.abs(x) > np.abs(x).max() * 0.2)); hx = x[:st + int(0.12 * SR)].copy()
    f = int(0.04 * SR); hx[-f:] *= np.linspace(1, 0, f) ** 2
    w = tail(hx, 1.1, 0.32)
    far = np.zeros(len(w)); far += w * 0.9; far[:len(hx)] += hx * 0.55
    far = far / (np.abs(far).max() + 1e-9) * 0.85
    enc(far, os.path.join(D, 'shot_' + k + '_far.ogg'), 'highpass=f=200,lowpass=f=2800,volume=-4dB')
print('segundo estalo cortado em:', fixed)
