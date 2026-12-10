# Alinha as falas de um agente (texto em vo_lines.py, copiado para lines.py como no vo_split.py) com as palavras do
# faster-whisper (tiny.en) e grava words/<agente>.json no formato que o vo_split.py corta. Fronteiras entre falas no
# silêncio mais comprido perto do ponto do whisper; falas que o whisper não percebe (palavras estrangeiras) ficam com
# um troço de voz cada, entre as vizinhas.
# Uso: python3 vo_align.py <agente> raw/<agente>_0.mp3   (depois: python3 vo_split.py <agente>)
import json, re, sys, difflib
from faster_whisper import WhisperModel
from lines import KEYS, V
agent, src = sys.argv[1], sys.argv[2]
m = WhisperModel('tiny.en', device='cpu', compute_type='int8')
import subprocess, numpy as np
aud = np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',src,'-ac','1','-ar','16000','-f','f32le','-'],capture_output=True).stdout, np.float32)
segs, _ = m.transcribe(aud, word_timestamps=True, language='en', vad_filter=False)
ws = [w for s in segs for w in s.words]
norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
hyp = [norm(w.word) for w in ws]
lines = [re.sub(r"\[[^\]]*\]", "", l).strip() for l in V[agent][2]]
ref, owner = [], []
for i, l in enumerate(lines):
    for t in l.split():
        if norm(t): ref.append(norm(t)); owner.append(i)
sm = difflib.SequenceMatcher(a=ref, b=hyp, autojunk=False)
first, last, fk, lk = {}, {}, {}, {}
for a, b, n in sm.get_matching_blocks():
    for k in range(n):
        i = owner[a + k]; w = ws[b + k]
        if i not in first: first[i] = w.start - 0.15; fk[i] = a + k   # o whisper marca os inícios um pouco tarde
        last[i] = w.end; lk[i] = a + k
# palavras das pontas que o whisper não apanhou (nomes como «Suzu»): a fala estica até perto da vizinha
starts = {i: owner.index(i) for i in set(owner)}
ends = {i: len(owner) - 1 - owner[::-1].index(i) for i in set(owner)}
dur = len(aud) / 16000
for i in sorted(first):
    if fk[i] != starts[i]: first[i] = (last[i - 1] + 0.25) if i and i - 1 in last else (first[i] if i else 0.0)
    if lk[i] != ends[i]: last[i] = max(last[i], first[i + 1] - 0.25 if i + 1 in first else dur)
# falas que o whisper não percebe (palavras estrangeiras como «Meia-lua!»): entre as vizinhas, um troço de voz cada
e = 20 * np.log10(np.sqrt((aud[:len(aud) // 160 * 160].reshape(-1, 160) ** 2).mean(1)) + 1e-9)
fl = np.percentile(e, 99) - 42
i = 0
while i < len(lines):
    if i in first: i += 1; continue
    j = i
    while j < len(lines) and j not in first: j += 1
    lo = last[i - 1] + 0.1 if i else 0.0; hi = first[j] - 0.1 if j < len(lines) else len(aud) / 16000
    v = e[int(lo * 100):int(hi * 100)] > fl
    chunks, k = [], 0
    while k < len(v):
        if v[k]:
            k0 = k
            while k < len(v) and (v[k] or (k + 30 < len(v) and v[k:k + 30].any())): k += 1
            chunks.append((lo + k0 / 100, lo + k / 100))
        k += 1
    chunks = [c for c in chunks if c[1] - c[0] > 0.15]
    print('falas', i, '..', j - 1, 'troços', [(round(a, 2), round(b, 2)) for a, b in chunks])
    if len(chunks) == j - i:
        for n, (a, b) in enumerate(chunks): first[i + n] = a; last[i + n] = b; fk[i + n] = starts.get(i + n); lk[i + n] = ends.get(i + n)
    i = j
# fronteira entre falas = o silêncio mais comprido perto do ponto que o whisper deu (as falas têm pausas longas entre si)
e = 20 * np.log10(np.sqrt((aud[:len(aud) // 160 * 160].reshape(-1, 160) ** 2).mean(1)) + 1e-9)   # janelas de 10 ms
fl = np.percentile(e, 99) - 42
for i in range(len(lines) - 1):
    if i not in first or i + 1 not in first: continue
    a0, a1 = int(max(first[i] + 0.3, last[i] - 1.0) * 100), int((first[i + 1] + 0.5) * 100)
    q = e[a0:a1] < fl; best = (0, 0, 0); run = 0
    for j, v in enumerate(q):
        run = run + 1 if v else 0
        if run > best[0]: best = (run, j - run + 1, j + 1)
    if best[0] >= 15:
        last[i] = (a0 + best[1]) / 100; first[i + 1] = (a0 + best[2]) / 100
miss = [i for i in range(len(lines)) if i not in first]
print('falas sem palavras', miss, 'palavras', len(ws))
out = []
for i in range(len(lines)):
    if i in miss: sys.exit('falta a fala %d: %s' % (i, lines[i]))
    if i: out += [{'text': '[long', 'type': 'word', 'start': first[i] - 0.05, 'end': first[i] - 0.04}, {'text': 'pause]', 'type': 'word', 'start': first[i] - 0.04, 'end': first[i] - 0.03}]
    out.append({'text': lines[i], 'type': 'word', 'start': first[i], 'end': last[i]})
    print(KEYS[i], round(first[i], 2), round(last[i], 2), lines[i])
import os; os.makedirs('words', exist_ok=True)
json.dump({'words': out}, open(f'words/{agent}.json', 'w'))
