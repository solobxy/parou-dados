# Sons gerados com o ElevenLabs (Sound Effects v3, conta do Dinis, plano pago: uso comercial permitido) e
# preparados para o jogo: escolhe a melhor versão de cada som, corta o silêncio, iguala o volume, faz os loops sem
# costura, as versões ao longe dos tiros e as variações de tom. Os pedidos (prompts) estão em sfx_eleven_prompts.json.
# Uso: python3 -I tools/sfx_eleven.py <pasta com os .wav separados> <pasta sfx do jogo>
#   cada som vem como <nome>__<versão>.wav (ex.: fire_vandal__r1.wav); a escolha das versões está em PICK
import sys, os, glob, json, subprocess, numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100
rng = np.random.default_rng(7)
HERE = os.path.dirname(os.path.abspath(__file__))
WEAPONS = json.load(open(os.path.join(HERE, '../game/data/weapons.json')))['list']
REF2KEY = {w['ref'].lower(): w['key'] for w in WEAPONS}

# versão escolhida (pela análise: ataque rápido, sem segundo estalo, mais "punch"); o resto usa __1
PICK = {'fire_ares': 'r1', 'fire_bucky': '1', 'fire_judge': 'r3', 'fire_marshal': '1', 'fire_operator': 'r3',
        'fire_sheriff': 'r3', 'fire_spectre': 'r2', 'fire_stinger': 'r1', 'fire_vandal': 'a1', 'fire_phantom': 's1', 'fire_classic': '3',
        'skin_kintsugi_layer': 'r2', 'skin_sovereign_layer': 'r3'}

def load(name, stereo=False):
    v = PICK.get(name, '1')
    p = os.path.join(SRC, f'{name}__{v}.wav')
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', p, '-f', 'f32le', '-ac', '2' if stereo else '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).copy()
    return x.reshape(-1, 2) if stereo else x

def mono(x): return x if x.ndim == 1 else x.mean(1)

def trim(x, lead_db=-26, tail_db=-52, fade=0.04, pre=0.003):
    m = np.abs(mono(x)); pk = m.max() + 1e-9
    a = int(np.argmax(m > pk * 10 ** (lead_db / 20))); a = max(0, a - int(pre * SR))
    idx = np.nonzero(m > pk * 10 ** (tail_db / 20))[0]; b = min(len(m), (idx[-1] if len(idx) else len(m)) + int(fade * SR))
    y = x[a:b].copy(); f = min(int(fade * SR), len(y) // 3)
    if f > 0:
        r = np.linspace(1, 0, f) ** 2
        if y.ndim == 2: r = r[:, None]
        y[-f:] *= r
    return y

def norm(x, peak): return x / (np.abs(x).max() + 1e-9) * peak

def _write(x, name, af, q):
    tmp = '/tmp/_el.raw'; x.astype(np.float32).tofile(tmp)
    ch = '2' if x.ndim == 2 else '1'
    cmd = ['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', ch, '-i', tmp]
    if af: cmd += ['-af', af]
    subprocess.run(cmd + ['-c:a', 'libvorbis', '-q:a', str(q), os.path.join(OUT, name + '.ogg')], check=True)

# Nível: normalizar pelo pico deixava alguns sons muito baixos (um estalo no meio de um fogo contínuo, por exemplo,
# punha o resto 15 dB abaixo). Depois de gravar mede-se o que ficou: os contínuos vão a -25 dBFS RMS e os curtos
# têm um mínimo por tipo (volume mais alto em 50 ms). Se faltar, volta a gravar com ganho e um limitador suave.
LOOP_RMS = -25.0
FLOOR = [('_far', -21.0), ('shot_', -13.0), ('rl_', -14.0), ('eq_', -13.0), ('skin_', -15.0), ('kill_', -11.5),
         ('hit_', -13.0), ('kn_', -13.0), ('flyby', -14.0), ('abil_', -15.0), ('', -12.5)]

def _measure(name):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(OUT, name + '.ogg'), '-f', 'f32le', '-ac', '1', '-ar', '22050', '-'],
                         capture_output=True).stdout
    y = np.frombuffer(raw, np.float32).astype(np.float64)
    if name.endswith('_loop'): return 10 * np.log10((y ** 2).mean() + 1e-12)
    w = 1102
    if len(y) < w: return 10 * np.log10((y ** 2).mean() + 1e-12)
    return 10 * np.log10(np.convolve(y ** 2, np.ones(w) / w, 'valid').max() + 1e-12)

