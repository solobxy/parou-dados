"""Police sounds made for TURF (no samples): a looping siren wail, a taser crackle and a radio chirp.
Writes 44.1 kHz mono WAVs; encode to Ogg Vorbis with ffmpeg (see bottom)."""
import numpy as np, wave, subprocess, sys, os
SR = 44100
OUT = sys.argv[1] if len(sys.argv) > 1 else '.'

def write(name, x):
    x = np.clip(x, -1, 1)
    p = os.path.join('/tmp', name + '.wav')
    with wave.open(p, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32000).astype('<i2').tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', p, '-c:a', 'libvorbis', '-q:a', '4', os.path.join(OUT, name + '.ogg')], check=True)

# siren: 4.8 s wail, frequency rises fast and falls slowly (like a mechanical/electronic wail), loops cleanly
T = 4.8; n = int(SR * T); t = np.arange(n) / SR
u = (t / T)
shape = np.where(u < 0.42, np.sin(np.clip(u / 0.42, 0, 1) * np.pi / 2) ** 1.4, np.cos(np.clip((u - 0.42) / 0.58, 0, 1) * np.pi / 2) ** 1.2)
f = 620 + 820 * shape
ph = 2 * np.pi * np.cumsum(f) / SR
ph *= np.round(ph[-1] / (2 * np.pi)) * 2 * np.pi / ph[-1]       # whole number of cycles: seamless loop
x = 0.55 * np.sin(ph) + 0.25 * np.sin(2 * ph + 0.3) + 0.12 * np.sin(3 * ph) + 0.06 * np.sin(5 * ph)
x = np.tanh(1.6 * x) * 0.6
write('siren', x)

# taser: 0.7 s of fast electric clicks with buzzing noise
n = int(SR * 0.7); t = np.arange(n) / SR
rng = np.random.default_rng(7)
buzz = rng.normal(0, 1, n)
k = np.ones(8) / 8; buzz = buzz - np.convolve(buzz, k, 'same')            # keep the hiss
clicks = np.zeros(n)
for c in np.arange(0, 0.7, 1 / 17.0):
    i = int(c * SR); L = int(SR * 0.012)
    clicks[i:i + L] += np.exp(-np.arange(min(L, n - i)) / (SR * 0.002)) * rng.uniform(0.6, 1.0)
tone = 0.25 * np.sign(np.sin(2 * np.pi * 120 * t))
env = np.minimum(1, t / 0.01) * np.minimum(1, (0.7 - t) / 0.08)
x = (0.45 * buzz * (0.4 + clicks) + 0.6 * clicks + tone * 0.3) * env
write('taser', np.tanh(x * 1.4) * 0.8)

# radio: squelch burst, two short beeps, squelch tail
def squelch(d):
    m = int(SR * d); s = rng.normal(0, 1, m); s = s - np.convolve(s, np.ones(4) / 4, 'same'); return s * 0.25
def beep(d, fr):
    m = int(SR * d); tt = np.arange(m) / SR; return 0.4 * np.sin(2 * np.pi * fr * tt) * np.minimum(1, np.minimum(tt, d - tt) / 0.004)
x = np.concatenate([squelch(0.09), np.zeros(int(SR * 0.02)), beep(0.07, 1400), np.zeros(int(SR * 0.03)), beep(0.09, 1850), squelch(0.12) * np.linspace(1, 0, int(SR * 0.12))])
write('radio', x)
