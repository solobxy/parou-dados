"""TURF - escala horizontal dos mapas (X e Z), aplicada à saída de cada gerador tools/gen_map_*.py.

Pedido do Dinis (13/12): os mapas estavam demasiado grandes, muito tempo a andar; reduzidos para a escala do Valorant.

Como: em vez de multiplicar as coordenadas (paredes de 0,5 m ficavam com 0,36 m e caíam entre as células da grelha
dos bots, portas estreitas fechavam-se e as escadas ficavam mais íngremes), tiram-se colunas e filas inteiras de 0,5 m
da planta, espalhadas por todo o mapa. Só sai uma coluna (ou fila) igual à vizinha em todo o comprimento do mapa
(mesmas caixas, mesmos materiais, nenhuma aresta lá dentro): nada desaparece, os espaços abertos e as paredes
compridas encurtam e os detalhes (portas, degraus, coberturas, beiras) ficam com as medidas de sempre. Nenhuma
passagem fica com menos de MIN_PASSO metros. Tudo continua na grelha de 0,5 m. As alturas (Y) não mudam.

O que tem posição no mapa vai pela mesma conversão: caixas, limites, spawns, zonas de compra, sites, orbes,
callouts, alturas, portas e interruptores, pontos dos bots, sebes, vinhas e montes de sal.
"""
import copy, math

RES = 0.5
MIN_PASSO = 2.0     # nenhuma faixa igual (corredor, porta, parede, chão) desce abaixo disto ao tirar colunas


def _cortes(n, sig, interior, alvo):
    """Escolhe as colunas a tirar (0..n-1). sig[c]: assinatura da coluna por fila; interior[c]: há arestas fora da grelha
    dentro da coluna. Devolve a lista de colunas tiradas."""
    rows = len(sig[0])
    # faixas originais por fila: id da faixa de cada coluna e o seu comprimento
    run_id = [[0] * n for _ in range(rows)]
    run_len = []
    for r in range(rows):
        start = 0
        for c in range(1, n + 1):
            if c == n or sig[c][r] != sig[start][r]:
                k = len(run_len)
                run_len.append(c - start)
                for q in range(start, c):
                    run_id[r][q] = k
                start = c
    tirados = [0] * len(run_len)
    minc = int(round(MIN_PASSO / RES))

    def pode(c):
        if c <= 0 or c >= n or interior[c] or sig[c] != sig[c - 1]:
            return False
        return all(run_len[run_id[r][c]] - tirados[run_id[r][c]] - 1 >= minc for r in range(rows))

    # alvos espalhados por igual; para cada um a coluna livre mais perto (para os dois lados), para o encolhimento não
    # se acumular num dos lados do mapa (os tempos de ataque e de defesa encolhem na mesma proporção)
    fora = set()
    for i in range(alvo):
        t = int((i + 0.5) * n / alvo)
        for d in range(0, n):
            hit = None
            for c in (t - d, t + d):
                if c not in fora and pode(c):
                    hit = c
                    break
            if hit is not None:
                fora.add(hit)
                for r in range(rows):
                    tirados[run_id[r][hit]] += 1
                break
    return sorted(fora)


def _eixo(rects, a0, n, s, other0, m, ax):
    """Mapa de conversão de um eixo. rects: (u0, u1, v0, v1, chave) no eixo (u) e no outro (v)."""
    # assinatura por coluna u (n colunas) e fila v (m filas)
    cel = [[[] for _ in range(m)] for _ in range(n)]
    interior = [False] * n
    for (u0, u1, v0, v1, key) in rects:
        i0 = max(0, int(math.ceil((u0 - a0) / RES - 0.5 - 1e-6)))
        i1 = min(n - 1, int(math.floor((u1 - a0) / RES - 0.5 + 1e-6)))
        j0 = max(0, int(math.ceil((v0 - other0) / RES - 0.5 - 1e-6)))
        j1 = min(m - 1, int(math.floor((v1 - other0) / RES - 0.5 + 1e-6)))
        for i in range(i0, i1 + 1):
            col = cel[i]
            for j in range(j0, j1 + 1):
                col[j].append(key)
        for e in (u0, u1):
            g = (e - a0) / RES
            if abs(g - round(g)) > 1e-6:
                k = int(math.floor(g))
                if 0 <= k < n:
                    interior[k] = True
    sig = [tuple(tuple(sorted(x, key=repr)) for x in col) for col in cel]
    fora = set(_cortes(n, sig, interior, round((1 - s) * n)))
    novo = [0] * (n + 1)          # linha k da grelha original -> linha nova
    for k in range(n):
        novo[k + 1] = novo[k] + (0 if k in fora else 1)
    return novo, fora


