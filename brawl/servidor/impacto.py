"""Indicadores auxiliares para ordenar escolhas próximas. Não são probabilidades.
Escalas relativas de velocidade base, vida e alcance, arredondadas por escalão.
Brawl Planet, 27/12/2026, /tier-list/{base_movement_speed,base_health,attack_range}.
Sem informação = neutro. Não inclui transformações, buffs ou deslocações de super.
"""
import numpy as np

ATRIBUTOS = {
    "ANGELO": (7, -2, 9),
    "BIBI": (7, 5, -9),
    "CORDELIUS": (7, 0, -4),
    "CROW": (7, -2, 5),
    "EDGAR": (7, 0, -13),
    "GIGI": (7, 3, -13),
    "KAZE": (7, 3, -13),
    "KENJI": (7, 0, -13),
    "KIT": (7, -2, -9),
    "LEON": (7, -2, 9),
    "LILY": (7, 3, -13),
    "MAX": (7, 0, 5),
    "MEG": (7, -5, 5),
    "MICO": (7, 0, -9),
    "MORTIS": (7, 0, -13),
    "NORI": (7, 0, -9),
    "SHADE": (7, 0, -9),
    "STARR NOVA": (7, 0, -4),
    "ALLI": (3, 0, -13),
    "BULL": (3, 5, -4),
    "BUSTER": (3, 5, -4),
    "BUZZ": (3, 5, -13),
    "CHESTER": (3, 0, 5),
    "CHUCK": (3, 3, -4),
    "DAMIAN": (3, 8, -13),
    "DARRYL": (3, 8, -4),
    "DOUG": (3, 5, -13),
    "DYNAMIKE": (3, -2, 0),
    "EL PRIMO": (3, 10, -13),
    "FANG": (3, 5, -13),
    "FINX": (3, 0, 5),
    "FRANK": (3, 10, -4),
    "GLOWY": (3, 0, 0),
    "JACKY": (3, 5, -13),
    "JAE-YONG": (3, 0, 5),
    "LARRY & LAWRIE": (3, -2, 0),
    "MINA": (3, 0, 5),
    "MOE": (3, 0, -4),
    "NAJIA": (3, 0, -4),
    "OLLIE": (3, 5, -4),
    "ROSA": (3, 5, -9),
    "SAM": (3, 8, -13),
    "SANDY": (3, 3, -4),
    "SHELLY": (3, 0, 0),
    "TRUNK": (3, 5, -13),
    "WENDY": (3, -5, 5),
    "ZIGGY": (3, -2, 0),
    "AMBER": (0, 0, 5),
    "ASH": (0, 8, -9),
    "BARLEY": (0, -2, 0),
    "BEA": (0, -2, 9),
    "BELLE": (0, -2, 9),
    "BERRY": (0, -5, -4),
    "BO": (0, 0, 5),
    "BROCK": (0, -2, 5),
    "BYRON": (0, -5, 9),
    "CARL": (0, 3, 5),
    "CHARLIE": (0, 0, 5),
    "CLANCY": (0, 0, 0),
    "COLETTE": (0, 0, 5),
    "COLT": (0, -2, 5),
    "COSMO": (0, 0, 5),
    "DRACO": (0, 8, -9),
    "EMZ": (0, 0, 0),
    "EVE": (0, -2, 5),
    "GALE": (0, 0, 5),
    "GENE": (0, 0, -4),
    "GRAY": (0, 0, 5),
    "GRIFF": (0, 0, 5),
    "GROM": (0, -2, 0),
    "GUS": (0, -2, 5),
    "HANK": (0, 8, -13),
    "JANET": (0, 0, -9),
    "JESSIE": (0, -2, 5),
    "JUJU": (0, -2, -4),
    "LOLA": (0, 0, 5),
    "LOU": (0, 0, 5),
    "LUMI": (0, 0, 5),
    "MAISIE": (0, 0, 5),
    "MANDY": (0, -2, 5),
    "MEEPLE": (0, -2, 0),
    "MELODIE": (0, 0, 5),
    "MR. P": (0, 0, 0),
    "NANI": (0, -5, 5),
    "NITA": (0, 3, -4),
    "OTIS": (0, 0, 5),
    "PAM": (0, 5, 5),
    "PEARL": (0, 3, 5),
    "PENNY": (0, 0, 5),
    "PIERCE": (0, -2, 9),
    "PIPER": (0, -2, 9),
    "POCO": (0, 0, 0),
    "R-T": (0, 3, 9),
    "RICO": (0, -2, 9),
    "RUFFS": (0, -2, 5),
    "SIRIUS": (0, 0, 0),
    "SPIKE": (0, -2, 0),
    "SPROUT": (0, -2, -4),
    "SQUEAK": (0, 0, 0),
    "STU": (0, 0, 0),
    "TARA": (0, -2, 5),
    "TICK": (0, -5, 5),
    "VINCE": (0, 0, 5),
    "WILLOW": (0, -2, 0),
    "SURGE": (-3, -2, 0),
    "BONNIE": (-8, 5, 5),
    "8-BIT": (-10, 5, 9),
    "BOLT": (-14, 5, 0),
}

def perfil(motor, mapa, modo, ctx, base):
    """Importância local de velocidade, resistência e alcance estimada entre brawlers.
    Compara com o mesmo modo. Apenas uma ajuda quando há poucas observações no mapa.
    A segunda parte usa a produção relativa ao próprio brawler para não favorecer
    automaticamente dano sobre suporte. Dano em jogadores não mede dano no cofre.
    """
    zero = np.zeros_like(ctx.s)
    if mapa is None or modo is None:
        return zero, zero
    ref = motor._niveis(None, modo)
    X = np.array([ATRIBUTOS.get(motor.nomes.get(base+i, "").upper(), (0, 0, 0))
                  for i in range(len(zero))], dtype=float) / 10
    pesos = ctx.n / (ctx.n + 300) * ctx.vale * np.any(X, axis=1)
    ajuste = zero
    if pesos.sum() >= 12:
        # Regressão regularizada, centrada no conjunto com dados.
        X -= np.average(X, axis=0, weights=pesos)
        X[pesos == 0] = 0
        W = X.T * pesos
        beta = np.linalg.solve(W @ X + 10*np.eye(3), W @ (ctx.s - ref.s))
        ajuste = np.clip(X @ beta, -.06, .06) * 600 / (600 + ctx.n)
    local = motor.metricas.get("por_mapa", {}).get(str(mapa), {})
    habitual = motor.metricas.get("desempenho", {}).get(modo, {})
    impacto = zero.copy()
    for b, a in local.items():
        r = habitual.get(b)
        i = int(b) - base
        if not r or not 0 <= i < len(zero) or a[0] < 40:
            continue
        impacto[i] = producao(a[1:], r) * a[0] / (a[0]+300)
    return ajuste, impacto

def producao(valores, ref):
    """Eliminações, sobrevivência e dano, saturados separadamente."""
    return sum(s * max(-1., min(1., (v-r)/max(1., r)))
               for s, v, r in zip((.025, -.035, .02), valores, ref[1:])
               if v is not None and r > 0)
