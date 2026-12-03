#!/usr/bin/env python3
"""TURF music, synthesised from scratch (no samples, so no licences): a night-city trip-hop loop for the menus
and a late-night jazz lounge loop for the casino. Seamless loops (the reverb tail wraps to the start).
Writes game/assets/music/menu.ogg and casino.ogg (ffmpeg + libvorbis).
Usage: python3 tools/music_gen.py
"""
import os, subprocess, numpy as np

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'game', 'assets', 'music')
rng = np.random.default_rng(7)

def note(n):           # MIDI note -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)

def t_(sec):
    return np.arange(int(sec * SR)) / SR

def env_adsr(n, a=0.005, d=0.1, s=0.6, r=0.1, hold=None):
    total = n / SR; hold = total - r if hold is None else hold
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    e = np.where(t > hold, e * np.exp(-(t - hold) / max(r / 4, 1e-4)), e)
    return e

def onepole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.empty_like(x); s = 0.0
    for i in range(len(x)):
        s = (1 - a) * x[i] + a * s; y[i] = s
    return y

def biquad(x, kind, f0, q=0.707):
    w = 2 * np.pi * f0 / SR; al = np.sin(w) / (2 * q); c = np.cos(w)
    if kind == 'lp': b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
    elif kind == 'hp': b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
    else: b = [al, 0, -al]   # bandpass
    a = [1 + al, -2 * c, 1 - al]
    b = np.array(b) / a[0]; a = np.array(a) / a[0]
    from scipy.signal import lfilter
    return lfilter(b, a, x)

# --- instruments -------------------------------------------------------------------------------------
def kick(vel=1.0):
    t = t_(0.45)
    f = 45 + 85 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t * 7.5) + 0.25 * np.sin(ph * 2) * np.exp(-t * 30)
    x[:200] += rng.normal(0, 0.3, 200) * np.linspace(1, 0, 200)
    return np.tanh(x * 1.6) * 0.9 * vel

def snare(vel=1.0, brushy=False):
    t = t_(0.35)
    n = rng.normal(0, 1, len(t))
    n = biquad(n, 'bp', 2400 if not brushy else 3500, 0.6)
    body = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 28)
    e = np.exp(-t * (18 if not brushy else 9))
    x = (n * 0.9 + body * (0.6 if not brushy else 0.1)) * e
    return x * 0.55 * vel

def hat(vel=1.0, open_=False):
    t = t_(0.4 if open_ else 0.08)
    n = biquad(rng.normal(0, 1, len(t)), 'hp', 7500)
    return n * np.exp(-t * (9 if open_ else 55)) * 0.22 * vel

def brush_swish(length=0.25, vel=1.0):
    t = t_(length)
    n = biquad(rng.normal(0, 1, len(t)), 'bp', 4200, 0.5)
    e = np.sin(np.pi * t / length) ** 2
    return n * e * 0.075 * vel

def ride(vel=1.0):
    t = t_(1.4)
    x = np.zeros_like(t)
    for r, a in [(1.0, 1.0), (2.52, 0.6), (3.84, 0.4), (5.43, 0.3), (6.9, 0.2)]:
        x += a * np.sin(2 * np.pi * 420 * r * t + rng.uniform(0, 6))
    x = x * np.exp(-t * 3.2) * 0.05 + biquad(rng.normal(0, 1, len(t)), 'hp', 7000) * np.exp(-t * 9) * 0.022
    x[:120] *= np.linspace(0, 1, 120)
    return x * vel

def ep(freqs, dur, vel=0.6, bright=1.0):
    """Electric piano (FM tine), several notes."""
    t = t_(dur + 1.2)
    out = np.zeros_like(t)
    for f in freqs:
        idx = (2.2 * bright) * np.exp(-t * 3.5) + 0.3
        mod = np.sin(2 * np.pi * f * t) * idx
        tine = np.sin(2 * np.pi * f * 14 * t) * np.exp(-t * 18) * 0.15 * bright
        x = np.sin(2 * np.pi * f * t + mod) + tine
        e = np.exp(-t * 1.4) * np.clip((dur + 0.05 - t) / 0.12, 0, 1) ** 0.5
        e = np.where(t > dur, np.exp(-(t - dur) * 9) * np.exp(-dur * 1.4), e)
        out += x * e
    out[:60] *= np.linspace(0, 1, 60)
    return out * vel / max(1, len(freqs)) ** 0.6

def pad(freqs, dur, vel=0.25):
    t = t_(dur + 1.5)
    out = np.zeros_like(t)
    for f in freqs:
        for det in (-0.006, 0.0, 0.007):
            ph = (f * (1 + det) * t) % 1.0
            out += (2 * ph - 1)
    e = np.clip(t / 0.9, 0, 1) * np.clip((dur + 1.4 - t) / 1.4, 0, 1)
    out = biquad(out * e, 'lp', 900, 0.5)
    return out * vel / (len(freqs) * 3) ** 0.7

