#!/usr/bin/env python3
"""Adds what the server needs for searching and territory to server/city.json, from game/data/city.json:
street bins (world x, z), searchable furniture inside units (unit, kind, world x, z) and city blocks (turf).
Run after gen_city.py (it calls this at the end)."""
import json, math, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEARCH = {"closet", "nightstand", "desk", "crates", "trash_can", "workbench", "bookshelf"}

def run():
    g = json.load(open(os.path.join(ROOT, "game", "data", "city.json")))
    sp = os.path.join(ROOT, "server", "city.json")
    s = json.load(open(sp))
    s["bins"] = [[round(f[1], 2), round(f[2], 2)] for f in g["furniture"] if f[0] == "street_bin"]
    cont = []
    for b in g["buildings"]:
        r = math.radians(b["rot"])
        for li, lv in enumerate(b["levels"]):
            for p in lv.get("props", []):
                if p["m"] not in SEARCH or not p.get("u"): continue
                x, z = p["p"][0], p["p"][2]
                wx = b["x"] + x * math.cos(r) + z * math.sin(r)
                wz = b["z"] - x * math.sin(r) + z * math.cos(r)
                cont.append([p["u"], p["m"], round(wx, 2), round(wz, 2)])
    s["containers"] = cont
    s["blocks"] = [dict(id="t%02d" % i, rect=bl["rect"], district=bl["district"]) for i, bl in enumerate(g["blocks"])]
    json.dump(s, open(sp, "w"), separators=(",", ":"))
    print("server extra: bins %d, containers %d, blocks %d" % (len(s["bins"]), len(cont), len(s["blocks"])))

if __name__ == "__main__":
    run()
