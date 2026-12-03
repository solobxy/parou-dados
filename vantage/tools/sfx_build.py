# Sons do jogo a partir de gravações reais CC0 do freesound.org (pré-visualizações HQ): só corte de cada evento,
# mono, filtro de graves (60 Hz), normalização de pico, entrada/saída curtas. Nada é sintetizado.
# Uso: python3 -I tools/sfx_build.py <pasta com os .ogg descarregados> game/assets/sfx
# (os nomes dos ficheiros de origem e os ids do freesound estão em SOURCES e em game/assets/sfx/CREDITS.txt)
import sys, os, subprocess, numpy as np
SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100

SOURCES = {  # ficheiro: (id freesound, título, autor)
    'rl_rifle': (815879, 'Assault Rifle Reload', 'qubodup'),
    'rl_pistol': (396331, '1911 Reload', 'nioczkus'),
    'rl_pistol2': (812532, 'Handgun clip change', 'CoalescenceGames'),
    'rl_smg': (593888, 'MP5_Reload.wav', 'coolabc'),
    'rl_shells': (660975, 'load_gun_slow.ogg', 'mchrpt'),
    'rl_pump': (370344, 'Pump Action Shotgun Cycle', 'Zott820'),
    'rl_bolt': (267895, 'Mosin Nagant Bolt (fast).wav', 'rammbostein'),
    'eq_pistol': (677159, '22lr revolver handling clicking foley', 'serotonin--deprived'),
    'eq_rifle': (725403, 'A rifle being moved around and handled w/ magazine removals', 'serotonin--deprived'),
    'kn_swing': (389690, 'Small Knife Whoosh.wav', 'Shamewap'),
    'kn_swing2': (475136, 'FX - Swoosh - Knife (High Pitch)', 'bolkmar'),
    'kn_hit': (411743, 'Knife Stab.wav', 'neilsher'),
    'kn_hit2': (179222, 'Knife Stab.wav', 'Mixedupmoviestuff'),
    'kn_draw': (466216, 'UnsheathingSmallKnife.wav', 'Harrisando'),
    'casings': (318964, 'Bouncing Shell Casings (Various Sizes)', 'GryffDavid'),
    'casings2': (210102, 'Brass bullet shell casing drop onto concrete, multiple takes', 'GrayJoy'),
    'flyby': (855248, 'Real Bullet Flyby Sound', 'qubodup'),
    'impacts': (144444, 'bullet impacts', 'pushkin'),
    'body': (138480, 'Bullet Blood 3', 'JustInvoke'),
    'body2': (423301, 'VisceralBulletImpacts.wav', 'u1769092'),
    'head1': (699699, 'Skull Shot', 'magnuswaker'),
    'head2': (511194, 'Headshot.wav', 'Pablobd'),
    'head3': (660769, 'Headshot sound', 'MadPanCake'),
    'steps': (816019, 'FPS Footsteps Loop', 'qubodup'),
    'steps2': (521590, 'Hiking Boot Footsteps on Stone', 'Fission9'),
    'ab_smoke': (551429, 'Gas Grenade.wav', 'Themiwa100'),
    'ab_flash': (737326, 'Flashbang', 'modusmogulus'),
    'ab_boom': (136765, 'Explode001', 'mitchelk'),
    'ab_teleport': (735062, 'Fast Warp In', 'GammaGool'),
    'ab_reveal': (539957, 'Sonar Ping', 'SamsterBirdies'),
    'ab_zap': (136542, 'ELECTRIC_ZAP_001.wav', 'JoelAudio'),
    'ab_throw': (346373, 'Throwing / Whip Effect', 'denao270'),
    'bf_click': (431533, 'Ballisong Click', 'supersound23'),
    'bf_flips': (853769, 'Butterfly Knife', 'funkyboiii123'),
    'bf_flip2': (762996, 'butterfly knife_2', 'ZACK989'),
    'sw_draw': (581594, 'Sword draw unsheathe', 'SamsterBirdies'),
    'fx_crystal': (639429, 'Crystal Twinkle', 'LaurenPonder'),
    'fx_fire': (260554, 'Basic Fire whoosh', 'LookIMadeAThing'),
    'fx_elec': (556717, 'Electricity Sound', 'NachtmahrTV'),
    'fx_ice': (342546, 'Ice cracking', 'timbreknight'),
    'fx_gleam': (351408, 'GLEAM-GLOW-SFX-CHIME.wav', 'newagesoup'),
}