def bass_sub(f, dur, vel=0.8):
    t = t_(dur + 0.08)
    x = np.sin(2 * np.pi * f * t) + 0.18 * np.sin(4 * np.pi * f * t)
    e = np.clip(t / 0.01, 0, 1) * np.clip((dur + 0.06 - t) / 0.06, 0, 1) * (0.75 + 0.25 * np.exp(-t * 6))
    return np.tanh(x * e * 1.3) * vel * 0.55

def upright(f, dur, vel=0.8):
    """Plucked upright bass (Karplus-Strong)."""
    n = int((dur + 0.4) * SR); p = int(SR / f)
    buf = rng.uniform(-1, 1, p) * np.hanning(p)
    out = np.zeros(n); i = 0
    for k in range(n):
        out[k] = buf[i]
        nxt = (i + 1) % p
        buf[i] = 0.996 * 0.5 * (buf[i] + buf[nxt])
        i = nxt
    out = biquad(out, 'lp', 900, 0.7) + 0.2 * np.sin(2 * np.pi * f * np.arange(n) / SR) * np.exp(-np.arange(n) / SR * 3)
    e = np.clip((dur + 0.35 - np.arange(n) / SR) / 0.25, 0, 1)
    return out * e * vel * 0.9

def vibes(f, dur, vel=0.5):
    t = t_(dur + 1.5)
    x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 4.0 * t) * np.exp(-t * 6)
    trem = 1 + 0.25 * np.sin(2 * np.pi * 5.2 * t)
    return x * np.exp(-t * 1.6) * trem * vel * 0.4

def reverb_ir(sec=2.0, damp=3.2):
    t = t_(sec)
    l = rng.normal(0, 1, len(t)) * np.exp(-t * damp)
    r = rng.normal(0, 1, len(t)) * np.exp(-t * damp)
    l = biquad(l, 'lp', 5000); r = biquad(r, 'lp', 5000)
    l[:int(0.012 * SR)] = 0; r[:int(0.017 * SR)] = 0
    return l / np.sqrt(np.sum(l ** 2)), r / np.sqrt(np.sum(r ** 2))

def convolve(x, h):
    n = len(x) + len(h) - 1; N = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(h, N), N)[:n]

# --- arrangement helpers ----------------------------------------------------------------------------
class Mix:
    def __init__(self, seconds):
        self.n = int(seconds * SR); self.L = np.zeros(self.n + SR * 4); self.R = np.zeros(self.n + SR * 4)
        self.wetL = np.zeros_like(self.L); self.wetR = np.zeros_like(self.R)
    def add(self, x, at, pan=0.0, wet=0.2, gain=1.0):
        i = int(at * SR); x = x * gain
        j = min(len(self.L), i + len(x)); x = x[:j - i]
        gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        self.L[i:j] += x * gl; self.R[i:j] += x * gr
        self.wetL[i:j] += x * gl * wet; self.wetR[i:j] += x * gr * wet
    def render(self, ir_sec=2.0, room=0.9, crackle=0.0):
        hl, hr = reverb_ir(ir_sec)
        L = self.L + convolve(self.wetL, hl)[:len(self.L)] * room
        R = self.R + convolve(self.wetR, hr)[:len(self.R)] * room
        if crackle:
            n = len(L); hiss = biquad(rng.normal(0, 1, n), 'lp', 3500) * 0.004 * crackle
            pops = np.zeros(n); idx = rng.integers(0, n, int(n / SR * 9)); pops[idx] = rng.uniform(-1, 1, len(idx)) * 0.25 * crackle
            pops = biquad(pops, 'bp', 2500, 0.8)
            L += hiss + pops; R += hiss + np.roll(pops, 37)
        # wrap the tail onto the start: seamless loop
        tailL, tailR = L[self.n:], R[self.n:]
        L = L[:self.n].copy(); R = R[:self.n].copy()
        L[:len(tailL)] += tailL[:self.n]; R[:len(tailR)] += tailR[:self.n]
        st = np.stack([L, R], 1)
        st = np.tanh(st * 1.2) / np.tanh(1.2)
        st *= 0.89 / np.max(np.abs(st))
        return st

