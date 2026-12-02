"""Envia as capturas de teste ao servidor local (/api/ler) e mostra o que leu e recomendou.
Uso no servidor: python3 brawl/testes/pedir.py [tag]"""
import glob, json, os, sys, urllib.request
aqui = os.path.dirname(os.path.abspath(__file__))
tag = sys.argv[1] if len(sys.argv) > 1 else ""
nomes = {}
try:
    nomes = {b["id"]: b["nome"] for b in json.load(urllib.request.urlopen("http://127.0.0.1:3210/api/brawlers", timeout=20))}
except Exception as e:
    print("sem nomes:", e)
nm = lambda k: nomes.get(k, k) if k else "-"
for f in sorted(glob.glob(os.path.join(aqui, "capturas", "*.jpg"))):
    dados = open(f, "rb").read()
    req = urllib.request.Request("http://127.0.0.1:3210/api/ler", data=dados,
                                 headers={"Content-Type": "image/jpeg", "X-Sessao": "teste-" + os.path.basename(f)[:1], "X-Tag": tag})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=60))
    except Exception as e:
        print(os.path.basename(f), "ERRO", e); continue
    L = r.get("leitura", {})
    print(os.path.basename(f), f"{r.get('ms_total', r.get('ms_leitura'))}ms", L.get("fase"), L.get("mapa"),
          [nm(x["brawler"]) for x in L.get("nossos", [])], [nm(x["brawler"]) for x in L.get("deles", [])],
          "bans", [nm(x) for x in (L.get("bans_nossos") or []) + (L.get("bans_deles") or [])], r.get("erro", ""))
    for k in ("banir", "os_teus_melhores", "para_ti", "para_colegas"):
        if k in r:
            print("   ", k, json.dumps([{**x, "brawler": nm(x["brawler"])} for x in r[k][:4]], ensure_ascii=False))
