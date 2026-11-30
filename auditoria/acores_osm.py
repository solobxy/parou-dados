#!/usr/bin/env python3
"""Gera acores_ilhas_osm.json (percursos da Farias no Faial e paragens do Pico) a partir do mapa do OpenStreetMap.

O construtor diário não descarrega o mapa: usa o ficheiro gerado aqui, que fica no repositório. Só é preciso voltar a
correr isto quando os horários mudarem de percurso ou de paragens.

Uso: pip install osmium
     python3 auditoria/acores_osm.py azores-latest.osm.pbf   (Geofabrik: europe/portugal/azores... ou o extrato dos Açores)
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import acores_ilhas as A  # noqa: E402

import osmium  # noqa: E402


class Leitor(osmium.SimpleHandler):
    def __init__(self, relacoes, nos):
        super().__init__()
        self.querem_rel, self.querem_nos = set(relacoes), set(nos)
        self.rels, self.membros, self.nos = {}, set(), {}

    def relation(self, r):
        if r.id in self.querem_rel:
            self.rels[r.id] = [(m.type, m.ref, m.role) for m in r.members]


class LeitorNos(osmium.SimpleHandler):
    def __init__(self, ids):
        super().__init__()
        self.ids, self.nos = ids, {}

    def node(self, n):
        if n.id in self.ids:
            self.nos[n.id] = {"id": n.id, "nome": n.tags.get("name", ""), "lat": round(n.location.lat, 6),
                              "lon": round(n.location.lon, 6)}


def paragens_da_relacao(membros, nos):
    """Paragens pela ordem do percurso: em cada par paragem/plataforma com o mesmo nome fica a plataforma."""
    grupos = []
    for tipo, ref, papel in membros:
        if tipo != "n" or not (papel.startswith("platform") or papel.startswith("stop")) or ref not in nos:
            continue
        n = nos[ref]
        if grupos and grupos[-1][0]["nome"] == n["nome"] and len(grupos[-1]) < 2 \
                and grupos[-1][0]["papel"].split("_")[0] != papel.split("_")[0]:
            grupos[-1].append({**n, "papel": papel})
        else:
            grupos.append([{**n, "papel": papel}])
    saida = []
    for g in grupos:
        p = next((x for x in g if x["papel"].startswith("platform")), g[0])
        saida.append({"id": p["id"], "nome": p["nome"], "lat": p["lat"], "lon": p["lon"]})
    return saida


def main(pbf):
    relacoes = sorted({v["relacao"] for linha in A.FAIAL["linhas"] for v in linha["viagens"]})
    l = Leitor(relacoes, [])
    l.apply_file(pbf)
    falta = set(relacoes) - set(l.rels)
    if falta:
        raise SystemExit(f"relações em falta no mapa: {sorted(falta)}")
    ids = {ref for m in l.rels.values() for t, ref, _ in m if t == "n"} | {n for n in A.PICO_PARAGENS.values() if n}
    ln = LeitorNos(ids)
    ln.apply_file(pbf, locations=True)
    saida = {"fonte": "OpenStreetMap (© contribuidores do OpenStreetMap, ODbL)",
             "relacoes": {str(r): paragens_da_relacao(l.rels[r], ln.nos) for r in relacoes},
             "nos": {str(n): ln.nos[n] for n in sorted(ids) if n in ln.nos and n in set(A.PICO_PARAGENS.values())}}
    falta_nos = [k for k, n in A.PICO_PARAGENS.items() if n and str(n) not in saida["nos"]]
    if falta_nos:
        raise SystemExit(f"paragens do Pico em falta no mapa: {falta_nos}")
    destino = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", A.FICHEIRO_OSM)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=0, sort_keys=True)
        f.write("\n")
    for r, ps in saida["relacoes"].items():
        print(r, len(ps), "paragens:", ps[0]["nome"], "->", ps[-1]["nome"])
    print(len(saida["nos"]), "paragens do Pico")


if __name__ == "__main__":
    main(sys.argv[1])
