# Sons das habilidades dos 7 agentes do elenco de 20 (ElevenLabs Sound Effects v3, plano pago: uso comercial permitido).
# Só prepara os ficheiros gerados: corta o silêncio do início e do fim, iguala o volume (o mais alto em 50 ms a -15 dBFS,
# como os outros abil_* em sfx_eleven.py) e grava em ogg. Pedidos (prompts) em sfx_eleven_prompts.json (agents20).
# Uso: python3 -I tools/sfx_agents20.py <pasta com <nome>.mp3> <pasta sfx do jogo>
import sys, os, subprocess, numpy as np
SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100
NAMES = ['zeca_card', 'zeca_vanish', 'zeca_curtain', 'tala_net', 'tala_fireflies', 'tala_hunters', 'demir_jam', 'demir_blackout',
         'zorya_well', 'zorya_nova', 'zorya_divide', 'thuy_wave', 'thuy_bubble', 'halmi_turret', 'halmi_lockdown', 'halmi_bot',
         'tapio_ice', 'tapio_net', 'tapio_bind']
MAXLEN = {'halmi_turret': 0.45, 'zeca_card': 1.2, 'demir_jam': 1.6}     # segundos (cortar caudas compridas)
for n in NAMES:
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', os.path.join(SRC, n + '.mp3'), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    a = np.abs(x); pk = a.max() + 1e-9
    i0 = max(0, int(np.argmax(a > pk * 10 ** (-30 / 20))) - int(0.004 * SR))
    idx = np.nonzero(a > pk * 10 ** (-50 / 20))[0]; i1 = (idx[-1] if len(idx) else len(x)) + int(0.05 * SR)
    y = x[i0:i1]
    if n in MAXLEN: y = y[:int(MAXLEN[n] * SR)]
    f = min(int(0.06 * SR), len(y) // 3); y[-f:] *= np.linspace(1, 0, f) ** 2
    w = int(0.05 * SR); p = np.convolve(y ** 2, np.ones(w) / w, 'valid').max() if len(y) > w else (y ** 2).mean()
    y = y * 10 ** ((-15.0 - 10 * np.log10(p + 1e-12)) / 20)
    y = np.clip(y, -0.97, 0.97)
    tmp = '/tmp/_a20sfx.raw'; y.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp, '-c:a', 'libvorbis', '-q:a', '5', os.path.join(OUT, f'abil_{n}.ogg')], check=True)
    print('abil_' + n, round(len(y) / SR, 2), 's')
