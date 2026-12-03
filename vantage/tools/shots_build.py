# Sons de tiro a partir da Free Firearm Sound Library ("Prepared SFX Library", CC0): só corte, mono, normalização,
# fade e (na versão distante) filtro de graves/agudos de uma gravação a meia distância. Nada é sintetizado.
# Uso: python3 -I tools/shots_build.py "<pasta Prepared SFX Library>" game/assets/sfx
import sys, subprocess, numpy as np, os
SRC, OUT = sys.argv[1], sys.argv[2]
SR = 44100
MAP = {  # arma: (pasta, perto, meia distância, duração s)
  'snub': ('Mossberg', 'N_30P', 'N_26P', 1.0), 'buzz': ('Bersa', 'F_47P', 'F_41P', 0.6),
  'jackal': ('1911', 'A_42P', 'A_34P', 0.8), 'wasp': ('Carl Gustav M45', 'G_31P', 'G_20P', 0.55),
  'gavel': ('Nova', 'O_21P', 'O_17P', 1.0), 'mastiff': ('AR-15', 'D_32P', 'D_24P', 0.8),
  'sentry': ('SKS', 'U_14P', 'U_19P', 0.9), 'halberd': ('Model 1894', 'L_23P', 'L_17P', 0.9),
  'outrider': ('Mosin Nagant', 'M_21P', 'M_26P', 1.4), 'anvil': ('AK-47', 'C_28P', 'C_31P', 0.7),
  'titan': ('PPSh', 'P_30P', 'P_16P', 0.6),
}
def load(p):
    raw = subprocess.run(['ffmpeg','-v','quiet','-i',p,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()
def cut(x, dur):
    a = np.abs(x); on = int(np.argmax(a > a.max()*0.2))
    y = x[max(0, on-64): max(0, on-64)+int(SR*dur)].copy()
    f = int(SR*min(0.25, dur*0.4)); y[-f:] *= np.linspace(1, 0, f)**2
    return y / (np.abs(y).max()+1e-9) * 0.89
def enc(y, name, af=None):
    tmp = '/tmp/_shot.raw'; y.astype(np.float32).tofile(tmp)
    cmd = ['ffmpeg','-v','quiet','-y','-f','f32le','-ar',str(SR),'-ac','1','-i',tmp]
    if af: cmd += ['-af', af]
    subprocess.run(cmd + ['-c:a','libvorbis','-q:a','5', os.path.join(OUT, name+'.ogg')], check=True)
for k, (d, near, mid, dur) in MAP.items():
    enc(cut(load(os.path.join(SRC, d, near+'.wav')), dur), 'shot_'+k)
    enc(cut(load(os.path.join(SRC, d, mid+'.wav')), dur*1.3), 'shot_'+k+'_far', 'highpass=f=180,lowpass=f=3200,volume=-4dB')
    print('ok', k)
