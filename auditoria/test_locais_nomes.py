#!/usr/bin/env python3
"""Nomes de locais corrigidos (locais.py): o OpenStreetMap chama «Alto da Boavista» ao Bairro da Boavista em Lisboa
(Benfica), mas quem lá vive diz «Bairro da Boavista» (comentário no Reddit, 30/11/2026). O nome antigo continua a dar
na pesquisa. Uso: pip install shapely && python auditoria/test_locais_nomes.py"""
import gzip
import json
import os
import subprocess
import sys
import tempfile

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
falhas = 0


def ok(nome, cond, extra=""):
    global falhas
    if not cond:
        falhas += 1
    print("OK     " if cond else "FALHOU ", nome, extra if not cond else "")


def ponto(lon, lat, **props):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": props}


entrada = [
    ponto(-9.20485, 38.734094, place="neighbourhood", name="Alto da Boavista", alt_name="Bairro da Boavista"),
    ponto(-9.206085, 38.733272, amenity="police", name="43ª Esquadra - Bairro da Boavista"),
    # Em Alenquer o Alto da Boavista é mesmo um alto: fica como está
    ponto(-9.001809, 39.061998, place="locality", name="Alto da Boavista"),
    ponto(-9.1393, 38.7223, place="city", name="Lisboa", population="545923"),
]
with tempfile.TemporaryDirectory() as d:
    e, s = os.path.join(d, "l.geojsonseq"), os.path.join(d, "l.json.gz")
    with open(e, "w", encoding="utf-8") as f:
        for x in entrada:
            f.write("\x1e" + json.dumps(x, ensure_ascii=False) + "\n")
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "locais.py"), e, s], capture_output=True, text=True)
    ok("locais.py corre", r.returncode == 0, r.stderr[-600:])
    dados = json.load(gzip.open(s, "rt", encoding="utf-8")) if r.returncode == 0 else {"colunas": [], "locais": []}

col = dados["colunas"]
linhas = [dict(zip(col, x)) for x in dados.get("locais") or dados.get("linhas") or []]
lisboa = [x for x in linhas if abs(x["lat"] - 38.734094) < 1e-4]
ok("Lisboa (Benfica): o bairro chama-se «Bairro da Boavista»", [x["nome"] for x in lisboa] == ["Bairro da Boavista"], str(lisboa))
ok("Lisboa: «Alto da Boavista» continua a dar na pesquisa (nome alternativo)",
   bool(lisboa) and "Alto da Boavista" in lisboa[0]["alt"].split("|"), str(lisboa))
esq = [x for x in linhas if x["nome"].startswith("43ª Esquadra")]
ok("Lisboa: os locais do bairro dizem «Bairro da Boavista» no sítio", bool(esq) and "Alto da Boavista" not in esq[0]["sitio"]
   and "Bairro da Boavista" in esq[0]["sitio"], str(esq))
alenquer = [x for x in linhas if abs(x["lat"] - 39.061998) < 1e-4]
ok("Alenquer: o Alto da Boavista fica com o nome do mapa", [x["nome"] for x in alenquer] == ["Alto da Boavista"], str(alenquer))

print(f"\n{falhas} falhas")
sys.exit(1 if falhas else 0)
