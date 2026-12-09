# Sons de skin por coleção (sacar/inspecionar, abate final e camada por cima do tiro), com as mesmas regras do
# sfx_eleven.py: corta o silêncio, normaliza pelo pico e garante um volume mínimo de -15 dBFS (o mais alto em 50 ms).
# Entrada: pasta com skin_<col>_equip__<v>.wav, skin_<col>_kill__<v>.wav e skin_<col>_layer__<v>.wav (ElevenLabs).
# Uso: python3 -I tools/sfx_skins.py <pasta> game/assets/sfx colecao[,colecao...] [versao=0]
import sys, os, subprocess, numpy as np

SRC, OUT, COLS = sys.argv[1], sys.argv[2], sys.argv[3].split(',')
VER = sys.argv[4] if len(sys.argv) > 4 else '0'
SR = 44100
FLOOR = -15.0

def load(name, stereo=False):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', os.path.join(SRC, f'{name}__{VER}.wav'), '-f', 'f32le',
                          '-ac', '2' if stereo else '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).copy()
    return x.reshape(-1, 2) if stereo else x

def mono(x): return x if x.ndim == 1 else x.mean(1)

def trim(x, lead_db=-26, tail_db=-52, fade=0.04, pre=0.003):
    m = np.abs(mono(x)); pk = m.max() + 1e-9
    a = max(0, int(np.argmax(m > pk * 10 ** (lead_db / 20))) - int(pre * SR))
    idx = np.nonzero(m > pk * 10 ** (tail_db / 20))[0]
    b = min(len(m), (idx[-1] if len(idx) else len(m)) + int(fade * SR))
    y = x[a:b].copy(); f = min(int(fade * SR), len(y) // 3)
    if f > 0:
        r = np.linspace(1, 0, f) ** 2
        y[-f:] *= r[:, None] if y.ndim == 2 else r
    return y

def norm(x, peak): return x / (np.abs(x).max() + 1e-9) * peak

def soft(y, knee=0.7, ceil=0.97):
    a = np.abs(y); z = y.copy(); o = a > knee
    z[o] = np.sign(y[o]) * (knee + (ceil - knee) * np.tanh((a[o] - knee) / (ceil - knee)))
    return z

def loud(x):
    m = mono(x).astype(np.float64); w = int(SR * 0.05)
    if len(m) < w: return 10 * np.log10((m ** 2).mean() + 1e-12)
    return 10 * np.log10(np.convolve(m ** 2, np.ones(w) / w, 'valid').max() + 1e-12)

def enc(x, name):
    g = FLOOR - loud(x)
    if g > 0.5: x = soft(x * 10 ** (min(10.0, g) / 20))
    tmp = '/tmp/_skin.raw'; x.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2' if x.ndim == 2 else '1',
                    '-i', tmp, '-c:a', 'libvorbis', '-q:a', '5', os.path.join(OUT, name + '.ogg')], check=True)
    print(name.ljust(24), round(len(x) / SR, 2), 's', round(loud(x), 1), 'dB')

for col in COLS:
    enc(norm(trim(load(f'skin_{col}_equip', True), fade=0.2), 0.7), f'skin_{col}_equip')
    enc(norm(trim(load(f'skin_{col}_kill', True), fade=0.2), 0.8), f'skin_{col}_kill')
    enc(norm(trim(load(f'skin_{col}_layer'), fade=0.08), 0.7), f'skin_{col}_layer')
