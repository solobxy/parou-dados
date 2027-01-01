import json
import copy
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base  # noqa: E402
import compacto  # noqa: E402
import estatisticas  # noqa: E402
import modelo  # noqa: E402
import motor  # noqa: E402
import motor as motor_mod  # noqa: E402
from recolha import Recolha  # noqa: E402
from supercell import tag_limpa  # noqa: E402


import numpy as np  # noqa: E402

# nos testes os brawlers são 1, 2, 3… (no jogo os ids começam em 16000000)
for _m in (compacto, estatisticas, modelo, motor_mod):
    _m.BASE_ID = 0


def simular(n, forca, contra=(), com=(), brawlers=20, mapas=1, semente=7, agora=None, rank=15, por_mapa=None):
    """Batalhas simuladas com verdade conhecida, direto para os ficheiros compactos, e as estatísticas delas.
    contra: (a, b, x) o a ganha x ao b; com: (a, b, x) o par vale x. Devolve (dados.json, modelo, pasta)."""
    agora = agora or time.time()
    rng = np.random.default_rng(semente)
    b = rng.random((n, brawlers)).argsort(1)[:, :6] + 1
    mp = rng.integers(1, mapas + 1, n)
    f = np.zeros((mapas + 1, compacto.BASE_ID + 128))
    for k, v in forca.items():
        f[:, k] = v
    for (m, k), v in (por_mapa or {}).items():
        f[m, k] = v
    F = f[mp[:, None], b]
    s = F[:, :3].sum(1) - F[:, 3:].sum(1)
    tem = lambda x, l: (b[:, 3 * l:3 * l + 3] == x).any(1)
    for x, y, v in contra:
        s += v * (tem(x, 0) & tem(y, 1)) - v * (tem(x, 1) & tem(y, 0))
    for x, y, v in com:
        s += v * (tem(x, 0) & tem(y, 0)) - v * (tem(x, 1) & tem(y, 1))
    a = np.zeros(n, compacto.DT)
    a["ts"] = agora - rng.random(n) * 86400 * 3
    a["mapa"], a["nivel"], a["b"], a["rk"], a["ban"] = mp, rank * 10, b, rank, 255
    a["venc"] = np.where(rng.random(n) < 1 / (1 + np.exp(-s)), 0, 1)
    a["k"], a["d"], a["dn"], a["dur"] = 3, 4, 300, 100
    pasta = tempfile.mkdtemp()
    D = compacto.Dias(os.path.join(pasta, "dias"))
    tam = {}
    for d in np.unique(a["ts"] // 86400):
        x = a[a["ts"] // 86400 == d]
        x.tofile(D._bin(compacto.nome_dia(d)))
        tam[compacto.nome_dia(d)] = len(x)
    compacto._escrever_json(D.marca_f, {"rowid": 0, "tamanhos": tam})
    compacto._escrever_json(D.mapas_f, {str(i): ["M" if mapas == 1 else f"M{i}", "gemGrab"] for i in range(1, mapas + 1)})
    db = base.abrir(os.path.join(pasta, "b.db"))
    estatisticas.correr(pasta, db, agora, log=lambda *x: None)
    db.close()
    return json.load(open(os.path.join(pasta, "dados.json"))), dict(np.load(os.path.join(pasta, "modelo.npz"))), pasta


def contas(db, agora):
    """O dados.json a partir de uma base pequena (sem treinar o modelo)."""
    D = compacto.Dias(tempfile.mkdtemp())
    D.juntar(db)
    mapas = D.mapas()
    ids = sorted(mapas)
    c = estatisticas.contagens(D, np.array(ids, int), agora, lambda *a: None)
    return estatisticas.juntar_dados(db, c, mapas, ids, agora)["faixas"]["todos"]


def item(tempo, dono, aliados, inimigos, resultado, tipo="soloRanked", mapa_id=15000001, extra=None):
    def p(tag, bid):
        b = {"id": bid, "name": f"B{bid}", "power": 11, "trophies": 15}
        return {"tag": tag, "name": tag, "brawler": b, "bannedBrawler": {"id": 100 + bid, "name": "X"},
                "stats": {"kills": 2, "deaths": 1, "damageDealt": 41545}}
    eq1 = [p(dono, aliados[0])] + [p(f"#A{i}", b) for i, b in enumerate(aliados[1:])]
    eq2 = [p(f"#E{i}", b) for i, b in enumerate(inimigos)]
    return {"battleTime": tempo, "event": {"id": mapa_id, "mode": "gemGrab", "map": "Hard Rock Mine"},
            "battle": {"mode": "gemGrab", "type": tipo, "result": resultado, "duration": 120,
                       "teams": [eq2, eq1]}}


class FakeCli:
    def __init__(self, itens):
        self.itens = itens

    def batalhas(self, tag):
        return {"items": self.itens}


class Testes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = base.abrir(os.path.join(self.tmp, "b.db"))

    def test_tag(self):
        self.assertEqual(tag_limpa(" #2ppo "), "#2PP0")
        with self.assertRaises(ValueError):
            tag_limpa("#ABC")

    def test_normalizar_vitoria_e_derrota(self):
        b = base.normalizar(item("20261202T201500.000Z", "#P", [1, 2, 3], [4, 5, 6], "victory"), "#P")
        self.assertEqual(b["vencedor"], 1)  # o dono está na equipa de índice 1
        self.assertEqual(b["ranked"], 1)
        self.assertEqual(b["ts"], 1796242500.0)
        b2 = base.normalizar(item("20261202T201500.000Z", "#P", [1, 2, 3], [4, 5, 6], "defeat"), "#P")
        self.assertEqual(b2["vencedor"], 0)
        self.assertEqual(b["id"], b2["id"])  # mesma batalha vista por outro lado = mesmo id
        self.assertIsNone(base.normalizar(item("20261202T201500.000Z", "#P", [1, 2, 3], [4, 5, 6],
                                               "victory", tipo="friendly"), "#P"))
        self.assertIsNone(base.normalizar(item("20261202T201500.000Z", "#P", [1, 2, 3], [4, 5, 6],
                                               "victory", tipo="ranked"), "#P"))  # troféus, não Ranked

    def test_formato_compacto(self):
        b = base.normalizar(item("20261202T201500.000Z", "#P", [1, 2, 3], [4, 5, 6], "victory"), "#P")
        self.assertEqual(b["equipas"][1][0], [1, 15, 101, 2, 1, 41.5])
        self.assertIn("#E0", b["tags"])

    def test_recolha_e_estatisticas(self):
        agora = time.time()
        t = time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(agora - 3600))
        t2 = time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(agora - 7200))
        itens = [item(t, "#P", [1, 2, 3], [4, 5, 6], "victory"),
                 item(t2, "#P", [1, 2, 7], [4, 5, 6], "defeat")]
        r = Recolha(self.db, FakeCli(itens), log=lambda *a: None)
        self.db.execute("INSERT INTO jogadores(tag) VALUES('#P')")
        novas, nr = r.visitar("#P")
        self.assertEqual((novas, nr), (2, 2))
        self.assertEqual(r.visitar("#P"), (0, 0))  # repetidas não contam
        fila = {x[0] for x in self.db.execute("SELECT tag FROM jogadores")}
        self.assertIn("#E0", fila)
        D = compacto.Dias(os.path.join(self.tmp, "dias"))
        self.assertEqual(D.juntar(self.db), 2)
        self.assertEqual(D.juntar(self.db), 0)                    # as mesmas não entram duas vezes
        ids = np.array([15000001])
        c = estatisticas.contagens(D, ids, agora, lambda *a: None)
        tot = lambda k, b: sum(x[k][:, 0, b].sum() for x in c.values())
        self.assertEqual((tot("p", 1), tot("v", 1)), (2, 1))
        self.assertEqual((tot("p", 3), tot("v", 3)), (1, 1))
        self.assertEqual((tot("p", 4), tot("v", 4)), (2, 1))
        self.assertEqual(tot("x", 104), 2)                         # 2 bans
        self.assertEqual(sum(x["n"][1].sum() for x in c.values()), 2)   # rank 15: faixa "mitico"
        # mais velha do que o que a base guarda: não volta a entrar (já podia ter sido contada e apagada)
        velho = item(time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(agora - 5 * 86400)), "#P", [1, 2, 3], [4, 5, 6], "victory")
        r.cli = FakeCli([velho])
        self.assertEqual(r.visitar("#P"), (0, 0))
        # nomes guardados para procurar o perfil pelo nome
        self.assertEqual(base.procurar_nomes(self.db, "E0")[0], {"tag": "#E0", "nome": "#E0", "rank": 15})


class TesteFila(unittest.TestCase):
    def test_quotas_por_nivel(self):
        """As visitas repartem-se pelos níveis dos lobbies e a limpeza nunca tira um nível inteiro por causa de outro."""
        import recolha
        db = base.abrir(os.path.join(tempfile.mkdtemp(), "q.db"))
        for lo, n in ((5, 900), (14, 300), (17, 300), (19, 300)):
            db.executemany("INSERT INTO jogadores(tag,nivel) VALUES(?,?)", [(f"#{lo}-{i}", lo) for i in range(n)])
        r = Recolha(db, FakeCli([]), log=lambda *a: None)
        f = r.proximos(200)
        self.assertEqual(len(set(f)), 200)
        self.assertEqual(sum(1 for t in f if t.startswith("#5-")), 90 + 6)      # o que sobra vai para quem espera há mais
        antigo = recolha.MAX_JOGADORES
        recolha.MAX_JOGADORES = 1000
        try:
            r.limpar()
        finally:
            recolha.MAX_JOGADORES = antigo
        c = {lo: db.execute("SELECT count(*) FROM jogadores WHERE nivel=?", (lo,)).fetchone()[0] for lo in (5, 14, 17, 19)}
        self.assertEqual(c, {5: 450, 14: 220, 17: 190, 19: 110})


class TestePratica(unittest.TestCase):
    def test_guarda_a_pratica_do_dono(self):
        """Fica quantas das outras batalhas do battlelog a pessoa fez com o mesmo brawler, e o lugar dela."""
        tmp = tempfile.mkdtemp()
        r = Recolha(base.abrir(os.path.join(tmp, "q.db")), None, log=lambda *a: None)
        agora = time.time()
        T = lambda k: time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(agora - 600 * k))
        its = [item(T(1), "#P", [1, 2, 3], [4, 5, 6], "victory"), item(T(2), "#P", [1, 2, 3], [4, 5, 6], "defeat"),
               item(T(3), "#P", [7, 2, 3], [4, 5, 6], "victory")]
        r.cli = FakeCli(its)
        r.visitar("#P")
        self.assertEqual(sorted((int(x[-2]), int(x[-1])) for x in r.pratica), [(0, 2), (1, 2), (1, 2)])
        p = os.path.join(tmp, "pratica")
        compacto.juntar_pratica(p, r.pratica)
        with open(os.path.join(p, os.listdir(p)[0]), "ab") as f:
            f.write(b"xx")                                   # escrita cortada
        compacto.juntar_pratica(p, r.pratica[:1])
        a = compacto.ler_pratica(p)
        self.assertEqual(len(a), 4)
        self.assertEqual([int(x["b"][x["dono"]]) for x in a[:3]], [int(x[4][x[-3]]) for x in r.pratica])


class TesteCompacto(unittest.TestCase):
    def _db(self, n, agora, i0=0):
        import random
        rnd = random.Random(4 + i0)
        out = []
        for i in range(n):
            ts = agora - rnd.randint(0, 5) * 86400 - rnd.randint(0, 80000)
            a = rnd.sample(range(1, 12), 6)
            it = item(time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(ts)), f"#P{i0 + i}", a[:3], a[3:], rnd.choice(["victory", "defeat"]))
            it["event"]["id"] = 15000001 + i % 3
            out.append(base.normalizar(it, f"#P{i0 + i}"))
        return out

    def test_juntar_aos_poucos_da_o_mesmo_e_nada_conta_duas_vezes(self):
        agora = 1796300000.0
        tmp = tempfile.mkdtemp()
        db = base.abrir(os.path.join(tmp, "b.db"))
        D = compacto.Dias(os.path.join(tmp, "dias"))
        lote1, lote2 = self._db(200, agora), self._db(150, agora, 1000)
        for b in lote1:
            base.guardar(db, b)
        db.commit()
        self.assertEqual(D.juntar(db), 200)
        # o processo morreu a meio de escrever: o que sobrou no ficheiro deita-se fora
        dia = D.dias()[-1]
        with open(D._bin(dia), "ab") as f:
            f.write(b"x" * 77)
        for b in lote2:
            base.guardar(db, b)
        db.commit()
        self.assertEqual(D.juntar(db), 150)
        total = lambda: sum(len(D.ler(d)["ts"]) for d in D.dias())
        self.assertEqual(total(), 350)
        # dias acabados passam a .npz e continuam a ler-se; uma batalha atrasada desse dia junta-se
        self.assertGreater(D.fechar(agora), 0)
        self.assertEqual(total(), 350)
        velho = next(b for b in self._db(50, agora, 5000) if compacto.nome_dia(b["ts"] // 86400) == D.dias()[0])
        base.guardar(db, velho)
        db.commit()
        self.assertEqual(D.juntar(db), 1)
        self.assertEqual(total(), 351)
        c = estatisticas.contagens(D, np.array([15000001, 15000002, 15000003]), agora, lambda *a: None)
        self.assertEqual(sum(int(x["total"]) for x in c.values()), 351)
        D.fechar(agora)
        c2 = estatisticas.contagens(D, np.array([15000001, 15000002, 15000003]), agora, lambda *a: None)
        self.assertEqual(sum(x["p"].sum() for x in c2.values()), 351 * 6)
        # a base foi compactada (VACUUM) e os rowid mudaram: nada de contar tudo outra vez
        D.fechar(agora + 40 * 86400)
        self.assertEqual(D.dias(), [])

    def _recolha_curta(self, reserva):
        import recolha
        antigo = recolha.RESERVA
        recolha.RESERVA = reserva
        self.addCleanup(setattr, recolha, "RESERVA", antigo)
        return recolha

    def test_limpeza_tira_o_texto_ja_resumido_e_nunca_conta_duas_vezes(self):
        self._recolha_curta(20)
        tmp = tempfile.mkdtemp()
        agora = time.time()
        db = base.abrir(os.path.join(tmp, "b.db"))
        D = compacto.Dias(os.path.join(tmp, "dias"))
        r = Recolha(db, FakeCli([]), log=lambda *a: None)
        lote = self._db(200, agora)
        self.assertEqual(sum(base.guardar(db, b) for b in lote), 200)
        db.commit()
        r.limpar()
        self.assertEqual(db.execute("SELECT count(*) FROM batalhas").fetchone()[0], 200)     # ainda não foram resumidas: ficam
        self.assertEqual(D.juntar(db), 200)
        r.limpar()
        self.assertEqual(db.execute("SELECT count(*), max(rowid) FROM batalhas").fetchone(), (20, 200))
        limite = agora - compacto.DIAS_BASE * 86400
        self.assertEqual(db.execute("SELECT count(*) FROM vistas").fetchone()[0], sum(b["ts"] >= limite for b in lote))
        # as mesmas batalhas voltam a aparecer no battlelog de outra pessoa: nenhuma conta outra vez
        novas = [b for b in lote if b["ts"] >= limite + 60]
        self.assertEqual(sum(base.guardar(db, b) for b in novas), 0)
        mais = self._db(30, agora, 1000)
        self.assertEqual(sum(base.guardar(db, b) for b in mais), 30)
        db.commit()
        self.assertEqual(D.juntar(db), 30)
        self.assertEqual(sum(len(D.ler(d)["ts"]) for d in D.dias()), 230)

    def test_marca_perdida_nao_deita_fora_os_ficheiros(self):
        self._recolha_curta(20)
        tmp = tempfile.mkdtemp()
        agora = time.time()
        db = base.abrir(os.path.join(tmp, "b.db"))
        D = compacto.Dias(os.path.join(tmp, "dias"))
        for b in self._db(200, agora):
            base.guardar(db, b)
        db.commit()
        D.juntar(db)
        Recolha(db, FakeCli([]), log=lambda *a: None).limpar()
        os.remove(D.marca_f)
        self.assertEqual(D.juntar(db), 0)
        self.assertEqual(sum(len(D.ler(d)["ts"]) for d in D.dias()), 200)
        for b in self._db(10, agora, 1000):
            base.guardar(db, b)
        db.commit()
        self.assertEqual(D.juntar(db), 10)
        self.assertEqual(sum(len(D.ler(d)["ts"]) for d in D.dias()), 210)

    def test_encolher_a_base_antiga(self):
        """A base do formato antigo passa para o novo sem perder nada: contas iguais e nada conta duas vezes."""
        import encolher
        self._recolha_curta(20)
        tmp = tempfile.mkdtemp()
        agora = time.time()
        c = os.path.join(tmp, "batalhas.db")
        db = base.abrir(c)
        D = compacto.Dias(os.path.join(tmp, "dias"))
        lote, tarde = self._db(200, agora), self._db(15, agora, 1000)
        for b in lote:
            base.guardar(db, b)
        db.commit()
        D.juntar(db)
        for b in tarde:                                     # ainda por resumir quando se encolhe
            base.guardar(db, b)
        db.execute("INSERT INTO jogadores(tag,nivel,origem) VALUES('#A',15,'x')")
        base.guardar_nomes(db, {"#A": ("Avó Mais", 13)})
        base.guardar_itens(db, {"brawlers": [{"id": 7, "gadgets": [{"id": 101, "name": "G"}], "starPowers": [], "gears": []}]},
                           [(7, "knockout", True)])
        # fica como a base antiga: sem vistas nem a marca do formato novo
        db.execute("DELETE FROM vistas")
        db.execute("DELETE FROM chaves WHERE nome='vistas'")
        db.commit()
        r = Recolha(db, FakeCli([]), log=lambda *a: None)
        r.limpar()
        self.assertEqual(db.execute("SELECT count(*) FROM batalhas").fetchone()[0], 215)     # sem as vistas nunca apaga batalhas
        db.close()
        self.assertTrue(encolher.encolher(tmp, log=lambda *a: None, livre_min=0))
        self.assertFalse(encolher.encolher(tmp, log=lambda *a: None, livre_min=0))
        db = base.abrir(c)
        self.assertEqual(db.execute("SELECT count(*), max(rowid) FROM batalhas").fetchone(), (20, 215))     # as 15 por resumir e mais 5
        self.assertEqual(base.procurar_nomes(db, "avo")[0]["tag"], "#A")
        self.assertEqual(db.execute("SELECT count(*) FROM itens").fetchone()[0], 1)
        self.assertEqual(db.execute("SELECT nivel FROM jogadores").fetchall(), [(15,)])
        limite = agora - compacto.DIAS_BASE * 86400 + 60
        self.assertEqual(sum(base.guardar(db, b) for b in lote + tarde if b["ts"] >= limite), 0)
        self.assertEqual(D.juntar(db), 15)
        self.assertEqual(sum(len(D.ler(d)["ts"]) for d in D.dias()), 215)

    def test_modelo_encontra_a_verdade(self):
        """Força, confronto e par simulados: o modelo treinado tem de os separar uns dos outros."""
        d, M, _ = simular(150000, {1: 0.5, 20: -0.5}, contra=[(5, 9, 0.8)], com=[(3, 4, 0.6)])
        self.assertGreater(M["K"][0, 5, 9], 0.5)
        self.assertAlmostEqual(M["K"][0, 5, 9], -M["K"][0, 9, 5], places=4)
        self.assertGreater(M["C"][0, 3, 4], 0.3)
        self.assertLess(abs(M["K"][0, 7, 8]), 0.15)
        f = M["F"][1, 0]
        self.assertEqual(int(np.argmax(f[1:21])) + 1, 1)
        self.assertEqual(int(np.argmin(f[1:21])) + 1, 20)
        self.assertAlmostEqual(f[1] - f[20], 1.0, delta=0.15)
        self.assertEqual(d["faixas"]["masters"]["global"]["n"], 0)


class TesteBuilds(unittest.TestCase):
    def test_itens_e_recomendacao(self):
        import builds
        db = base.abrir(os.path.join(tempfile.mkdtemp(), "i.db"))
        so_g1 = {"brawlers": [{"id": 7, "gadgets": [{"id": 101, "name": "POWER SHIELD"}],
                               "starPowers": [{"id": 201, "name": "SERVE ICE COLD"}, {"id": 202, "name": "TO THE MAX!"}],
                               "gears": [{"id": 62000004, "name": "SHIELD"}, {"id": 62000002, "name": "DAMAGE"}]}]}
        so_g2 = {"brawlers": [{"id": 7, "gadgets": [{"id": 102, "name": "POWER SURGE"}], "starPowers": [],
                               "gears": [{"id": 62000000, "name": "SPEED"}]}]}
        for i in range(100):        # quem só tem o 101 ganha 60%, quem só tem o 102 ganha 45%
            base.guardar_itens(db, so_g1, [(7, "knockout", i % 10 < 6)])
            base.guardar_itens(db, so_g2, [(7, "knockout", i % 20 < 9)])
        agora = time.time()
        d = contas(db, agora)
        self.assertEqual(d["itens"]["7"]["g"]["101"][:2], [100, 60])
        self.assertEqual(d["itens_nomes"]["101"], "POWER SHIELD")
        r = builds.recomendar(d, 7, "knockout")
        self.assertEqual(r["gadget"]["itens"][0]["id"], 101)
        self.assertEqual(r["gadget"]["itens"][0]["nome"], "Power Shield")
        self.assertGreater(r["gadget"]["dif"], 5)
        self.assertEqual({x["id"] for x in r["gears"]["itens"]}, {62000004, 62000002})
        self.assertNotIn("star", r)                                   # ninguém tinha só 1 star power
        # só o que a pessoa tem desbloqueado
        r2 = builds.recomendar(d, 7, "knockout", {"gadgets": [{"id": 102, "name": "POWER SURGE"}], "gears": [],
                                                  "hyperCharges": [{"id": 9, "name": "JUICED UP!"}]})
        self.assertEqual(r2["gadget"]["itens"][0]["id"], 102)
        self.assertEqual(r2["hyper"], "Juiced Up!")
        self.assertEqual(builds.recomendar(d, 999, None), {})


class TesteNomes(unittest.TestCase):
    def test_procurar(self):
        db = base.abrir(os.path.join(tempfile.mkdtemp(), "n.db"))
        base.guardar_nomes(db, {"#A": ("avomaisfixe", 13), "#B": ("Avo Mais ⚡", 15), "#C": ("tito", 13),
                                "#D": ("José Ação", 10)})
        self.assertEqual(base.chave_nome("Avo Mais ⚡"), "avomais")
        self.assertEqual({x["tag"] for x in base.procurar_nomes(db, "avo mais")}, {"#A", "#B"})
        self.assertEqual(base.procurar_nomes(db, "TITO")[0], {"tag": "#C", "nome": "tito", "rank": 13})
        self.assertEqual(base.procurar_nomes(db, "jose acao")[0]["tag"], "#D")
        self.assertEqual(base.procurar_nomes(db, "maisf")[0]["tag"], "#A")     # contém
        self.assertEqual(base.procurar_nomes(db, "x"), [])


class TesteResumo(unittest.TestCase):
    def test_resumo(self):
        import resumo
        agora = time.time()
        f = lambda s: time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(agora - s))
        a = item(f(60), "#P", [1, 2, 3], [4, 5, 6], "defeat")
        for p in a["battle"]["teams"][0]:           # equipa deles
            p["stats"] = {"kills": 1, "deaths": 2, "damageDealt": 60000}
        a["battle"]["teams"][0][0]["stats"]["kills"] = 7
        a["battle"]["teams"][1][0]["stats"] = {"kills": 0, "deaths": 6, "damageDealt": 20000}
        b = item(f(300), "#P", [1, 2, 3], [4, 5, 6], "victory")
        c = item(f(3000), "#P", [1, 2, 3], [4, 5, 6], "victory")      # outra série (muito antes)
        desemp = {"gemGrab": {"1": [100, 2.0, 2.5, 40.0]}}
        r = resumo.resumir({"items": [c, a, b]}, "#P", agora - 200, desemp)
        self.assertTrue(r["pronto"])
        self.assertEqual(r["resultado"], "derrota")
        self.assertEqual(r["primeiro_fim"], int(agora - 300))
        self.assertEqual((r["serie"]["v"], r["serie"]["d"], r["serie"]["jogos"]), (1, 1, ["vitoria", "derrota"]))
        self.assertEqual((r["serie"]["melhor_de"], r["serie"]["fim"], r["jogo_n"]), (3, False, 2))
        self.assertIn("B4", r["proxima"])                                  # dica para a 3.ª ronda
        self.assertTrue(all(f["tipo"] == -1 for f in r["mal"]) and len(r["mal"]) <= 3)
        eu = [p for p in r["nossos"] if p["eu"]]
        self.assertEqual(len(eu), 1)
        txt = " ".join(x["texto"] for x in r["frases"])
        self.assertIn("7 eliminações", txt)
        self.assertIn("abaixo do normal", txt)
        self.assertIn("Morreste 6 vezes", txt)
        self.assertFalse(resumo.resumir({"items": [c]}, "#P", agora - 200)["pronto"])   # ainda não saiu
        # o jogo anterior da série (antes do fim do draft) nunca aparece como o jogo novo
        self.assertFalse(resumo.resumir({"items": [b, c]}, "#P", agora - 200)["pronto"])
        self.assertTrue(resumo.resumir({"items": [a, b]}, "#P", agora - 200, eu=99)["pronto"])   # leitura errada: vale a hora
        self.assertTrue(resumo.resumir({"items": [a, b]}, "#P", agora - 200, eu=1)["pronto"])
        # série acabada (2 vitórias) e o draft contra o resultado
        v1 = item(f(400), "#P", [1, 2, 3], [4, 5, 6], "victory")
        v2 = item(f(250), "#P", [1, 2, 3], [4, 5, 6], "victory")
        r2 = resumo.resumir({"items": [v2, v1]}, "#P", agora - 500, desemp, prev=0.40)
        self.assertTrue(r2["serie"]["fim"])
        self.assertEqual(r2["serie"]["resultado"], "vitoria")
        self.assertNotIn("proxima", r2)
        self.assertIn("O draft dava-vos 40%", " ".join(x["texto"] for x in r2["bem"]))
        # o jogo de outra série (outros jogadores) não entra
        outro = item(f(100), "#P", [1, 2, 3], [7, 8, 9], "defeat")
        outro["battle"]["teams"][0] = [dict(p, tag="#Z" + str(i)) for i, p in enumerate(outro["battle"]["teams"][0])]
        r3 = resumo.resumir({"items": [outro, v2, v1]}, "#P", agora - 500, desemp)
        self.assertEqual(r3["serie"]["jogos"], ["vitoria", "vitoria"])
        # desforra logo a seguir com os mesmos jogadores mas outros brawlers: é outra série
        v3 = item(f(100), "#P", [1, 2, 3], [4, 5, 6], "defeat")
        for eq in v3["battle"]["teams"]:
            for p in eq:
                p["brawler"] = dict(p["brawler"], id=p["brawler"]["id"] + 50)
        r4 = resumo.resumir({"items": [v3, v2, v1]}, "#P", agora - 500, desemp)
        self.assertEqual(r4["serie"]["jogos"], ["vitoria", "vitoria"])
        self.assertFalse(resumo.resumir({"items": []}, "#P")["pronto"])
        json.dumps(r)

    def test_desempenho(self):
        tmp = tempfile.mkdtemp()
        db = base.abrir(os.path.join(tmp, "d.db"))
        agora = time.time()
        for i in range(6):
            eq = [[[1, 15, None, 3, 2, 40.5], [2, 15, None, 0, 0, 0], [3, 15, None, 0, 0, 0]],
                  [[4, 15, None, 0, 0, 0], [5, 15, None, 0, 0, 0], [6, 15, None, 0, 0, 0]]]
            base.guardar(db, {"id": f"{i:020x}", "tempo": "", "ts": agora - 100 * i, "ranked": 1, "tipo": "soloRanked",
                              "modo": "gemGrab", "mapa": "M", "mapa_id": 1, "vencedor": 0, "duracao": 100,
                              "nivel": 15, "equipas": eq})
        d = contas(db, agora)["desempenho"]["gemGrab"]["1"]
        self.assertEqual(round(d[1]), 3)
        self.assertEqual(round(d[2]), 2)
        self.assertAlmostEqual(d[3], 40.5, delta=0.5)


class TestePessoal(unittest.TestCase):
    def test_historico_e_mestria(self):
        import pessoal
        p = pessoal.Pessoal(tempfile.mkdtemp())
        agora = time.time()
        itens = []
        for i in range(20):        # 16 vitórias em 20 com o brawler 1
            it = item(time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(agora - 600 * (i + 1))), "#P", [1, 2, 3], [4, 5, 6],
                      "victory" if i % 5 else "defeat")
            itens.append(it)
        self.assertEqual(p.juntar("#P", {"items": itens}), 20)
        self.assertEqual(p.juntar("P", {"items": itens}), 0)          # repetidos não contam
        ms = p.mestria("#P", lambda b: 0.5)
        self.assertGreater(ms[1][0], 0.05)                              # ganha mais do que o normal com o 1
        self.assertLessEqual(ms[1][0], 0.3)                             # limitado
        self.assertEqual(ms[1][1:], [16, 20])
        p.guardar_perfil("#P", {"name": "x", "brawlers": [{"id": 1, "power": 11}]})
        self.assertEqual(p.perfil_guardado("P")["name"], "x")