def soft(y, knee=0.7, ceil=0.97):
    a = np.abs(y)
    over = a > knee
    z = y.copy()
    z[over] = np.sign(y[over]) * (knee + (ceil - knee) * np.tanh((a[over] - knee) / (ceil - knee)))
    return z

def enc(x, name, af=None, q=5):
    _write(x, name, af, q)
    got = _measure(name)
    if name.endswith('_loop'): g = LOOP_RMS - got
    else:
        tgt = next(t for k, t in FLOOR if k in name)
        g = min(10.0, tgt - got)
    if (name.endswith('_loop') and abs(g) > 0.5) or g > 0.5:
        _write(soft(x * 10 ** (g / 20)), name, af, q)
        levels.append((name, round(got, 1), round(_measure(name), 1)))
levels = []

def pitch(x, semis):
    r = 2 ** (semis / 12)
    return f'asetrate={int(SR * r)},aresample={SR}'

def loop(x, xf=0.3, peak=0.6):
    n = int(xf * SR); y = x[:-n].copy(); t = np.linspace(0, 1, n)
    if y.ndim == 2: t = t[:, None]
    y[:n] = x[:n] * np.sqrt(t) + x[-n:] * np.sqrt(1 - t)
    return norm(y, peak)

def env_db(x, ms=5):
    n = int(SR * ms / 1000); m = len(x) // n
    e = np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(1) + 1e-12)
    return 20 * np.log10(e / e.max()), n

def second_hit(x):
    db, n = env_db(x)
    start = int(np.argmax(db > -6))
    for i in range(start + 12, len(db)):
        if db[i] > -20 and db[i] - db[max(0, i - 3):i].min() > 10: return i * n
    return None

def tail(x, secs, decay):
    t = np.arange(int(secs * SR)) / SR
    ir = rng.standard_normal(len(t)) * np.exp(-t / decay)
    ir[:int(0.008 * SR)] = 0
    ir /= np.abs(ir).sum() ** 0.5 * 18
    return np.convolve(x, ir)[:len(x) + len(t)]

done = []
def out(name): done.append(name); return name

# ---------- tiros (mono: o mesmo ficheiro serve na 1.ª pessoa e no mundo 3D) + versão ao longe ----------
for f in sorted(glob.glob(os.path.join(SRC, 'fire_*__1.wav'))):
    ref = os.path.basename(f)[5:-7]
    key = REF2KEY.get(ref)
    if not key: continue
    x = trim(load('fire_' + ref), lead_db=-30, tail_db=-55, fade=0.05)
    h = second_hit(x)
    if h is not None and h > int(0.12 * SR):   # um estalo tardio (outro tiro) é cortado e trocado por cauda difusa
        fl = int(0.03 * SR); y = x[:h].copy(); y[-fl:] *= np.linspace(1, 0, fl) ** 2
        w = tail(y, 0.5, 0.16); x2 = np.zeros(max(len(x), len(w))); x2[:len(w)] += w * 0.5; x2[:len(y)] += y; x = x2
    x = norm(x, 0.89)
    enc(x, out('shot_' + key))
    st = int(np.argmax(np.abs(x) > np.abs(x).max() * 0.2)); hx = x[:st + int(0.12 * SR)].copy()
    fl = int(0.04 * SR); hx[-fl:] *= np.linspace(1, 0, fl) ** 2
    w = tail(hx, 1.1, 0.32); far = np.zeros(len(w)); far += w * 0.9; far[:len(hx)] += hx * 0.55
    enc(norm(far, 0.85), out('shot_' + key + '_far'), 'highpass=f=200,lowpass=f=2800,volume=-4dB')

