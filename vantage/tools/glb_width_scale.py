#!/usr/bin/env python3
"""Afina (ou engrossa) uma arma já empacotada só na largura (eixo X), sem refazer o bake:
posições x×s, normais e tangentes corrigidas, nós (bolt, eject...) x×s, min/max dos acessores.
As texturas ficam iguais (o mapeamento é por UV). Uso: glb_width_scale.py <ficheiro.glb> <s> [y0 k]
Com y0 e k: além disso, a parte de cima (y > y0, ex. miras grandes de mais) é achatada: y' = y0 + (y - y0)·k."""
import json, struct, sys, math
path, s = sys.argv[1], float(sys.argv[2])
y0 = float(sys.argv[3]) if len(sys.argv) > 4 else None
ky = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
b = bytearray(open(path, "rb").read())
jlen = struct.unpack_from("<I", b, 12)[0]
j = json.loads(b[20:20 + jlen])
bin_off = 20 + jlen + 8   # cabeçalho do bloco BIN
def acc_view(ai):
    a = j["accessors"][ai]; v = j["bufferViews"][a["bufferView"]]
    assert a["componentType"] == 5126, "só float"
    n = {"VEC3": 3, "VEC4": 4}[a["type"]]
    off = bin_off + v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride", 4 * n)
    return a, off, stride, n
done = set()
top = {}   # acessor de normais/tangentes -> lista de bools (vértice na parte achatada)
for m in j["meshes"]:
    for p in m["primitives"]:
        at = p["attributes"]
        if y0 is not None and "POSITION" in at and at["POSITION"] not in done:
            a, off, stride, n = acc_view(at["POSITION"])
            flags = [struct.unpack_from("<3f", b, off + i * stride)[1] > y0 for i in range(a["count"])]
            for kk in ("NORMAL", "TANGENT"):
                if kk in at: top[at[kk]] = flags
        for key in ("POSITION", "NORMAL", "TANGENT"):
            if key not in at or at[key] in done: continue
            done.add(at[key])
            a, off, stride, n = acc_view(at[key])
            mn = [1e9] * n; mx = [-1e9] * n
            for i in range(a["count"]):
                o = off + i * stride
                v = list(struct.unpack_from("<%df" % n, b, o))
                if key == "POSITION":
                    v[0] *= s
                    if y0 is not None and v[1] > y0: v[1] = y0 + (v[1] - y0) * ky
                elif key == "NORMAL":
                    v[0] /= s
                    if at[key] in top and top[at[key]][i]: v[1] /= ky
                    L = math.sqrt(v[0]**2 + v[1]**2 + v[2]**2) or 1.0; v = [c / L for c in v]
                else:
                    w = v[3]; v[0] *= s
                    if at[key] in top and top[at[key]][i]: v[1] *= ky
                    L = math.sqrt(v[0]**2 + v[1]**2 + v[2]**2) or 1.0; v = [v[0]/L, v[1]/L, v[2]/L, w]
                struct.pack_into("<%df" % n, b, o, *v)
                mn = [min(x, y) for x, y in zip(mn, v)]; mx = [max(x, y) for x, y in zip(mx, v)]
            if "min" in a: a["min"] = mn; a["max"] = mx
for nd in j["nodes"]:
    if "translation" in nd: nd["translation"][0] *= s
js = json.dumps(j, separators=(",", ":")).encode()
js += b" " * ((4 - len(js) % 4) % 4)
out = bytearray(b[:12]) + struct.pack("<II", len(js), 0x4E4F534A) + js + b[20 + jlen:]
struct.pack_into("<I", out, 8, len(out))
open(path, "wb").write(out)
print("OK", path, "x×", s)
