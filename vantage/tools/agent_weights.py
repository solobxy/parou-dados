# Agentes (glb do Meshy já ligado ao esqueleto do jogo): corrige os pesos dos braços e da cabeça diretamente no glb,
# sem reexportar (posições, UVs, materiais e ordem dos ossos ficam iguais, byte a byte; só mudam JOINTS_0/WEIGHTS_0).
#  - braços: a passagem braço -> antebraço fica centrada no cotovelo do esqueleto (antes começava no cotovelo e acabava
#    14 cm depois, por isso meio antebraço seguia o braço de cima e ficava espetado para o lado com a arma na mão);
#    pulso: a manga perto da luva passa a seguir a mão em parte, para não abrir um degrau.
#  - cabeça: a cara e o queixo seguem só a cabeça (pesos copiados do pescoço do corpo-base esticavam o queixo).
#  - eixo do braço: o braço do Meshy fica 7-12 cm abaixo (e às vezes à frente) dos ossos do braço do jogo; a rodar o
#    antebraço para agarrar a arma, o pulso descolava-se da luva. Mede-se esse desvio por lado e grava-se em
#    data/arm_fit.json; em jogo (CharKit.agent_skin + Avatar) o ombro, o cotovelo e a mão do esqueleto desse
#    agente descem para dentro do braço da malha. As luvas do jogo (presas à mão) descem aqui o mesmo, até ao pulso.
# Uso: python3 -I tools/agent_weights.py <agente.glb> [--report]   (uma vez por glb: as luvas só se movem uma vez)
import json, os, struct, sys
import numpy as np

P = sys.argv[1]; REPORT = "--report" in sys.argv
AGENT = os.path.basename(P)[:-4]
FIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "data", "arm_fit.json")   # data/*.json vai no APK; não entra no hash
fits = json.load(open(FIT)) if os.path.exists(FIT) else {}
if AGENT in fits and not REPORT: sys.exit("já corrigido (%s em arm_fit.json): repor o glb original antes" % AGENT)
raw = bytearray(open(P, "rb").read())
jl = struct.unpack_from("<I", raw, 12)[0]
J = json.loads(bytes(raw[20:20 + jl]))
bin_off = 20 + jl + 8            # início dos dados do bloco BIN
CT = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}

def acc(i):
    a = J["accessors"][i]; bv = J["bufferViews"][a["bufferView"]]
    dt = np.dtype(CT[a["componentType"]]); n = NC[a["type"]]
    off = bin_off + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride", dt.itemsize * n)
    assert stride == dt.itemsize * n, "acessor intercalado: não suportado"
    arr = np.frombuffer(raw, dtype=dt, count=a["count"] * n, offset=off).reshape(a["count"], n).copy()
    return arr, off, a

skin = J["skins"][0]
names = [J["nodes"][j]["name"] for j in skin["joints"]]
ibm, _, _ = acc(skin["inverseBindMatrices"])
# posição de cada osso no espaço da malha (bind): inversa da IBM (glTF guarda em coluna)
pos = {}
for k, nm in enumerate(names):
    m = ibm[k].reshape(4, 4).T.astype(np.float64)
    pos[nm] = np.linalg.inv(m)[:3, 3]
bi = {nm: k for k, nm in enumerate(names)}

def ss(x): x = np.clip(x, 0.0, 1.0); return x * x * (3 - 2 * x)