def escalar(out, s):
    """Cópia do mapa encolhida para ~s em X e Z (Y igual), tirando colunas e filas repetidas. s = 1: tal e qual."""
    if s == 1:
        return out
    o = copy.deepcopy(out)
    m = o["meta"]
    X0, Z0, X1, Z1 = m["bounds"]
    NX, NZ = int(round((X1 - X0) / RES)), int(round((Z1 - Z0) / RES))
    # tudo o que é sólido ou mexe na planta conta para a assinatura (portas e alturas também)
    solid = [(b[0], b[3], b[2], b[5], (b[1], b[4], b[6])) for b in o["boxes"]]
    for d in m.get("doors", []):
        b = d["box"]; solid.append((b[0], b[3], b[2], b[5], ("porta", d["id"])))
    for h in m.get("heights", []):
        b = h["box"]; solid.append((b[0], b[3], b[2], b[5], ("altura", h["id"])))
    nx, fx = _eixo(solid, X0, NX, s, Z0, NZ, "x")
    nz, fz = _eixo([(z0, z1, x0, x1, k) for (x0, x1, z0, z1, k) in solid], Z0, NZ, s, X0, NX, "z")
    # a origem fica no sítio (x = 0 continua no meio, entre os spawns)
    kx0, kz0 = int(round(-X0 / RES)), int(round(-Z0 / RES))
    nX0, nZ0 = -nx[kx0] * RES, -nz[kz0] * RES

    def conv(v, a0, novo, fora, n0):
        g = (v - a0) / RES
        k = int(math.floor(g + 1e-9))
        if k < 0: return round(n0 + g * RES, 3)
        if k >= len(novo) - 1: return round(n0 + (novo[-1] + g - (len(novo) - 1)) * RES, 3)
        f = 0.0 if k in fora else g - k
        return round(n0 + (novo[k] + f) * RES, 3)

    X = lambda v: conv(v, X0, nx, fx, nX0)
    Z = lambda v: conv(v, Z0, nz, fz, nZ0)
    bx = []
    for b in o["boxes"]:
        q = [X(b[0]), b[1], Z(b[2]), X(b[3]), b[4], Z(b[5])] + b[6:]
        if q[3] - q[0] > 1e-6 and q[5] - q[2] > 1e-6:
            bx.append(q)
    o["boxes"] = bx
    rect = lambda r: [X(r[0]), Z(r[1]), X(r[2]), Z(r[3])] + list(r[4:])
    box6 = lambda b: [X(b[0]), b[1], Z(b[2]), X(b[3]), b[4], Z(b[5])] + list(b[6:])
    pt = lambda p: [X(p[0]), p[1], Z(p[2])] + list(p[3:])
    m["bounds"] = [nX0, nZ0, nX0 + nx[-1] * RES, nZ0 + nz[-1] * RES]
    m["spawns"] = {k: [pt(p) for p in v] for k, v in m["spawns"].items()}
    m["buy"] = {k: rect(v) for k, v in m["buy"].items()}
    m["sites"] = {k: rect(v) for k, v in m["sites"].items()}
    m["orbs"] = [pt(p) for p in m.get("orbs", [])]
    old_call = {c[0]: (c[1], c[2]) for c in m.get("callouts", [])}
    m["callouts"] = [[c[0], X(c[1]), Z(c[2])] + list(c[3:]) for c in m.get("callouts", [])]
    for h in m.get("heights", []):
        h["box"] = box6(h["box"])
    for d in m.get("doors", []):
        d["box"] = box6(d["box"])
        if "sw" in d:
            d["sw"] = pt(d["sw"])
    for v in m.get("bots", {}).values():
        for lst in ("entry", "hold"):
            if lst in v:   # [callout, dx, dz, (y)]: o ponto absoluto vai pela conversão e o desvio é refeito
                nv = []
                for e in v[lst]:
                    cx, cz = old_call[e[0]]
                    nv.append([e[0], round(X(cx + e[1]) - X(cx), 3), round(Z(cz + e[2]) - Z(cz), 3)] + list(e[3:]))
                v[lst] = nv
    for key in ("hedges", "vines"):
        if key in m:
            m[key] = [rect(r) for r in m[key]]
    if "heaps" in m:   # [x, z, lado, altura]
        m["heaps"] = [[X(h[0]), Z(h[1])] + list(h[2:]) for h in m["heaps"]]
    sx, sz = nx[-1] / NX, nz[-1] / NZ
    # para os testes converterem posições da planta original (server/test/map_scale.mjs)
    m["scale"] = {"x": round(sx, 3), "z": round(sz, 3), "from": [X0, Z0, X1, Z1], "cutX": sorted(fx), "cutZ": sorted(fz)}
    print(f"escala: X {sx:.3f} ({NX * RES:.0f} -> {nx[-1] * RES:.0f} m), Z {sz:.3f} ({NZ * RES:.0f} -> {nz[-1] * RES:.0f} m)")
    return o
