# Sons do banner de kill por coleção de skin (como as skins premium: cada kill da ronda soa mais alto e mais cheio).
# Entrada: pasta com kb_<col>__<v>.wav, kb_<col>_hs__<v>.wav e kb_<col>_ace__<v>.wav (gerados no ElevenLabs).
#   kills 1–4: o mesmo toque a subir (0, +2, +4, +7 meios-tons), o 4.º com uma camada uma oitava acima;
#   kill 5 (equipa inteira): o final próprio da coleção; headshot: acento curto próprio.
# Uso: python3 -I tools/sfx_killbanner.py <pasta> game/assets/sfx [colecao,colecao...]
import sys, os, json, subprocess
import numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100
PICK = json.load(open(os.path.join(SRC, '..', 'best.json'))) if os.path.exists(os.path.join(SRC, '..', 'best.json')) else {}

def load(p):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(b, np.float32).astype(np.float64)

def trim(x, below=48.0, fade=0.06):
    """corta o silêncio do início e a cauda abaixo de -48 dB do pico, com fade curto no fim"""
    h = int(SR * 0.005); m = len(x) // h
    e = 20 * np.log10(np.sqrt((x[:m * h].reshape(m, h) ** 2).mean(1) + 1e-12) + 1e-9)
    pk = e.max(); on = np.where(e > pk - below)[0]
    a = max(0, on[0] * h - h); b = min(len(x), (on[-1] + 1) * h)
    y = x[a:b].copy(); n = min(len(y) // 3, int(fade * SR))
    y[-n:] *= np.linspace(1, 0, n) ** 2
    y[:32] *= np.linspace(0, 1, 32)
    return y

def shift(x, semis):
    """tom acima por reamostragem (como acelerar a fita): mais agudo e mais curto"""
    r = 2 ** (semis / 12)
    t = np.arange(0, len(x) - 1, r)
    return np.interp(t, np.arange(len(x)), x)

def soft(y, knee=0.7, ceil=0.97):
    a = np.abs(y); z = y.copy(); o = a > knee
    z[o] = np.sign(y[o]) * (knee + (ceil - knee) * np.tanh((a[o] - knee) / (ceil - knee)))
    return z

def write(x, name):
    tmp = '/tmp/_kb.raw'; x.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp,
                    '-c:a', 'libvorbis', '-q:a', '5', os.path.join(OUT, name + '.ogg')], check=True)

def loud(x):
    w = int(SR * 0.05)
    if len(x) < w: return 10 * np.log10((x ** 2).mean() + 1e-12)
    return 10 * np.log10(np.convolve(x ** 2, np.ones(w) / w, 'valid').max() + 1e-12)

def enc(x, name, tgt):
    """volume: o mais alto em 50 ms fica em tgt dBFS (igual para todas as coleções), com limitador suave"""
    g = tgt - loud(x)
    y = soft(x * 10 ** (g / 20))
    write(y, name)
    return round(loud(y), 1)

def pick(base):
    v = PICK.get(base, base + '__0').split('__')[-1]
    return load(os.path.join(SRC, f'{base}__{v}.wav'))

rep = []
COLS = sys.argv[3].split(',') if len(sys.argv) > 3 else ['synth']
for col in COLS:
    base = trim(pick(f'kb_{col}'))
    for k, semis in enumerate([0, 2, 4, 7], start=1):
        y = shift(base, semis)
        if k == 4:   # 4.º kill: mais cheio, com o mesmo toque uma oitava acima por baixo
            up = shift(base, semis + 12); z = np.zeros(max(len(y), len(up))); z[:len(y)] += y; z[:len(up)] += up * 0.35; y = z
        rep.append((f'kb_{col}_{k}', enc(y, f'kb_{col}_{k}', -11.0 + 0.5 * k)))
    rep.append((f'kb_{col}_5', enc(trim(pick(f'kb_{col}_ace'), below=54, fade=0.25), f'kb_{col}_5', -8.5)))
    rep.append((f'kb_{col}_hs', enc(trim(pick(f'kb_{col}_hs'), below=45, fade=0.04), f'kb_{col}_hs', -12.0)))
for n, l in rep: print(n.ljust(18), l)