# ---------- faca, recargas, sacar ----------
s = norm(trim(load('melee_swing')), 0.8); enc(s, out('kn_swing0')); enc(s, out('kn_swing1'), pitch(s, 1.2))
s = norm(trim(load('melee_hit')), 0.85); enc(s, out('kn_hit0')); enc(s, out('kn_hit1'), pitch(s, -1.0))
for c in ['pistol', 'smg', 'rifle', 'shotgun', 'sniper', 'heavy']:
    enc(norm(trim(load('reload_out_' + c, True)), 0.75), out('rl_%s_out' % c))
    enc(norm(trim(load('reload_in_' + c, True)), 0.8), out('rl_%s_in' % c))
for c, n in [('pistol', 'eq_pistol'), ('rifle', 'eq_rifle'), ('knife', 'eq_knife'), ('shotgun', 'eq_shotgun'), ('sniper', 'eq_sniper'), ('heavy', 'eq_heavy')]:
    enc(norm(trim(load('equip_' + c, True)), 0.7), out(n))

# ---------- skins: sacar/inspecionar, abate e camada por cima do tiro ----------
for col in ['aurora', 'obsidian', 'sovereign', 'kintsugi', 'synth', 'verdant', 'tide']:
    enc(norm(trim(load(f'skin_{col}_equip', True), fade=0.2), 0.7), out(f'skin_{col}_equip'))
    enc(norm(trim(load(f'skin_{col}_kill', True), fade=0.2), 0.8), out(f'skin_{col}_kill'))
    enc(norm(trim(load(f'skin_{col}_layer'), fade=0.08), 0.7), out(f'skin_{col}_layer'))

# ---------- habilidades (mono, mundo 3D) ----------
LOOPS = {'abil_smoke_loop': 0.5, 'abil_acid_loop': 0.55, 'abil_gaswall_loop': 0.5, 'abil_drone_loop': 0.55,
         'abil_firewall_loop': 0.6, 'abil_kovac_ember_loop': 0.6, 'abil_roller_loop': 0.6}
for f in sorted(glob.glob(os.path.join(SRC, 'abil_*__1.wav'))):
    n = os.path.basename(f)[:-7]
    if n in LOOPS: enc(loop(load(n), peak=LOOPS[n]), out(n)); continue
    enc(norm(trim(load(n), fade=0.12), 0.85), out(n))
enc(norm(trim(load('abil_reveal'), fade=0.1), 0.6), out('abil_reveal'))

# ---------- jogo e interface ----------
x = norm(trim(load('kill_confirm', True), fade=0.12), 0.8)
for i, semis in enumerate([0, 2, 4, 5, 7]): enc(x, out('kill_%d' % (i + 1)), pitch(x, semis) if semis else None)
enc(norm(trim(load('kill_headshot', True), fade=0.12), 0.75), out('kill_head'))
x = norm(trim(load('hit_body'), fade=0.05), 0.8)
for i, semis in enumerate([0, -0.8, 0.7, -0.4]): enc(x, out('hit_body%d' % i), pitch(x, semis) if semis else None)
x = norm(trim(load('hit_head'), fade=0.06), 0.8); enc(x, out('hit_head0')); enc(x, out('hit_head1'), pitch(x, 0.6))
enc(norm(trim(load('bullet_flyby'), fade=0.05), 0.8), out('flyby0'))
enc(norm(trim(load('ult_ready', True), fade=0.2), 0.75), out('ult_ready'))
enc(norm(trim(load('round_win', True), fade=0.3), 0.75), out('ui_round_win'))
enc(norm(trim(load('round_lose', True), fade=0.3), 0.7), out('ui_round_lose'))
enc(norm(trim(load('round_start', True), fade=0.3), 0.75), out('round_start'))
enc(norm(trim(load('countdown_beep', True), fade=0.03), 0.7), out('ui_beep'))
enc(norm(trim(load('agent_lock', True), fade=0.15), 0.75), out('ui_lock'))
enc(norm(trim(load('spike_beep'), fade=0.03), 0.75), out('spike_beep'))
enc(norm(trim(load('spike_planted', True), fade=0.2), 0.75), out('spike_planted'))
enc(norm(trim(load('spike_defused', True), fade=0.2), 0.75), out('spike_defused'))
enc(norm(trim(load('spike_explode'), fade=0.5), 0.9), out('spike_explode'))
print(len(done), 'sons escritos em', OUT)
for n, a, b in levels: print('nível', n, a, '->', b)
