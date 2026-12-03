# Mistura gravações reais CC0 (VSCO 2 CE: glockenspiel, xilofone, tímpanos, prato; Kenney: knifeSlice, metalClick)
# em sons de kill por nível. Só corte, alinhamento, volume e fade: nada é sintetizado.
import subprocess, numpy as np, sys, os
SR = 44100
P = '/home/claude/sgossner/vsco-2-ce/Percussion/'
K = '/home/claude/parou-dados/vantage/game/assets/sfx/'
OUT = sys.argv[1]
def load(p):
    raw = subprocess.run(['ffmpeg','-v','quiet','-i',p,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).copy()
    a = np.abs(x); on = np.argmax(a > a.max()*0.08)
    x = x[max(0, on-40):]           # alinhar o ataque ao início
    return x / (a.max() + 1e-9)     # pico 1.0
def mix(layers, dur, fade):
    out = np.zeros(int(SR*dur), np.float32)
    for x, ms, db in layers:
        o = int(SR*ms/1000); g = 10**(db/20)
        n = min(len(x), len(out)-o)
        if n > 0: out[o:o+n] += x[:n]*g
    f = int(SR*fade); out[-f:] *= np.linspace(1, 0, f)**2
    out /= np.abs(out).max() / 0.89  # pico -1 dBFS
    return out
def save(name, y):
    wav = OUT + '/' + name + '.raw'
    y.astype(np.float32).tofile(wav)
    subprocess.run(['ffmpeg','-v','quiet','-y','-f','f32le','-ar',str(SR),'-ac','1','-i',wav,'-c:a','libvorbis','-q:a','6',K+name+'.ogg'],check=True)
    os.remove(wav)
g = {n: load(P+'Glock/glock_medium_%s.wav' % n) for n in ['G5','C6','G6','C7']}
xC7 = load(P+'Xylo/Xylo_Medium_C7_ff_01_far.wav'); xG6 = load(P+'Xylo/Xylo_Medium_G6_ff_01_far.wav')
t4 = load(P+'Timpani/Timpani4_Hit_v4_rr1_Sum.wav'); t5 = load(P+'Timpani/Timpani5_Hit_v4_rr1_Sum.wav'); t2 = load(P+'Timpani/Timpani2_Hit_v4_rr1_Sum.wav')
cr = load(P+'cymbal-crashshort_v1.wav')
sl = load(K+'knifeSlice.ogg'); mc = load(K+'metalClick.ogg')[:int(0.07*SR)]; mc[-600:] *= np.linspace(1,0,600)
# kill 1..4: nota a subir + batida grave + "shink" metálico
save('kill_1', mix([(g['G5'],0,0),(t4,0,-9),(sl,0,-15)], 1.1, 0.5))
save('kill_2', mix([(g['C6'],0,0),(g['G5'],0,-12),(t4,0,-8),(sl,0,-14)], 1.1, 0.5))
save('kill_3', mix([(g['G6'],0,0),(g['C6'],0,-9),(t2,0,-8),(sl,0,-13)], 1.2, 0.55))
save('kill_4', mix([(g['C7'],0,0),(g['G6'],0,-6),(g['C6'],0,-12),(t2,0,-7),(sl,0,-12)], 1.3, 0.6))
# ACE: arpejo, tímpano e prato
save('kill_5', mix([(g['C6'],0,-2),(g['G6'],75,-1),(g['C7'],150,0),(xC7,150,-10),(t5,0,-5),(t2,0,-9),(cr,0,-9),(sl,0,-12)], 2.4, 1.2))
# camada de headshot (toca por cima do nível) e "ding" de acerto na cabeça
save('kill_head', mix([(xC7,0,0),(mc,0,-8)], 0.45, 0.25))
save('hit_head', mix([(xG6,0,0),(mc,0,-10)], 0.35, 0.2))
print('ok')