def load(name):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', os.path.join(SRC, name + '.ogg'), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).copy()
    # graves inaudíveis fora (vento, mesa): passa-alto simples de 1.ª ordem a 60 Hz
    a = np.exp(-2 * np.pi * 60 / SR); y = np.zeros_like(x); px = 0.0; py = 0.0
    for i in range(len(x)): py = a * (py + x[i] - px); px = x[i]; y[i] = py
    return y

def env_segments(x, thr_db=-30, gap=0.08, minlen=0.04):
    n = int(SR * 0.01); m = len(x) // n
    e = np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(1) + 1e-12); db = 20 * np.log10(e / (e.max() + 1e-9))
    on = db > thr_db; segs = []; i = 0
    while i < m:
        if on[i]:
            j = i; last = i
            while j < m and (on[j] or (j - last) * n / SR < gap):
                if on[j]: last = j
                j += 1
            if (last - i + 1) * n / SR >= minlen: segs.append((i * n / SR, (last + 1) * n / SR))
            i = j
        else: i += 1
    return segs

def cut(x, a, b, fade_out=0.04, pre=0.006, peak=0.89):
    i0 = max(0, int((a - pre) * SR)); i1 = min(len(x), int(b * SR))
    y = x[i0:i1].copy()
    fi = int(0.004 * SR); y[:fi] *= np.linspace(0, 1, fi)
    fo = min(len(y) // 2, int(fade_out * SR)); y[-fo:] *= np.linspace(1, 0, fo) ** 1.5
    return y / (np.abs(y).max() + 1e-9) * peak

def enc(y, name, q=5):
    tmp = '/tmp/_sfx.raw'; y.astype(np.float32).tofile(tmp)
    subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', tmp, '-c:a', 'libvorbis', '-q:a', str(q), os.path.join(OUT, name + '.ogg')], check=True)
    print('ok', name, '%.2fs' % (len(y) / SR))

def events(name, n, maxlen=0.45, minlen=0.05, skip=0, thr=-30, tail=0.12):
    x = load(name)
    segs = [s for s in env_segments(x, thr) if minlen <= s[1] - s[0] <= maxlen][skip:skip + n]
    return [cut(x, a, min(b + tail, a + maxlen + tail)) for a, b in segs]

# passos: 8 do loop de FPS + 4 de botas em pedra
st = events('steps', 8, maxlen=0.25, tail=0.06) + events('steps2', 4, maxlen=0.2, tail=0.06)
for i, y in enumerate(st): enc(y * (0.8 if i >= 8 else 1.0), 'fs_step%d' % i)

# recargas por tipo de arma: tirar (início) e meter + armar (fim)
x = load('rl_rifle');   enc(cut(x, 0.0, 0.48), 'rl_rifle_out'); enc(cut(x, 0.55, 1.87, 0.1), 'rl_rifle_in')
x = load('rl_pistol');  enc(cut(x, 0.0, 0.23), 'rl_pistol_out'); enc(cut(x, 0.25, 1.0, 0.08), 'rl_pistol_in')
x = load('rl_pistol2'); enc(cut(x, 0.8, 1.5, 0.08), 'rl_pistol_slide')
x = load('rl_smg');     enc(cut(x, 0.0, 0.55), 'rl_smg_out'); enc(cut(x, 0.9, 2.42, 0.1), 'rl_smg_in')
x = load('rl_shells');  enc(cut(x, 0.5, 1.15, 0.08), 'rl_shotgun_out')
x = load('rl_pump');    enc(cut(x, 0.0, 0.7, 0.1), 'rl_shotgun_in')
x = load('rl_bolt');    enc(cut(x, 1.1, 1.86, 0.06), 'rl_sniper_out'); enc(cut(x, 1.86, 2.6, 0.12), 'rl_sniper_in')

# sacar a arma
x = load('eq_pistol');  enc(cut(x, 0.2, 0.7, 0.1), 'eq_pistol')
x = load('eq_rifle');   enc(cut(x, 0.6, 1.15, 0.1), 'eq_rifle')
x = load('kn_draw');    enc(cut(x, 0.0, 0.9, 0.2), 'eq_knife')

# faca: golpe no ar e a acertar
x = load('kn_swing2');  enc(cut(x, 0.1, 0.42, 0.08), 'kn_swing0')
x = load('kn_swing');   enc(cut(x, 0.42, 0.75, 0.08), 'kn_swing1')
x = load('kn_hit');     enc(cut(x, 0.25, 0.8, 0.1), 'kn_hit0')
x = load('kn_hit2');    enc(cut(x, 0.12, 0.5, 0.08), 'kn_hit1')

# cápsulas a cair, bala a passar perto, impactos nas paredes
for i, y in enumerate(events('casings', 5, maxlen=0.4, minlen=0.05, thr=-28) + events('casings2', 3, maxlen=0.45, minlen=0.08, thr=-26)):
    enc(y * 0.9, 'casing%d' % i)
x = load('flyby');      enc(cut(x, 0.0, 0.08, 0.02), 'flyby0')
for i, y in enumerate(events('impacts', 6, maxlen=0.35, minlen=0.05, thr=-26)): enc(y, 'impact%d' % i)

# acertar no corpo e na cabeça (confirmação para quem dispara)
x = load('body');       enc(cut(x, 0.0, 0.15, 0.03), 'hit_body0')
for i, y in enumerate(events('body2', 3, maxlen=0.3, minlen=0.05)): enc(y, 'hit_body%d' % (i + 1))
x = load('head3');      enc(cut(x, 0.0, 0.3, 0.08), 'hit_head0')
x = load('head2');      enc(cut(x, 0.03, 0.5, 0.1), 'hit_head1')

# habilidades (gravações reais: gás, flash, explosão, choque elétrico, arremesso)
x = load('ab_smoke');   enc(cut(x, 0.0, 3.2, 1.2), 'abil_smoke')
x = load('ab_flash');   enc(cut(x, 0.0, 1.95, 0.6), 'abil_flash')
x = load('ab_boom');    enc(cut(x, 0.0, 3.3, 1.0), 'abil_boom')
x = load('ab_teleport'); enc(cut(x, 0.08, 0.75, 0.15), 'abil_teleport')
x = load('ab_reveal');  enc(cut(x, 0.0, 1.6, 0.5), 'abil_reveal')
x = load('ab_zap');     enc(cut(x, 0.0, 0.74, 0.15), 'abil_beam')
x = load('ab_throw');   enc(cut(x, 0.07, 0.3, 0.06), 'abil_cast')

# facas: canivete borboleta (estalos do fecho, voltas), karambit (lâmina a sair), efeito de cada skin
for i, y in enumerate(events('bf_click', 3, maxlen=0.25, minlen=0.03, tail=0.08)): enc(y, 'bf_click%d' % i)
for i, y in enumerate(events('bf_flips', 5, maxlen=0.2, minlen=0.03, skip=2, tail=0.06)): enc(y * 0.85, 'bf_flip%d' % i)
x = load('bf_flip2');   enc(cut(x, 0.28, 0.98, 0.1), 'bf_open')
x = load('sw_draw');    enc(cut(x, 0.28, 1.25, 0.25), 'kr_draw')
x = load('fx_crystal'); enc(cut(x, 0.15, 2.4, 0.8, peak=0.6), 'kfx_crystal')
x = load('fx_fire');    enc(cut(x, 0.0, 1.4, 0.5, peak=0.6), 'kfx_fire')
x = load('fx_elec');    enc(cut(x, 0.12, 1.1, 0.25, peak=0.55), 'kfx_elec')
x = load('fx_ice');     enc(cut(x, 2.25, 2.85, 0.15, peak=0.6), 'kfx_ice')
x = load('fx_gleam');   enc(cut(x, 1.25, 3.45, 0.8, peak=0.6), 'kfx_gleam')

with open(os.path.join(OUT, 'CREDITS_freesound.txt'), 'w') as f:
    f.write('Gravações reais CC0 1.0 do freesound.org (cortadas e normalizadas por tools/sfx_build.py):\n')
    for k, (sid, title, user) in SOURCES.items():
        f.write('  - %s: "%s" by %s, https://freesound.org/s/%d/ (CC0 1.0)\n' % (k, title, user, sid))