def write(name, st):
    os.makedirs(OUT, exist_ok=True)
    raw = os.path.join('/tmp', name + '.f32')
    st.astype(np.float32).tofile(raw)
    dst = os.path.join(OUT, name + '.ogg')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', raw,
                    '-c:a', 'libvorbis', '-q:a', '4', dst], check=True)
    os.remove(raw)
    print(name, '%.1f s' % (len(st) / SR), os.path.getsize(dst) // 1024, 'KB')

# --- menu: night city, trip-hop, A minor, 84 bpm -----------------------------------------------------
def menu():
    bpm = 84; beat = 60 / bpm; bar = beat * 4; bars = 16
    m = Mix(bars * bar)
    sw = lambda b8: (b8 // 2) * beat + (beat * 0.58 if b8 % 2 else 0)   # swung eighths
    chords = [[57, 60, 64, 67, 71], [53, 57, 60, 64], [50, 53, 57, 60, 64], [52, 56, 59, 62, 65]]   # Am9 Fmaj7 Dm9 E7b9
    roots = [45, 41, 38, 40]
    for b in range(bars):
        t0 = b * bar; ci = (b // 2) % 4
        # drums: boom-bap
        m.add(kick(1.0), t0, 0, 0.05); m.add(kick(0.7), t0 + sw(5), 0, 0.05)
        if b % 2 == 1: m.add(kick(0.6), t0 + sw(7), 0, 0.05)
        for s in (1, 3): m.add(snare(0.9), t0 + s * beat, 0.05, 0.25)
        for h in range(8):
            m.add(hat(0.9 if h % 2 == 0 else 0.55, open_=(h == 7 and b % 4 == 3)), t0 + sw(h), 0.35, 0.08)
        # bass
        r = roots[ci]
        m.add(bass_sub(note(r), beat * 1.4, 0.9), t0, 0, 0.02)
        m.add(bass_sub(note(r + (7 if b % 2 else 12)), beat * 0.45, 0.6), t0 + sw(3), 0, 0.02)
        m.add(bass_sub(note(r), beat * 1.2, 0.8), t0 + beat * 2.5, 0, 0.02)
        # pad on every chord change, EP stabs
        if b % 2 == 0: m.add(pad([note(n) for n in chords[ci]], bar * 2, 0.3), t0, 0, 0.5)
        m.add(ep([note(n + 12) for n in chords[ci][1:]], beat * 0.9, 0.42, 0.8), t0 + sw(1), -0.3, 0.45)
        m.add(ep([note(n + 12) for n in chords[ci][1:]], beat * 0.5, 0.3, 0.6), t0 + sw(6), -0.3, 0.45)
        # a quiet minor-pentatonic line in the second half
        if b >= 8:
            line = [76, 79, 81, 79, 76, 74, 72, 74]
            for k in range(0, 8, 2 if b % 2 else 3):
                m.add(ep([note(line[(k + b) % 8])], beat * 0.45, 0.33, 1.2), t0 + sw(k), 0.4, 0.55)
    write('menu', m.render(2.2, 0.8, crackle=1.0))

# --- casino: late-night jazz lounge, F major, 112 bpm swing -------------------------------------------
def casino():
    bpm = 112; beat = 60 / bpm; bar = beat * 4; bars = 16
    m = Mix(bars * bar)
    sw = lambda b8: (b8 // 2) * beat + (beat * 0.64 if b8 % 2 else 0)
    chords = [[55, 58, 62, 65, 69], [48, 52, 58, 62, 69], [53, 57, 60, 64, 67], [50, 54, 57, 60, 63]]   # Gm9 C13 Fmaj9 D7b9
    walks = [[43, 46, 50, 49], [36, 40, 43, 42], [41, 45, 48, 44], [38, 42, 45, 44]]
    melody = {8: [(0, 69, 1.5), (3, 72, 0.5), (5, 70, 1.0)], 9: [(0, 69, 1.0), (2, 67, 1.0), (4, 64, 1.5)],
              10: [(0, 65, 1.5), (3, 69, 0.5), (4, 72, 1.0), (6, 74, 0.5)], 11: [(0, 72, 1.0), (2, 70, 1.0), (4, 66, 2.0)],
              12: [(0, 70, 1.0), (2, 74, 1.0), (5, 77, 1.0)], 13: [(0, 76, 1.5), (3, 72, 0.5), (4, 70, 1.5)],
              14: [(0, 69, 1.0), (2, 72, 0.5), (3, 77, 1.5)], 15: [(0, 74, 1.0), (2, 70, 1.0), (4, 66, 1.5), (7, 67, 0.5)]}
    for b in range(bars):
        t0 = b * bar; ci = b % 4
        # ride: ding, ding-da ding
        for k, v in [(0, 0.9), (2, 0.7), (3, 0.5), (4, 0.85), (6, 0.7), (7, 0.5)]:
            m.add(ride(v), t0 + sw(k), 0.45, 0.2)
        for s in (1, 3):
            m.add(hat(0.6), t0 + s * beat, 0.3, 0.1)                       # foot chick
            m.add(brush_swish(beat * 0.9, 0.9), t0 + s * beat - 0.04, -0.2, 0.25)
        if b % 4 == 3: m.add(kick(0.35), t0 + sw(7), 0, 0.1)
        # walking bass
        for q, n in enumerate(walks[ci]):
            m.add(upright(note(n), beat * 0.95, 0.85), t0 + q * beat, -0.05, 0.12)
        # Charleston comping on the EP
        m.add(ep([note(n) for n in chords[ci][1:]], beat * 0.7, 0.4, 0.7), t0, -0.35, 0.35)
        m.add(ep([note(n) for n in chords[ci][1:]], beat * 0.45, 0.32, 0.6), t0 + sw(3), -0.35, 0.35)
        if b % 2: m.add(ep([note(n) for n in chords[ci][2:]], beat * 0.3, 0.25, 0.5), t0 + sw(6), -0.35, 0.35)
        for (k, n, d) in melody.get(b, []):
            m.add(vibes(note(n), beat * d, 0.55), t0 + sw(k), 0.35, 0.45)
    write('casino', m.render(1.8, 0.9))

if __name__ == '__main__':
    menu(); casino()
