# Sons da interface (menus, loja, After Hours, fila, passe) e os sons que antes eram sintetizados no código (acertos,
# levar tiro, Faro, Saba, Suzu, Caju e o spray), todos gerados no ElevenLabs (Sound Effects v3, conta do Dinis, plano
# pago: uso comercial permitido). Os pedidos estão em sfx_menufx_prompts.json. Aqui só se escolhe a versão, se corta,
# se iguala o volume e se fazem os loops sem costura; nada é sintetizado.
# Uso: python3 -I tools/sfx_menufx.py <pasta com os .mp3 descarregados> game/assets/sfx
#   cada som vem como <pedido>__<versão>.mp3 (ex.: ui_flip__0.mp3); a escolha e o corte de cada um estão em OUT
import sys, os, subprocess, numpy as np

SRC, DST = sys.argv[1], sys.argv[2]
SR = 44100

def load(name):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', os.path.join(SRC, name + '.mp3'), '-f', 'f32le', '-ac', '1',
                          '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    # filtro de graves a 35 Hz (tira o «ronco» DC das gerações)
    a = np.exp(-2 * np.pi * 35 / SR); y = np.zeros_like(x); px = py = 0.0
    for i in range(len(x)): py = a * (py + x[i] - px); px = x[i]; y[i] = py
    return y

def env_db(x, h=0.002):
    n = max(1, int(SR * h)); m = len(x) // n
    return 20 * np.log10(np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(1) + 1e-14) + 1e-12), n

def onsets(x, rise=12.0, floor=26.0):
    """inícios dos acontecimentos (subidas de >rise dB em 6 ms acima de pico-floor), em segundos"""
    e, n = env_db(x); pk = e.max(); out = []; last = -999
    for i in range(3, len(e)):
        if e[i] > pk - floor and e[i] - e[i - 3] > rise and i - last > 20:
            out.append(max(0, (i - 3) * n) / SR); last = i
    if not out: out = [max(0, int(np.argmax(e > pk - floor)) * n - n) / SR]
    return out

def cut(x, a, b, fi=0.002, fo=0.04):
    i0 = max(0, int(a * SR)); i1 = min(len(x), int(b * SR)) if b else len(x)
    y = x[i0:i1].copy()
    f = min(len(y) // 2, int(fi * SR))
    if f > 0: y[:f] *= np.linspace(0, 1, f)
    g = min(len(y) // 2, int(fo * SR))
    if g > 0: y[-g:] *= np.linspace(1, 0, g) ** 2
    return y

def tail_trim(y, below=50.0, fo=0.04):
    """corta a cauda abaixo de -below dB do pico (com fade curto)"""
    e, n = env_db(y); pk = e.max(); idx = np.where(e > pk - below)[0]
    end = min(len(y), (idx[-1] + 1) * n + int(0.01 * SR)) if len(idx) else len(y)
    return cut(y, 0, end / SR, 0.0, fo)

def loop(y, xf=0.35):
    """loop sem costura: a cauda entra por cima do início (crossfade de potência igual)"""
    k = int(xf * SR); body = y[:-k].copy(); t = np.linspace(0, np.pi / 2, k)
    body[:k] = body[:k] * np.sin(t) + y[-k:] * np.cos(t)
    return body

def loud(y):
    w = int(SR * 0.05)
    if len(y) < w: return 10 * np.log10((y ** 2).mean() + 1e-12)
    return 10 * np.log10(np.convolve(y ** 2, np.ones(w) / w, 'valid').max() + 1e-12)

def soft(y, knee=0.75, ceil=0.97):
    a = np.abs(y); z = y.copy(); o = a > knee
    z[o] = np.sign(y[o]) * (knee + (ceil - knee) * np.tanh((a[o] - knee) / (ceil - knee)))
    return z

def enc(y, name, peak_db, lufs=None):
    """peak_db: pico; lufs (aqui: o mais alto em 50 ms) iguala o volume percebido entre sons do mesmo conjunto,
    com no máximo +6 dB acima do pico normalizado (o excesso passa por um limitador suave)"""
    y = y / (np.abs(y).max() + 1e-9) * 10 ** (peak_db / 20)
    if lufs is not None:
        g = min(6.0, lufs - loud(y))
        y = soft(y * 10 ** (g / 20))
    tmp = '/tmp/_menufx.raw'; y.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp,
                    '-c:a', 'libvorbis', '-q:a', '6', os.path.join(DST, name + '.ogg')], check=True)
    print(name.ljust(24), '%.3f s' % (len(y) / SR), 'pico %.1f dB' % peak_db, 'máx. 50 ms %.1f dB' % loud(y))

def first(src, length, ev=0, pre=0.003, peak=-1.0, name=None, fo=0.03, lufs=None):
    """um só acontecimento: a partir do início n.º ev, com a duração dada"""
    x = load(src); o = onsets(x)[min(ev, len(onsets(x)) - 1)]
    enc(tail_trim(cut(x, o - pre, o + length, fo=fo)), name, peak, lufs)

def span(src, a, b, peak=-1.0, name=None, fo=0.06, lufs=None):
    x = load(src); enc(tail_trim(cut(x, a, b, fo=fo), fo=fo), name, peak, lufs)

