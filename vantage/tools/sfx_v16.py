# Sons novos da v16, gerados com o ElevenLabs (Sound Effects v3, conta do Dinis, uso comercial permitido):
#  - Vandal e Phantom refeitos (o Vandal antigo tinha ataque lento, ~115 ms, e o Phantom três estalos por tiro);
#  - butterfly: sacar com 1,1 s e estalos nos tempos das voltas da animação, e estalos de volta mais ricos.
# Uso: python3 -I tools/sfx_v16.py <pasta com os .mp3 descarregados> <pasta sfx do jogo>
#   ficheiros esperados: van2_d.mp3 (Vandal), ph2_a.mp3 + ph3_d.mp3 (Phantom, corpo + estalo agudo),
#   bin_a.mp3 e bin_d.mp3 (voltas de butterfly), e na pasta sfx os bf_click*.ogg atuais.
import sys, os, subprocess, numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100
rng = np.random.default_rng(16)

def load(p):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)

def filt(x, af):
    tmp = '/tmp/_v16_in.raw'; x.astype(np.float32).tofile(tmp)
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp, '-af', af,
                          '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)[:len(x)]

def norm(x, peak): return x / (np.abs(x).max() + 1e-9) * peak

def trim(x, lead_db=-30, tail_db=-55, fade=0.05, pre=0.002):
    m = np.abs(x); pk = m.max() + 1e-9
    a = max(0, int(np.argmax(m > pk * 10 ** (lead_db / 20))) - int(pre * SR))
    idx = np.nonzero(m > pk * 10 ** (tail_db / 20))[0]
    b = min(len(m), idx[-1] + int(fade * SR))
    y = x[a:b].copy(); f = min(int(fade * SR), len(y) // 3)
    y[-f:] *= np.linspace(1, 0, f) ** 2
    return y

def onset(x, frac=0.3): return int(np.argmax(np.abs(x) > np.abs(x).max() * frac))

def soft(y, knee=0.7, ceil=0.97):
    a = np.abs(y); over = a > knee; z = y.copy()
    z[over] = np.sign(y[over]) * (knee + (ceil - knee) * np.tanh((a[over] - knee) / (ceil - knee)))
    return z

def tail(x, secs, decay):
    t = np.arange(int(secs * SR)) / SR
    ir = rng.standard_normal(len(t)) * np.exp(-t / decay); ir[:int(0.008 * SR)] = 0
    ir /= np.abs(ir).sum() ** 0.5 * 18
    return np.convolve(x, ir)[:len(x) + len(t)]

# mesmo critério de nível do sfx_eleven.py: mínimo do volume mais alto em 50 ms, por tipo
FLOOR = [('_far', -21.0), ('shot_', -13.0), ('bf_', -12.5)]
def _write(x, name, af):
    tmp = '/tmp/_v16.raw'; x.astype(np.float32).tofile(tmp)
    cmd = ['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp]
    if af: cmd += ['-af', af]
    subprocess.run(cmd + ['-c:a', 'libvorbis', '-q:a', '5', os.path.join(OUT, name + '.ogg')], check=True)

def _measure(name):
    y = load(os.path.join(OUT, name + '.ogg')); w = int(0.05 * SR)
    return 10 * np.log10(np.convolve(y ** 2, np.ones(w) / w, 'valid').max() + 1e-12)

def enc(x, name, af=None):
    _write(x, name, af)
    got = _measure(name); tgt = next(t for k, t in FLOOR if name.startswith(k) or k in name)
    g = min(10.0, tgt - got)
    if g > 0.5: _write(soft(x * 10 ** (g / 20)), name, af)
    print(f'{name}: {got:.1f} -> {_measure(name):.1f} dB (50 ms), {len(load(os.path.join(OUT, name + ".ogg"))) / SR:.2f} s')

def far_of(x, name):
    st = onset(x, 0.2); hx = x[:st + int(0.12 * SR)].copy()
    fl = int(0.04 * SR); hx[-fl:] *= np.linspace(1, 0, fl) ** 2
    w = tail(hx, 1.1, 0.32); far = np.zeros(len(w)); far += w * 0.9; far[:len(hx)] += hx * 0.55
    enc(norm(far, 0.85), name, 'highpass=f=200,lowpass=f=2800,volume=-4dB')

# ---------- Vandal: um só estalo com ataque de 5 ms; corpo graves +2 dB e presença +2 dB (para se ouvir no telemóvel)
v = load(os.path.join(SRC, 'van2_d.mp3'))
v = filt(v, 'highpass=f=40,bass=g=2:f=120,equalizer=f=2600:t=q:w=1.2:g=2')
v = norm(trim(v), 0.89)
enc(v, 'shot_vanguard'); far_of(v, 'shot_vanguard_far')

# ---------- Phantom (silenciador): corpo «thup» de uma versão + estalo agudo «tsk» de outra, alinhados no início.
# As versões vinham com 80-90 % da energia abaixo de 150 Hz, que a coluna de um telemóvel não reproduz: corta-se.
# Todas tinham um 2.º estalo aos 65-100 ms; a 11 tiros/s (91 ms) isso soa a rajada com o dobro dos tiros, que era o
# defeito do Phantom antigo. Fica só o 1.º estalo (35 ms) e uma cauda de sala curta e difusa por cima.
def head(x, keep, fade):
    a = max(0, onset(x) - int(0.002 * SR)); y = x[a:a + int((keep + fade) * SR)].copy()
    f = int(fade * SR); y[-f:] *= np.linspace(1, 0, f) ** 2
    return y
b = norm(head(filt(load(os.path.join(SRC, 'ph2_a.mp3')), 'highpass=f=110,highpass=f=110,equalizer=f=900:t=q:w=1:g=3'), 0.035, 0.02), 1.0)
c = norm(head(filt(load(os.path.join(SRC, 'ph3_d.mp3')), 'highpass=f=1500,highpass=f=1500,lowpass=f=7000'), 0.03, 0.02), 0.3)
dry = np.zeros(max(len(b), len(c))); dry[:len(b)] += b; dry[:len(c)] += c
wet = tail(dry, 0.45, 0.075); ph = wet * 8.0; ph[:len(dry)] += dry
fo = int(0.05 * SR); ph[-fo:] *= np.linspace(1, 0, fo) ** 2
ph = norm(ph, 0.89)
enc(ph, 'shot_phase'); far_of(ph, 'shot_phase_far')

# ---------- butterfly: estalos reais das voltas (com o ruído do cabo antes e o tremido depois)
def clacks(x):
    hx = np.diff(x, prepend=0); n = int(SR * 0.004); m = len(hx) // n
    e = np.sqrt((hx[:m * n].reshape(m, n) ** 2).mean(1) + 1e-14); db = 20 * np.log10(e / e.max())
    tr = []
    for i in range(4, len(db)):
        if db[i] > -22 and db[i] - db[i - 4:i].min() > 9 and (not tr or i - tr[-1] > 15): tr.append(i)
    out = []
    for i in tr:   # pico exato
        a = i * n; seg = np.abs(x[a:a + 3 * n]); out.append(a + int(np.argmax(seg)))
    return out

pieces = []
for f in ['bin_d.mp3', 'bin_a.mp3']:
    x = filt(load(os.path.join(SRC, f)), 'highpass=f=150')
    ps = clacks(x)
    for k, p in enumerate(ps):
        nxt = ps[k + 1] if k + 1 < len(ps) else len(x)
        a = p - int(0.05 * SR); bnd = min(p + int(0.24 * SR), nxt - int(0.025 * SR))
        if a < 0 or bnd - p < int(0.09 * SR): continue
        seg = x[a:bnd].copy()
        fi = int(0.03 * SR); seg[:fi] *= np.linspace(0, 1, fi) ** 2
        fo = int(0.05 * SR); seg[-fo:] *= np.linspace(1, 0, fo) ** 2
        hp = filt(seg, 'highpass=f=2000'); bright = np.abs(hp).max() / (np.abs(seg).max() + 1e-9)
        pieces.append((np.abs(seg).max(), bright, f, p / SR, seg))
# os mais fortes e com brilho (estalo metálico, não um baque surdo)
pieces.sort(key=lambda t: -(t[0] * (0.5 + t[1])))
sel = pieces[:7]
for t in sel: print(f'  estalo {t[2]} {t[3]:.2f}s pico={t[0]:.3f} brilho={t[1]:.2f} dur={len(t[4]) / SR:.2f}s')
for i in range(5): enc(norm(sel[i][4], 0.85), 'bf_flip%d' % i)

# ---------- sacar (1,1 s): os estalos caem quando a lâmina passa pelo cabo na animação de view_arms.gd
# (a = -4π(1-u) - π(1-u)³, u = ease(k, 0,7), k = t/1,05 s): 0,11 / 0,25 / 0,43 / 0,66 s, e o fecho a 0,95 s
clk = [load(os.path.join(OUT, 'bf_click%d.ogg' % i)) for i in range(3)]
L = int(1.15 * SR); dr = np.zeros(L)
def put(seg, t, g, peak_at=None):
    p = int(np.argmax(np.abs(seg))) if peak_at is None else peak_at
    a = int(t * SR) - p
    s0 = max(0, -a); a = max(0, a); e = min(L, a + len(seg) - s0)
    dr[a:e] += norm(seg, 1.0)[s0:s0 + e - a] * g
put(clk[2], 0.012, 0.55)                       # destrancar
for k, (t, g) in enumerate([(0.11, 0.62), (0.25, 0.7), (0.43, 0.78), (0.66, 0.86)]):
    put(sel[k + 1][4], t, g)
put(sel[0][4], 0.95, 0.95); put(clk[0], 0.955, 0.75)   # fecho: estalo forte + trinco
fo = int(0.06 * SR); dr[-fo:] *= np.linspace(1, 0, fo) ** 2
enc(norm(dr, 0.9), 'bf_open')
