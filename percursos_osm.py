#!/usr/bin/env python3
"""Percursos de transportes do OSM: [{"id","ref","name","network","operator","from","to","paragens":[[lat,lon,nome,ref,papel], …]}]"""
import json
import sys

import osmium


def main(entrada, saida):
    rel, falta = [], set()
    for r in osmium.FileProcessor(entrada, osmium.osm.RELATION):
        t = dict(r.tags)
        if t.get("type") != "route":
            continue
        nos = [(m.ref, m.role) for m in r.members if m.type == "n"]
        falta |= {n for n, _ in nos}
        rel.append((r.id, t, nos))
    pos = {}
    for n in osmium.FileProcessor(entrada, osmium.osm.NODE):
        if n.id in falta and n.location.valid():
            pos[n.id] = [round(n.location.lat, 6), round(n.location.lon, 6), n.tags.get("name", ""), n.tags.get("ref", "")]
    fora = []
    for i, t, nos in rel:
        fora.append({"id": i, **{k: t[k] for k in ("ref", "name", "network", "operator", "from", "to", "via", "route", "colour") if k in t},
                     "paragens": [[*pos[n], p] for n, p in nos if n in pos]})
    with open(saida, "w", encoding="utf-8") as f:
        json.dump(fora, f, ensure_ascii=False, separators=(",", ":"))
    print(len(fora), "percursos;", sum(len(x["paragens"]) for x in fora), "paragens")


if __name__ == "__main__":
    main(*sys.argv[1:3])