# ---------------- interface (uix_*): um conjunto coerente, secos e curtos
first('ui_tap__0', 0.16, name='uix_tap', peak=-1.0, lufs=-17)               # tocar em botões, chips, cartas
first('ui_tick2__2', 0.06, name='uix_tick', peak=-3.0, lufs=-23)            # passar por cima / deslizar / números a subir
first('ui_count__1', 0.05, name='uix_count', peak=-4.0, lufs=-25)           # contador a rolar (um tique digital)
first('ui_confirm__0', 0.30, name='uix_confirm', peak=-1.0, lufs=-15)       # confirmar (duplo clique + baque)
first('ui_back2__2', 0.20, name='uix_back', peak=-1.0, lufs=-17)            # voltar / fechar
span('ui_tab__1', 0.0, 0.28, name='uix_tab', peak=-2.0, lufs=-18)           # trocar de separador
span('ui_mode__1', 0.0, 0.45, name='uix_mode', peak=-1.0, lufs=-14)         # escolher modo (trinco metálico)
span('ui_queue__1', 0.0, 0.95, name='uix_queue', peak=-1.5, lufs=-14)       # começar a procurar
span('ui_found__1', 0.0, 1.30, name='uix_found', peak=-0.5, lufs=-9)       # partida encontrada
span('ui_purchase__0', 0.0, 0.75, name='uix_purchase', peak=-1.0, lufs=-12) # comprar
first('ui_flip__0', 0.30, name='uix_flip0', peak=-1.0, lufs=-15, pre=0.09)  # virar carta (sopro + estalo)
first('ui_flip__1', 0.40, name='uix_flip1', peak=-1.0, lufs=-15, pre=0.06)
span('ui_reveal__1', 0.0, 1.10, name='uix_reveal', peak=-2.0, lufs=-14)     # carta revelada (brilho)
span('ui_reveal_big__0', 0.0, 1.70, name='uix_reveal_big', peak=-1.0, lufs=-9)   # revelação rara (Exclusive/Ultra)
span('ui_tierup__1', 0.0, 1.10, name='uix_tierup', peak=-1.0, lufs=-10)     # escalão do passe / nível
span('ui_error__1', 0.0, 0.42, name='uix_error', peak=-2.0, lufs=-14)       # não dá
span('ui_whoosh__0', 0.0, 0.30, name='uix_whoosh', peak=-4.0, lufs=-20)     # mudar de ecrã / painel a entrar
first('ui_toast__0', 0.26, name='uix_toast', peak=-3.0, lufs=-17)           # aviso a entrar
span('ui_panel__1', 0.0, 0.55, name='uix_panel', peak=-3.0, lufs=-19, fo=0.12)   # painel a abrir (tabela, loja de armas)

# ---------------- acertos e levar tiro (antes tools/sfx_hits.py, sintetizados)
for i, (src, ev) in enumerate([('hitmark_body__1', 0), ('hitmark_body__3', 0), ('hitmark_body__0', 0), ('hitmark_body__2', 0)]):
    first(src, 0.10, ev, name='hitmark_body%d' % i, peak=-1.8, fo=0.03, lufs=-15)
first('hitmark_head__1', 0.30, name='hitmark_head0', peak=-1.5, fo=0.08, lufs=-13)
first('hitmark_head__2', 0.30, name='hitmark_head1', peak=-1.5, fo=0.08, lufs=-13)
first('hitmark_abil__1', 0.12, name='hitmark_abil', peak=-2.5)
for i, src in enumerate(['hurt_hit__1', 'hurt_hit__2', 'hurt_hit__0']):
    first(src, 0.20, name='hurt_hit%d' % i, peak=-0.8, fo=0.05, lufs=-13)

# ---------------- Faro e Saba (antes tools/sfx_faro_saba.py)
span('abil_faro_horn__0', 0.0, 2.40, name='abil_faro_horn', peak=-0.9, fo=0.4)
span('abil_faro_gust__1', 0.0, 1.28, name='abil_faro_gust', peak=-1.2, fo=0.25)
span('abil_faro_lamp__0', 0.0, 0.80, name='abil_faro_lamp', peak=-1.8, fo=0.15)
x = load('abil_saba_swarm_loop__1'); y = loop(cut(x, 0.3, 4.65, 0.0, 0.0))
y = y / (np.sqrt((y ** 2).mean()) + 1e-9) * 10 ** (-25.4 / 20)          # -25 dBFS RMS como os outros contínuos
enc(y, 'abil_saba_swarm_loop', 20 * np.log10(np.abs(y).max()))
span('abil_saba_sting__1', 0.0, 0.62, name='abil_saba_sting', peak=-1.0, fo=0.12)
span('abil_saba_release__1', 0.0, 1.10, name='abil_saba_release', peak=-1.4, fo=0.25)
span('abil_saba_queen__1', 0.0, 2.20, name='abil_saba_queen', peak=-1.3, fo=0.4)

# ---------------- Suzu e Caju (antes tools/sfx_suzu_caju.py)
span('abil_suzu_bell__1', 0.0, 1.80, name='abil_suzu_bell', peak=-1.2, fo=0.5)
span('abil_suzu_toll__1', 0.0, 5.00, name='abil_suzu_toll', peak=-0.7, fo=1.0)
span('abil_suzu_gravel__0', 0.0, 0.45, name='abil_suzu_gravel', peak=-1.7, fo=0.08)
span('abil_suzu_charm__0', 0.0, 0.88, name='abil_suzu_charm', peak=-2.5, fo=0.2)
span('abil_caju_kick__0', 0.0, 0.60, name='abil_caju_kick', peak=-1.0, fo=0.08)
span('abil_caju_hit__1', 0.0, 0.68, name='abil_caju_hit', peak=-1.0, fo=0.12)
span('abil_caju_slide__0', 0.0, 0.48, name='abil_caju_slide', peak=-1.4, fo=0.1)
span('abil_caju_sand__1', 0.0, 0.68, name='abil_caju_sand', peak=-2.5, fo=0.15)
span('abil_caju_roda__0', 0.0, 2.20, name='abil_caju_roda', peak=-0.7, fo=0.3)

# ---------------- spray (antes tools/sfx_spray.py)
span('spray__0', 0.0, 1.0, name='spray', peak=-3.4, fo=0.15)
