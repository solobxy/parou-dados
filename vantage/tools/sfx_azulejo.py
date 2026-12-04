# Sons da coleção «Azulejo» (ElevenLabs Sound Effects v3, conta do Dinis, uso comercial permitido): sacar (azulejos
# a encaixar e um sino de porcelana), inspecionar (brilho de vidro), camada do tiro (um «tim» de porcelana),
# abate (porcelana a partir com um sino grave por baixo), recarga (o carregador a partir e o novo a montar) e o
# banner de kill (o mesmo sino a subir de tom nos kills 1 a 4, um final próprio no 5 e um acento no headshot).
# Uso: python3 -I tools/sfx_azulejo.py <pasta com os .mp3> game/assets/sfx
import sys, os, subprocess, numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100
PICK = {'equip': 'equip_a', 'inspect': 'insp_a', 'layer': 'layer_a', 'kill': 'kill_b', 'bell': 'kb_c',
        'kb': 'kb_b', 'ace': 'ace_a', 'hs': 'kb_d', 'shatter': 'kill_d', 'rlin': 'rlin_a'}

def load(k):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', os.path.join(SRC, PICK[k] + '.mp3'), '-f', 'f32le', '-ac', '1',
                          '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)

def trim(x, below=48.0, fade=0.06, lead=0.004, maxlen=None):
    h = int(SR * 0.005); m = len(x) // h
    e = 20 * np.log10(np.sqrt((x[:m * h].reshape(m, h) ** 2).mean(1) + 1e-12) + 1e-9)
    on = np.where(e > e.max() - below)[0]
    a = max(0, on[0] * h - int(lead * SR)); b = min(len(x), (on[-1] + 1) * h)
    if maxlen: b = min(b, a + int(maxlen * SR))
    y = x[a:b].copy(); n = min(len(y) // 3, int(fade * SR))
    y[-n:] *= np.linspace(1, 0, n) ** 2; y[:32] *= np.linspace(0, 1, 32)
    return y

def shift(x, semis):
    r = 2 ** (semis / 12); t = np.arange(0, len(x) - 1, r)
    return np.interp(t, np.arange(len(x)), x)

def mix(*parts):
    n = max(int(o * SR) + len(p) for p, o, g in parts); y = np.zeros(n)
    for p, o, g in parts: y[int(o * SR):int(o * SR) + len(p)] += p / (np.abs(p).max() + 1e-9) * g
    return y

def soft(y, knee=0.7, ceil=0.97):
    a = np.abs(y); z = y.copy(); o = a > knee
    z[o] = np.sign(y[o]) * (knee + (ceil - knee) * np.tanh((a[o] - knee) / (ceil - knee)))
    return z

def loud(x):
    w = int(SR * 0.05)
    return 10 * np.log10(np.convolve(x ** 2, np.ones(w) / w, 'valid').max() + 1e-12) if len(x) > w else 10 * np.log10((x ** 2).mean() + 1e-12)

def enc(x, name, tgt, af=None):
    y = soft(x * 10 ** ((tgt - loud(x)) / 20))
    tmp = '/tmp/_azu.raw'; y.astype(np.float32).tofile(tmp)
    cmd = ['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp]
    if af: cmd += ['-af', af]
    subprocess.run(cmd + ['-c:a', 'libvorbis', '-q:a', '5', os.path.join(OUT, name + '.ogg')], check=True)
    print(f'{name:22s} {len(y) / SR:.2f} s  {loud(y):.1f} dB')

enc(trim(load('equip'), below=50, fade=0.25), 'skin_azulejo_equip', -13.0)
enc(trim(load('inspect'), below=46, fade=0.3), 'skin_azulejo_inspect', -16.0)
enc(trim(load('layer'), below=40, fade=0.08, maxlen=0.36), 'skin_azulejo_layer', -15.0, 'highpass=f=500')
# abate: porcelana a partir (muito aguda) + o sino uma quarta abaixo para dar corpo
enc(mix((trim(load('kill'), below=50, fade=0.3), 0.0, 1.0), (trim(shift(load('bell'), -5), below=50, fade=0.4), 0.03, 0.55)),
    'skin_azulejo_kill', -11.0)
# recarga: o carregador vazio parte-se (porcelana curta) e o novo monta-se (cacos a juntar e o encaixe)
enc(trim(load('shatter'), below=40, fade=0.15, maxlen=0.45), 'rl_azulejo_out', -14.0, 'highpass=f=300')
enc(trim(load('rlin'), below=46, fade=0.12), 'rl_azulejo_in', -13.0)
# banner: kills 1–4 o mesmo sino a subir (0, +2, +4, +7), o 4.º com a oitava por baixo; 5 o final; headshot curto
base = trim(load('kb'), below=48, fade=0.06)
for k, semis in enumerate([0, 2, 4, 7], start=1):
    y = shift(base, semis)
    if k == 4:
        up = shift(base, semis + 12); z = np.zeros(max(len(y), len(up))); z[:len(y)] += y; z[:len(up)] += up * 0.35; y = z
    enc(y, f'kb_azulejo_{k}', -11.0 + 0.5 * k)
enc(trim(load('ace'), below=54, fade=0.25), 'kb_azulejo_5', -8.5)
enc(trim(load('hs'), below=45, fade=0.04, maxlen=0.35), 'kb_azulejo_hs', -12.0)
