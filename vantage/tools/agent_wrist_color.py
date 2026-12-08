# Agentes: cor da pele junto ao pulso, tirada da textura do próprio modelo do Meshy (média dos pontos do antebraço nos
# últimos 4 cm antes da luva). Grava "wrist": [r, g, b] (0-1) em data/arm_fit.json; nas mãos da 1.ª pessoa (FPArmsModel)
# dos agentes sem luvas a pele fica desta cor, igual à do antebraço do modelo.
# Uso: python3 -I tools/agent_wrist_color.py <agente.glb>...
import json, os, struct, sys
import numpy as np
from PIL import Image

FIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "data", "arm_fit.json")
CT = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
fits = json.load(open(FIT))
for P in sys.argv[1:]:
    ag = os.path.basename(P)[:-4]
    raw = open(P, "rb").read(); jl = struct.unpack_from("<I", raw, 12)[0]
    J = json.loads(raw[20:20 + jl]); bo = 20 + jl + 8
    def acc(i):
        a = J["accessors"][i]; bv = J["bufferViews"][a["bufferView"]]
        dt = np.dtype(CT[a["componentType"]]); n = NC[a["type"]]
        x = np.frombuffer(raw, dtype=dt, count=a["count"] * n, offset=bo + bv.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(a["count"], n).astype(np.float64)
        if a.get("normalized") and dt != np.float32: x /= np.iinfo(dt).max
        return x
    names = [J["nodes"][j]["name"] for j in J["skins"][0]["joints"]]
    ibm = acc(J["skins"][0]["inverseBindMatrices"])
    pos = {n: np.linalg.inv(ibm[k].reshape(4, 4).T)[:3, 3] for k, n in enumerate(names)}
    mn = [n for n in J["nodes"] if "mesh" in n and "skin" in n][0]
    pr = J["meshes"][mn["mesh"]]["primitives"][0]
    P3 = acc(pr["attributes"]["POSITION"]); UV = acc(pr["attributes"]["TEXCOORD_0"])
    JN = acc(pr["attributes"]["JOINTS_0"]).astype(int); W = acc(pr["attributes"]["WEIGHTS_0"])
    hand_ids = [k for k, n in enumerate(names) if any(n.startswith(p) for p in ("hand_", "thumb_", "index_", "middle_", "ring_", "pinky_"))]
    hl = np.zeros(len(P3))
    for c in range(4): hl += np.isin(JN[:, c], hand_ids) * W[:, c]
    alb = np.asarray(Image.open(os.path.join(os.path.dirname(P), ag + "_a.png")).convert("RGB")).astype(np.float64) / 255.0
    h, w = alb.shape[:2]
    cols = []
    for side, sg in (("r", -1.0), ("l", 1.0)):
        wx = pos["hand_" + side][0] * sg
        ax = P3[:, 0] * sg
        m = (ax > wx - 0.05) & (ax < wx - 0.01) & (hl < 0.5)
        for u, v in UV[m]:
            cols.append(alb[int(np.clip(v, 0, 1) * (h - 1)), int(np.clip(u, 0, 1) * (w - 1))])
    c = np.median(np.array(cols), axis=0) if cols else np.array([0.5, 0.4, 0.35])
    fits.setdefault(ag, {})["wrist"] = [round(float(x), 3) for x in c]
    print(ag, "pontos", len(cols), "cor", fits[ag]["wrist"])
json.dump(dict(sorted(fits.items())), open(FIT, "w"), indent=1)