mesh_nodes = [n for n in J["nodes"] if "mesh" in n and "skin" in n]
assert len(mesh_nodes) == 1, "esperava uma malha com pele"
mn = mesh_nodes[0]
assert not any(k in mn for k in ("matrix", "rotation", "scale", "translation")) or True
changed_total = 0
for prim in J["meshes"][mn["mesh"]]["primitives"]:
    at = prim["attributes"]
    P3, po, pa = acc(at["POSITION"])
    JN, jo, ja = acc(at["JOINTS_0"])
    WT, wo, wa = acc(at["WEIGHTS_0"])
    wf = WT.astype(np.float64)
    if wa["componentType"] != 5126: wf /= np.iinfo(CT[wa["componentType"]]).max
    n = len(P3)
    # pesos densos (n x 65)
    D = np.zeros((n, len(names)))
    for c in range(4): np.add.at(D, (np.arange(n), JN[:, c].astype(int)), wf[:, c])
    D /= np.maximum(D.sum(1, keepdims=True), 1e-9)
    hand_like = np.zeros(n)
    for nm in names:
        if any(nm.startswith(p) for p in ("hand_", "thumb_", "index_", "middle_", "ring_", "pinky_")): hand_like += D[:, bi[nm]]
    rep = {}
    for side, sg in (("r", -1.0), ("l", 1.0)):
        up, lo, ha, cl = (pos["upperarm_" + side], pos["lowerarm_" + side], pos["hand_" + side], pos["clavicle_" + side])
        ax = P3[:, 0] * sg                      # distância ao centro ao longo do braço (braços em T, eixo x)
        ex, wx, sx = lo[0] * sg, ha[0] * sg, up[0] * sg
        # zona do braço: para lá do ombro, à altura do braço (com folga para mangas largas e a descida do braço do Meshy)
        arm_y = up[1]
        sel = (ax > sx + 0.02) & (P3[:, 1] > arm_y - 0.30) & (P3[:, 1] < arm_y + 0.22) & (np.abs(P3[:, 2] - up[2]) < 0.32)
        sel &= hand_like < 0.5                  # as luvas do jogo ficam com os pesos delas
        armw = D[:, bi["upperarm_" + side]] + D[:, bi["lowerarm_" + side]] + D[:, bi["clavicle_" + side]]
        sel &= armw > 0.3                       # só o que já era braço (casacos e mochilas ficam como estão)
        f = ss((ax - (sx + 0.02)) / 0.10)       # 0 ombro (pesos antigos), 1 braço
        s = ss((ax - (ex - 0.035)) / 0.07)      # cotovelo: 7 cm de transição, centrada no osso
        h = ss((ax - (wx - 0.025)) / 0.035) * 0.5   # pulso: a manga junto à luva segue metade a mão
        new = np.zeros_like(D)
        new[:, bi["upperarm_" + side]] = 1 - s
        new[:, bi["lowerarm_" + side]] = s * (1 - h)
        new[:, bi["hand_" + side]] = s * h
        mix = (1 - f)[:, None] * D + f[:, None] * new
        D[sel] = mix[sel]
        rep[side] = int(sel.sum())
    # eixo do braço: centro do antebraço da malha (já com os pesos novos) contra a linha dos ossos
    top = np.argmax(D, 1)
    fit = {}
    for side, sg in (("r", -1.0), ("l", 1.0)):
        lo, ha = pos["lowerarm_" + side], pos["hand_" + side]
        ax = P3[:, 0] * sg
        m = (top == bi["lowerarm_" + side]) & (ax > lo[0] * sg + 0.06) & (ax < ha[0] * sg - 0.04)
        c = P3[m]
        dy = (np.percentile(c[:, 1], 5) + np.percentile(c[:, 1], 95)) / 2 - lo[1]
        dz = (np.percentile(c[:, 2], 5) + np.percentile(c[:, 2], 95)) / 2 - lo[2]
        fit[side] = [0.0, round(float(dy), 4), round(float(dz), 4)]
        # luvas do jogo: descem até ao pulso da malha
        g = (hand_like > 0.5) & (ax > ha[0] * sg - 0.05)
        P3[g, 1] += dy; P3[g, 2] += dz
        rep["g" + side] = int(g.sum())
    rep["fit"] = fit
    # cabeça: tudo o que está acima do queixo e perto da cabeça segue só a cabeça; transição de 4 cm para o pescoço
    hd, nk = pos["Head"], pos["neck_01"]
    chin = hd[1] - 0.045
    r = np.hypot(P3[:, 0] - hd[0], P3[:, 2] - hd[2])
    # coluna do pescoço e da cabeça, seja qual for o peso antigo (na Igna o queixo estava preso às clavículas)
    hsel = (P3[:, 1] > chin - 0.04) & (r < 0.12) & (hand_like < 0.5)
    t = ss((P3[:, 1] - (chin - 0.04)) / 0.06)
    newh = np.zeros_like(D); newh[:, bi["Head"]] = t; newh[:, bi["neck_01"]] = 1 - t
    D[hsel] = newh[hsel]
    # pescoço (entre os ombros e o queixo, só a coluna fina): segue o pescoço, não as clavículas (esticava em riscas)
    ny = nk[1]
    rn = np.hypot(P3[:, 0] - nk[0], P3[:, 2] - nk[2])
    nsel = (P3[:, 1] > ny - 0.05) & (P3[:, 1] <= chin - 0.04) & (rn < 0.085) & (hand_like < 0.5)
    tn = ss((P3[:, 1] - (ny - 0.05)) / 0.06)
    newn = np.zeros_like(D); newn[:, bi["neck_01"]] = tn; newn[:, bi["spine_03"]] = 1 - tn
    D[nsel] = newn[nsel]
    rep["head"] = int(hsel.sum()) + int(nsel.sum())
    # voltar a 4 ossos por vértice
    order = np.argsort(-D, axis=1)[:, :4]
    w4 = np.take_along_axis(D, order, 1)
    w4 /= np.maximum(w4.sum(1, keepdims=True), 1e-9)
    changed = int((np.abs(np.sort(w4, 1) - np.sort(wf, 1)).max(1) > 1e-3).sum())
    changed_total += changed
    print(P.split("/")[-1], "vértices", n, "braço dir/esq", rep["r"], rep["l"], "cabeça", rep["head"], "alterados", changed,
          "luvas", rep["gr"], rep["gl"], "desvio", rep["fit"])
    if REPORT: continue
    JN2 = order.astype(CT[ja["componentType"]])
    if wa["componentType"] == 5126: WT2 = w4.astype(np.float32)
    else:
        mx = np.iinfo(CT[wa["componentType"]]).max
        WT2 = np.round(w4 * mx).astype(CT[wa["componentType"]])
        WT2[:, 0] += (mx - WT2.sum(1)).astype(WT2.dtype)   # soma exata
    raw[jo:jo + JN2.nbytes] = JN2.tobytes()
    raw[wo:wo + WT2.nbytes] = WT2.tobytes()
    P3f = P3.astype(np.float32)
    raw[po:po + P3f.nbytes] = P3f.tobytes()
    pa["min"] = [float(v) for v in P3f.min(0)]; pa["max"] = [float(v) for v in P3f.max(0)]
    fits[AGENT] = rep["fit"]
if not REPORT:
    # min/max do POSITION mudaram: reescrever o JSON com o mesmo tamanho (espaços no fim, como manda o glTF)
    js = json.dumps(J, separators=(",", ":")).encode()
    assert len(js) <= jl, "JSON do glb cresceu"
    js += b" " * (jl - len(js))
    raw[20:20 + jl] = js
    open(P, "wb").write(bytes(raw))
    json.dump(dict(sorted(fits.items())), open(FIT, "w"), indent=1)
    print("GRAVADO", P, "alterados", changed_total)