class TesteMotor(unittest.TestCase):
    """Batalhas simuladas com verdade conhecida: o motor tem de a encontrar."""

    @classmethod
    def setUpClass(cls):
        # o 1 é o mais forte no mapa e o 20 o mais fraco; o 5 faz counter ao 9; o 3 e o 4 juntos são fortes
        cls.dados, cls.M, _ = simular(120000, {1: 0.5, 20: -0.5}, contra=[(5, 9, 0.8)], com=[(3, 4, 0.6)])

    def setUp(self):
        import leitura
        leitura._sessoes.clear()
        leitura._guardados.clear()
        self.motor = motor_mod
        self.m = motor_mod.Motor(self.dados["faixas"]["mitico"], self.M, "mitico")

    @mock.patch("leitura._recuperar", lambda *a: None)         # cada sessão aqui é um draft à parte
    def test_diamante_todos_ao_mesmo_tempo(self):
        """Diamante: bans e depois todos escolhem ao mesmo tempo ("TIME TO PICK"). Sugestões logo, sem ordem."""
        import leitura

        class Falso:
            def __init__(self):
                self.l = None

            def ler(self, img, mapas, sessao):
                return dict(self.l)

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        try:
            perfil = {"name": "tito", "rankedRank": 11, "tag": "#P", "brawlers": [{"id": b, "power": 11} for b in range(1, 21)]}
            vazio = [{"brawler": None, "conf": 0, "margem": 0}] * 3
            lt.l = {"draft": True, "fase": None, "cabecalho": "TIME TO PICK 13s", "nomes": ["Olek7", "tito", "Kasia"],
                    "trancados_nos": [False] * 3, "trancados_deles": [False] * 3, "bans_revelados": True,
                    "nossos": vazio, "deles": vazio, "bans_nossos": [1, 2, None], "bans_deles": [3, None, None],
                    "mapa": "M", "somos_primeiros": True}
            args = ({"M": (1, "gemGrab")}, lambda f: self.m, perfil, lambda p: "todos", {}, None)
            r = leitura.ler(None, "diamante-1", *args)
            self.assertTrue(r.get("simultaneo"))
            self.assertEqual(r["leitura"]["fase"], "minha_vez")           # sugestões logo, sem esperar pela vez
            self.assertIsNone(r["leitura"]["somos_primeiros"])
            self.assertNotIn("meu_slot", r)
            self.assertTrue(r["para_ti"])
            self.assertFalse([c for c in r.get("comentarios", []) if c.get("k") in ("ordem",) or str(c.get("k")).startswith("p")])
            lt.l = dict(lt.l, trancados_nos=[True, True, False])         # já confirmei o meu
            self.assertEqual(leitura.ler(None, "diamante-1", *args)["leitura"]["fase"], "pick")
            # o mesmo rank mas com o cabeçalho da vez de alguém: draft completo (lobby com Míticos)
            lt.l = dict(lt.l, cabecalho="SLAVIC'S TURN 15s", fase="pick", trancados_nos=[True, False, False],
                        trancados_deles=[False] * 3)
            r2 = leitura.ler(None, "mitico-1", *args)
            self.assertFalse(r2.get("simultaneo"))
            # noutra língua (cabeçalho por ler): os números dos picks nas linhas mostram o draft completo
            lt.l = dict(lt.l, cabecalho="", fase=None, numeros=[2, 3, None], slots_nos=[2, 3, 6], trancados_nos=[False] * 3)
            self.assertFalse(leitura.ler(None, "mitico-2", *args).get("simultaneo"))
            # Diamante com um amigo Mítico com o Trunfo no mesmo draft: formato do Mítico
            lt.l = dict(lt.l, numeros=None, slots_nos=None, nomes=["Olek7", "tito", "Kasia"], mapa="M")
            amigo = {"name": "Olek7", "rankedRank": 14, "tag": "#Q", "brawlers": perfil["brawlers"]}
            leitura.ler(None, "amigo-1", {"M": (1, "gemGrab")}, lambda f: self.m, amigo, lambda p: "todos", {}, None)
            self.assertFalse(leitura.ler(None, "diamante-2", *args).get("simultaneo"))
        finally:
            leitura._leitor["l"] = antigo

    def test_a_minha_linha_nao_salta_por_um_nome_mal_lido(self):
        """25/12: com o jogo numa janela a minha linha passou para a de um colega na minha vez e o cartão dizia ESPERA."""
        import leitura
        nada = {"brawler": None, "conf": 0.0, "margem": 0.0}
        nomes, mold = [None], [None]

        class Falso:
            def ler(self, img, mapas, sessao):
                return {**({} if mold[0] is None else {"minha_linha": mold[0]}), "draft": True, "fase": "pick", "mapa": "M", "modo_icone": "gemGrab", "nomes": list(nomes[0]),
                        "nossos": [dict(nada)] * 3, "deles": [dict(nada)] * 3, "trancados_nos": [False] * 3,
                        "trancados_deles": [False] * 3, "bans_revelados": True, "bans_nossos": [None] * 3,
                        "bans_deles": [None] * 3, "cabecalho": "", "tempo": 20}
        antigo = leitura._leitor.get("l")
        leitura._leitor["l"] = Falso()
        try:
            perfil = {"tag": "#EU", "name": "dinis", "rankedRank": 14, "brawlers": []}

            def le(quem):
                nomes[0] = quem
                return leitura.ler(None, "eu-1", {"M": (1, "gemGrab")}, lambda f: self.m, perfil, lambda p: "mitico", {}, None)["eu_linha"]
            certo = ["ana", "rui", "dinis"]
            self.assertEqual(le(certo), 2)
            mold[0] = 0                                  # moldura mal lida, com o nome no mesmo sítio: não conta logo
            self.assertEqual([le(certo), le(certo)], [2, 2])
            mold[0] = None
            self.assertEqual(le(certo), 2)
            # 26/12: trocou mesmo de lugar com um colega: conta logo, e fica
            self.assertEqual([le(["ana", "dinis", "rui"]), le(["ana", "dinis", None]), le(["ana", "dinis", "rui"])], [1, 1, 1])
        finally:
            leitura._leitor["l"] = antigo

    def test_hover_de_quem_escolhe_depois_nao_conta(self):
        """Na minha vez, um colega que escolhe depois de mim a experimentar brawlers não muda as sugestões."""
        import leitura, equipa
        equipa._drafts.clear()

        class Falso:
            l = None

            def ler(self, img, mapas, sessao):
                return dict(self.l)

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        try:
            perfil = {"name": "tito", "rankedRank": 15, "tag": "#H", "brawlers": [{"id": b, "power": 11} for b in range(1, 21)]}
            linha = lambda b: {"brawler": b, "conf": 0.9, "margem": 0.2}
            # somos 2-3-6: a linha 0 (pick 2) já confirmou o 7, eu sou a linha 1 (pick 3), a linha 2 (pick 6)
            # anda a experimentar o 1 (o mais forte)
            lt.l = {"draft": True, "fase": "minha_vez", "cabecalho": "YOUR PICK TURN 15s", "nomes": ["Ana", "tito", "Rui"],
                    "trancados_nos": [True, False, False], "trancados_deles": [True, False, False], "bans_revelados": True,
                    "nossos": [linha(7), linha(None), linha(1)], "deles": [linha(9), linha(None), linha(None)],
                    "bans_nossos": [None] * 3, "bans_deles": [None] * 3, "mapa": "M", "somos_primeiros": False,
                    "slots_nos": [2, 3, 6]}
            r = leitura.ler(None, "hover-1", {"M": (1, "gemGrab")}, lambda f: self.m, perfil, lambda p: "mitico", {}, None)
            self.assertEqual(r["meu_slot"], 3)
            self.assertTrue(r["para_ti"][0]["avaliacao"]["solo"])
            self.assertIn(1, [x["brawler"] for x in r["para_ti"]])
            # uma leitura mal lida a meio dos picks ("ban", sem vistos por causa da animação) não volta aos bans
            leitura.ler(None, "hover-1", {"M": (1, "gemGrab")}, lambda f: self.m, perfil, lambda p: "mitico", {}, None)
            lt.l = dict(lt.l, fase="ban", cabecalho="BAN A BRAWLER", trancados_nos=[False] * 3,
                        trancados_deles=[False] * 3, bans_revelados=False)
            r = leitura.ler(None, "hover-1", {"M": (1, "gemGrab")}, lambda f: self.m, perfil, lambda p: "mitico", {}, None)
            self.assertNotEqual(r["leitura"]["fase"], "ban")
            self.assertNotIn("banir", r)
        finally:
            leitura._leitor["l"] = antigo

    def test_amigo_a_escolher_aparece_no_meu_cartao(self):
        """Duo com o Trunfo: na vez do amigo, o meu cartão mostra o que o Trunfo dele lhe está a sugerir; depois
        do pick dele, o comentário diz se seguiu a sugestão. Nos comentários e no plano ele aparece pelo nome."""
        import leitura
        import equipa

        class Falso:
            def __init__(self):
                self.l = None

            def ler(self, img, mapas, sessao):
                return dict(self.l)

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        equipa._drafts.clear()
        try:
            bw = [{"id": b, "power": 11} for b in range(1, 21)]
            marta = {"name": "Marta", "rankedRank": 14, "tag": "#BER", "brawlers": bw}
            dinis = {"name": "tito", "rankedRank": 15, "tag": "#DIN", "brawlers": bw}
            vazio = {"brawler": None, "conf": 0, "margem": 0}
            base_l = {"draft": True, "nomes": ["Marta", "Rui", "tito"], "trancados_nos": [False] * 3,
                      "trancados_deles": [True, False, False], "bans_revelados": True,
                      "nossos": [vazio] * 3, "deles": [{"brawler": 9, "conf": 0.9, "margem": 0.3}, vazio, vazio],
                      "bans_nossos": [None] * 3, "bans_deles": [None] * 3, "mapa": "M", "somos_primeiros": False,
                      "slots_nos": [2, 3, 6]}
            args = lambda p: ({"M": (1, "gemGrab")}, lambda f: self.m, p, lambda x: "mitico", {}, None)
            # o Marta (linha 0, 2.º pick) está a escolher: o Trunfo dele mostra-lhe as sugestões
            lt.l = dict(base_l, fase="minha_vez", cabecalho="YOUR PICK TURN 15s")
            rb = leitura.ler(None, "duo-marta", *args(marta))
            recs = [x["brawler"] for x in rb["para_ti"][:3]]
            # eu (linha 2, 6.º pick) vejo no meu cartão a vez dele e o que lhe é sugerido
            lt.l = dict(base_l, fase="pick", cabecalho="MARTA PICK TURN 15s")
            rd = leitura.ler(None, "duo-dinis", *args(dinis))
            self.assertEqual(rd["amigo_agora"]["nome"], "Marta")
            self.assertEqual(rd["amigo_agora"]["recs"], recs)
            self.assertEqual(rd["amigos"], ["Marta"])
            self.assertTrue(rd["para_ti"])
            self.assertTrue(all(x["avaliacao"]["duo"] for x in rd["para_ti"]))
            # o Marta escolhe a 1.ª sugestão: o comentário diz o nome e que seguiu o Trunfo
            linha_b = {"brawler": recs[0], "conf": 0.9, "margem": 0.3}
            lt.l = dict(base_l, fase="pick", cabecalho="RUI PICK TURN 15s", nossos=[linha_b, vazio, vazio],
                        trancados_nos=[True, False, False])
            rd = leitura.ler(None, "duo-dinis", *args(dinis))
            txt = " ".join(c["txt"] for c in rd["comentarios"])
            self.assertIn("Marta escolheu {b%d}" % recs[0], txt)
            self.assertIn("1.ª sugestão do Trunfo dele", txt)
            self.assertNotIn("amigo_agora", rd)
        finally:
            leitura._leitor["l"] = antigo

    def test_so_mostra_quando_ja_nao_muda(self):
        """24/12: enquanto o jogo abre o draft não há mapa no ecrã e a app já mostrava bans que depois trocava."""
        import leitura
        import equipa

        class Falso:
            l = None

            def ler(self, img, mapas, sessao):
                return dict(self.l)

            def prep(self, img):
                return False
        lt, antigo = Falso(), leitura._leitor["l"]
        leitura._leitor["l"] = lt
        equipa._drafts.clear()
        try:
            p = {"name": "tito", "rankedRank": 15, "tag": "#SLY", "brawlers": [{"id": b, "power": 11} for b in range(1, 11)]}
            vz = {"brawler": None, "conf": 0, "margem": 0}
            base = {"draft": True, "nomes": [None] * 3, "trancados_nos": [False] * 3, "trancados_deles": [False] * 3,
                    "bans_revelados": False, "nossos": [vz] * 3, "deles": [vz] * 3, "bans_nossos": [None] * 3,
                    "bans_deles": [None] * 3, "mapa": None, "somos_primeiros": False, "slots_nos": [2, 3, 6], "fase": "ban",
                    "cabecalho": "", "bans_a_escolher": [None] * 3, "tempo": None}
            args = ({"M": (1, "gemGrab")}, lambda f: self.m, p, lambda x: "mitico", {}, None)
            ler = lambda **k: (setattr(lt, "l", dict(base, **k)), leitura.ler(None, "firme", *args))[1]
            r = ler()
            self.assertEqual((r["pronto"], r["falta"]), (False, "mapa"))           # a abrir: diz que está a escolher
            ban = dict(mapa="M", tempo=20, cabecalho="BAN A BRAWLER TURN 20s", nomes=["a", "tito", "b"])
            r = ler(**ban)
            self.assertTrue(r["pronto"])                                            # mapa lido: já pode mostrar
            ditos = [x["brawler"] for x in r["banir"][:3]]
            for t in (18, 15, 9):                                                   # e não muda mais
                r = ler(**dict(ban, tempo=t, mapa=None if t == 15 else "M", slots_nos=None if t == 9 else [2, 3, 6]))
                self.assertTrue(r["pronto"])
            self.assertEqual([x["brawler"] for x in r["banir"][:3]], ditos)
            # um colega bane o 1.º: sai, e os outros ficam pela mesma ordem
            r = ler(**dict(ban, bans_a_escolher=[ditos[0], None, None]))
            self.assertEqual([x["brawler"] for x in r["banir"][:2]], ditos[1:3])
            # a minha vez: com um pick deles confirmado por ler ainda não se mostra
            pick = dict(ban, fase="minha_vez", cabecalho="YOUR PICK TURN", bans_revelados=True, trancados_deles=[True, False, False],
                        slots_nos=[3, 2, 6])
            r = ler(**pick)
            self.assertEqual((r["pronto"], r["falta"]), (False, "picks"))
            lido = [{"brawler": 9, "conf": 0.9, "margem": 0.3}, vz, vz]
            r = ler(**dict(pick, deles=lido))
            self.assertFalse(r["pronto"])  # um único retrato ainda não chega
            r = ler(**dict(pick, deles=lido))
            self.assertTrue(r["pronto"])
            topo = [x["brawler"] for x in r["para_ti"]]
            for b in (1, 4, 7):                                                     # um colega a mexer não muda nada
                r = ler(**dict(pick, deles=lido, nossos=[{"brawler": b, "conf": 0.9, "margem": 0.3}, vz, vz]))
                self.assertEqual([x["brawler"] for x in r["para_ti"]], topo)
            # e nunca se espera para sempre
            leitura._sessoes["firme"].update(_vez_t=0)
            leitura._sessoes["firme"].pop("_vez_ok")
            self.assertTrue(ler(**dict(pick, trancados_deles=[True, True, False], deles=lido))["pronto"])
            # 24/12: uma leitura solta a dizer que já tinha escolhido recomeçava a espera, e as sugestões só vieram aos 3 s
            por_ler = dict(pick, trancados_deles=[True, True, False], deles=lido)
            ler(**dict(por_ler, fase="pick", cabecalho="A PICK TURN"))
            self.assertTrue(ler(**por_ler)["pronto"])
            # e um retrato que já se tentou ler há mais de 1 s não segura a sugestão
            s1 = leitura._sessoes["firme"]
            for k in ("_vez_ok", "_vez_t"):
                s1.pop(k, None)
            s1["_por_ler_t"] = {("deles", 1): 0}
            self.assertTrue(ler(**por_ler)["pronto"])
        finally:
            leitura._leitor["l"] = antigo

    def test_verde_da_lista_nao_e_visto(self):
        """24/12: ao correr a lista de brawlers, os cartões verdes encostados ao painel contavam como o visto do meu pick."""
        import numpy as np
        import visao
        lt = visao.Leitor.__new__(visao.Leitor)
        img = np.zeros((1159, 1200, 3), np.uint8)
        g = (1.0, 0.0, 0.0)
        for i, (cx, cy) in enumerate(visao.CENTRO_NOS):
            img[cy - 40:cy + 40, cx + 50:cx + 200] = (40, 220, 40)
        self.assertEqual(lt._trancados(img, g)[0], [False] * 3)
        # o visto a sério começa em cima do número e sai pela direita
        import cv2
        for cx, cy in visao.CENTRO_NOS:
            cv2.polylines(img, [np.array([[cx + 10, cy], [cx + 28, cy + 24], [cx + 70, cy - 34]])], False, (40, 220, 40), 16)
        self.assertEqual(lt._trancados(img, g)[0], [True] * 3)

    def test_ban_ja_mostrado_fica_com_o_dono(self):
        """Um amigo que se liga ao draft mais tarde não me troca o ban que já vi."""
        import equipa
        ms = [{"linha": 0, "nome": "Paulo"}, {"linha": 1, "nome": "Dinis"}]
        self.assertEqual(equipa.dividir_bans(ms, [1, 2, 3], None, None, {1: 1})[0], {1: 1, 0: 2})
        self.assertEqual(equipa.dividir_bans(ms, [1, 2, 3], None, None, {0: 1, 1: 1})[0], {0: 1, 1: 2})
        self.assertEqual(equipa.dividir_bans(ms, [1, 2, 3], None, None, {1: 77})[0], {0: 1, 1: 2})

    def test_bans_ja_lidos_por_um_amigo(self):
        """A sessão recebe os bans que o telemóvel de um amigo, no mesmo draft e agora, já leu; os antigos não."""
        import leitura
        import time as tm

        class Falso:
            def ler(self, img, mapas, sessao):
                self.vi = dict(sessao["bans_amigo"])
                return {"draft": False}

            def prep(self, img):
                return False
        lt, antigo = Falso(), leitura._leitor["l"]
        leitura._leitor["l"] = lt
        try:
            args = ({"M": (1, "gemGrab")}, lambda f: self.m, None, lambda x: "mitico", {}, None)
            leitura.ler(None, "eu-b", *args)
            leitura._sessoes["eu-b"]["_sid_amigos"] = ["am-b"]
            leitura._sessoes["am-b"] = {"_visto": tm.time(), "_draft_t": 1, "bans": {"deles0": 7, "deles1": None}}
            leitura.ler(None, "eu-b", *args)
            self.assertEqual(lt.vi, {"deles0": 7})
            leitura._sessoes["am-b"]["_visto"] = tm.time() - 60
            leitura.ler(None, "eu-b", *args)
            self.assertEqual(lt.vi, {})
        finally:
            leitura._leitor["l"] = antigo

    def test_bans_de_dois_amigos(self):
        """2 amigos e um desconhecido: a 3.ª carta é a reserva; se o desconhecido já bane um dos vossos, muda."""
        import equipa
        ms = [{"linha": 0, "nome": "Dinis"}, {"linha": 2, "nome": "Paulo"}]
        f = {b: {"brawler": b} for b in range(1, 7)}
        def cartas(eu, mexe=None):
            d, r = equipa.dividir_bans(ms, [1, 2, 3, 4, 5], None, mexe)
            return [(x.get("nome", "reserva" if x.get("reserva") else None), x["brawler"]) for x in equipa.bans_da_equipa(ms, eu, d, r, f)]
        self.assertEqual(cartas(0), [("Dinis", 1), ("Paulo", 2), ("reserva", 3)])
        self.assertEqual(cartas(2), [("Paulo", 2), ("Dinis", 1), ("reserva", 3)])
        self.assertEqual(cartas(0, [None, 1, None]), [("Dinis", 3), ("Paulo", 2), ("reserva", 4)])
        self.assertEqual(cartas(0, [None, 3, None]), [("Dinis", 1), ("Paulo", 2), ("reserva", 4)])
        self.assertEqual(cartas(2, [2, None, None]), [("Paulo", 1), ("Dinis", 2), ("reserva", 3)])

    def test_trio_com_trunfo(self):
        """3 amigos com o Trunfo: o "joga X" do plano de equipa é o mesmo que o Trunfo de cada um lhe sugere; o
        brawler com que o 1.º pick da equipa vai abrir não aparece para banir; a ordem é a dos números dos picks."""
        import leitura
        import equipa

        class Falso:
            def __init__(self):
                self.l = None

            def ler(self, img, mapas, sessao):
                return dict(self.l)

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        equipa._drafts.clear()
        try:
            perfis = {"Ana": {"name": "Ana", "rankedRank": 15, "tag": "#ANA", "brawlers": [{"id": b, "power": 11} for b in (1, 2, 3, 6)]},
                      "Rui": {"name": "Rui", "rankedRank": 15, "tag": "#RUI", "brawlers": [{"id": b, "power": 11} for b in (1, 4, 7, 8)]},
                      "tito": {"name": "tito", "rankedRank": 15, "tag": "#SLY", "brawlers": [{"id": b, "power": 11} for b in (1, 5, 9, 10)]}}
            vazio = {"brawler": None, "conf": 0, "margem": 0}
            # a ordem foi trocada: a linha de baixo (Rui) abre; Ana é a 4.ª e eu (tito) a 5.ª
            base_l = {"draft": True, "nomes": ["Ana", "tito", "Rui"], "trancados_nos": [False] * 3,
                      "trancados_deles": [False] * 3, "bans_revelados": False, "nossos": [vazio] * 3, "deles": [vazio] * 3,
                      "bans_nossos": [None] * 3, "bans_deles": [None] * 3, "mapa": "M", "somos_primeiros": True,
                      "slots_nos": [4, 5, 1], "fase": "ban", "cabecalho": "BAN A BRAWLER TURN 20s", "bans_a_escolher": [None] * 3}
            args = lambda nome: ({"M": (1, "gemGrab")}, lambda f: self.m, perfis[nome], lambda x: "mitico", {}, None)
            lt.l = dict(base_l)
            for nome in ("Ana", "Rui", "tito"):
                r = leitura.ler(None, "trio-" + nome, *args(nome))
            # o Rui abre com o 4 (junto com o 3 da Ana é o melhor trio, com o 1 para mim): ninguém os bane
            self.assertNotIn(1, [x["brawler"] for x in r["banir"]])
            self.assertEqual({x["nome"]: x["brawler"] for x in r["trio"]}, {"Ana": 3, "tito": 1, "Rui": 4})
            self.assertFalse({1, 3, 4} & ({x["brawler"] for x in r["banir"]} | {x["brawler"] for x in r["bans_equipa"]}))
            self.assertEqual(r["protegido"], {"brawler": 4, "nome": "Rui"})
            self.assertIn("Rui abre o draft", " ".join(c["txt"] for c in r["comentarios"]))
            self.assertEqual([e["nome"] for e in r["equipa"]], ["Rui", "Ana", "tito"])          # pela ordem dos picks
            bans = [e["ban"] for e in r["equipa"]]
            self.assertEqual(len(set(bans)), 3)                                                  # 3 bans diferentes
            self.assertEqual(r["banir"][0]["brawler"], bans[2])                                  # o meu (tito) primeiro
            # pelo menos 3 opções, e as alternativas não são os bans dados aos amigos (cada um vê as suas)
            meus_bans = [x["brawler"] for x in r["banir"]]
            self.assertGreaterEqual(len(meus_bans), 3)
            self.assertFalse(set(meus_bans[1:]) & {bans[0], bans[1]})
            # as 3 cartas têm nome e a minha vem sempre primeiro: nenhum telemóvel abre com o mesmo ban
            cartas = {n: leitura.ler(None, "trio-" + n, *args(n))["bans_equipa"] for n in ("Ana", "Rui", "tito")}
            for n, c in cartas.items():
                self.assertEqual((c[0]["nome"], [x["eu"] for x in c]), (n, [True, False, False]))
                self.assertEqual({x["nome"]: x["brawler"] for x in c}, dict(zip(["Rui", "Ana", "tito"], bans)))
            self.assertEqual(len({c[0]["brawler"] for c in cartas.values()}), 3)
            # a Ana vai banir o que era do Rui: trocam, e os três telemóveis dizem o mesmo
            lt.l = dict(base_l, bans_a_escolher=[bans[0], None, None])
            troca = [{x["nome"]: x["brawler"] for x in leitura.ler(None, "trio-" + n, *args(n))["bans_equipa"]}
                     for n in ("Ana", "Rui", "tito")]
            self.assertEqual(troca, [{"Rui": bans[1], "Ana": bans[0], "tito": bans[2]}] * 3)
            # a Ana já está a escolher o ban dela: a divisão não muda em nenhum telemóvel
            lt.l = dict(base_l, bans_a_escolher=[bans[1], None, None])
            r2 = leitura.ler(None, "trio-tito", *args("tito"))
            r3 = leitura.ler(None, "trio-Rui", *args("Rui"))
            self.assertEqual([e["ban"] for e in r2["equipa"]], bans)
            self.assertEqual([e["ban"] for e in r3["equipa"]], bans)
            lt.l = dict(base_l)
            # picks: o Rui escolheu o 1; eles o 9 e o 20; agora é a Ana (4.º) e depois eu (5.º)
            linha = lambda b: {"brawler": b, "conf": 0.9, "margem": 0.3}
            lt.l = dict(base_l, fase="pick", cabecalho="ANA PICK TURN 15s", bans_revelados=True,
                        nossos=[vazio, vazio, linha(1)], trancados_nos=[False, False, True],
                        deles=[linha(9), linha(20), vazio], trancados_deles=[True, True, False])
            leitura.ler(None, "trio-Ana", *args("Ana"))
            lt.l = dict(lt.l, fase="minha_vez", cabecalho="YOUR PICK TURN 15s")
            ra = leitura.ler(None, "trio-Ana", *args("Ana"))
            lt.l = dict(lt.l, fase="pick", cabecalho="ANA PICK TURN 15s")
            leitura.ler(None, "trio-tito", *args("tito"))  # confirmar também neste aparelho
            rs = leitura.ler(None, "trio-tito", *args("tito"))
            plano_ana = next(e for e in rs["equipa"] if e["nome"] == "Ana")["pick"]
            self.assertEqual(plano_ana, ra["para_ti"][0]["brawler"])       # o meu cartão diz o mesmo que o dela
            self.assertEqual(rs["amigo_agora"]["recs"][0], plano_ana)
            # a Ana escolhe o que o Trunfo dela sugeriu; agora sou eu: o "Tu · joga X" do plano é o meu 1.º
            lt.l = dict(lt.l, fase="minha_vez", cabecalho="YOUR PICK TURN 15s", nossos=[linha(plano_ana), vazio, linha(1)],
                        trancados_nos=[True, False, True])
            rs = leitura.ler(None, "trio-tito", *args("tito"))
            eu_plano = next(e for e in rs["equipa"] if e["nome"] == "tito")["pick"]
            self.assertEqual(eu_plano, rs["para_ti"][0]["brawler"])
        finally:
            leitura._leitor["l"] = antigo

    def test_trio_diamante_mesmas_sugestoes(self):
        """Diamante (todos escolhem ao mesmo tempo) com 3 amigos: a 1.ª sugestão de cada um é o "joga X" do plano
        de equipa e os 3 ficam com brawlers diferentes."""
        import leitura
        import equipa

        class Falso:
            l = None

            def ler(self, img, mapas, sessao):
                return dict(self.l)

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        equipa._drafts.clear()
        try:
            todos = [{"id": b, "power": 11} for b in range(1, 21)]
            perfis = {n: {"name": n, "rankedRank": 11, "tag": "#" + n.upper(), "brawlers": todos} for n in ("Ana", "Rui", "Eva")}
            vazio = {"brawler": None, "conf": 0, "margem": 0}
            lt.l = {"draft": True, "nomes": ["Ana", "Rui", "Eva"], "trancados_nos": [False] * 3, "trancados_deles": [False] * 3,
                    "bans_revelados": True, "nossos": [vazio] * 3, "deles": [vazio] * 3, "bans_nossos": [None] * 3,
                    "bans_deles": [None] * 3, "mapa": "M", "somos_primeiros": None, "fase": None,
                    "cabecalho": "TIME TO PICK 13s"}
            args = lambda n: ({"M": (1, "gemGrab")}, lambda f: self.m, perfis[n], lambda x: "todos", {}, None)
            for _ in range(2):
                rs = {n: leitura.ler(None, "dtrio-" + n, *args(n)) for n in ("Ana", "Rui", "Eva")}
            escolhas = []
            for n, r in rs.items():
                self.assertTrue(r.get("simultaneo"))
                plano = next(e for e in r["equipa"] if e["nome"] == n)["pick"]
                self.assertEqual(plano, r["para_ti"][0]["brawler"], n)
                escolhas.append(plano)
            self.assertEqual(len(set(escolhas)), 3)
        finally:
            leitura._leitor["l"] = antigo

    @mock.patch("leitura._recuperar", lambda *a: None)         # cada sessão aqui é um draft à parte
    def test_lista_de_brawlers_aberta_nao_acaba_o_draft(self):
        """A lista de brawlers aberta para banir ou escolher tapa o draft inteiro no telemóvel (visto a 3/12 em quase
        todos os drafts do Marta): fica o que se mostrava, sem "cancelado" e sem recomeçar a sessão. Um draft
        cancelado a sério só acaba depois do tempo de uma fase; com os 6 picks feitos acaba logo."""
        import leitura

        class Falso:
            l = None

            def ler(self, img, mapas, sessao):
                d = dict(self.l)
                if d.get("draft") and d.get("mapa") and not sessao.get("mapa"):
                    sessao["mapa"] = d["mapa"]          # como a visão: o mapa lê-se uma vez e fica na sessão
                if d.get("draft"):
                    d["mapa"] = sessao.get("mapa")
                return d

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        try:
            perfil = {"name": "tito", "rankedRank": 15, "tag": "#TAP", "brawlers": [{"id": b, "power": 11} for b in range(1, 21)]}
            vazio = {"brawler": None, "conf": 0, "margem": 0}
            linha = lambda b: {"brawler": b, "conf": 0.9, "margem": 0.2}
            bans = {"draft": True, "fase": "ban", "cabecalho": "BAN A BRAWLER TURN 14s", "nomes": ["tito", "Ana", "Rui"],
                    "trancados_nos": [False] * 3, "trancados_deles": [False] * 3, "bans_revelados": False,
                    "nossos": [vazio] * 3, "deles": [vazio] * 3, "mapa": "M", "slots_nos": [1, 4, 5], "somos_primeiros": True}
            tapado = {"draft": False, "ancora": 0.47, "painel": 0.0}
            leitura._guardados.clear()
            args = ({"M": (1, "gemGrab"), "N": (2, "gemGrab")}, lambda f: self.m, perfil, lambda p: "mitico", {}, None)
            lt.l = bans
            r0 = leitura.ler(None, "tapa-1", *args)
            self.assertTrue(r0["banir"])
            s = leitura._sessoes["tapa-1"]
            s["_marca"] = 1
            lt.l = tapado
            for _ in range(4):
                r = leitura.ler(None, "tapa-1", *args)
                self.assertTrue(r["leitura"]["draft"])
                self.assertTrue(r["leitura"]["coberto"])
                self.assertNotIn("fim", r)
                self.assertEqual(r["banir"], r0["banir"])
            # a lista fecha ao fim de 20 s: é o mesmo draft (nada recomeça)
            s["_draft_t"] -= 20
            lt.l = dict(bans, cabecalho="BAN A BRAWLER TURN 2s")
            r = leitura.ler(None, "tapa-1", *args)
            self.assertFalse(r["leitura"].get("coberto"))
            self.assertEqual(s.get("_marca"), 1)
            self.assertEqual(r["leitura"]["mapa"], "M")
            # alguém saiu: o draft não volta. Passado o tempo de uma fase, "cancelado"
            lt.l = tapado
            leitura.ler(None, "tapa-1", *args)
            s["_draft_t"] -= leitura.SEGURAR_S + 1
            self.assertEqual(leitura.ler(None, "tapa-1", *args).get("fim"), "cancelado")
            # draft novo na mesma sessão logo a seguir, noutro mapa e ainda sem picks: recomeça
            lt.l = bans
            leitura.ler(None, "tapa-2", *args)
            s2 = leitura._sessoes["tapa-2"]
            s2["_marca"] = 1
            s2["_draft_t"] -= 10
            lt.l = dict(bans, mapa="N")
            r = leitura.ler(None, "tapa-2", *args)
            self.assertNotIn("_marca", s2)
            self.assertEqual(r["leitura"]["mapa"], "N")
            # picks ao mesmo tempo: os nossos 3 trancados e os deles escondidos. Saiu do draft: acaba logo com o
            # plano (antes ficava 35 s em "À espera dos outros" por cima da partida e dava "cancelado")
            sim = dict(bans, fase="pick", cabecalho="TIME TO PICK", trancados_nos=[True] * 3,
                       trancados_deles=[False] * 3, nossos=[linha(1), linha(2), linha(3)], deles=[vazio] * 3,
                       bans_revelados=True)
            lt.l = sim
            leitura.ler(None, "tapa-sim", *args)
            lt.l = tapado
            r1 = leitura.ler(None, "tapa-sim", *args)
            self.assertNotEqual(r1.get("fim"), "cancelado")
            self.assertFalse(r1["leitura"].get("coberto"))
            r2 = leitura.ler(None, "tapa-sim", *args)
            self.assertEqual(r2.get("fim"), "completo")
            self.assertIn("plano", r2)
            # com os 6 picks feitos acaba logo (ecrã de preparação)
            cheio = dict(bans, fase="pick", cabecalho="", trancados_nos=[True] * 3, trancados_deles=[True] * 3,
                         nossos=[linha(1), linha(2), linha(3)], deles=[linha(4), linha(5), linha(6)], bans_revelados=True)
            lt.l = cheio
            leitura.ler(None, "tapa-3", *args)
            lt.l = tapado
            r = leitura.ler(None, "tapa-3", *args)
            self.assertFalse(r["leitura"].get("coberto"))
            self.assertEqual(r.get("fim"), "completo")
            # 5 feitos e falta o meu (último da equipa, sou a linha 0 em 1-4-5... aqui 2-3-6 e sou a linha 2): segura
            ult = dict(cheio, slots_nos=[2, 3, 6], nomes=["Ana", "Rui", "tito"], trancados_nos=[True, True, False],
                       nossos=[linha(1), linha(2), vazio], fase="minha_vez", cabecalho="YOUR PICK TURN 12s",
                       somos_primeiros=False)
            lt.l = ult
            leitura.ler(None, "tapa-4", *args)
            lt.l = tapado
            r = leitura.ler(None, "tapa-4", *args)
            self.assertTrue(r["leitura"].get("coberto"))
            self.assertEqual(r["leitura"]["fase"], "minha_vez")
            # escolhi: o jogo pisca ~3 s entre o visto e o número; o cartão não volta a "a tua vez" (Hideout, 23/12)
            pisca = dict(ult, moldura=("nos", 2), caixas=[False, False, True])
            feito = dict(ult, moldura=("nos", 2), caixas=[False] * 3, trancados_nos=[True] * 3, fase="pick")
            fases = []
            for x in (pisca, feito, pisca, feito, pisca, pisca):
                lt.l = dict(x, trancados_nos=list(x["trancados_nos"]))
                fases.append(leitura.ler(None, "tapa-4", *args)["leitura"]["fase"])
            self.assertEqual(fases, ["minha_vez", "pick", "minha_vez", "pick", "pick", "pick"])
            # 5 feitos e falta o último deles: é o fim do draft (não segura)
            lt.l = dict(cheio, trancados_deles=[True, True, False], deles=[linha(4), linha(5), vazio])
            leitura.ler(None, "tapa-5", *args)
            lt.l = tapado
            self.assertFalse(leitura.ler(None, "tapa-5", *args)["leitura"].get("coberto"))
            self.assertEqual(leitura.ler(None, "tapa-5", *args).get("fim"), "completo")
            # o mesmo, mas a última leitura do draft apanhou a animação de um pick (só 4 vistos): conta o que já se viu
            lt.l = dict(cheio, trancados_deles=[True, True, False], deles=[linha(4), linha(5), vazio])
            leitura.ler(None, "tapa-6", *args)
            lt.l = dict(lt.l, trancados_nos=[True, False, True])
            leitura.ler(None, "tapa-6", *args)
            lt.l = tapado
            self.assertFalse(leitura.ler(None, "tapa-6", *args)["leitura"].get("coberto"))
            self.assertEqual(leitura.ler(None, "tapa-6", *args).get("fim"), "completo")
        finally:
            leitura._leitor["l"] = antigo

    def test_plano_nas_escolhas_ao_mesmo_tempo(self):
        """Até ao Diamante os picks deles nunca se veem (43 drafts seguidos sem plano a 18 e 21/12). Com o meu
        confirmado sai logo o plano, feito com o que é provável; fica no ecrã de carregar e o draft acaba como
        completo mesmo que o último visto não se tenha chegado a ver (4 deram "cancelado" e 35 s de cartão a mais)."""
        import leitura

        class Falso:
            l = None

            def ler(self, img, mapas, sessao):
                return dict(self.l)

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        try:
            perfil = {"name": "tito", "rankedRank": 11, "tag": "#CEG", "brawlers": [{"id": b, "power": 11} for b in range(1, 21)]}
            vazio = {"brawler": None, "conf": 0, "margem": 0}
            linha = lambda b: {"brawler": b, "conf": 0.9, "margem": 0.2}
            lt.l = {"draft": True, "fase": None, "cabecalho": "TIME TO PICK 9s", "tempo": 9, "nomes": ["Ana", "tito", "Rui"],
                    "trancados_nos": [False] * 3, "trancados_deles": [False] * 3, "bans_revelados": True,
                    "nossos": [vazio] * 3, "deles": [vazio] * 3, "bans_nossos": [1, 2, None], "bans_deles": [3, None, None],
                    "mapa": "M", "somos_primeiros": None}
            args = ({"M": (1, "gemGrab")}, lambda f: self.m, perfil, lambda p: "todos", {5: "Tank", 7: "Marksman"}, None)
            r = leitura.ler(None, "cego-1", *args)
            self.assertNotIn("plano", r)
            lt.l = dict(lt.l, trancados_nos=[False, True, False], nossos=[vazio, linha(5), vazio], cabecalho="TIME TO PICK 6s", tempo=6)
            p = leitura.ler(None, "cego-1", *args)["plano"]
            self.assertTrue(p["cego"])
            self.assertLessEqual(p["pior"], p["previsao"])
            self.assertGreaterEqual(p["melhor"], p["previsao"])
            self.assertFalse({1, 2, 3} & {x[0] for x in p["provaveis"]})          # banidos não aparecem
            self.assertEqual([x["brawler"] for x in p["linhas"]], [5])
            self.assertEqual(p["linhas"][0]["procura"][0], 9)                      # o 5 ganha ao 9
            self.assertTrue(p["linhas"][0]["eu"])
            lt.l = dict(lt.l, trancados_nos=[True, True, False], nossos=[linha(7), linha(5), vazio], tempo=3)
            leitura.ler(None, "cego-1", *args)
            # o jogo passou para o ecrã de carregar: nunca se viu o 3.º visto
            lt.l = {"draft": False, "ancora": 0.4, "painel": 0.0}
            r1 = leitura.ler(None, "cego-1", *args)
            self.assertFalse(r1["leitura"].get("coberto"))
            r2 = leitura.ler(None, "cego-1", *args)
            self.assertEqual(r2.get("fim"), "completo")
            self.assertEqual({x["brawler"] for x in r2["plano"]["linhas"]}, {5, 7})
            json.dumps(r2)
        finally:
            leitura._leitor["l"] = antigo

    def test_experiencia_suave(self):
        """Brawler quase nunca jogado desce um pouco (no máximo EXP_MAX); a metade da mediana ou mais, nada."""
        import leitura
        perfil = {"brawlers": [{"id": i, "power": 11, "trophies": 800, "highestTrophies": 1000} for i in range(1, 9)]
                  + [{"id": 9, "power": 11, "trophies": 0, "highestTrophies": 40},
                     {"id": 10, "power": 11, "trophies": 300, "highestTrophies": 600}]}
        e = leitura._experiencia(perfil, list(range(1, 11)))
        self.assertIn(9, e)
        self.assertTrue(-leitura.EXP_MAX <= e[9] < -0.07)
        self.assertNotIn(10, e)
        self.assertEqual(leitura._experiencia({"brawlers": perfil["brawlers"][:3]}, [1, 2, 3]), {})

    def test_gadgets_da_wiki_e_dica(self):
        """Lê a secção de gadgets da wiki, tira o tipo de efeito e dá uma dica com os nomes deste draft."""
        import gadgets
        w = ("intro\n==Gadgets==\n===Fast Forward===\n{{Quote|Shelly dashes to an aimed direction or forwards, fully "
             "reloading her ammo! Cooldown: 16 seconds.}}\n{{Gadget|1}}\ntexto\n\n===Clay Pigeons===\n{{Quote|Shelly "
             "focuses her fire to a smaller area with an increased range.}}\n==Star Powers==\n===Shell Shock===\n"
             "{{Quote|Slows enemies.}}")
        g = gadgets.extrair(w)
        self.assertEqual(set(g), {"FAST FORWARD", "CLAY PIGEONS"})
        self.assertEqual(set(gadgets.extrair(w.replace("==Gadgets==", "== Gadgets =="))), {"FAST FORWARD", "CLAY PIGEONS"})
        self.assertEqual(gadgets.tipo_de(g["FAST FORWARD"]), "salto")
        self.assertEqual(gadgets.tipo_de("Edgar gets a shield that protects him from the next 3700 damage."), "escudo")
        self.assertEqual(gadgets.tipo_de("Stuns enemies around"), "controlo")
        d = gadgets.dica("salto", "Damage Dealer", "Fast Forward", evita="Grom")
        self.assertIn("fugir quando o Grom", d)
        d = gadgets.dica("salto", "Assassin", "Let's Fly", procura="Piper")
        self.assertIn("chegar ao Piper", d)
        self.assertEqual(gadgets._titulo("MR. P"), "Mr. P")
        self.assertEqual(gadgets._titulo("EL PRIMO"), "El Primo")

    def test_ban_nao_segue_os_bans_dos_outros(self):
        """Dois igualmente fortes: o que os outros já banem muito vale menos um ban nosso (os bans são escondidos e
        podem sair repetidos)."""
        M = dict(self.M, F=self.M["F"].copy(), ban=self.M["ban"].copy(), pop=self.M["pop"].copy())
        M["F"][:, 0, 1] = M["F"][:, 0, 2] = 0.4
        M["pop"][:, 0, 1] = M["pop"][:, 0, 2] = 0.05
        M["ban"][:, 0, 1], M["ban"][:, 0, 2] = 0.7, 0.05
        r = motor_mod.Motor({}, M, "mitico").recomendar({"mapa_id": 1, "fase": "ban"}, 20)
        ordem = [x["brawler"] for x in r]
        self.assertLess(ordem.index(2), ordem.index(1))

    def test_ban_nao_tira_o_que_eu_vou_jogar(self):
        """O brawler que um de nós ia escolher não se bane; o que ganha ao meu melhor sobe. (A 12/12: "porque é que me
        mandas banir a Melodie e, se não a banir, mandas-me escolhê-la?")"""
        M = dict(self.M, F=self.M["F"].copy())
        M["F"][:, 0, 1] = 0.05
        M["F"][:, 0, 9] = 0.9                       # o 9 é de longe o mais forte e só eu o vou jogar
        m = motor_mod.Motor({}, M, "mitico")
        todos = m.recomendar({"mapa_id": 1, "fase": "ban", "simultaneo": True}, 20)
        meus = m.recomendar({"mapa_id": 1, "fase": "ban", "simultaneo": True, "meus": [9, 12, 13, 14]}, 20)
        self.assertEqual(todos[0]["brawler"], 9)
        self.assertNotIn(9, [x["brawler"] for x in meus])
        self.assertLess([x["brawler"] for x in meus].index(5), 3)               # o 5 faz counter ao 9
        self.assertEqual(next(x for x in meus if x["brawler"] == 5)["ganha_ao_teu"][0], 9)

    def _bo(self):
        """O 9 é de longe o melhor do mapa e toda a gente o joga."""
        M = dict(self.M, F=self.M["F"].copy(), pop=self.M["pop"].copy())
        M["F"][:, 0, :21] = np.minimum(M["F"][:, 0, :21], 0.3)
        M["F"][:, 0, 9], M["pop"][:, 0, 9] = 0.9, 0.12
        return motor_mod.Motor({}, M, "mitico")

    def test_ban_o_melhor_so_se_ninguem_o_tem(self):
        """25/12: "o Bo é o melhor e eu não o tenho, mas o meu amigo tem: não faz sentido mandares-me bani-lo"."""
        m, sem, com = self._bo(), [1, 2, 3, 4, 6], [5, 7, 8, 9, 10]
        for cego in (True, False):
            e = {"mapa_id": 1, "fase": "ban", "simultaneo": cego, "somos_primeiros": None if cego else True}
            bans = lambda eq: [x["brawler"] for x in m.recomendar({**e, "equipa": eq}, 8)]
            eu = {"meus": sem, "eu": True, "slot": 4}
            self.assertEqual(bans([eu, {"meus": sem[1:], "slot": 5}])[0], 9)             # ninguém o tem: é o 1.º ban
            self.assertNotIn(9, bans([eu, {"meus": com, "slot": 1}]))                    # o amigo tem-no: joga-o ele
            self.assertNotIn(9, bans([{"meus": com, "eu": True, "slot": 1}]))            # tenho-o eu, sozinho
        # no Mítico, quem o tem é o último e eles escolhem 3 antes: já não deve cá chegar
        p = m.plano_bans({"mapa_id": 1, "somos_primeiros": False, "equipa": [{"meus": com, "eu": True, "slot": 6}]})
        self.assertEqual((p["trio"], p["guardar"]), ([9], []))

    def test_na_minha_vez_os_picks_antes_do_meu_contam(self):
        """25/12, Hot Potato: era a minha vez (6.º), os 3 deles à vista, mas só se viu 1 visto: as sugestões não mudaram com
        o último pick deles (o Mico)."""
        import leitura
        import equipa
        v = lambda b: {"brawler": b, "conf": 0.95, "margem": 0.4}
        l = {"draft": True, "nomes": ["Ana", "Rui", "tito"], "trancados_nos": [True, True, False], "trancados_deles": [True, False, False],
             "bans_revelados": True, "nossos": [v(3), v(4), v(None)], "deles": [v(12), v(13), v(None)], "bans_nossos": [None] * 3,
             "bans_deles": [None] * 3, "mapa": "M", "somos_primeiros": False, "slots_nos": [2, 3, 6], "fase": "minha_vez",
             "cabecalho": "YOUR PICK TURN 18s", "minha_linha": 2, "tempo": 18}

        class Falso:
            def ler(self, img, mapas, sessao):
                return copy.deepcopy(l)

            def prep(self, img):
                return False
        antigo, leitura._leitor["l"] = leitura._leitor["l"], Falso()
        equipa._drafts.clear()
        try:
            pf = {"name": "tito", "rankedRank": 15, "tag": "#P", "brawlers": [{"id": b, "power": 11} for b in range(1, 21)]}
            ler = lambda: leitura.ler(None, "tarde", {"M": (1, "gemGrab")}, lambda f: self.m, pf, lambda p: "mitico", {}, None)
            ler()
            l["deles"][2] = v(9)                      # sai o 5.º, ainda sem se ver o visto
            for _ in range(2):
                r = ler()
            self.assertEqual(r["leitura"]["trancados_deles"], [True] * 3)
            certo = self.m.recomendar({"mapa_id": 1, "modo": "gemGrab", "nossos": [3, 4], "deles": [12, 13, 9], "bans": [],
                                       "somos_primeiros": False, "meu_slot": 6, "meus": list(range(1, 21))}, 3)
            self.assertEqual(r["para_ti"][0]["brawler"], certo[0]["brawler"])
            self.assertIn(5, [x["brawler"] for x in r["para_ti"][:2]])                 # o 5 faz counter ao 9
        finally:
            leitura._leitor["l"] = antigo

    def test_nao_diz_livre_com_um_ban_por_ler(self):
        """25/12, Layer Cake: "Mr. P ficou livre" com o Mr. P banido por baixo do cartão. Com um ban por ler não se diz."""
        import comentario
        l = {"bans_revelados": True, "bans_nossos": [7, None, 8], "bans_deles": [9, 10, 11], "somos_primeiros": False,
             "bans_duvida": 1, "trancados_nos": [False] * 3, "trancados_deles": [False] * 3, "nossos": [{}] * 3, "deles": [{}] * 3}
        s, T = {}, 5000.0
        diz = lambda t: [c["txt"] for c in comentario.atualizar(s, self.m, 1, "gemGrab", {}, l, 2)[0] if c["k"] == "bans"]
        with mock.patch("time.time", lambda: T):
            self.assertEqual(diz(0), [])                                   # espera pelo que falta
        with mock.patch("time.time", lambda: T + 4):
            self.assertIn("Falta-me ler um dos bans", diz(4)[0])
            self.assertNotIn("livre", diz(4)[0])
        l.update(bans_nossos=[7, 1, 8], bans_duvida=0)                     # leu-se: era o mais forte do mapa
        with mock.patch("time.time", lambda: T + 5):
            f = diz(5)
        self.assertEqual(len(f), 1)
        self.assertIn("ficou livre", f[0])
        self.assertNotIn("{b1}", f[0])

    def test_urgencia_na_vez_e_bans(self):
        import leitura
        pk = {"nossos": [None]*3, "deles": [None]*3}
        s = {}
        l = {"fase": "minha_vez", "tempo": 4, "bans_por_ler": 2}
        def falta(t):
            return leitura._falta_ler(s, l, 0, True, True, 1, pk, t)
        self.assertEqual(falta(100.), "bans")
        self.assertIsNone(falta(100.26))
        s.clear()
        l.update(fase="ban", tempo=10)
        self.assertEqual(falta(101.), "equipa")
        l["tempo"] = 3
        self.assertIsNone(falta(101.1))

    def test_ban_do_amigo_dispensa_espreita(self):
        import leitura
        s = {"bans_amigo": {"deles0": 8}}
        l = {"draft": True, "tapados": ["deles0"], "fase": "pick", "bans_revelados": True}
        self.assertFalse(leitura._espreitar(s, {"leitura": l}, False, False, 1000))
        s["bans_amigo"].clear()
        self.assertTrue(leitura._espreitar(s, {"leitura": l}, False, False, 1001))

    def test_espreitar_por_baixo_do_cartao(self):
        """25/12: o cartão estava em cima do ícone do meu ban e o Trunfo não soube que bani o Bo. A app esconde-o só para
        uma imagem, quando falta saber o que lá está; e poucas vezes por draft, para não se notar."""
        import leitura
        s, T, pedidos = {"bans": {}}, 1000.0, []
        base = {"draft": True, "tapados": ["nossos0"], "mapa": "M", "nomes": ["a", "b", "c"], "slots_nos": [1, 4, 5],
                "trancados_nos": [False] * 3, "trancados_deles": [False] * 3, "nossos": [{}] * 3, "deles": [{}] * 3}

        def volta(t, l, toque=False):
            if leitura._espreitar(s, {"leitura": dict(base, **l)}, toque, False, T + t):
                pedidos.append(round(t, 1))
                leitura._espreitar(s, {"leitura": dict(base, **l, tapados=[])} if "tapados" not in l else {"leitura": dict(base, **l)},
                                   False, True, T + t + 0.1)
        # bans, 20 s: toca num brawler aos 8 s; a lista de brawlers aberta (coberto) nunca faz piscar
        for k in range(50):
            volta(k * 0.4, {"fase": "ban", "tempo": 20 - k * 0.4, "bans_revelados": False, "coberto": 10 <= k < 19}, toque=k == 20)
        self.assertLessEqual(len(pedidos), 5)
        self.assertTrue(any(8.3 <= t <= 9.3 for t in pedidos), pedidos)       # logo a seguir ao toque
        # revelados: pede logo; depois de lido não pede mais, nem nas vezes seguintes (só o ban está tapado)
        n = len(pedidos)
        volta(21.0, {"fase": "pick", "tempo": 20, "bans_revelados": True})
        self.assertEqual(len(pedidos), n + 1)
        s["bans"]["nossos0"] = 14
        for k in range(100):
            volta(22 + k * 0.4, {"fase": "pick", "tempo": 20 - (k % 25) * 0.8, "bans_revelados": True})
        self.assertEqual(len(pedidos), n + 1)
        # nada tapado: nunca
        for k in range(20):
            volta(80 + k, {"fase": "pick", "tempo": 20 - k, "bans_revelados": True, "tapados": []})
        self.assertEqual(len(pedidos), n + 1)

    def test_diamante_dois_telemoveis(self):
        """O Bo da história, com os dois telemóveis no Diamante: nenhum manda banir o 9 e o plano é o mesmo nos dois.
        Se o 9 for grátis nesta temporada, conta para quem não o tem."""
        import leitura
        import equipa
        m = self._bo()
        vazio = {"brawler": None, "conf": 0, "margem": 0}
        l = {"draft": True, "nomes": ["Rui", "tito", "Outro"], "trancados_nos": [False] * 3, "trancados_deles": [False] * 3,
             "bans_revelados": False, "nossos": [vazio] * 3, "deles": [vazio] * 3, "bans_nossos": [None] * 3,
             "bans_deles": [None] * 3, "mapa": "M", "somos_primeiros": None, "slots_nos": None, "fase": "ban",
             "cabecalho": "BAN A BRAWLER 20s", "bans_a_escolher": [None] * 3}

        class Falso:
            def ler(self, img, mapas, sessao):
                return dict(l)

            def prep(self, img):
                return False
        antigo, leitura._leitor["l"] = leitura._leitor["l"], Falso()
        try:
            for caso, dele, gratis in (("tem", [5, 7, 8, 9, 10], []), ("ninguem", [5, 7, 8, 10], []), ("gratis", [5, 7, 8, 10], [9])):
                equipa._drafts.clear()
                pf = {k: {"name": k, "rankedRank": 11, "tag": "#" + k, "_gratis": gratis, "brawlers": [
                    {"id": b, "power": 11} for b in v]} for k, v in (("tito", [1, 2, 3, 4, 6]), ("Rui", dele))}
                r = {}
                for _ in range(3):
                    for k in pf:
                        r[k] = leitura.ler(None, caso + k, {"M": (1, "gemGrab")}, lambda f: m, pf[k], lambda p: "todos", {}, None)
                bans = {b["brawler"] for x in r.values() for b in x["banir"] + x["bans_equipa"]}
                trio = {k: {(t["nome"], t["brawler"]) for t in x["trio"]} for k, x in r.items()}
                self.assertEqual(trio["tito"], trio["Rui"], caso)
                self.assertEqual(9 in bans, caso == "ninguem", caso)
                self.assertEqual(9 in {b for _, b in trio["tito"]}, caso != "ninguem", caso)
        finally:
            leitura._leitor["l"] = antigo

    def test_trio_dos_bans_e_o_dos_picks(self):
        """O trio que se mostra nos bans é o que o Trunfo manda jogar a seguir, em Diamante e no Mítico."""
        import equipa
        rng = np.random.RandomState(5)
        for _ in range(40):
            cego, prim = bool(rng.randint(2)), bool(rng.randint(2))
            slots = None if cego else list(rng.permutation([1, 4, 5] if prim else [2, 3, 6]))
            ms = [{"linha": i, "nome": str(i), "meus": [int(b) for b in rng.choice(np.arange(1, 21), 8, replace=False)]}
                  for i in range(rng.randint(2, 4))]
            e = {"mapa_id": 1, "simultaneo": cego, "somos_primeiros": None if cego else prim, "bans": []}
            eq = [{**x, "eu": i == 0, "slot": slots[i] if slots else None} for i, x in enumerate(ms)]
            p = self.m.plano_bans({**e, "equipa": eq})
            picks = equipa.plano_equipa(self.m, e, ms, [None] * 3, "pick", [], slots)
            self.assertEqual({x["linha"]: x["pick"] for x in picks}, {i: b for i, b in enumerate(p["trio"])})
            for x, b in zip(ms, p["trio"]):
                self.assertIn(b, x["meus"])
            self.assertEqual(len(set(p["trio"])), len(ms))
            bans = {x["brawler"] for x in self.m.recomendar({**e, "equipa": eq, "fase": "ban"}, 8)}
            self.assertFalse(bans & set(p["guardar"]))
            if cego:
                self.assertEqual(p["guardar"], p["trio"])

    def test_o_mais_disputado_fica_para_quem_escolhe_primeiro(self):
        """Mítico: dois amigos têm os mesmos brawlers; o que eles mais jogam é para quem escolhe antes."""
        m, meus = self._bo(), [9, 12, 13, 14]
        for s1, s2 in ((1, 5), (5, 1), (2, 6), (6, 2)):
            r = m.conjunto({"mapa_id": 1, "somos_primeiros": 1 in (s1, s2), "meu_slot": min(s1, s2)},
                           [{"meus": meus, "slot": s1}, {"meus": meus, "slot": s2}])
            self.assertEqual(r[0 if s1 < s2 else 1], 9)

    def test_comentario_dos_bans_diz_o_mesmo_que_o_cartao(self):
        """Quem abre vê X no cartão dele: o comentário de todos diz X, nunca outro (23/12: El Primo contra Bibi)."""
        import comentario
        cm = comentario.Comentador(self.m, 1, "brawlBall", {})
        t = cm.bans([1], {1}, False, abrir=(12, "Rui", False))
        self.assertIn("Rui abre: o Trunfo sugere-lhe {b12}", t["txt"])
        self.assertEqual(t["b"], 12)
        self.assertNotIn("abrir com ele", cm.bans([1], {1}, False)["txt"])

    def test_pick_cedo_com_counters_livres_avisa(self):
        """Um pick nosso feito cedo, com um counter dele ainda livre e picks deles por fazer, não fica a verde sem
        aviso (o motor desconta esse risco; o comentário tem de dizer o mesmo). No último pick não há aviso."""
        import comentario
        cm = comentario.Comentador(self.m, 1, "gemGrab", {})
        r = cm.pick_nosso(9, 2, False, [], [1], {1, 9}, None, False, [], deles_depois=2)
        self.assertIn("O perigo é {b5}", r["txt"])
        self.assertNotEqual(r["tipo"], "bom")
        # o que o Trunfo te sugeriu não leva a seguir "havia melhor" (Rico, 24/12)
        r = cm.pick_nosso(12, 4, True, [], [1], {1, 12}, None, False, [], recs=[12, 9])
        self.assertIn("Era a 1.ª sugestão", r["txt"])
        # e o comentário usa sempre a mesma conta das sugestões: não inventar sugestões que o jogador não viu
        e = {"mapa_id": 1, "modo": "gemGrab", "bans": [2], "nossos": [], "deles": [1], "somos_primeiros": False, "meu_slot": 2}
        sug = [x["brawler"] for x in self.m.recomendar(e, 20)]
        for b in sug[:3]:
            self.assertNotIn("sugest", cm.pick_nosso(b, 2, True, [], [1], {1, 2, b}, None, False, [2], estado=e)["txt"])
        ult = cm.pick_nosso(sug[-1], 2, True, [], [1], {1, 2, sug[-1]}, None, False, [2], estado=e)["txt"]
        self.assertNotIn("preferia", ult)
        self.assertNotIn("Havia melhor", ult)
        r = cm.pick_nosso(9, 6, False, [], [1], {1, 9}, None, False, [], deles_depois=0)
        self.assertNotIn("ainda escolhem", r["txt"])

    def test_mapa_e_linha_com_o_amigo(self):
        """Um telemóvel que não lê o mapa usa o do amigo no mesmo draft; e depois de a equipa confirmar um pick,
        um frame sem o meu nome lido não me tira da linha nem da equipa."""
        import leitura
        import equipa

        class Falso:
            l = None

            def ler(self, img, mapas, sessao):
                return dict(self.l)

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        equipa._drafts.clear()
        try:
            bw = [{"id": b, "power": 11} for b in range(1, 21)]
            marta = {"name": "Marta", "rankedRank": 14, "tag": "#BER2", "brawlers": bw}
            lyc = {"name": "Pinto", "rankedRank": 13, "tag": "#LYC2", "brawlers": bw}
            vazio = {"brawler": None, "conf": 0, "margem": 0}
            base_l = {"draft": True, "fase": "pick", "cabecalho": "RUI PICK TURN 15s", "nomes": ["Rui", "Pinto", "Marta"],
                      "trancados_nos": [False] * 3, "trancados_deles": [False] * 3, "bans_revelados": True,
                      "nossos": [vazio] * 3, "deles": [vazio] * 3, "mapa": "M", "slots_nos": [1, 4, 5],
                      "somos_primeiros": True}
            mapas = {"M": (7, "knockout")}
            args = lambda p: (mapas, lambda f: self.m, p, lambda x: "mitico", {}, None)
            lt.l = base_l
            leitura.ler(None, "map-marta", *args(marta))
            lt.l = dict(base_l, mapa=None)
            r = leitura.ler(None, "map-lyc", *args(lyc))
            self.assertEqual(r["leitura"]["mapa"], "M")
            self.assertEqual(r["mapa_id"], 7)
            self.assertEqual(r["eu_linha"], 1)
            self.assertEqual(r["leitura"]["nome_bate"], [False, True, False])
            # a linha 0 confirmou; neste frame o meu nome não se leu: continuo na linha 1 e na equipa
            lt.l = dict(base_l, mapa=None, nomes=["Rui", None, "Marta"], trancados_nos=[True, False, False],
                        nossos=[{"brawler": 3, "conf": 0.9, "margem": 0.3}, vazio, vazio])
            r = leitura.ler(None, "map-lyc", *args(lyc))
            self.assertEqual(r["eu_linha"], 1)
            self.assertEqual(r["amigos"], ["Marta"])
            # outro telemóvel que não lê o mapa nem o próprio nome: usa o mapa do draft pelos nomes dos colegas
            outro = {"name": "Zeca", "rankedRank": 13, "tag": "#ZEC2", "brawlers": bw}
            lt.l = dict(base_l, mapa=None, nomes=["Rui", None, "Marta"])
            r = leitura.ler(None, "map-zeca", *args(outro))
            self.assertEqual(r["leitura"]["mapa"], "M")
            self.assertIsNone(r["eu_linha"])
        finally:
            leitura._leitor["l"] = antigo

    def test_fraco_no_mapa_nao_sobe_com_os_pares(self):
        """Um brawler normal no geral mas fraco NESTE mapa não pode ganhar pontos de counter/sinergia só por isso
        (antes os pares, quase todos de outros mapas, eram comparados com as forças do mapa: Gene a 26 % no mapa
        saía em 1.º com picks já feitos)."""
        d, M, _ = simular(60000, {}, brawlers=12, mapas=8, semente=3,
                          por_mapa={(m, 7): (-1.2 if m == 1 else 0.2) for m in range(1, 9)})
        m = motor_mod.Motor(d["faixas"]["mitico"], M, "mitico")
        r = m.recomendar({"mapa_id": 1, "nossos": [1, 2], "deles": [3, 4, 5], "bans": [], "somos_primeiros": False}, 12)
        ordem = [x["brawler"] for x in r]
        self.assertEqual(ordem[-1], 7, ordem)                   # fica em último, não sobe com os pares
        niv = m._niveis(1, None)
        self.assertLess(abs(m.residuo(niv, "contra", 7, 3)[0]), 0.3)
        self.assertLess(abs(m.residuo(niv, "com", 7, 1)[0]), 0.3)

    def test_mais_forte_primeiro(self):
        r = self.m.recomendar({"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "somos_primeiros": True})
        self.assertEqual(r[0]["brawler"], 1)

    def test_memoria(self):
        e = {"mapa_id": 1, "nossos": [3], "deles": [9], "bans": [1], "somos_primeiros": True}
        r1 = self.m.recomendar(e, 4)
        r1[0]["brawler"] = -1                       # quem recebe mexe na lista: a memória não pode mudar
        r2 = self.m.recomendar(dict(e), 4)
        self.assertNotEqual(r2[0]["brawler"], -1)
        self.assertEqual(r2, self.m._recomendar(e, 4))
        self.assertNotEqual(self.m.recomendar({**e, "deles": [5]}, 4), r2)   # estado diferente, conta nova

    def test_solo_e_duo_contam_a_equipa_inteira(self):
        # medido a 29/12: ignorar a sinergia com os desconhecidos dava listas piores nos quatro testes
        for slot, lado in enumerate(motor.ORDEM, 1):
            o = [i for i in range(1, slot) if motor.ORDEM[i-1] == lado]
            e = [i for i in range(1, slot) if i not in o]
            for cego in (True, False):
                st = dict(mapa_id=1, meu_slot=slot, somos_primeiros=not lado, nossos=o, deles=[] if cego else e,
                          bans=[7], meus=[7,10,11,12], simultaneo=cego)
                def lista(**k):
                    return [(x["brawler"], x["prob"], x["avaliacao"]["nota"], x["com"]) for x in self.m._recomendar(dict(st, **k))]
                self.assertEqual(lista(), lista(solo=True))
                self.assertEqual(lista(), lista(duo=True, parceiro=(o or [None])[0]))
        self.assertTrue(self.m._recomendar(dict(st, solo=True))[0]["avaliacao"]["solo"])
        self.assertTrue(self.m._recomendar(dict(st, duo=True))[0]["avaliacao"]["duo"])

    def test_duo_expira_e_volta_a_solo(self):
        import equipa
        equipa._drafts.clear()
        def entra(sid, nome, linha, segundos):
            with mock.patch("time.time", return_value=1000+segundos):
                return equipa.ligar(sid,"M",["Ana","Rui","X"],nome,[1,2],linha_certa=linha,ini=999)[0]
        self.assertEqual(len(entra("a","Ana",0,0)),1)
        self.assertEqual(len(entra("b","Rui",1,1)),2)
        self.assertEqual(len(entra("a","Ana",0,8)),2)
        self.assertEqual(len(entra("a","Ana",0,14)),1)
        self.assertEqual(len(entra("b","Rui",1,15)),2)
        equipa._drafts.clear()

    def test_solo_conta_o_par_com_quem_ja_escolheu(self):
        ctx = self.m._niveis(1, None)
        old = ctx.C.copy()
        try:
            st = dict(mapa_id=1, nossos=[1,2], deles=[3,4,5], meu_slot=6, meus=[10,11,12], solo=True)
            antes = {x["brawler"]: x["avaliacao"]["nota"] for x in self.m._recomendar(st)}
            ctx.C[10,1] += 1
            ctx.C[1,10] += 1
            depois = {x["brawler"]: x["avaliacao"]["nota"] for x in self.m._recomendar(st)}
            self.assertGreater(depois[10], antes[10])
            self.assertEqual(depois[11], antes[11])
        finally:
            ctx.C[:] = old

    def test_solo_ultimo_segue_a_vitoria(self):
        ctx = self.m._niveis(1,None)
        ctx.s[:] = 0
        ctx.raro[:] = ctx.pouco_teu[:] = 0
        ctx.pop[:] = .05
        ctx.K[:] = 0
        ctx.K[10,3:6] = [.65,-.10,-.15]
        ctx.K[11,3:6] = [.13,.13,.13]
        ctx.C[10,1] = 1
        st = dict(mapa_id=1,nossos=[1,2],deles=[3,4,5],meu_slot=6,meus=[10,11])
        self.assertEqual(self.m.recomendar(st)[0]["brawler"],10)
        # sozinho é a mesma conta: o par com o colega conta, e a 1.ª sugestão é a que dá mais % de vitória
        r = self.m.recomendar(dict(st,solo=True))
        self.assertEqual(r[0]["brawler"],10)
        self.assertGreater(r[0]["prob"],r[1]["prob"])
        self.assertEqual(r[0]["avaliacao"]["risco"],0.)

    def test_solo_abrir_e_cego(self):
        ctx = self.m._niveis(1,None)
        ctx.s[:] = 0
        ctx.raro[:] = ctx.pouco_teu[:] = 0
        ctx.pop[:] = .05
        ctx.K[:] = 0
        ctx.K[9,5],ctx.K[5,9] = -1.,1.
        ctx.s[9] = .05
        st = dict(mapa_id=1,meu_slot=1,somos_primeiros=True,meus=[9,10],solo=True)
        a = self.m.recomendar(st)
        b = self.m.recomendar(dict(st,simultaneo=True))
        self.assertEqual(a[0]["brawler"],10)
        self.assertLess(a[1]["avaliacao"]["risco"],b[1]["avaliacao"]["risco"])
        self.assertEqual(self.m.recomendar(dict(st,bans=[5]))[0]["brawler"],9)

    def test_comentario_preserva_estimativa(self):
        import comentario
        cm = comentario.Comentador(self.m,1,"gemGrab",{})
        st = dict(mapa_id=1,nossos=[20,2],deles=[3,4],meu_slot=5,somos_primeiros=True,solo=True,meus=[10,11])
        def frase(b,estado):
            return cm.pick_nosso(b,5,True,[20,2],[3,4],{20,2,3,4,b},None,True,[],estado=estado)["txt"]
        self.assertIn("39%",frase(10,dict(st,previstas={10:.39})))
        alt = next(x for x in self.m.recomendar(st) if x["brawler"]==11)
        self.assertIn(str(int(100*alt["prob"]+.5))+"%",frase(11,dict(st,previstas={10:.39})))
        self.assertNotIn("%",frase(11,st))
        self.assertNotIn("%",frase(10,dict(st,previstas={10:.39},meu_slot=2)))

    def test_trios_partilhados_equivalentes(self):
        ctx = self.m._niveis(1,None)
        for cego in (True, False):
            v = self.m._valores(ctx,[3],[],[8,9],cego,3,1)
            sim = self.m._trios_partilhados(ctx,[3],v["pe"])
            for c in (1,4,10,12):
                ref = self.m._cenarios(ctx,c,[3],[],v["pe"][c],3,.23)
                np.testing.assert_allclose(sim(c,.23),ref,atol=.00001)

    def test_ban_com_substituto_e_amostra(self):
        ctx = self.m._niveis(1,None)
        ctx.s[:] = 0.
        ctx.s[2] = .25
        ctx.s[3] = .10
        ctx.K[:,9] = 0.
        ctx.K[5,9] = 2.
        ctx.nK[5,9] = 1
        ctx.pop[:] = .05
        ctx.ban[:] = 0.
        plano = dict(trio=[9],guardar=[9],chega=[1.],membros=[{"eu":True}])
        r = self.m.recomendar(dict(mapa_id=1,fase="ban",plano=plano,bans=[1]),20)
        self.assertEqual(r[0]["brawler"],2)
        self.assertGreater(r[0]["margem_ban"],0.)
        self.assertFalse(any(x.get("ganha_a") for x in r))
        self.assertFalse({9,1}.intersection(x["brawler"] for x in r))

    def test_seis_posicoes_e_notas(self):
        for slot, lado in enumerate(motor.ORDEM, 1):
            o = [i for i in range(1, slot) if motor.ORDEM[i-1] == lado]
            e = [i for i in range(1, slot) if i not in o]
            st = dict(mapa_id=1, nossos=o, deles=e, somos_primeiros=not lado,
                      meu_slot=slot, bans=[10], meus=list(range(1,21)))
            self.assertEqual(self.m._faltam(st,len(o),len(e)), (False,3-len(e),2-len(o)))
            with mock.patch.object(self.m, "_cenarios", wraps=self.m._cenarios) as f:
                r = self.m.recomendar(st)
                if len(e) in (1,2):
                    self.assertEqual(f.call_count,20-slot)
            self.assertEqual(len(r),5)
            self.assertFalse(set(o+e+[10]).intersection(x["brawler"] for x in r))
            notas = [x["avaliacao"]["nota"] for x in r]
            self.assertEqual(notas, sorted(notas,reverse=True))
            json.dumps(r,allow_nan=False)

    def test_impacto_pessoal(self):
        import pessoal
        p = pessoal.Pessoal(tempfile.mkdtemp())
        agora = int(time.time())
        self.m.metricas = self.dados["faixas"]["todos"]
        def avaliar(mid, k, d, dano):
            p.historico = lambda tag: {0:[agora,7,1,"gemGrab",mid,k,d,dano]}
            return p.por_draft("#P",self.m,1,"gemGrab")[7]
        forte = avaliar(1,11,2,90000)
        self.assertLess(forte[0],.08)
        self.assertGreater(forte[0], avaliar(2,11,2,90000)[0])
        self.assertGreater(forte[0], avaliar(1,1,7,4000)[0])
        self.assertEqual(avaliar(1,None,None,None)[4],0)
        r = self.m.recomendar(dict(mapa_id=1,meus=[7],mestria={7:forte}))[0]
        self.assertEqual(r["avaliacao"]["jogos_mapa"],1)

    def test_regras_dos_profissionais(self):
        import regras
        cod = lambda *a, **k: {c for _, c in regras.regras(*a, **k)}
        TICK, PIPER, NITA, BULL, FRANK, POCO, GENE, RICO = 22, 15, 8, 2, 20, 13, 21, 4
        self.assertIn("arti_livre", cod(TICK, [NITA, POCO], [PIPER, NITA, RICO], "gemGrab"))
        self.assertNotIn("arti_livre", cod(TICK, [NITA, POCO], [PIPER, BULL, RICO], "gemGrab"))
        self.assertIn("arti_cedo", cod(TICK, [], [PIPER], "gemGrab", eles_depois=2))
        self.assertNotIn("arti_cedo", cod(TICK, [], [], "gemGrab", cego=True))
        self.assertIn("falta_anti", cod(NITA, [POCO], [RICO], "brawlBall"))
        self.assertIn("sem_anti", cod(GENE, [POCO, RICO], [], "brawlBall"))
        self.assertIn("salta_e_anti", cod(BULL, [NITA], [], "hotZone"))
        self.assertIn("tanque_livre", cod(FRANK, [NITA], [RICO, POCO, PIPER], "bounty"))
        self.assertIn("dois_atiradores", cod(PIPER, [3], [], "heist"))
        self.assertNotIn("dois_atiradores", cod(PIPER, [3], [], "bounty"))      # aqui os atiradores são normais
        m = regras.motivo(RICO, [], [BULL], "gemGrab", [(BULL, 3.0)])
        self.assertEqual(m["curto"], "Bate {b16000002}")
        self.assertIsNone(regras.motivo(RICO, [], [], "gemGrab").get("curto"))

    def test_regras_so_desempatam(self):
        ctx = self.m._niveis(1, None)
        ctx.s[:] = 0
        ctx.raro[:] = ctx.pouco_teu[:] = 0
        ctx.pop[:] = .05
        ctx.K[:] = ctx.C[:] = 0
        st = dict(mapa_id=1, nossos=[6, 7], deles=[3, 4, 9], meu_slot=6, meus=[5, 11])      # 5 = Spike (anti-tanque)
        import regras
        modo = self.m._modo(st)
        self.assertIn(modo, regras.AGRESSIVOS)
        ctx.s[11] = .015
        self.assertEqual(self.m._recomendar(st)[0]["brawler"], 5)        # quase iguais: ganha a regra
        ctx.s[11] = .05
        r = self.m._recomendar(st)
        self.assertEqual(r[0]["brawler"], 11)                            # diferença a sério: manda o modelo
        self.assertEqual(next(x for x in r if x["brawler"] == 5)["motivo"]["curto"], "Falta-vos anti-tanque")

    def test_bans_pela_ordem_dos_picks(self):
        ctx = self.m._niveis(1, None)
        ctx.s[:] = .1
        ctx.pop[:] = .05
        ctx.ban[:] = 0
        ctx.K[:] = 0
        plano = dict(trio=[], guardar=[], chega=[], membros=[])
        def primeiro(**k):
            return self.m._recomendar(dict(mapa_id=1, fase="ban", plano=plano, **k), 20)[0]
        self.assertNotIn("motivo", primeiro())
        self.assertIn(primeiro(primeiros=True)["brawler"], {6, 9, 2, 11, 18})
        self.assertIn(primeiro(primeiros=False)["brawler"], {5, 8, 12})

    def test_producao_com_limites(self):
        import impacto
        self.assertEqual(impacto.producao([None,None,None],[1,3,4,30]),0)
        self.assertTrue(0 < impacto.producao([30,0,500],[1,3,4,30]) <= .08)

    def test_primeiro_pick_solido(self):
        """1.º pick: um brawler com um counter forte e jogável fica atrás de um igualmente forte sem counters, porque
        eles ainda podem responder. Às cegas ninguém responde: aí não se desconta nada por isso."""
        M = dict(self.M, F=self.M["F"].copy(), K=self.M["K"].copy())
        M["K"][:] = 0
        M["K"][:, 5, 9], M["K"][:, 9, 5] = 1.2, -1.2
        M["F"][:, 0, 9] = M["F"][:, 0, 12] = 0.4
        M["F"][:, 0, 5] = 0.0
        m = motor_mod.Motor({}, M, "mitico")
        e = {"mapa_id": 1, "nossos": [], "deles": [], "bans": [1]}
        r = {x["brawler"]: x for x in m.recomendar({**e, "somos_primeiros": True, "meu_slot": 1}, 20)}
        c = {x["brawler"]: x for x in m.recomendar({**e, "simultaneo": True}, 20)}
        self.assertGreater(r[12]["prob"], r[9]["prob"])
        self.assertLess(r[9]["pior"], r[12]["pior"])
        self.assertEqual(r[9]["perigos"][0][0], 5)
        self.assertGreater(r[12]["prob"] - r[9]["prob"], c[12]["prob"] - c[9]["prob"])

    def test_conjunto_amigos_e_o_melhor(self):
        """O plano de equipa é a melhor de todas as combinações dos brawlers dos amigos (conferido uma a uma)."""
        import itertools
        ms = [{"meus": [3, 7, 8]}, {"meus": [4, 9, 12]}, {"meus": [5, 3, 13]}]
        e = {"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "simultaneo": True}
        r = self.m.conjunto(e, ms)
        ctx = self.m._niveis(1, None)
        v = max((x for x in itertools.product(*[x["meus"] for x in ms]) if len(set(x)) == 3),
                key=lambda t: self.m._margem(ctx, list(t), []))
        dif = self.m._margem(ctx, list(v), []) - self.m._margem(ctx, r, [])
        self.assertLess(dif, 0.03)
        self.assertEqual(r[:2], [3, 4])

    def test_todos_os_drafts_dao_respostas_validas(self):
        """Centenas de drafts ao calhas, nos dois formatos e em todas as alturas: nunca sai um banido, um já escolhido
        ou um que a pessoa não tem; as percentagens fazem sentido (pior <= média <= melhor)."""
        import random
        rnd = random.Random(11)
        for i in range(400):
            bs = rnd.sample(range(1, 21), 20)
            bans, bs = bs[:rnd.randint(0, 6)], bs[6:]
            cego = rnd.random() < 0.5
            nos, bs = bs[:rnd.randint(0, 2)], bs[2:]
            deles = [] if cego else bs[:rnd.randint(0, 3)]
            meus = rnd.sample(range(1, 21), rnd.randint(8, 20))
            e = {"mapa_id": rnd.choice([1, 99, None]), "modo": "gemGrab", "nossos": nos, "deles": deles, "bans": bans,
                 "meus": meus, "mestria": {rnd.randint(1, 20): [0.1, 5, 8]}}
            e.update({"simultaneo": True} if cego else {"somos_primeiros": rnd.random() < 0.5, "meu_slot": rnd.randint(1, 6)})
            r = self.m.recomendar(e, 5)
            self.assertTrue(r)
            fora = set(bans) | set(nos) | (set() if cego else set(deles))
            livres = set(meus) - fora
            for x in r:
                self.assertNotIn(x["brawler"], fora)
                if livres:
                    self.assertIn(x["brawler"], livres)
                self.assertTrue(0.02 < x["prob"] < 0.98)
                if "pior" in x:
                    self.assertLessEqual(x["pior"], x["prob"] + 0.003)
                    self.assertGreaterEqual(x["melhor"], x["prob"] - 0.003)
            self.assertEqual(len({x["brawler"] for x in r}), len(r))
            b = self.m.recomendar({**e, "fase": "ban"}, 5)
            self.assertFalse({x["brawler"] for x in b} & set(bans))
            eq = nos + [x["brawler"] for x in r[:3 - len(nos)]]
            p = self.m.contra_provaveis({**e, "nossos": eq[:3]})
            if len(deles) < 3:
                self.assertLessEqual(p["pior"], p["prob"])
                self.assertFalse(set(p["pior_equipa"][len(deles):]) & set(bans))
                self.assertEqual(len(set(p["pior_equipa"])), 3)

    def test_counter(self):
        r = self.m.recomendar({"mapa_id": 1, "nossos": [], "deles": [9], "bans": [1], "somos_primeiros": False})
        self.assertEqual(r[0]["brawler"], 5, r[:3])
        self.assertGreater(r[0]["contra"]["9"][0], 5)

    def test_sinergia(self):
        r = self.m.recomendar({"mapa_id": 1, "nossos": [3], "deles": [], "bans": [1], "somos_primeiros": True})
        self.assertEqual(r[0]["brawler"], 4, r[:3])

    def test_sem_escolhas_legais(self):
        for meus in ([], [1]):
            e = {"mapa_id": 1, "meus": meus, "bans": [1], "plano_meu": 1}
            self.assertEqual(self.m.recomendar(e), [])
        for n in (2, 3):
            self.assertIsNone(self.m.conjunto({"mapa_id": 1}, [{"meus": [1]}] * n))

    def test_plano_comum_fora_dos_cinco(self):
        e = {"mapa_id": 1, "meus": list(range(1, 21)), "deles": [7, 8, 9], "meu_slot": 6}
        self.assertNotIn(20, [p["brawler"] for p in self.m.recomendar(e)])
        self.assertEqual(self.m.recomendar(dict(e, plano_meu=20))[0]["brawler"], 20)
        self.assertNotIn(20, [p["brawler"] for p in self.m.recomendar(dict(e, plano_meu=20, bans=[20]))])

    def test_previsao_e_leitura(self):
        import leitura
        s = {"_picks": {"nossos": [1, 2, 3], "deles": [4, 5, 6]},
             "_ctx": {"mapa_id": 1, "eu": 0}, "_ajustes_linha": {0: {1: .08}}}
        p = leitura._plano_com_picks(self.m, s, {})
        self.assertFalse(p["parcial"])
        self.assertGreater(p["previsao"], p["previsao_base"])
        self.assertLessEqual(p["previsao"] - p["previsao_base"], .021)
        s["_picks"]["deles"] = [4, 5, 1]
        self.assertIsNone(leitura._plano_com_picks(self.m, s, {}))
        s["_picks"]["deles"] = [4, 5, None]
        self.assertTrue(leitura._plano_com_picks(self.m, s, {})["parcial"])
        s["_ctx"]["cego"] = True
        s["_picks"]["deles"] = [None] * 3
        p = leitura._plano_com_picks(self.m, s, {})
        self.assertTrue(p["cego"])
        self.assertEqual((p["lidos"], p["esperados"]), (3, 3))
        self.assertFalse(p["parcial"])

    def test_nao_contra_si_proprio(self):
        ctx = self.m._niveis(1, None)
        v = self.m._valores(ctx, [], [], [1], False, 3, 0)
        self.assertTrue(np.all(np.diag(v["pe"]) == 0))

    def test_conforto_nao_anula_vantagem(self):
        m = TesteRaros()._motor()
        ctx = m._niveis(7, None)
        ctx.s[1:4], ctx.s[4:7] = -.09, .09
        ctx.pop[:] = .02
        ctx.raro[:] = ctx.pouco_teu[:] = 0.
        ms = [{"meus": [i, i+3], "mestria": {i: [.28, 40, 60]}, "slot": q}
              for i, q in zip([1, 2, 3], [1, 4, 5])]
        for cego in (True, False):
            e = {"mapa_id": 7, "simultaneo": cego, "somos_primeiros": True}
            self.assertEqual(m.conjunto(e, ms), [4, 5, 6])

    def test_sinergia_fora_dos_dezoito(self):
        m = TesteRaros()._motor()
        ctx = m._niveis(7, None)
        ctx.s[19] = -.45
        ctx.C[19, 20] = ctx.C[20, 19] = 2.
        trio = m.conjunto({"mapa_id": 7, "simultaneo": True},
                          [{"meus": list(range(1, 20))}, {"meus": [20]}, {"meus": [21]}])
        self.assertEqual(trio, [19, 20, 21])

    def test_so_os_meus(self):
        r = self.m.recomendar({"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "somos_primeiros": True,
                               "meus": [7, 8, 20]})
        self.assertEqual({x["brawler"] for x in r}, {7, 8, 20})
        self.assertEqual(r[-1]["brawler"], 20)

    def test_plano_de_jogo(self):
        import plano
        classes = {5: "Controller", 3: "Tank", 4: "Marksman", 9: "Assassin", 10: "Support", 11: "Artillery"}
        p = plano.plano(self.m, 1, "gemGrab", [5, 3, 4], [9, 10, 11], classes, eu_linha=0, linhas=[0, 1, 2])
        self.assertIsNotNone(p)
        self.assertEqual(p["linhas"][0]["adversario"], 9)       # o 5 faz counter ao 9: fica com ele
        self.assertEqual(p["linhas"][0]["intensidade"], "agressivo")
        self.assertTrue(p["linhas"][0]["eu"])
        self.assertEqual([l["posicao"] for l in p["linhas"]].count("meio"), 1)
        self.assertGreater(p["previsao"], 0.5)                   # 3 e 4 juntos + counter ao 9
        self.assertIn("{b", p["objetivo"])
        self.assertEqual(p["linhas"][0]["procura"][0], 9)         # o 5 ganha ao 9: é quem ele procura
        self.assertTrue(p["linhas"][0]["faz"] and p["linhas"][0]["evitar"])
        # do outro lado: o 9 deve evitar o 5, e o 5 é quem a equipa deve focar
        p2 = plano.plano(self.m, 1, "gemGrab", [9, 3, 4], [5, 10, 11], classes, eu_linha=0, linhas=[0, 1, 2])
        self.assertEqual(p2["linhas"][0]["evita"][0], 5)
        self.assertLess(p2["linhas"][0]["evita"][1], 0)
        self.assertEqual(p2["foco"][0], 5)

    def test_equipa(self):
        import equipa
        nomes = ["avomaisfixe", "tito", "KTZ"]
        m1, l1 = equipa.ligar("a", "Mapa X", nomes, "tito", [7, 8, 20])
        m2, l2 = equipa.ligar("b", "Mapa X", ["avomaisfixe |", "tito", "KTZ"], "avomaisfixe", [7, 12, 13])
        self.assertEqual((l1, l2), (1, 0))
        self.assertEqual(len(m2), 2)
        base = {"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "somos_primeiros": False}
        pl = equipa.plano_equipa(self.m, base, m2, [None, None, None], "pick", [])
        picks = {p["linha"]: p["pick"] for p in pl}
        self.assertNotEqual(picks[0], picks[1])                  # nunca o mesmo brawler para os dois
        self.assertIn(picks[1], [7, 8, 20])
        bans = equipa.plano_equipa(self.m, base, m2, [None] * 3, "ban", [{"brawler": 1}, {"brawler": 2}])
        self.assertEqual([b["ban"] for b in bans], [1, 2])
        self.assertEqual(len(equipa.ligar("c", "Outro mapa", nomes, "KTZ", [1])[0]), 1)   # outro draft: só ele próprio
        # draft cancelado e outro logo a seguir, mesmos colegas e mapa: a sessão antiga de cada um sai
        m3, _ = equipa.ligar("a2", "Mapa X", nomes, "tito", [7, 8, 20])
        self.assertEqual(sorted(m["sid"] for m in m3), ["a2", "b"])
        with equipa._lock:                                   # "b" saiu há 30 s e a linha dele é agora de outro
            for d in equipa._drafts.values():
                if "b" in d["membros"]:
                    d["membros"]["b"]["visto"] -= 30
        m4, l4 = equipa.ligar("d", "Mapa X", ["Novo", "tito", "KTZ"], "Novo", [1])
        self.assertEqual((l4, sorted(m["sid"] for m in m4)), (0, ["a2", "d"]))

    def test_amigos_ligam_se_mesmo_sem_se_lerem_os_nomes(self):
        """27/12, Layer Cake: três amigos com o Trunfo aberto e os bans inteiros sem se ligarem (cada telemóvel leu os nomes à sua
        maneira). Já jogaram juntos: basta o mesmo mapa à mesma hora, e ficam ligados até o draft acabar."""
        import equipa
        equipa._drafts.clear()
        P = {"#A": "tito", "#B": "pedracraque10", "#C": "tomasinho"}
        conta = {t: {"nome": n, "conta": lambda t=t: ([{"#A": 7, "#B": 8, "#C": 9}[t]], {}, 14)} for t, n in P.items()}

        def le(t, nomes, mapa="M", certa=None, ant=None, ini=1000.0, sid=None, agora=1005.0, slots=None):
            with mock.patch("time.time", lambda: agora):
                m, eu = equipa.ligar(sid or "s" + t, mapa, nomes, P[t], [1], 14, {}, linha_ant=ant, linha_certa=certa, tag=t,
                                     amigos={k: v for k, v in conta.items() if k != t}, ini=ini, slots=slots)
            return eu, sorted((x["linha"], x["nome"], bool(x.get("sem_app"))) for x in m)
        lixo = [None, "Q)x", None]
        todos = [(0, "pedracraque10", False), (1, "tito", False), (2, "tomasinho", False)]
        le("#B", lixo, certa=0)
        le("#C", ["zz", None, "l1"], certa=2)
        self.assertEqual(le("#A", lixo, certa=1), (1, todos))
        self.assertEqual(le("#B", lixo, certa=0), (0, todos))
        # um nome mal lido, ou nenhum, a meio do draft: ninguém sai
        for k, n in enumerate((["pedracraque10", "tito", "Nita"], [None] * 3, ["a", "b", "c"], ["tito", None, None])):
            self.assertEqual(le("#A", n, certa=1, ant=1, agora=1006.0 + k)[1], todos)
        # quem não soube a sua linha: é a que sobra
        self.assertEqual(le("#C", [None] * 3, agora=1011.0), (2, todos))
        # draft novo no mesmo mapa, só com um deles: o outro não fica pendurado
        le("#B", lixo, certa=1, ini=1200.0, sid="b2", agora=1201.0)
        self.assertEqual(le("#A", lixo, certa=0, ini=1200.0, sid="a2", agora=1202.0),
                         (0, [(0, "tito", False), (1, "pedracraque10", False)]))

    def test_amigos_que_nao_estao_no_mesmo_draft(self):
        import equipa
        equipa._drafts.clear()

        def le(t, sid, amigos, mapa, linha, slots=None, ini=0.0, agora=5.0, nomes=()):
            with mock.patch("time.time", lambda: agora):
                return len(equipa.ligar(sid, mapa, list(nomes), t, [1], 14, {}, linha_certa=linha, tag=t, slots=slots, ini=ini,
                                        amigos={a: {"nome": a, "conta": lambda: ([1], {}, 14)} for a in amigos})[0])
        le("#Aa", "1", ["#Bb"], "M", 0, [1, 4, 5])
        self.assertEqual(le("#Bb", "2", ["#Aa"], "Outro", 1), 1)                       # outro mapa
        self.assertEqual(le("#Bb", "2", ["#Aa"], "M", 1, [2, 3, 6]), 1)                # do outro lado
        self.assertEqual(le("#Bb", "2", ["#Aa"], None, 1, ini=-60.0), 1)               # mapa por ler e começou noutra altura
        self.assertEqual(le("#Zz", "3", [], "M", 1), 1)                                # um desconhecido, sem nomes iguais
        self.assertEqual(le("#Bb", "2", ["#Aa"], "M", 1, [4, 1, 5]), 2)                # agora sim (e trocaram a ordem)

    def test_amigo_sem_o_trunfo_aberto(self):
        """Um nome conhecido não permite atribuir picks e bans a um telemóvel desligado."""
        import equipa
        equipa._drafts.clear()
        am = {"#B": {"nome": "pedracraque10", "conta": lambda: ([8, 9], {8: [0.1, 3, 5]}, 14)},
              "#D": {"nome": "outro", "conta": lambda: self.fail("não está na equipa")}}
        m, eu = equipa.ligar("a", "M", ["Lee", "tito", "pedracraque1"], "tito", [7], 14, {}, tag="#A", amigos=am, ini=0.0)
        self.assertEqual((eu, [(x["nome"], x["linha"], x["meus"]) for x in m]), (1, [("tito", 1, [7])]))
        # abre-o a meio: passa a contar o telemóvel dele, sem ficar a dobrar
        equipa.ligar("b", "M", [], "pedracraque10", [8], 14, {}, linha_certa=2, tag="#B", amigos={"#A": {"nome": "tito", "conta": None}}, ini=0.0)
        m, _ = equipa.ligar("a", "M", ["Lee", "tito", "pedracraque1"], "tito", [7], 14, {}, tag="#A", amigos=am, ini=0.0)
        self.assertEqual([(x["nome"], x["meus"], x["sid"]) for x in m], [("tito", [7], "a"), ("pedracraque10", [8], "b")])

    def test_plano_com_picks_incompletos(self):
        import leitura
        classes = {5: "Controller", 3: "Tank", 4: "Marksman", 9: "Assassin"}
        s = {"_picks": {"nossos": [5, 3, None], "deles": [9, None, None]},
             "_ctx": {"mapa_id": 1, "modo": "gemGrab", "eu": 0}}
        p = leitura._plano_com_picks(self.m, s, classes)          # falta ler 2 picks deles e 1 nosso
        self.assertIsNotNone(p)
        eu = [x for x in p["linhas"] if x["eu"]]
        self.assertEqual(eu[0]["brawler"], 5)
        self.assertEqual(eu[0]["procura"][0], 9)
        s["_ctx"]["eu"] = 2                                         # o meu pick não foi lido: sem plano
        self.assertIsNone(leitura._plano_com_picks(self.m, s, classes))
        s["_picks"]["nossos"] = [5, 3, 4]
        self.assertEqual(len(leitura._plano_com_picks(self.m, s, classes)["linhas"]), 3)

    def test_comentarios_ao_vivo(self):
        import comentario
        s = {"_picks": {"nossos": [None] * 3, "deles": [None] * 3}}
        F, T = False, True
        lt = {"somos_primeiros": False, "trancados_nos": [F, F, F], "trancados_deles": [F, F, F],
              "bans_revelados": True, "bans_nossos": [13, 14, None], "bans_deles": [10, 11, 12]}
        cs, _ = comentario.atualizar(s, self.m, 1, "gemGrab", {}, lt, 1)
        ks = [c["k"] for c in cs]
        self.assertEqual(ks, ["mapa", "ordem", "bans"])
        self.assertIn("{b1} ficou livre", cs[2]["txt"])                 # o mais forte que sobra
        self.assertIn("Os rivais podem abrir com ele", cs[2]["txt"])             # eles abrem
        s["_picks"]["deles"][0] = 9
        lt["trancados_deles"] = [T, F, F]
        cs, _ = comentario.atualizar(s, self.m, 1, "gemGrab", {}, lt, 1)
        self.assertEqual([c["k"] for c in cs[-2:]], ["p1", "vez2"])     # e logo o que convém ao colega do 2.º pick
        self.assertIn("Abriram com {b9}", cs[-2]["txt"])
        self.assertNotIn("Resposta", cs[-2]["txt"])                     # quem responde vê-se nas sugestões (contam com tudo)
        self.assertNotIn("Começaram mal", cs[-2]["txt"])           # o 1 (o mais forte) estava livre
        self.assertIn("Agora o teu colega (2.º pick)", cs[-1]["txt"])
        s["_picks"]["nossos"][0] = 5
        lt["trancados_nos"] = [T, F, F]
        cs, pd = comentario.atualizar(s, self.m, 1, "gemGrab", {}, lt, 1)
        self.assertIsNone(pd)                                           # 1 contra 1: cedo demais para dizer
        self.assertEqual(cs[-1]["k"], "p2")
        self.assertIn("O teu colega escolheu {b5}", cs[-1]["txt"])
        self.assertIn("Bom contra o {b9} deles", cs[-1]["txt"])
        self.assertNotIn("Para o colega", cs[-1]["txt"])               # o 3.º pick é o meu: não se adianta
        n = len(s["_coment"])
        lt["trancados_nos"] = [F, F, F]                                 # visto tapado num frame: nada se repete
        comentario.atualizar(s, self.m, 1, "gemGrab", {}, lt, 1)
        self.assertEqual(len(s["_coment"]), n)
        # eu (linha 1) escolho o 3.º; depois é a vez deles (4.º): previsão do que vão escolher
        s["_picks"]["nossos"][1] = 3
        lt["trancados_nos"] = [T, T, F]
        cs, pd = comentario.atualizar(s, self.m, 1, "gemGrab", {}, lt, 1)
        self.assertGreater(pd, 0.55)                                    # o 5 contra o 9: draft a nosso favor
        self.assertEqual([c["k"] for c in cs[-2:]], ["p3", "prev4"])
        self.assertIn("Escolheste {b3}", cs[-2]["txt"])
        # eles escolhem o 4.º e o 5.º: vez do colega do 6.º pick, a quem encaixa o 4 (par com o 3)
        s["_picks"]["deles"][1:] = [10, 11]
        lt["trancados_deles"] = [T, T, T]
        cs, _ = comentario.atualizar(s, self.m, 1, "gemGrab", {}, lt, 1)
        self.assertEqual(cs[-1]["k"], "vez6")
        self.assertIn("{b4}", cs[-1]["txt"])
        # amigo com o Trunfo na linha 2: o nome dele e se seguiu a sugestão do Trunfo dele
        s["_picks"]["nossos"][2] = 4
        lt["trancados_nos"] = [T, T, T]
        cs, _ = comentario.atualizar(s, self.m, 1, "gemGrab", {}, lt, 1, amigos={2: "Marta"}, amigos_vez={2: ("Marta", [4, 7])})
        self.assertEqual(cs[-1]["k"], "p6")
        self.assertIn("Marta escolheu {b4}", cs[-1]["txt"])
        self.assertIn("Era a 1.ª sugestão do Trunfo dele", cs[-1]["txt"])

    def test_mestria_sobe_nas_sugestoes(self):
        base = {"mapa_id": 1, "nossos": [], "deles": [], "meus": [1, 2, 6]}
        sem = [x["brawler"] for x in self.m.recomendar(base)]
        com = self.m.recomendar({**base, "mestria": {6: [0.3, 18, 20]}})
        self.assertEqual(sem[0], 1)
        self.assertLess(com[[x["brawler"] for x in com].index(6)]["prob"], 1)
        self.assertIn("mestria", [x for x in com if x["brawler"] == 6][0])
        self.assertLess([x["brawler"] for x in com].index(6), sem.index(6) + 1)

    def test_bans(self):
        r = self.m.recomendar({"mapa_id": 1, "fase": "ban"})
        self.assertEqual(r[0]["brawler"], 1)
        self.assertNotIn(20, [x["brawler"] for x in r])



class TesteLingua(unittest.TestCase):
    """O Trunfo tem de funcionar com o jogo em qualquer língua."""

    def test_draft_novo_na_mesma_sessao(self):
        import leitura
        F, T = False, True
        agora = time.time()
        s = {"_draft_t": agora - 2, "_trancados_max": 3, "_ultima": {"nossos": [{"brawler": 5}], "deles": []}}
        meio = {"fase": "pick", "trancados_nos": [T, F, F], "trancados_deles": [T, T, F], "bans_revelados": True}
        self.assertFalse(leitura._novo_draft(s, meio))                                   # o mesmo draft
        self.assertEqual(leitura._novo_draft(s, {"fase": "ban"}), "pendente")          # 1 leitura: pode ser animação
        self.assertTrue(leitura._novo_draft(s, {"fase": "ban"}))                        # 2.ª seguida: voltou aos bans
        self.assertFalse(leitura._novo_draft(s, {"fase": "ban", "trancados_nos": [T, F, F],   # texto mal lido a meio
                                                 "bans_revelados": True}))
        self.assertTrue(leitura._novo_draft(s, {"fase": None, "trancados_nos": [F] * 3,  # bans noutra língua
                                                "trancados_deles": [F] * 3, "bans_revelados": False}))
        self.assertFalse(leitura._novo_draft(s, {"fase": None, "trancados_nos": [F] * 3,  # 1.º pick ainda por fazer
                                                 "trancados_deles": [F] * 3, "bans_revelados": True}))
        s["_draft_t"] = agora - 60                                                       # pausa longa: draft novo
        self.assertTrue(leitura._novo_draft(s, meio))
        self.assertFalse(leitura._novo_draft({}, meio))
        # na fase de bans uma linha com retrato (sem nenhum visto) não é um draft novo a cada leitura
        s2 = {"_draft_t": agora - 1, "_trancados_max": 0, "_ultima": {"fase": "ban", "nossos": [{"brawler": 5}]}}
        self.assertFalse(leitura._novo_draft(s2, {"fase": "ban"}))
        s2["_ultima"]["fase"] = "pick"                                                   # cancelado nos picks
        self.assertTrue(leitura._novo_draft(s2, {"fase": "ban"}))

    def _sessao_falsa(self, sid):
        """(ler, base): leituras inventadas por cima do caminho todo do servidor, com o relógio à mão."""
        import leitura
        from unittest import mock
        m = TesteMotor.__dict__["setUpClass"].__func__
        caso = type("C", (), {})
        m(caso)
        caso.m = motor_mod.Motor(caso.dados["faixas"]["mitico"], caso.M, "mitico")
        leitura._sessoes.pop(sid, None)

        class Falso:
            l = None

            def ler(self, img, mapas, s):
                r = copy.deepcopy(self.l)
                if s.get("mapa"):
                    r["mapa"] = s["mapa"]
                elif r.get("mapa"):
                    s["mapa"] = r["mapa"]
                s.update(f=0.39, altura=540)
                return r

            def prep(self, img):
                return False
        lt = Falso()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        self.addCleanup(lambda: leitura._leitor.__setitem__("l", antigo))
        vz = {"brawler": None, "conf": 0, "margem": 0}
        base = {"draft": True, "nomes": ["Ana", "tito", "Rui"], "trancados_nos": [False] * 3, "trancados_deles": [False] * 3,
                "bans_revelados": False, "nossos": [vz] * 3, "deles": [vz] * 3, "bans_nossos": [None] * 3, "bans_deles": [None] * 3,
                "mapa": "M", "somos_primeiros": True, "slots_nos": [1, 4, 5], "fase": "ban", "cabecalho": "BAN A BRAWLER TURN 20s",
                "bans_a_escolher": [None] * 3, "tempo": None, "minha_linha": 1}
        perfil = {"name": "tito", "rankedRank": 15, "tag": "#SLY", "brawlers": [{"id": b, "power": 11} for b in range(1, 11)]}

        leitura._guardados.clear()
        for k in [k for k, v in leitura._sessoes.items() if v.get("_tag") == "#SLY"]:
            leitura._sessoes.pop(k)

        def ler(t, _img=None, _sid=None, **k):
            lt.l = dict(base, **k)
            with mock.patch("time.time", lambda: t):
                return leitura.ler(_img, _sid or sid, {"M": (1, "gemGrab"), "N": (2, "gemGrab")}, lambda f: caso.m, perfil, lambda x: "mitico", {}, None)
        return ler, base, vz

    def test_inimigo_exige_duas_leituras_reais_apos_visto(self):
        ler, _, vz = self._sessao_falsa("berry")
        t = 1800000000
        def retrato(j, b, visto=True, **k):
            x = dict(brawler=b, t=k.pop("foto", j), conf=k.pop("conf", .94), margem=.3)
            r = ler(t+j/4, fase="pick", cabecalho="PICK TURN", bans_revelados=True,
                    trancados_deles=[visto, False, False], deles=[x, vz, vz], **k)
            return r["leitura"]["deles"][0]["brawler"]
        self.assertIsNone(retrato(1, 9, False))
        self.assertIsNone(retrato(2, 9))
        self.assertIsNone(retrato(3, 9, foto=2))
        self.assertIsNone(retrato(4, 9, tapados=["e0"]))
        self.assertIsNone(retrato(5, 9))
        self.assertIsNone(retrato(6, None))
        self.assertIsNone(retrato(7, 9, conf=.44))
        self.assertIsNone(retrato(8, 9, conf=.44))
        self.assertIsNone(retrato(9, 8))
        self.assertEqual(retrato(10, 8), 8)
        self.assertEqual(retrato(11, 9), 8)
        self.assertEqual(retrato(12, 9, oculto=True), 8)
        self.assertEqual(retrato(13, 7), 8)
        self.assertEqual(retrato(14, 7), 7)
        self.assertIsNone(retrato(15, 7, bans_deles=[7, None, None]))

    def test_inimigos_cache_e_picks_impossiveis(self):
        import leitura
        s = {"_picks": {"deles": [None]*3}, "_tr_deles": [True]*3}
        def ler(t, foto, aliados):
            s["ok_t"] = s["_draft_t"] = t
            fotos = [dict(t=foto, brawler=b, conf=.92, margem=.2) for b in (7, 7, 8)]
            return leitura._inimigos(s, {}, fotos, [], aliados)
        self.assertEqual(ler(2, 1, [8]), [])
        self.assertEqual(ler(3, 3, [8]), [])
        self.assertEqual(ler(4, 4, [8]), [7])
        self.assertEqual(ler(5, 5, []), [7])
        self.assertEqual(ler(6, 6, []), [7, 8])

    # --- o draft tapado, o draft perdido e o servidor a reiniciar (1/1/2027: 8 dos 19 drafts de um amigo cortados a meio)
    def _ecras(self):
        import numpy as np
        rnd = np.random.RandomState(4)
        import cv2
        pano = lambda: cv2.resize(rnd.randint(0, 255, (27, 36, 3), dtype=np.uint8), (712, 540), interpolation=cv2.INTER_LINEAR)
        draft, outro = pano(), pano()
        janela = (draft * .27).astype(np.uint8)
        janela[78:478, 14:] = (235, 140, 20)             # a janela dos gadgets: tapa o "VS" e o painel, o resto escurece
        return draft, janela, outro

    def test_ecra_por_baixo(self):
        import ecra
        draft, janela, outro = self._ecras()
        m = ecra.marca(draft)
        self.assertIs(ecra.e_o_draft(m, ecra.marca(janela))[0], True)
        self.assertIs(ecra.e_o_draft(m, ecra.marca(outro))[0], False)
        self.assertIs(ecra.e_o_draft(m, ecra.marca(janela), None, (0, 0, 712, 80))[0], True)      # cartão em cima: vale a de baixo
        self.assertIsNone(ecra.e_o_draft(m, ecra.marca(janela), None, (0, 0, 712, 540))[0])
        self.assertIsNone(ecra.e_o_draft(None, ecra.marca(janela))[0])

    def _meio_do_draft(self, sid, t=1800000000.0):
        """Um draft a meio dos picks, com o ecrã de verdade (falso) por trás. Devolve (ler, ecrãs, t)."""
        import leitura
        ler0, base, _ = self._sessao_falsa(sid)
        draft, janela, outro = self._ecras()
        def ler(seg, img, sid2=None, **k):
            return ler0(t + seg, _img=img, _sid=sid2 or sid, **k)
        for j in range(3):
            ler(j, draft, tempo=17 - j)
        for j in range(4):
            ler(4 + j, draft, fase="pick", cabecalho="PICK TURN", bans_revelados=True,
                trancados_nos=[True, False, False], trancados_deles=[True, True, False], tempo=18 - j)
        return ler, (draft, janela, outro), t

    FORA = dict(draft=False, mapa=None, fase=None, tempo=None)
    A_MEIO = dict(fase="pick", cabecalho="PICK TURN", bans_revelados=True, trancados_nos=[True, False, False],
                  trancados_deles=[True, True, False])

    def test_janela_dos_gadgets_nao_acaba_o_draft(self):
        import leitura
        ler, (draft, janela, outro), t = self._meio_do_draft("janela")
        s = leitura._sessoes["janela"]
        mapa = s["mapa"] if "mapa" in s else None
        for j in range(60):                         # 30 s com a janela aberta, na vez de outro
            r = ler(8 + j * .5, janela, **self.FORA)
            self.assertTrue(r["leitura"]["coberto"])
            self.assertNotIn("fim", r)
        r = ler(39, draft, **self.A_MEIO)
        self.assertNotIn("novo", r)
        self.assertEqual(s["_tr_deles"], [True, True, False])
        self.assertEqual(s.get("mapa"), mapa)

    def test_saiu_mesmo_do_draft(self):
        ler, (draft, janela, outro), t = self._meio_do_draft("saiu-mesmo")
        fim = None
        for j in range(12):
            r = ler(8 + j * .5, outro, **self.FORA)
            if r.get("fim"):
                fim = j * .5
                break
        self.assertEqual(r["fim"], "cancelado")
        self.assertTrue(2 <= fim <= 4, fim)          # depressa, para não ficar nada por cima do que vier a seguir

    def test_draft_perdido_volta_inteiro(self):
        import leitura
        for sid2 in ("perdido", "outra-sessao"):      # a mesma sessão, ou a app recomeçou com outra
            leitura._sessoes.clear(); leitura._guardados.clear()
            ler, (draft, janela, outro), t = self._meio_do_draft("perdido")
            antes = dict(leitura._sessoes["perdido"])
            for j in range(12):
                if ler(8 + j * .5, outro, **self.FORA).get("fim"):
                    break
            self.assertNotIn("_draft_t", leitura._sessoes["perdido"])
            r = ler(16, draft, sid2, **self.A_MEIO)
            s = leitura._sessoes[sid2]
            self.assertEqual(s["_recuperado"], 1)
            self.assertEqual(s["_tr_deles"], [True, True, False])
            self.assertEqual(s["_ctx"]["eu"], antes["_ctx"]["eu"])
            self.assertNotIn("novo", r)
            # e um draft novo (outra vez nos bans) não herda nada
            leitura._guardados["#SLY"] = dict(antes, _draft_t=t + 16)
            leitura._sessoes.clear()
            ler(22, draft, "novo-draft", tempo=18)
            self.assertNotIn("_recuperado", leitura._sessoes["novo-draft"])
            self.assertEqual(leitura._sessoes["novo-draft"]["_tr_deles"], [False] * 3)

    def test_servidor_reinicia_a_meio(self):
        import leitura, tempfile, os as os_
        leitura._sessoes.clear()
        ler, (draft, janela, outro), t = self._meio_do_draft("reinicia", time.time())
        f = os_.path.join(tempfile.mkdtemp(), "s.bin")
        self.assertEqual(leitura.guardar_sessoes(f), 1)
        leitura._sessoes.clear(); leitura._guardados.clear()
        self.assertEqual(leitura.repor_sessoes(f), 1)
        self.assertFalse(os_.path.exists(f))
        r = ler(9, draft, **self.A_MEIO)
        self.assertNotIn("novo", r)
        self.assertEqual(leitura._sessoes["reinicia"]["_tr_deles"], [True, True, False])
        self.assertEqual(leitura.repor_sessoes(f), 0)

    def test_cancelar_antes_do_primeiro_pick(self):
        import leitura
        ler, _, _ = self._sessao_falsa("sem-picks")
        t = 1800000000
        for j in range(3):
            ler(t+j, fase="pick", cabecalho="PICK TURN", bans_revelados=True, tempo=18-j)
        leitura._ultimo["#SLY"] = {"sid": "sem-picks"}
        for j in (3, 5, 9):
            r = ler(t+j, draft=False, mapa=None, fase=None, tempo=None)
            self.assertTrue(r["leitura"]["coberto"])          # sem ver se está por baixo, 2,5 s não chegam para apagar tudo
        r = ler(t+15, draft=False, mapa=None, fase=None, tempo=None)
        self.assertEqual(r.get("fim"), "cancelado")
        self.assertNotIn("_draft_t", leitura._sessoes["sem-picks"])
        self.assertNotIn("#SLY", leitura._ultimo)

    def test_reinicio_mesmo_mapa_sem_picks(self):
        import leitura
        ler, _, _ = self._sessao_falsa("reinicio")
        t = 1800000000
        ler(t, fase="pick", cabecalho="PICK TURN", bans_revelados=True)
        s = leitura._sessoes["reinicio"]
        s.update(res={"e0": {"brawler": 9}}, mini={"e0": 1}, bans_fase={"bf0": 9})
        self.assertFalse(ler(t+1).get("novo"))
        self.assertTrue(ler(t+2).get("novo"))
        for k in ("res", "mini", "bans_fase"):
            self.assertFalse(s.get(k))

    def test_cancelado_depois_de_quatro_confirmacoes(self):
        ler, _, _ = self._sessao_falsa("quatro")
        t = 1800000000
        for j in range(3):
            ler(t+j, tempo=17-j)
        for j in range(4):
            ler(t+4+j, fase="pick", cabecalho="PICK TURN", bans_revelados=True,
                trancados_nos=[True, True, False], trancados_deles=[True, True, False], tempo=10-j)
        def sem_painel(seg):
            return ler(t+seg, draft=False, mapa=None, fase=None, tempo=None)
        self.assertTrue(sem_painel(8)["leitura"]["coberto"])
        self.assertTrue(sem_painel(10)["leitura"]["coberto"])
        self.assertEqual(sem_painel(20).get("fim"), "cancelado")

    def test_alguem_saiu_nos_bans(self):
        """25/12: alguém saiu a meio dos bans, começou outro draft 5 s depois e ficaram os bans do mapa de antes."""
        T0 = 1_800_000_000.0
        ler, base, _ = self._sessao_falsa("saiu")
        for i in range(8):
            r = ler(T0 + i * 0.5, tempo=14 - i // 2)
        self.assertEqual(r["leitura"]["mapa"], "M")
        self.assertTrue(r["pronto"])
        self.assertFalse(r.get("novo"))
        # 5 s fora; o draft novo abre ainda sem o nome do mapa: não se mostra nada do anterior
        r = ler(T0 + 8.6, mapa=None)
        self.assertIsNone(r["leitura"].get("mapa"))
        self.assertFalse(r["pronto"])
        r = ler(T0 + 9.4, mapa="N", tempo=18)
        self.assertEqual(r["leitura"]["mapa"], "N")
        self.assertTrue(r.get("novo"))
        self.assertFalse(ler(T0 + 9.8, mapa="N", tempo=18).get("novo"))
        # e se calhar outra vez no mesmo mapa: o relógio dos bans voltou a subir
        ler(T0 + 13.8, mapa="N", tempo=14)
        self.assertFalse(ler(T0 + 14.8, mapa="N", tempo=3).get("novo"))                 # uma leitura solta mal lida não conta
        self.assertFalse(ler(T0 + 15.3, mapa="N", tempo=12).get("novo"))
        n = [ler(T0 + 16.0 + i * 0.5, mapa="N", tempo=19).get("novo") for i in range(3)]
        self.assertEqual(n, [None, True, None])

    def test_lista_aberta_nos_bans_e_o_mesmo_draft(self):
        T0 = 1_800_000_000.0
        ler, base, _ = self._sessao_falsa("lista")
        for i in range(6):
            r = ler(T0 + i * 0.5, tempo=18 - i // 2)
        r = ler(T0 + 5.5, tempo=13)                         # 3 s tapado e voltou: o mesmo mapa, o relógio a descer
        self.assertFalse(r.get("novo"))
        self.assertTrue(r["pronto"])
        self.assertEqual(r["leitura"]["mapa"], "M")

    def test_troca_de_brawler_no_ultimo_instante(self):
        """25/12: o colega andava no Bull, trancou o Crow no mesmo segundo, e o Trunfo disse "escolheu Bull"."""
        T0 = 1_800_000_000.0
        ler, base, vz = self._sessao_falsa("troca")
        b = lambda x, c=0.9: {"brawler": x, "conf": c, "margem": 0.4}
        pk = dict(fase="pick", cabecalho="PICK TURN", bans_revelados=True, bans_nossos=[13, 14, 15], bans_deles=[10, 11, 12])
        txt = lambda r: " ".join(c["txt"] for c in r["comentarios"] if c["k"] == "p1")
        ler(T0, tempo=5)
        ler(T0 + 1, **pk, nossos=[b(2), vz, vz])
        ler(T0 + 1.5, **pk, nossos=[b(2), vz, vz])
        ler(T0 + 2.0, **pk, nossos=[b(9, 0.6), vz, vz])     # passou para o 9, ainda sem certeza
        t = dict(pk, trancados_nos=[True, False, False])
        r = ler(T0 + 2.2, **t, nossos=[vz, vz, vz])         # o visto aparece com o retrato por ler
        self.assertEqual(txt(r), "")
        r = ler(T0 + 2.5, **t, nossos=[b(9), vz, vz])
        self.assertIn("{b9}", txt(r))
        self.assertNotIn("escolheu {b2}", txt(r))
        # e se a frase já saiu com o errado, corrige-se
        ler, base, vz = self._sessao_falsa("troca2")
        ler(T0, tempo=5)
        for i in range(3):
            ler(T0 + 1 + i * 0.3, **pk, nossos=[b(2), vz, vz])
        ler(T0 + 2.0, **t, nossos=[vz, vz, vz])
        self.assertIn("{b2}", txt(ler(T0 + 3.2, **t, nossos=[vz, vz, vz])))
        r = ler(T0 + 3.6, **t, nossos=[b(9), vz, vz])
        self.assertIn("{b9}", txt(r))
        self.assertNotIn("escolheu {b2}", txt(r))

    def test_fase_visual(self):
        import leitura
        F, T = False, True
        fv = leitura.fase_visual
        self.assertEqual(fv([F] * 3, [F] * 3, None, None, False), "ban")
        self.assertEqual(fv([F] * 3, [F] * 3, True, 0, True), "minha_vez")        # 1.º pick é meu
        self.assertEqual(fv([F] * 3, [F] * 3, False, 0, True), "pick")            # 1.º pick é deles
        # somos a 2.ª equipa (2, 3, 6): eles já escolheram o 1.º; o 2.º é da linha 0, só depois o 3.º (eu, linha 1)
        self.assertEqual(fv([F, F, F], [T, F, F], False, 1, True), "pick")
        self.assertEqual(fv([F, F, F], [T, F, F], False, 0, True), "minha_vez")
        self.assertEqual(fv([T, F, F], [T, F, F], False, 1, True), "minha_vez")
        self.assertEqual(fv([T, F, F], [T, F, F], False, 0, True), "pick")
        self.assertIsNone(fv([F, F, F], [T, F, F], False, None, True))            # vez da equipa, linha por saber
        self.assertEqual(fv([T, T, F], [T, F, F], False, 2, True), "pick")        # 4-5 são deles
        self.assertEqual(fv([T, T, F], [T, T, T], False, 2, True), "minha_vez")   # último pick
        self.assertIsNone(fv([T, T, T], [T, T, T], False, 2, True))               # acabou

    def test_mapa_aprendido(self):
        import leitura
        with tempfile.TemporaryDirectory() as d:
            leitura.TRAD_F = os.path.join(d, "t.json")
            leitura._trad["d"] = None
            mapas = {"Hard Rock Mine": (15000001, "gemGrab"), "Backyard Bowl": (15000002, "brawlBall")}
            self.assertIsNone(leitura.mapa_traduzido("MINA ROCHOSA", mapas))
            leitura._pendentes["#2PP"] = {"txt": leitura._norm("Mina Rochosa"), "modo": "gemGrab", "t": time.time()}
            self.assertTrue(leitura.aprender_mapa("#2PP", "Hard Rock Mine"))
            self.assertEqual(leitura.mapa_traduzido("Mina Rochosa", mapas), "Hard Rock Mine")
            self.assertEqual(leitura.mapa_traduzido("MINA R0CHOSA", mapas), "Hard Rock Mine")   # erro de leitura
            self.assertIsNone(leitura.mapa_traduzido("Mina Rochosa", mapas, "brawlBall"))       # outro modo
            leitura._trad["d"] = None                                                            # volta a ler do disco
            self.assertEqual(leitura.mapa_traduzido("MINA ROCHOSA", mapas), "Hard Rock Mine")
            leitura._pendentes["#2PP"] = {"txt": leitura._norm("HARD R0CK MINE"), "modo": None, "t": time.time()}
            self.assertFalse(leitura.aprender_mapa("#2PP", "Hard Rock Mine"))                    # já era inglês

    def test_vistos_e_modo_nas_capturas(self):
        import cv2
        import visao
        aqui = os.path.dirname(os.path.abspath(__file__))
        pasta = os.path.join(aqui, "..", "testes", "capturas")
        if not os.path.isdir(pasta):
            self.skipTest("sem capturas")
        rec = visao.Recursos.__new__(visao.Recursos)
        rec.vs = cv2.imread(os.path.join(aqui, "modelos", "vs.png"))
        rec.modos = {}
        lt = visao.Leitor(rec)
        esperado = {"1-bans": ([0, 0, 0], [0, 0, 0], False), "2-pick1-vazio": ([0, 0, 0], [0, 0, 0], True),
                    "4-pick2": ([0, 0, 0], [1, 0, 0], True), "5-minha-vez": ([1, 0, 0], [1, 0, 0], True),
                    "7-pick4": ([1, 1, 0], [1, 1, 0], True), "8-pick5": ([1, 1, 0], [1, 1, 1], True)}
        for nome, (en, ed, rev) in esperado.items():
            img = cv2.imread(os.path.join(pasta, nome + ".jpg"))
            img = img[:, :min(img.shape[1], int(img.shape[0] * 1.32))]
            f, dx, dy, _ = lt._ancora(img)
            n, d = lt._trancados(img, (f, dx, dy))
            json.dumps([n, d])                       # tipos do Python (a resposta da API é JSON)
            self.assertEqual(([int(x) for x in n], [int(x) for x in d]), (en, ed), nome)
            self.assertEqual(lt._bans_revelados(img, (f, dx, dy)), rev, nome)

    def test_leitura_completa_nas_capturas(self):
        """Corre Leitor.ler sobre o draft inteiro (duas vezes cada captura, como no servidor), com os
        reconhecedores pesados trocados por respostas fixas: apanha erros na lógica da sessão."""
        import cv2
        import visao
        aqui = os.path.dirname(os.path.abspath(__file__))
        pasta = os.path.join(aqui, "..", "testes", "capturas")
        if not os.path.isdir(pasta):
            self.skipTest("sem capturas")
        rec = visao.Recursos.__new__(visao.Recursos)
        rec.vs = cv2.imread(os.path.join(aqui, "modelos", "vs.png"))
        rec.modos = {}
        lt = visao.Leitor(rec)
        chamadas = {"ban": 0}

        def ban(img, g, cx, *a):
            chamadas["ban"] += 1
            return (None, 0.0) if cx == visao.BAN_ELES[2] else (7, 0.9)   # uma caixa fica por reconhecer
        lt._ban = ban
        lt._linha = lambda img, g, i, *a: (3 + i, 0.9, 0.2)
        lt._quad = lambda img, g, i: (10 + i, 0.9, 0.2)
        lt._fase = lambda img, g, *a: ("pick", 15, "")
        lt._mapa = lambda img, g, n: (None, "", "")
        lt._nomes = lambda img, g, *a: ["a", "b", "c"]
        lt._numeros = lambda img, g: [1, 4, 5]
        sessao = {}
        for nome in sorted(os.listdir(pasta)):
            img = cv2.imread(os.path.join(pasta, nome))
            img = img[:, :min(img.shape[1], int(img.shape[0] * 1.32))]
            for _ in range(2):
                out = lt.ler(img, [], sessao)
                json.dumps(out)
        self.assertTrue(out["draft"])
        self.assertEqual(out["bans_deles"][:2], [7, 7])
        self.assertIsNone(out["bans_deles"][2])
        self.assertLess(chamadas["ban"], 20, "caixa vazia relida em todas as leituras")




class TesteGratis(unittest.TestCase):
    def test_brawler_gratis_da_temporada(self):
        """Jogo de Ranked desta temporada com um brawler que a conta não tem no 11: é um dos grátis, para todos."""
        import calendar
        import pessoal
        p = pessoal.Pessoal(tempfile.mkdtemp())
        agora = calendar.timegm((2026, 12, 17, 21, 0, 0))
        perfil = {"brawlers": [{"id": 1, "power": 11}, {"id": 2, "power": 9}]}
        jogo = lambda b, quando, tipo="soloRanked": {"battleTime": quando, "battle": {"type": tipo, "teams": [
            [{"tag": "#ABC", "brawler": {"id": b, "power": 11}}], [{"tag": "#X", "brawler": {"id": 5}}]]}}
        bl = {"items": [jogo(1, "20261217T200000.000Z"),          # tem no 11: não diz nada
                        jogo(2, "20261217T201000.000Z"),          # tem no 9 e jogou Ranked: grátis
                        jogo(7, "20261217T202000.000Z"),          # nem o tem: grátis
                        jogo(8, "20261211T200000.000Z"),          # temporada anterior: não conta
                        jogo(9, "20261217T203000.000Z", "gemGrab")]}   # não é Ranked
        self.assertEqual(p.gratis_ver("#abc", perfil, bl, agora), [])
        self.assertEqual(p.gratis_ver("#abc", perfil, bl, agora), [])
        with mock.patch.object(pessoal, "GRATIS", {}):
            self.assertEqual(p.gratis(agora), [])
            bl2 = json.loads(json.dumps(bl).replace("#ABC", "#DEF"))
            self.assertEqual(p.gratis_ver("#def", perfil, bl2, agora), [2, 7])
            self.assertEqual(p.gratis(agora), [2, 7])
        conhecidos = sorted(pessoal.GRATIS["2026-12"])
        self.assertEqual(p.gratis(agora), conhecidos)
        self.assertEqual(conhecidos, [16000016, 16000028, 16000043, 16000057, 16000080, 16000083])
        self.assertEqual(p.gratis(calendar.timegm((2027, 1, 22, 12, 0, 0))), [])      # temporada nova: lista nova
        # a 1.ª quinta-feira muda o Brawl Pass, não o Ranked: a lista de dezembro ainda vale a 8 de janeiro
        self.assertEqual(p.gratis(calendar.timegm((2027, 1, 8, 12, 0, 0))), conhecidos)


class TesteRaros(unittest.TestCase):
    """Dry Season, 24/12: a Bibi (1 em 500 picks) em 1.º, por só a escolherem especialistas."""
    def _motor(self):
        B, F = motor.B, len(motor.mod.FAIXAS)
        M = {"ids": np.array([7]), "modo": np.array([0]), "F": np.zeros((F, 1, B)), "K": np.zeros((6, B, B)),
             "C": np.zeros((6, B, B)), "nF": np.full((1, F, B), 5000.0), "nK": np.zeros((6, B, B)),
             "nC": np.zeros((6, B, B)), "pop": np.full((F, 1, B), 0.02), "ban": np.zeros((F, 1, B)), "batalhas": 1}
        M["F"][:, 0, :12] = -0.3
        M["F"][:, 0, 1], M["pop"][:, 0, 1] = 0.28, 0.002          # raro: parece o melhor
        M["F"][:, 0, 2], M["pop"][:, 0, 2] = 0.40, 0.001          # quase ninguém o joga
        M["F"][:, 0, 3] = 0.24                                    # popular e quase tão bom
        return motor.Motor({}, M, "mitico")

    def test_so_para_quem_os_joga(self):
        m, b = self._motor(), motor.BASE_ID
        e = {"mapa_id": 7, "nossos": [b + 4, b + 5], "deles": [b + 6, b + 7, b + 8], "bans": [], "meu_slot": 6,
             "somos_primeiros": False, "meus": [b + i for i in range(12)]}
        r = [x["brawler"] - b for x in m.recomendar(e, 5)]
        self.assertEqual(r[:2], [3, 1])
        self.assertNotIn(2, r)
        # quem os joga com regularidade continua a vê-los
        r = [x["brawler"] - b for x in m.recomendar({**e, "mestria": {b + 2: [0.3, 9, 12]}}, 5)]
        self.assertEqual(r[0], 2)
        # e quem só tem brawlers raros não fica sem sugestões
        self.assertEqual(m.recomendar({**e, "meus": [b + 2]}, 5)[0]["brawler"], b + 2)


class TesteCapturaGuardada(unittest.TestCase):
    def test_so_o_painel_do_draft(self):
        """Nunca se guarda o resto do ecrã, nem nada quando não é certo que a imagem é o draft."""
        import cv2
        import api
        jpg = cv2.imencode(".jpg", np.full((475, 712, 3), 90, np.uint8))[1].tobytes()
        lt = {"draft": True, "geo": [0.394, 130 + 40, 306], "tempo": 11, "ancora": 0.95}
        p = cv2.imdecode(np.frombuffer(api._so_o_draft(lt, jpg), np.uint8), 1)
        self.assertLess(p.shape[1], 380)
        for x in ({"oculto": True}, {"coberto": True}, {"prep": True}, {"tempo": None}, {"ancora": 0.5}, {"draft": False}):
            self.assertIsNone(api._so_o_draft({**lt, **x}, jpg), x)


class TesteRelogio(unittest.TestCase):
    def test_todos_os_segundos(self):
        """O relógio do draft: cada número de 0 a 30, em vários tamanhos, com a moeda ao lado e sobre preto ou o
        vermelho dos últimos segundos."""
        import cv2
        import visao
        m = cv2.imread(os.path.join(visao.AQUI, "modelos", "relogio.png"), cv2.IMREAD_GRAYSCALE)
        l = visao.Leitor.__new__(visao.Leitor)
        l._mod_relogio = None
        for f in (0.35, 0.395, 0.466, 1.0):
            for fundo in ((0, 0, 0), (0, 0, 60), (0, 0, 155)):
                for n in range(31):
                    img = np.full((160, 1000, 3), fundo, np.uint8)
                    cv2.circle(img, (750, 82), 25, (40, 170, 245), -1)
                    d = cv2.resize(m[n * 20:n * 20 + 20], (134, 48), interpolation=cv2.INTER_CUBIC)[..., None] / 255.0
                    zona = img[58:106, 788:922]
                    zona[:] = zona * (1 - d) + np.array((0, 255, 255)) * d
                    p = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
                    self.assertEqual(l._relogio(p, (f, 0.0, 0.0)), n, (f, fundo, n))
        self.assertIsNone(l._relogio(np.zeros((160, 1000, 3), np.uint8), (1.0, 0.0, 0.0)))


class TesteResetTemporada(unittest.TestCase):
    def test_reset_de_2_ranks_nao_avisa(self):
        """Desde novembro de 2026 o reset de temporada desce 2 ranks: com uma derrota no battlelog, antes parecia
        uma descida a sério e os amigos recebiam "desceu para..."."""
        import calendar
        import pessoal
        p = pessoal.Pessoal(tempfile.mkdtemp())
        antes = calendar.timegm((2026, 12, 17, 7, 50, 0))        # 10 min antes do início da temporada
        depois = calendar.timegm((2026, 12, 17, 8, 5, 0))
        bl = {"items": [{"battleTime": "20261217T074500.000Z", "battle": {"type": "soloRanked", "result": "defeat",
                         "teams": [[{"tag": "#R"}], [{"tag": "#Z"}]]}}]}
        p.mudanca_rank("#R", {"rankedRank": 14, "name": "r"}, bl, antes)
        self.assertIsNone(p.mudanca_rank("#R", {"rankedRank": 12, "name": "r"}, bl, depois))
        self.assertEqual(p.eventos_rank(), [])
        # a meio da temporada, a mesma descida com uma derrota avisa
        meio = depois + 3600
        bl2 = {"items": [{"battleTime": time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(meio - 60)),
                          "battle": {"type": "soloRanked", "result": "defeat", "teams": [[{"tag": "#R"}], [{"tag": "#Z"}]]}}]}
        p.mudanca_rank("#R", {"rankedRank": 12, "name": "r"}, bl2, meio - 600)
        ev = p.mudanca_rank("#R", {"rankedRank": 11, "name": "r"}, bl2, meio)
        self.assertEqual((ev["de"], ev["para"]), (12, 11))


class TesteVisaoRobusta(unittest.TestCase):
    """O "VS" tapado a meio do draft não pode acabar com o draft; um ecrã sem o painel vermelho não é draft;
    os números dos picks trocados (desde novembro de 2026) mudam a minha vez."""

    def _leitor(self):
        import cv2
        import visao
        aqui = os.path.dirname(os.path.abspath(__file__))
        self.pasta = os.path.join(aqui, "..", "testes", "capturas")
        if not os.path.isdir(self.pasta):
            self.skipTest("sem capturas")
        rec = visao.Recursos.__new__(visao.Recursos)
        rec.vs = cv2.imread(os.path.join(aqui, "modelos", "vs.png"))
        rec.modos = {}
        lt = visao.Leitor(rec)
        lt._ban = lambda img, g, cx, *a: (None, 0.0)
        lt._linha = lambda img, g, i, *a: (None, 0.0, 0.0)
        lt._quad = lambda img, g, i: (None, 0.0, 0.0)
        lt._fase = lambda img, g, *a: ("pick", 15, "")
        lt._mapa = lambda img, g, n: (None, "", "")
        lt._nomes = lambda img, g, *a: ["a", "b", "c"]
        return lt

    def _img(self, nome):
        import cv2
        img = cv2.imread(os.path.join(self.pasta, nome))
        img = img[:, :min(img.shape[1], int(img.shape[0] * 1.32))]
        return cv2.resize(img, (int(img.shape[1] * 540 / img.shape[0]), 540), interpolation=cv2.INTER_AREA)

    def test_vs_tapado_continua_draft(self):
        import cv2
        import visao
        lt = self._leitor()
        img = self._img("2-pick1-vazio.jpg")
        sessao = {}
        self.assertTrue(lt.ler(img, [], sessao)["draft"])
        # bolha branca do quick chat (ou o cartão do Trunfo) por cima do "VS"
        f, (lx, ly) = sessao["f"], sessao["loc"]
        tapada = img.copy()
        cv2.rectangle(tapada, (lx - 10, ly - 10), (lx + int(150 * f), ly + int(110 * f)), (235, 235, 235), -1)
        out = lt.ler(tapada, [], sessao)
        self.assertTrue(out["draft"], out)
        self.assertTrue(out.get("oculto"))
        # o lobby (sem o painel vermelho) logo a seguir já não é draft
        lobby = tapada.copy()
        lobby[:] = (150, 60, 110)
        self.assertFalse(lt.ler(lobby, [], sessao)["draft"])
        # muito tempo sem ver o "VS": a tolerância acaba
        sessao["visto_t"] = time.time() - visao.VS_TOLERANCIA - 1
        sessao["ok_t"] = time.time()
        self.assertFalse(lt.ler(tapada, [], sessao)["draft"])

    def test_ecra_escurecido_da_moeda_continua_draft(self):
        """"Which team starts?": o ecrã escurece; o "VS" continua nítido para a correlação."""
        lt = self._leitor()
        img = self._img("1-bans.jpg")
        sessao = {}
        self.assertTrue(lt.ler(img, [], sessao)["draft"])
        escuro = (img.astype("float32") * 0.45).astype("uint8")
        self.assertTrue(lt.ler(escuro, [], sessao)["draft"])

    def test_sessao_nova_usa_a_posicao_do_aparelho(self):
        import leitura
        lt = self._leitor()
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        try:
            img = self._img("1-bans.jpg")
            perfil = {"tag": "#GEO", "name": "zz", "rankedRank": 14, "brawlers": []}
            args = ({}, lambda f: None, perfil, lambda p: "todos", {}, None)
            leitura.ler(img, "geo-1", *args)
            self.assertIn("#GEO", leitura._geo_tag)
            s = leitura._sessao("geo-2")
            leitura.ler(img, "geo-2", *args)
            self.assertEqual(s.get("f"), leitura._geo_tag["#GEO"]["f"])
        finally:
            leitura._leitor["l"] = antigo

    def test_nos_bans_mudar_de_janela_nao_passa_para_os_picks(self):
        """25/12: minimizar ou pôr o jogo em metade do ecrã nos bans e voltar fazia o Trunfo dizer "escolhe"."""
        import cv2
        lt, sessao = self._leitor(), {}
        img = self._img("1-bans.jpg")
        inteira = [round(img.shape[1]), round(img.shape[0])]
        for esc in (1, 1, 1, 0.8, 0.8, 1, 1, 0.66, 0.66, 1, 0.8):
            r = lt.ler(cv2.resize(img, (int(inteira[0] * esc), int(inteira[1] * esc)), interpolation=cv2.INTER_AREA), [], sessao)
            self.assertTrue(r["draft"])
            self.assertEqual((r["bans_revelados"], r["trancados_nos"], r["trancados_deles"]), (False, [False] * 3, [False] * 3), esc)
        self.assertEqual(len(sessao["geos"]), 3)        # cada tamanho com a sua posição

    def test_troca_de_lugar_com_um_colega(self):
        """26/12: trocou o 6.º pick pelo 3.º com um colega já com o 1.º pick da equipa feito; o Trunfo ficou com os nomes de antes."""
        import visao
        j = visao.Leitor._juntar_nomes
        v = ["pedraca", "mirka", "tito"]
        self.assertEqual(j(["pedraca", "tito", "mirka"], v, True), ["pedraca", "tito", "mirka"])
        self.assertEqual(j([None, "tito", None], v, True), ["pedraca", "tito", "mirka"])            # só se leu um
        self.assertEqual(j(["pedraca", None, "mirka"], v, True), ["pedraca", "tito", "mirka"])
        self.assertEqual(j(["pedraca", "tito", "Q)x"], ["pedraca", None, "tito"], True), ["pedraca", "tito", "Q)x"])
        self.assertEqual(j(["mirka", "tito", "pedraca"], v, True), ["mirka", "tito", "pedraca"])   # duas trocas seguidas
        self.assertEqual(j(["Good luck", "mirka", None], v, True), v)                                # bolha do chat por cima
        self.assertEqual(j(["tito2", "tito", None], ["tito", "tito2", "ana"], True), ["tito", "tito2", "ana"])   # nomes quase iguais
        self.assertEqual(j(["nova", "mirka", "tito"], v, False), ["nova", "mirka", "tito"])

    def test_ban_com_o_sinal_a_vista_le_se_sempre(self):
        """26/12: a Nori nunca se lia (a miniatura deixava-a de fora) e o Buzz e a Bibi falhavam. Com o sinal vermelho à vista
        comparam-se todos no sítio certo; sem ele (o cartão do Trunfo, uma bolha do chat) não se diz nada."""
        import cv2
        import numpy as np
        import visao
        lt, f = self._leitor(), 0.392
        rng, emo = np.random.RandomState(4), {}
        for k in range(12):
            e = np.zeros((visao.E_BAN, visao.E_BAN, 4), np.uint8)
            cv2.circle(e, (22, 22), 20, (*[int(x) for x in rng.randint(40, 180, 3)], 255), -1)
            for _ in range(5):
                x, y = rng.randint(8, 32, 2)
                cv2.rectangle(e, (int(x), int(y)), (int(x) + 7, int(y) + 5), (*[int(c) for c in rng.randint(0, 180, 3)], 255), -1)
            emo[str(16000000 + k)] = e
        caixa = visao.BAN_NOS[1]
        lado = int(visao.E_BAN * 2.2 * f)

        def ecra(k, sinal):
            img = np.full((540, 712, 3), (230, 60, 20), np.uint8)
            cx, cy = int(790 * f), int(450 * f)
            e = cv2.resize(emo[k], (lado, lado), interpolation=cv2.INTER_AREA)
            z = img[cy - lado // 2:cy - lado // 2 + lado, cx - lado // 2:cx - lado // 2 + lado]
            z[e[:, :, 3] > 127] = e[:, :, :3][e[:, :, 3] > 127]
            if sinal:
                s = (int(round(cx + 30 * f)), int(round(cy + 28.5 * f)))
                cv2.circle(img, s, int(25 * f), (0, 0, 255), -1)
                cv2.circle(img, s, int(12 * f), (120, 60, 20), -1)
                cv2.line(img, (s[0] - 5, s[1] - 5), (s[0] + 5, s[1] + 5), (0, 0, 255), 3)
            return img
        with mock.patch.object(lt.rec, "emo", emo, create=True), mock.patch.object(lt, "_cache_ps", {}):
            for k in list(emo)[:6]:
                self.assertEqual(lt._ban_sinal(ecra(k, True), (f, 0.0, 0.0), caixa)[0], int(k))
                self.assertIsNone(lt._ban_sinal(ecra(k, False), (f, 0.0, 0.0), caixa)[0])

    def test_medida_pior_nao_substitui_a_boa(self):
        """25/12, Belle's Rock: com o jogo numa janela a medida foi encolhendo (0,374 a 0,317) e deixou de se ler o draft."""
        lt, sessao = self._leitor(), {}
        img = self._img("1-bans.jpg")
        for _ in range(3):
            lt.ler(img, [], sessao)
        f, dx, dy = sessao["fino"]
        f2 = f * 0.95
        with mock.patch.object(lt, "_afinar", return_value=(f2, dx + 440 * (f - f2), dy + 775 * (f - f2))):
            for _ in range(6):
                lt.ler(img, [], sessao)
        self.assertAlmostEqual(sessao["fino"][0], f, places=4)

    def test_aprende_skin_pelo_battlelog(self):
        """Um pick confirmado por reconhecer (skin) que é o único que falta segundo o battlelog passa a ser
        reconhecido no draft seguinte. Com 2 por reconhecer não se adivinha."""
        import threading
        import numpy as np
        import leitura
        import visao
        lt = self._leitor()
        del lt._quad                                     # o reconhecimento dos quadrados a sério
        rec = lt.rec
        rec.quad, rec.vazio_quad, rec.lock = {}, None, threading.Lock()
        mq = np.ones((visao.S_QUAD, visao.S_QUAD), np.uint8) * 255
        rec.mask_quad = mq
        rec.pasta_aprend = tempfile.mkdtemp()
        rec.aprend = {"quad": {}, "linha": {}}
        rec.aprender = visao.Recursos.aprender.__get__(rec)
        antigo = leitura._leitor["l"]
        leitura._leitor["l"] = lt
        try:
            img = self._img("8-pick5.jpg")              # os 3 picks deles confirmados
            sessao = {}
            lt.ler(img, [], sessao)
            out = lt.ler(img, [], sessao)                # 2.ª leitura igual: retratos estáveis
            self.assertEqual([x["brawler"] for x in out["deles"]], [None, None, None])
            self.assertEqual(sorted(k for k in sessao["recortes"] if k[0] == "e"), ["e0", "e1", "e2"])
            # dois por reconhecer: não se adivinha
            leitura._ultimo["#APR"] = {"t": time.time(), "recortes": sessao["recortes"], "lidos_d": [9, None, None],
                                       "lidos_n": [None] * 3, "feito": False}
            self.assertEqual(leitura.aprender_picks("#APR", [], [9, 26, 14]), 0)
            # só um: aprende-se
            leitura._ultimo["#APR"] = {"t": time.time(), "recortes": sessao["recortes"], "lidos_d": [9, 26, None],
                                       "lidos_n": [None] * 3, "feito": False}
            self.assertEqual(leitura.aprender_picks("#APR", [], [9, 26, 14]), 1)
            self.assertEqual(leitura.aprender_picks("#APR", [], [9, 26, 14]), 0)      # uma vez por draft
            self.assertEqual(len(os.listdir(os.path.join(rec.pasta_aprend, "quad"))), 1)
            k, v, mg = lt._quad(img, (sessao["f"], sessao["loc"][0] - visao.VS_REF[0] * sessao["f"],
                                      sessao["loc"][1] - visao.VS_REF[1] * sessao["f"]), 2)
            self.assertEqual(k, 14)
            self.assertGreater(v, 0.9)
        finally:
            leitura._leitor["l"] = antigo

    def test_numeros_trocados(self):
        import leitura
        import visao
        # a linha de baixo trocou com a de cima: eu (linha 2) sou o 2.º pick, não o 6.º
        self.assertEqual(leitura.fase_visual([0, 0, 0], [0, 0, 0], False, 2, True, [6, 3, 2]), "pick")
        self.assertEqual(leitura.fase_visual([0, 0, 0], [1, 0, 0], False, 2, True, [6, 3, 2]), "minha_vez")
        self.assertEqual(leitura.fase_visual([0, 0, 0], [1, 0, 0], False, 2, True), "pick")    # sem os números
        # o visto pode estar noutra linha (a de baixo escolheu primeiro): conta-se por equipa
        self.assertEqual(leitura.fase_visual([0, 0, 1], [1, 0, 0], False, 0, True, [6, 3, 2]), "pick")
        self.assertEqual(leitura.fase_visual([0, 0, 1], [1, 0, 0], False, 1, True, [6, 3, 2]), "minha_vez")

    def test_ordem_corrige_se(self):
        """Layer Cake, 23/12: a 1.ª leitura (janela pequena) deu 1-4-5; as seguintes 2-3-6. A ordem corrige-se logo e
        a vez é de quem tem a moldura branca, nunca a minha só pelas contas."""
        import ordem
        N = [(None, 0.0)] * 3
        le = lambda **k: {"trancados_nos": [False] * 3, "trancados_deles": [False] * 3, "numeros": N,
                          "numeros_deles": N, "moldura": None, "caixas": [False] * 3, **k}
        s = {}
        l = le(numeros=[(1, .6), (4, .6), (None, 0)], moldura=("nos", 2), caixas=[True] * 3)
        ordem.atualizar(s, l)
        self.assertEqual((l["slots_nos"], l["minha_linha"], ordem.fase(l, 2)), ([1, 4, 5], 2, "ban"))
        for _ in range(2):
            l = le(numeros=[(2, .6), (3, .6), (6, .7)], numeros_deles=[(1, .5), (4, .6), (5, .6)], moldura=("deles", 0))
            ordem.atualizar(s, l)
        self.assertEqual((l["slots_nos"], l["somos_primeiros"], ordem.fase(l, 2)), ([2, 3, 6], False, "pick"))
        # 5.º pick, deles: eu sou o 6.º (linha 2) e ainda não é a minha vez, com ou sem moldura à vista
        for m in (("deles", 2), None):
            l = le(trancados_nos=[True, True, False], trancados_deles=[True, True, False], moldura=m,
                   numeros=[(None, 0), (None, 0), (6, .6)], numeros_deles=[(None, 0), (None, 0), (5, .5)])
            ordem.atualizar(s, l)
            self.assertNotEqual(ordem.fase(l, 2), "minha_vez")
            self.assertEqual(l["trancados_deles"], [True, True, False])
        # um visto que falha numa captura não volta atrás; e a minha vez chega com a moldura na minha linha
        l = le(trancados_nos=[True, False, False], trancados_deles=[True, False, False])
        ordem.atualizar(s, l)
        self.assertEqual((l["trancados_nos"], l["trancados_deles"]), ([True, True, False], [True, True, False]))
        l = le(trancados_nos=[True, True, False], trancados_deles=[True, True, True], moldura=("nos", 2), caixas=[False, False, True])
        ordem.atualizar(s, l)
        self.assertEqual(ordem.fase(l, 2), "minha_vez")
        # às cegas (Diamante) não há números nem ordem; a moldura mostra só a minha linha
        s, l = {}, le(moldura=("nos", 1))
        ordem.atualizar(s, l)
        self.assertEqual((l["somos_primeiros"], l["minha_linha"], ordem.fase(l, 1)), (None, 1, None))

    def test_cartao_por_cima_dos_colegas_nos_bans(self):
        """27/12: com o cartão por cima das linhas dos colegas só se via a minha caixa branca, e nos bans o Trunfo passava para "a tua
        vez" e voltava; de cada vez apagava a sessão e o texto do cartão piscava."""
        import ordem
        N = [(None, 0.0)] * 3
        le = lambda **k: {"trancados_nos": [False] * 3, "trancados_deles": [False] * 3, "numeros": N, "numeros_deles": N,
                          "moldura": ("nos", 2), "caixas": [None, None, True], "tapados": ["v0", "v1"], "bans_revelados": False, **k}
        s = {}
        ordem.atualizar(s, le(numeros=[(2, .8), (3, .8), (6, 1.)], caixas=[True] * 3, tapados=[], cabecalho="BAN A BRAWLER TURN 12s"))
        for cab, f in (("BANABRAWLERTURN 9S", "ban"), ("", None), ("A 58 54", None), ("BANABRAWLER TURN 3S", "ban")):
            l = le(numeros=[(None, 0), (None, 0), (6, 1.)], cabecalho=cab)
            ordem.atualizar(s, l)
            self.assertEqual((ordem.fase(l, 2), any(l["trancados_nos"] + l["trancados_deles"])), (f, False), cab)
        # nos picks, a mesma imagem é mesmo a minha vez
        l = le(numeros=[(None, 0), (None, 0), (6, 1.)], cabecalho="YOUR PICK TURN 15s")
        ordem.atualizar(s, l)
        self.assertEqual(ordem.fase(l, 2), "minha_vez")
        for _ in range(2):
            l = le(numeros=[(None, 0), (None, 0), (6, 1.)], cabecalho="", bans_revelados=True)
            ordem.atualizar(s, l)
        l = le(numeros=[(None, 0), (None, 0), (6, 1.)], cabecalho="")            # bans já revelados antes: continua nos picks
        ordem.atualizar(s, l)
        self.assertEqual(ordem.fase(l, 2), "minha_vez")

    def test_banco_igual_ao_opencv(self):
        """A comparação de todas as imagens de uma vez dá o mesmo que o cv2.matchTemplate uma a uma."""
        import cv2
        import visao
        r = np.random.default_rng(1)
        suave = lambda *t: cv2.GaussianBlur(r.integers(0, 255, t, np.uint8), (5, 5), 0)
        img = suave(24, 26, 3)
        ts = [suave(14, 14, 3) for _ in range(20)]
        ts[3] = img[5:19, 7:21].copy()
        ms = [(r.random((14, 14)) > 0.3).astype(np.uint8) * np.uint8(200) for _ in ts]
        a = [visao._ncc_max(img, t, m)[0] for t, m in zip(ts, ms)]
        b = visao.Banco(range(20), ts, ms).comparar(img)
        self.assertLess(np.abs(np.array(a) - b).max(), 1e-3)
        self.assertEqual(int(b.argmax()), 3)

    def test_numeros_nas_capturas(self):
        """Os números lidos nas capturas reais dão os picks 2-3-6 (somos os segundos)."""
        lt = self._leitor()
        sessao = {}
        out = lt.ler(self._img("1-bans.jpg"), [], sessao)
        self.assertTrue(out["draft"])                       # a 1.ª leitura traz só o que os bans precisam
        out = lt.ler(self._img("1-bans.jpg"), [], sessao)
        self.assertEqual(out.get("slots_nos"), [2, 3, 6])
        self.assertFalse(out["somos_primeiros"])


class TesteNotificacoes(unittest.TestCase):
    def setUp(self):
        import notificacoes
        self.pasta = tempfile.mkdtemp()
        self.n = notificacoes.Notificacoes(self.pasta)
        self.agora = 1796300000.0                      # 2026-12-03
        dia = lambda k: time.strftime("%Y-%m-%d", time.gmtime(self.agora - k * 86400))
        self.nomes = {1: "Spike", 2: "Bull", 3: "Gene", 4: "Mortis", 5: "Bonnie"}
        # Spike levou nerf há 5 dias: 55% antes, 48% depois; Bonnie forte (57%)
        dias = {}
        for k in range(16):
            sp = (2000, 1100) if k > 5 else (2000, 960)
            dias[dia(k)] = {"n": 10000, "b": {"1": [sp[0], sp[1], 0], "2": [2000, 1000, 0], "3": [2000, 1000, 0],
                                              "4": [2000, 1000, 0], "5": [2000, 1140, 0]}}
        self.dados = {"global": {"brawlers": {"1": [30000, 15500], "2": [30000, 15000], "3": [30000, 15100],
                                              "4": [30000, 15300], "5": [30000, 17100]}},
                      "modos": {"heist": {"brawlers": {"2": [800, 470], "5": [900, 520]}}}, "dias": dias}
        self.balanco = [{"id": "a1", "data": int(self.agora - 5 * 86400), "brawler": 1, "tipo": "nerf",
                         "linhas": ["Main Attack: damage 1200 → 1100"], "fonte": "u"},
                        {"id": "a2", "data": int(self.agora - 5 * 86400), "brawler": 2, "tipo": "buff",
                         "linhas": ["Health increased from 5000 to 5200"], "fonte": "u"}]
        self.perfil = {"rankedRank": 12, "brawlers": [{"id": 1, "power": 11}, {"id": 3, "power": 11},
                                                     {"id": 4, "power": 10}, {"id": 5, "power": 11}, {"id": 2, "power": 11}]}
        h = {}
        t = self.agora - 3 * 86400
        for i in range(12):
            h[f"a{i}"] = [t + i, 1, 1 if i < 9 else 0, "gemGrab", 1, 5, 3, 9]     # Spike 9/12 = 75%
        for i in range(10):
            h[f"b{i}"] = [t + 100 + i, 4, 1 if i < 3 else 0, "heist", 2, 5, 3, 9]  # Mortis 3/10, Heist 30%
        self.hist = h

    def gerar(self, **k):
        a = dict(tag="#2PP", perfil=self.perfil, hist=self.hist, battlelog={}, dados=self.dados, balanco=self.balanco,
                 nomes=self.nomes, agora=self.agora)
        a.update(k)
        return self.n.gerar(**a)

    def test_primeira_vez_so_uma_e_nada_velho(self):
        r = self.gerar()
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["tipo"], "dica")                 # o nerf tem 5 dias: na 1.ª vez fica como visto
        self.assertIn("Spike", r[0]["titulo"])                 # o teu trunfo: 75 % em 12 jogos
        self.assertEqual(self.gerar(), [])                     # sem repetir; uma dica por dia

    def test_nerf_no_teu_brawler_impacto_e_rank(self):
        self.n._guardar("#2PP", {"enviadas": {}, "ult": {"dica": self.agora}, "rank": 11})
        r = self.gerar()
        tipos = [x["tipo"] for x in r]
        self.assertEqual(tipos[0], "rank")
        self.assertIn("Diamante III", r[0]["titulo"])
        bal = next(x for x in r if x["tipo"] == "balanco")
        self.assertEqual(bal["titulo"], "O teu Spike levou nerf")  # o que mais jogas vem primeiro
        self.assertIn("Ataque: dano 1200 → 1100", bal["texto"])
        imp = next(x for x in r if x["tipo"] == "impacto")
        self.assertIn("Spike 55% → 48%", imp["texto"])
        self.assertEqual([x["tipo"] for x in self.gerar()], [])  # tudo já enviado

    def test_serie_de_derrotas(self):
        self.n._guardar("#2PP", {"enviadas": {}, "ult": {"dica": self.agora, "meta": self.agora}, "rank": 12})
        bt = time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(self.agora - 600))
        bl = {"items": [{"battleTime": bt, "battle": {"type": "soloRanked", "result": "defeat"}} for _ in range(5)]}
        r = self.gerar(battlelog=bl, balanco=[])
        self.assertEqual(r[0]["titulo"], "5 jogos perdidos seguidos")

    def test_dicas_rodam(self):
        self.n._guardar("#2PP", {"enviadas": {}, "ult": {"meta": self.agora}, "rank": 12})
        vistas = []
        for d in range(4):
            r = [x for x in self.gerar(agora=self.agora + d * 86400, balanco=[]) if x["tipo"] == "dica"]
            vistas += [x["titulo"] for x in r]
        self.assertEqual(len(vistas), len(set(vistas)))         # nunca a mesma dica em 14 dias
        self.assertTrue(any("Bonnie" in v for v in vistas))      # forte e quase não a jogas
        self.assertTrue(any("Heist" in v for v in vistas))       # o modo onde perdes


class TesteMelhorias(unittest.TestCase):
    """O que subir a seguir: pela conta da pessoa, com os hypercharges desbloqueados à frente."""

    class Ens:                       # 100 drafts inventados, 6 brawlers
        def __init__(self, P):
            import melhorias
            self.P = np.zeros((len(P), 128))
            self.P[:, :len(P[0])] = P
            self.mapa = np.zeros(len(P), int)
            self.melhor = lambda t: melhorias.Ensaio.melhor(self, t)

    class Mot:
        M = {"ids": np.array([1]), "modo": np.array([0])}
        metricas = {"mapas": {"1": {"nome": "M", "modo": "gemGrab"}}}
        d = {}

    def conta(self, P, brawlers, **k):
        import melhorias
        nomes = {i: f"B{i}" for i in range(20)}
        with mock.patch.multiple(melhorias, BASE_ID=0):
            return melhorias.aconselhar(self.Ens(P), self.Mot(), {"brawlers": brawlers}, nomes, {1: "Tank"}, **k)

    def test_custos(self):
        import melhorias
        self.assertEqual(melhorias.custo(1), (3740, 7765))      # duas tabelas públicas dizem o mesmo
        self.assertEqual(melhorias.custo(10), (1440, 2800))
        self.assertEqual(melhorias.custo(11), (0, 0))

    def test_hypercharge_primeiro_e_sem_repetir_o_que_ja_se_tem(self):
        # 4, 5 e 6 prontos (50, 51, 52 %). O 1 (57 %) e o 2 (56 %) só ajudam nos mesmos drafts; o 3 (54 %) tem hypercharge
        P = [[0, .57, .56, .54, .50, .51, .52, .40]] * 100
        b = lambda i, p, hc=False: {"id": i, "power": p, "hyperCharges": [{"id": 9}] if hc else []}
        r = self.conta(P, [b(1, 1), b(2, 1), b(3, 1, True), b(4, 11), b(5, 11, True), b(6, 11, True), b(7, 1, True)])
        self.assertEqual([x["brawler"] for x in r["subir"]], [3, 1])   # o 2 já não acrescenta nada; o 7 nunca entrava
        self.assertEqual(r["subir"][0]["moedas"], 7765)
        self.assertEqual(r["subir"][1]["moedas"], 7765 + 5000)         # falta-lhe o hypercharge
        self.assertEqual([(x["brawler"], x["em100"]) for x in r["hyper"]], [(4, 100)])   # o número da frase e o do campo são o mesmo
        self.assertIn("100 de cada 100", r["subir"][0]["porque"])
        self.assertIn("Não tens nenhum tanque", r["subir"][1]["porque"])

    def test_nomes_a_meio_de_frases(self):
        import api
        self.assertEqual([api.bonito(n) for n in ("LARRY & LAWRIE", "MR. P", "8-BIT", "R-T", "JAE-YONG", "BOLT")],
                         ["Larry & Lawrie", "Mr. P", "8-Bit", "R-T", "Jae-Yong", "Bolt"])

    def test_conta_sem_nada(self):
        self.assertEqual(self.conta([[0, .5]] * 100, [])["subir"], [])

    def test_ensaio_com_drafts_a_serio(self):
        """Drafts tirados dos ficheiros do dia: o mais forte (1) tem de ser o primeiro conselho, e não se bane nem repete."""
        import melhorias
        dados, M, pasta = simular(60000, {1: 0.6, 2: 0.3, 20: -0.5})
        m = motor_mod.Motor(dados["faixas"]["mitico"], M, "mitico")
        ml = melhorias.Melhorias(os.path.join(pasta, "dias"))
        with mock.patch.multiple(melhorias, BASE_ID=0, DRAFTS=200):
            e = ml.ensaio(m)
            self.assertGreater(len(e.P), 100)
            brs = [{"id": i, "power": 11 if i > 4 else 1, "hyperCharges": [1]} for i in range(1, 21)]
            r = ml.de(m, {"brawlers": brs}, {i: f"B{i}" for i in range(1, 21)}, {})
            self.assertEqual(r["subir"][0]["brawler"], 1)
            self.assertEqual(melhorias.melhores_no_mapa(m, {"brawlers": brs}, 1)[0] > 4, True)
        self.assertIs(ml.ensaio(m), e)                              # guardado

    def test_mapa_que_entra_na_rotacao(self):
        import melhorias
        ml = melhorias.Melhorias(os.path.join(tempfile.mkdtemp(), "dias"))
        bat = lambda ids: np.array([(0, i) for i in ids for _ in range(3000)], [("ts", "u4"), ("mapa", "u4")])
        ml._ver_rotacao(bat([1, 2]), 1000.0)
        self.assertEqual(ml.mapas_novos(2000.0), [])                # da 1.ª vez nada é novo
        ml._ver_rotacao(bat([1, 2, 3]), 90000.0)
        self.assertEqual(ml.mapas_novos(91000.0), [(3, 90000)])
        self.assertEqual(ml.mapas_novos(90000.0 + 5 * 86400), [])

    def test_avisos_da_conta(self):
        import notificacoes
        n = notificacoes.Notificacoes(tempfile.mkdtemp())
        t = 1796300000.0
        mel = {"subir": [{"brawler": 3, "nome": "Gene", "hyper": True, "moedas": 7765, "porque": "Entrava em 20 de cada 100 drafts."}],
               "em100": {"1": 30, "3": 20, "4": 1}}
        b = lambda i, p, hc=0: {"id": i, "power": p, "hyperCharges": [1] * hc}
        g = lambda bs, k, mapas=(): n.gerar("#2PP", {"brawlers": bs}, {}, {}, {}, [], {1: "Spike", 3: "Gene", 4: "Mortis"},
                                            agora=t + k * 86400, extra={"melhorias": mel, "mapas": list(mapas)})
        r = g([b(1, 10, 1), b(3, 1, 1), b(4, 1)], 0)
        self.assertEqual([x["titulo"] for x in r], ["Sobe o Gene a seguir"])      # o que já tinha não é novidade
        self.assertIn("7 765 moedas", r[0]["texto"])
        r = g([b(1, 11, 1), b(3, 1, 1), b(4, 1, 1)], 1)
        self.assertEqual([x["titulo"] for x in r], ["Tens o hypercharge do Mortis", "O Spike já conta para o Ranked"])
        self.assertIn("Ainda não é prioridade", r[0]["texto"])
        self.assertIn("Primeiro o Gene", r[0]["texto"])
        self.assertEqual(g([b(1, 11, 1), b(3, 1, 1), b(4, 1, 1)], 2), [])
        mapa = {"id": 7, "nome": "Hideout", "modo": "bounty", "desde": t + 2 * 86400, "teus": [1, 3]}
        r = g([b(1, 11, 1), b(3, 1, 1), b(4, 1, 1)], 3, [mapa])
        self.assertEqual(r[0]["texto"], "É de Bounty. Os teus melhores lá: Spike e Gene.")
        self.assertEqual(g([b(1, 11, 1), b(3, 1, 1), b(4, 1, 1)], 4, [mapa]), [])


class TesteAmigos(unittest.TestCase):
    def test_ranks_dos_amigos(self):
        import pessoal
        import notificacoes
        pasta = tempfile.mkdtemp()
        ps = pessoal.Pessoal(pasta)
        agora = time.time()
        f = lambda s: time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(agora - s))
        # quem usa o Trunfo: eu (#P), #A0 (jogou comigo) e #Z (nunca jogou comigo)
        for t in ("#P", "#A0", "#Z"):
            ps.registar(t)
        ps.juntar("#P", {"items": [item(f(600), "#P", [1, 2, 3], [4, 5, 6], "victory")]})
        self.assertEqual(ps.amigos("#P"), {"#A0"})
        self.assertEqual(ps.amigos("#A0"), {"#P"})          # do lado do outro também conta
        self.assertEqual(ps.amigos("#Z"), set())
        # mudanças de rank do #A0
        perfil = lambda r: {"name": "tito", "rankedRank": r}
        self.assertIsNone(ps.mudanca_rank("#A0", perfil(13), None, agora - 7200))      # 1.ª vez: só guarda
        ev = ps.mudanca_rank("#A0", perfil(14), None, agora - 3600)                       # subiu
        self.assertEqual((ev["de"], ev["para"]), (13, 14))
        self.assertIsNone(ps.mudanca_rank("#A0", perfil(8), None, agora - 3000))         # fim da temporada
        self.assertIsNone(ps.mudanca_rank("#A0", perfil(7), None, agora - 2400))         # sem derrota: pendente
        derrota = {"items": [item(f(2300), "#A0", [7, 8, 9], [4, 5, 6], "defeat")]}
        ev2 = ps.mudanca_rank("#A0", perfil(7), derrota, agora - 2200)                   # confirmada
        self.assertEqual((ev2["de"], ev2["para"]), (8, 7))
        self.assertIsNone(ps.mudanca_rank("#Z", perfil(10), None, agora - 2000))
        self.assertIsNone(ps.mudanca_rank("#Z", perfil(9), None, agora - 1900))           # pendente
        self.assertIsNone(ps.mudanca_rank("#Z", perfil(9), None, agora - 1))              # 30 min sem derrota: passa
        self.assertEqual(len(ps.eventos_rank()), 2)
        # notificações: só a mais recente de cada amigo; Ouro II → Ouro I não é notícia, Diamante → Ouro é
        n = notificacoes.Notificacoes(pasta)
        evs = [e for e in ps.eventos_rank() if e["tag"] in ps.amigos("#P")]
        self.assertEqual(n.gerar("#P", {"rankedRank": 12, "brawlers": []}, {}, {}, {}, [], {}, agora=agora, amigos=evs), [])
        evs.append(dict(evs[-1], id="x9", de=10, ts=agora - 2000))
        out = n.gerar("#P", {"rankedRank": 12, "brawlers": []}, {}, {}, {}, [], {}, agora=agora, amigos=evs)
        amigo = [x for x in out if x["tipo"] == "amigo"]
        self.assertEqual([x["titulo"] for x in amigo], ["tito desceu para Ouro I"])
        self.assertEqual(amigo[0]["rank"], 7)
        self.assertEqual(n.gerar("#P", {"rankedRank": 12, "brawlers": []}, {}, {}, {}, [], {}, agora=agora + 20,
                                 amigos=evs), [])                                      # não repete


class TesteNoticias(unittest.TestCase):
    def test_notas_de_versao(self):
        import noticias
        nomes = {16000005: "Spike", 16000016: "Jacky", 16000011: "8-Bit", 16000012: "Crow", 16000000: "Shelly",
                 16000060: "Clancy", 16000062: "Lumi"}
        pag = """<p>November 11, 2026</p><h3>MAINTENANCE - NOVEMBER 11</h3><p><b>⚖ BALANCE CHANGES ⚖</b></p>
<p>SPIKE Too strong in Ranked. • Main Attack: damage 1200 → 1100 • Super: radius 5 → 4.5</p>
<h3>Buffs</h3><p>Jacky</p><ul><li>Health increased from 5000 to 5200</li></ul>
<h3>Nerfs</h3><p>8-BIT</p><ul><li>Reload time increased from 1.5s to 1.7s</li></ul>
<h3>Brawl Arena Only</h3><p>Nerfs</p><p>Crow</p><ul><li>Damage 10% → 8%</li></ul>
<h3>MAINTENANCE - NOVEMBER 25</h3><p>Balance Changes</p><p>Clancy</p><ul><li>Reload reduced 1.6 -> 1.4</li></ul>
<p>Lumi</p><ul><li>Health: 4000 → 3800</li><li>Range 23 → 25</li></ul>
<h3>New skins</h3><p>Shelly - new skin</p><ul><li>Price: 79 → 59 gems</li></ul>"""
        r = noticias.analisar(noticias.texto(pag), nomes, "https://x/blog/game-updates/release-notes-november-2026/")
        self.assertEqual([(x["brawler"], x["tipo"]) for x in r],
                         [(16000005, "nerf"), (16000016, "buff"), (16000011, "nerf"), (16000060, "buff"), (16000062, "mudanca")])
        self.assertEqual(time.strftime("%d/%m", time.gmtime(r[3]["data"])), "25/11")
        # nomes curtos que começam outras palavras ("Bonus", "Max Health") não partem o bloco do brawler certo
        pag2 = """<p>November 11, 2026</p><p><b>BALANCE CHANGES</b></p><p>Jacky</p><ul><li>Health increased from 5000 to 5200</li></ul>
<p>Bonus damage increased from 10% to 15%</p><p>Max Health: 3000 → 3200</p><p>MAX</p><ul><li>Reload time increased from 1.5s to 1.7s</li></ul>
<p>Bo: Super charge increased</p>"""
        r2 = noticias.analisar(noticias.texto(pag2), {16000016: "Jacky", 16000024: "Bo", 16000032: "Max"}, "https://x/notes-2026/")
        self.assertEqual([(x["brawler"], len(x["linhas"])) for x in r2], [(16000016, 3), (16000032, 1), (16000024, 1)])
        # nota lida outra vez com uma leitura melhor: as entradas erradas de antes saem, as certas ficam
        pasta = tempfile.mkdtemp()
        url = "https://supercell.com/brawlstars/en/blog/game-updates/release-notes-november-2026/"
        pags = {noticias.LISTA: '<a href="/brawlstars/en/blog/game-updates/release-notes-november-2026/">n</a>', url: pag2}
        nt = noticias.Noticias(pasta, log=lambda *a: None)
        errada = {"id": "velha", "data": int(time.time()), "brawler": 16000024, "tipo": "buff", "linhas": ["x"], "fonte": url}
        with open(os.path.join(pasta, "balanco.json"), "w") as fh:
            json.dump([errada], fh)
        self.assertEqual(nt.atualizar({16000016: "Jacky", 16000024: "Bo", 16000032: "Max"}, pags.get), 3)
        self.assertNotIn("velha", {x["id"] for x in nt.todas()})
        self.assertEqual(nt.atualizar({16000016: "Jacky", 16000024: "Bo", 16000032: "Max"}, pags.get), 0)
        self.assertEqual(len(nt.todas()), 3)
        links = noticias.links_notas('<a href="/brawlstars/en/blog/esports/x/">a</a><a href="/brawlstars/en/blog/game-updates/release-notes-november-2026/">b</a>')
        self.assertEqual(links, ["https://supercell.com/brawlstars/en/blog/game-updates/release-notes-november-2026/"])


class TravoesDoDisco(unittest.TestCase):
    """13/12/2026: o -wal da recolha chegou aos 9 GB e encheu o disco do servidor (a PAROU ficou sem bases)."""

    def setUp(self):
        import recolha
        self.r = recolha
        self.tmp = tempfile.mkdtemp()
        self.caminho = os.path.join(self.tmp, "w.db")
        self.db = base.abrir(self.caminho)
        self.rec = Recolha(self.db, FakeCli([]), log=lambda *a: None)

    def escrever(self, n=300):
        for i in range(n):
            self.db.execute("INSERT OR REPLACE INTO jogadores(tag,proxima,nivel,origem) VALUES(?,?,?,?)",
                            (f"#T{i}", 0, 0, "x" * 500))
        self.db.commit()

    def test_contagem_pesada_so_de_hora_a_hora(self):
        cache, chamadas = {}, []

        class Espia:
            def __init__(s, db):
                s.db = db

            def execute(s, q, *a):
                chamadas.append(q)
                return s.db.execute(q, *a)
        esp = Espia(self.db)
        self.r.contagens(esp, cache, agora=10000)
        self.r.contagens(esp, cache, agora=10015)
        self.r.contagens(esp, cache, agora=13500)
        self.assertEqual(sum("FROM vistas" in q for q in chamadas), 1)
        self.r.contagens(esp, cache, agora=13700)
        self.assertEqual(sum("FROM vistas" in q for q in chamadas), 2)
        self.assertFalse(any("FROM batalhas" in q for q in chamadas))

    def test_wal_normal_fica_como_esta(self):
        self.escrever()
        self.assertTrue(self.rec.vigiar_wal())

    def test_wal_grande_volta_ao_tamanho_normal(self):
        antigo = self.r.WAL_MAX
        self.r.WAL_MAX = 1024
        try:
            self.escrever()
            self.assertGreater(os.path.getsize(self.caminho + "-wal"), 1024)
            self.assertTrue(self.rec.vigiar_wal())
            self.assertLessEqual(os.path.getsize(self.caminho + "-wal"), 1024)
        finally:
            self.r.WAL_MAX = antigo

    def test_leitura_presa_pede_reinicio(self):
        import sqlite3
        antigo = self.r.WAL_MAX
        self.r.WAL_MAX = 1024
        leitor = sqlite3.connect(self.caminho, timeout=0.1)
        try:
            self.escrever(10)
            leitor.execute("BEGIN")
            leitor.execute("SELECT count(*) FROM jogadores").fetchone()   # leitura que nunca acaba
            self.escrever()
            self.db.execute("PRAGMA busy_timeout=100")
            self.assertFalse(self.rec.vigiar_wal())
        finally:
            leitor.close()
            self.r.WAL_MAX = antigo

    def test_disco_quase_cheio_pausa_a_recolha(self):
        antigo = self.r.DISCO_MIN
        try:
            self.r.DISCO_MIN = 1
            self.assertFalse(self.rec.disco_cheio())
            self.r.DISCO_MIN = 10 ** 18
            self.assertTrue(self.rec.disco_cheio())
        finally:
            self.r.DISCO_MIN = antigo


if __name__ == "__main__":
    unittest.main()


class TesteNovidades(unittest.TestCase):
    def test_hoje_e_brawlers(self):
        import tempfile
        import novidades as N
        agora = time.time()
        t = lambda dt: time.strftime("%Y%m%dT%H%M%S.000Z", time.gmtime(agora - dt))
        bl = {"items": [
            {"battleTime": t(60), "battle": {"type": "soloRanked", "result": "victory",
                                            "teams": [[{"tag": "#ABC", "brawler": {"id": 5}}], []]}},
            {"battleTime": t(120), "battle": {"type": "soloRanked", "result": "defeat",
                                             "teams": [[{"tag": "#ABC", "brawler": {"id": 5}}], []]}},
            {"battleTime": t(90), "battle": {"type": "gemGrab", "result": "victory"}},
            {"battleTime": "20200101T000000.000Z", "battle": {"type": "soloRanked", "result": "victory"}},
        ]}
        v, d, por = N.ranked_hoje(bl, "abc", agora=agora, desde=agora - 3600)
        self.assertEqual((v, d), (1, 1))
        self.assertEqual(por[5], [1, 2])
        pasta = tempfile.mkdtemp()
        self.assertEqual(N.mudancas_brawlers(pasta, "#X", {"brawlers": [{"id": 1, "power": 10}]}, {1: "A"}), [])
        m = N.mudancas_brawlers(pasta, "#X", {"brawlers": [{"id": 1, "power": 11, "gadgets": [1]}, {"id": 2}]},
                                {1: "A", 2: "B"})
        titulos = {x["titulo"] for x in m}
        self.assertIn("Novo brawler: B", titulos)
        self.assertIn("A no nível 11", titulos)
        self.assertIn("A: novo gadget", titulos)
