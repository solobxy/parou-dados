#!/usr/bin/env python3
"""Puts facts.json into sites/madebythumb/brain/index.html. Needs only Python.

  python3 update.py            writes the page
  python3 update.py --check    changes nothing, says if the page and the facts agree

facts.json: data[chatgpt|claude|grok][free|paid] has "now" (what people get without touching anything) and four
needs: q quick question, m something that matters, b big job, l happening now. Each need has use, steps, why, cost
and sometimes mock (the small drawing: menu or slide, and "on" = what to press). "checked" is the date on the page.
"""
import html, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.normpath(os.path.join(H, "..", "..", "sites", "madebythumb", "brain", "index.html"))
F = json.load(open(os.path.join(H, "facts.json"), encoding="utf-8")); D = F["data"]; N = {"chatgpt": "ChatGPT", "claude": "Claude", "grok": "Grok"}; E = lambda s: html.escape(s, quote=False)
for a in N:
    for p in ("free", "paid"):
        assert D[a][p]["now"], (a, p)
        for t in "qmbl":
            r = D[a][p][t]; assert r["use"] and r["steps"] and r["why"] and "cost" in r, (a, p, t)
            m = r.get("mock"); assert not m or not m.get("on") or m["on"] in (m.get("menu") or m.get("slide") or []), (a, p, t, "the drawing marks something that isn't in it")
s = old = open(P, encoding="utf-8").read()
def put(pattern, new, flags=re.S):
    global s
    s, n = re.subn(pattern, lambda m: new, s, flags=flags); assert n == 1, ("not found exactly once", pattern, n)
put(r'(?<=id="bd">).*?(?=</script>)', json.dumps(D, ensure_ascii=False).replace("</", "<\\/"))
put(r'<tbody>.*?</tbody>', "<tbody>" + "".join(f'<tr><th scope="row">{N[a]}, {p}</th>' + "".join(f'<td>{E(D[a][p][t]["use"])}</td>' for t in "qmbl") + "</tr>" for a in N for p in ("free", "paid")) + "</tbody>")
d = D["chatgpt"]["free"]; r = d["m"]
put(r'(?<=aria-live="polite">).*?(?=</div><p class="ck">)', f'<p class="nw">Right now you get: {E(d["now"])}</p><h2>{E(r["use"])}</h2><ol>' + "".join(f"<li><span>{E(x)}</span></li>" for x in r["steps"]) + f'</ol><p class="wy">{E(r["why"])}</p>')
put(r'(?<=<p class="ck">Checked on ).*?(?=,)', F["checked"])
s = re.sub(r"(?<=checked on )\d{1,2} [A-Z][a-z]+ \d{4}", F["checked"], s)
if "--check" in sys.argv: print("the page matches the facts" if s == old else "the page is DIFFERENT from the facts"); sys.exit(s != old)
open(P, "w", encoding="utf-8").write(s); print("page written" if s != old else "nothing to change", "| checked on", F["checked"])
