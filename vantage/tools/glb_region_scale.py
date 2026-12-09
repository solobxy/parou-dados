#!/usr/bin/env python3
"""Encolhe (ou aumenta) uma peça saliente de uma arma já empacotada, sem refazer o bake.

Escala, à volta de um ponto de âncora, os vértices que estão dentro de uma caixa e para fora de um plano
lateral. Junto ao plano a escala desaparece aos poucos (faixa de transição), para a peça continuar colada ao corpo.
As texturas ficam iguais, porque o mapeamento é por UV.

Uso: glb_region_scale.py <ficheiro.glb> <s> <eixo> <limite> <faixa> <ymin> <ymax> <zmin> <zmax> [ax ay az]
  eixo:   -x ou +x, o lado para onde a peça sai
  limite: coordenada do lado do corpo (ex.: -0.010)
  faixa:  largura da transição (ex.: 0.004)
  âncora: por omissão, o centro da peça encostado ao limite
Exemplo (máscara oni da Shogun 40% mais pequena):
  glb_region_scale.py hornet_shogun.glb 0.6 -x -0.010 0.004 -0.05 0.03 0.0 0.06"""
import json, struct, sys, math

path, s, axis = sys.argv[1], float(sys.argv[2]), sys.argv[3]
lim, band = float(sys.argv[4]), float(sys.argv[5])
ymin, ymax, zmin, zmax = map(float, sys.argv[6:10])
sign = -1.0 if axis == "-x" else 1.0

b = bytearray(open(path, "rb").read())
jlen = struct.unpack_from("<I", b, 12)[0]
j = json.loads(b[20:20 + jlen])
bin_off = 20 + jlen + 8


def view(ai):
    a = j["accessors"][ai]
    v = j["bufferViews"][a["bufferView"]]
    n = {"VEC3": 3, "VEC4": 4}[a["type"]]
    return a, bin_off + v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", 4 * n), n


def weight(p):
    """0 = fica igual, 1 = escala inteira"""
    if not (ymin <= p[1] <= ymax and zmin <= p[2] <= zmax):
        return 0.0
    out = (p[0] - lim) * sign          # quanto sai para fora do corpo
    return max(0.0, min(1.0, out / band)) if band > 0 else (1.0 if out > 0 else 0.0)


# a âncora: centro da peça (só os vértices com peso total), encostado ao limite
pos_ids = sorted({p["attributes"]["POSITION"] for m in j["meshes"] for p in m["primitives"]})
if len(sys.argv) > 12:
    anchor = [float(x) for x in sys.argv[10:13]]
else:
    acc = [0.0, 0.0, 0.0]
    cnt = 0
    for ai in pos_ids:
        a, off, st, n = view(ai)
        for i in range(a["count"]):
            p = struct.unpack_from("<3f", b, off + i * st)
            if weight(p) >= 1.0:
                acc = [acc[0] + p[0], acc[1] + p[1], acc[2] + p[2]]
                cnt += 1
    assert cnt, "nenhum vértice na caixa"
    anchor = [lim, acc[1] / cnt, acc[2] / cnt]

moved = 0
for ai in pos_ids:
    a, off, st, n = view(ai)
    mn = [1e9] * 3
    mx = [-1e9] * 3
    for i in range(a["count"]):
        o = off + i * st
        p = list(struct.unpack_from("<3f", b, o))
        w = weight(p)
        if w > 0.0:
            k = 1.0 - w * (1.0 - s)
            p = [anchor[c] + (p[c] - anchor[c]) * k for c in range(3)]
            struct.pack_into("<3f", b, o, *p)
            moved += 1
        mn = [min(x, y) for x, y in zip(mn, p)]
        mx = [max(x, y) for x, y in zip(mx, p)]
    if "min" in a:
        a["min"] = mn
        a["max"] = mx

js = json.dumps(j, separators=(",", ":")).encode()
js += b" " * ((4 - len(js) % 4) % 4)
out = bytearray(b[:12]) + struct.pack("<II", len(js), 0x4E4F534A) + js + b[20 + jlen:]
struct.pack_into("<I", out, 8, len(out))
open(path, "wb").write(out)
print("OK", path, "vertices", moved, "anchor", [round(x, 4) for x in anchor], "scale", s)
