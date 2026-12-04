# Corta o ficheiro de cada agente nas 19 falas, usando o alinhamento palavra a palavra (words/<agente>.json)
# e a energia do som para afinar o início e o fim. Saída: cut/<agente>__<chave>.wav (mono 44,1 kHz)
import json, sys, os, wave, subprocess
import numpy as np
from lines import KEYS, V
SR = 44100

def load(p):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(b, np.float32).astype(np.float64)

def wr(p, y):
    y = np.clip(y, -1, 1)
    w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((y * 32767).astype('<i2').tobytes()); w.close()

OUT = os.environ.get('VO_OUT', 'ogg')
def enc(y, path, tgt=-16.0):
    """volume igual em todas as falas: o mais alto em 300 ms fica em -16 dBFS RMS, pico limitado a -1 dB"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    w = int(SR * 0.3)
    p = np.convolve(y ** 2, np.ones(w) / w, 'valid').max() if len(y) > w else (y ** 2).mean()
    g = 10 ** ((tgt - 10 * np.log10(p + 1e-12)) / 20)
    z = y * g
    a = np.abs(z); knee = 0.75; ceil = 0.89
    o = a > knee; z[o] = np.sign(z[o]) * (knee + (ceil - knee) * np.tanh((a[o] - knee) / (ceil - knee)))
    tmp = '/tmp/_vo.raw'; z.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp,
                    '-c:a', 'libvorbis', '-q:a', '4', path], check=True)

def groups(words):
    """divide em falas pelos marcadores [long pause]; devolve (início da 1.ª palavra falada, fim da última, limite seguinte)"""
    out, cur = [], []
    ws = words['words']
    i = 0
    while i < len(ws):
        t = ws[i]['text']
        if t.startswith('[long'):
            if cur: out.append(cur); cur = []
            i += 2 if i + 1 < len(ws) and ws[i + 1]['text'].startswith('pause]') else 1
            continue
        if ws[i].get('type') == 'word': cur.append(ws[i])
        i += 1
    if cur: out.append(cur)
    res = []
    for g in out:
        spoken = [w for w in g if not w['text'].startswith('[') and not w['text'].endswith(']')]
        tags = [w for w in g if w['text'].startswith('[') or w['text'].endswith(']')]
        a = (spoken[0] if spoken else g[0])['start']
        # um tag não-verbal ([sighs], [gasps], [groans], [laughs]) é som que faz parte da fala
        if tags and any(k in tags[0]['text'] for k in ('sigh', 'gasp', 'groan', 'laugh', 'pained')): a = tags[0]['start']
        res.append([a, g[-1]['end']])
    return res

def cut(agent, src):
    x = load(src)
    words = json.load(open(f'words/{agent}.json'))
    gs = groups(words)
    if len(gs) != len(KEYS):
        print(agent, 'ERRO: falas', len(gs), '!=', len(KEYS)); return False
    h = int(SR * 0.01); m = len(x) // h
    e = 20 * np.log10(np.sqrt((x[:m * h].reshape(m, h) ** 2).mean(1) + 1e-12) + 1e-9)
    floor = np.percentile(e, 99) - 40
    os.makedirs('cut', exist_ok=True)
    for k, (a, b) in enumerate(gs):
        lo = gs[k - 1][1] if k else 0.0          # não invadir a fala anterior
        hi = gs[k + 1][0] if k + 1 < len(gs) else len(x) / SR
        # procurar a primeira e a última janela com voz entre os limites
        i0, i1 = int(max(lo, a - 0.35) * 100), int(min(hi, b + 0.6) * 100)
        act = np.where(e[i0:i1] > floor)[0]
        if len(act) == 0: s0, s1 = a, b
        else: s0, s1 = (i0 + act[0]) / 100, (i0 + act[-1] + 1) / 100
        # cauda: acaba na última janela a menos de 30 dB do pico da própria fala (corta respirações longas)
        j0, j1 = int(s0 * 100), int(s1 * 100)
        if j1 > j0 + 5:
            seg = e[j0:j1]; strong = np.where(seg > max(floor, seg.max() - 30))[0]
            s1 = (j0 + strong[-1] + 1) / 100
        cap = 2.6 if KEYS[k] == 'death' else 4.2
        s0 = max(lo, s0 - 0.04); s1 = min(hi, s1 + 0.15, s0 + cap)
        y = x[int(s0 * SR):int(s1 * SR)].copy()
        n = min(len(y) // 4, int(0.012 * SR)); y[:n] *= np.linspace(0, 1, n)
        n = min(len(y) // 4, int(0.06 * SR)); y[-n:] *= np.linspace(1, 0, n)
        wr(f'cut/{agent}__{KEYS[k]}.wav', y)
        enc(y, f'{OUT}/vo_{agent}_{KEYS[k]}.ogg')
        print(f'{agent:8s} {KEYS[k]:10s} {s1 - s0:5.2f}s  {V[agent][2][k]}')
    return True

if __name__ == '__main__':
    for a in sys.argv[1:]: cut(a, f'raw/{a}_0.mp3')
