import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base  # noqa: E402
import estatisticas  # noqa: E402
from recolha import Recolha  # noqa: E402
from supercell import tag_limpa  # noqa: E402


def item(tempo, dono, aliados, inimigos, resultado, tipo="soloRanked", mapa_id=15000001, extra=None):
    def p(tag, bid):
        b = {"id": bid, "name": f"B{bid}", "power": 11, "trophies": 15}
        if extra:
            b.update(extra)
        return {"tag": tag, "name": tag, "brawler": b}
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

    def test_extra_loadout_guardado(self):
        b = base.normalizar(item("20261202T201500.000Z", "#P", [1, 2, 3], [4, 5, 6], "victory",
                                 extra={"gadgets": [{"id": 9}]}), "#P")
        self.assertEqual(b["equipas"][1][0]["x"], {"gadgets": [{"id": 9}]})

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
        d = estatisticas.calcular(self.db, agora)
        m = d["mapas"]["15000001"]
        self.assertEqual(d["batalhas"], 2)
        n1, w1 = m["brawlers"]["1"]
        self.assertAlmostEqual(w1 / n1, 0.5, places=2)
        self.assertAlmostEqual(m["brawlers"]["3"][1] / m["brawlers"]["3"][0], 1.0)
        self.assertAlmostEqual(m["brawlers"]["4"][1] / m["brawlers"]["4"][0], 0.5, places=2)
        self.assertIn("1-4", d["global"]["contra"])
        self.assertIn("1-2", d["global"]["com"])
        json.dumps(d)


class TesteMotor(unittest.TestCase):
    """Batalhas simuladas com verdade conhecida: o motor tem de a encontrar."""

    def setUp(self):
        import random
        import motor
        self.motor = motor
        rnd = random.Random(7)
        tmp = tempfile.mkdtemp()
        db = base.abrir(os.path.join(tmp, "m.db"))
        forca = {b: 0.0 for b in range(1, 21)}
        forca[1] = 0.5          # o 1 é o mais forte no mapa
        forca[20] = -0.5        # o 20 é o mais fraco
        agora = time.time()
        for i in range(30000):
            bs = rnd.sample(range(1, 21), 6)
            a, b = bs[:3], bs[3:]
            s = sum(forca[x] for x in a) - sum(forca[x] for x in b)
            if 5 in a and 9 in b: s += 0.8      # o 5 faz counter ao 9
            if 5 in b and 9 in a: s -= 0.8
            if 3 in a and 4 in a: s += 0.6      # o 3 e o 4 juntos são fortes
            if 3 in b and 4 in b: s -= 0.6
            venc = 0 if rnd.random() < 1 / (1 + 2.718281828 ** -s) else 1
            eq = [[{"t": f"#{i}{k}", "b": x, "p": 11, "r": 15} for k, x in enumerate(a)],
                  [{"t": f"#{i}{k}x", "b": x, "p": 11, "r": 15} for k, x in enumerate(b)]]
            base.guardar(db, {"id": str(i), "tempo": "", "ts": agora - rnd.random() * 86400 * 3, "ranked": 1,
                              "tipo": "soloRanked", "modo": "gemGrab", "mapa": "M", "mapa_id": 1,
                              "vencedor": venc, "duracao": 100, "nivel": 15, "equipas": eq})
        self.dados = estatisticas.calcular(db, agora)
        self.m = motor.Motor(self.dados)

    def test_mais_forte_primeiro(self):
        r = self.m.recomendar({"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "somos_primeiros": True})
        self.assertEqual(r[0]["brawler"], 1)

    def test_counter(self):
        r = self.m.recomendar({"mapa_id": 1, "nossos": [], "deles": [9], "bans": [1], "somos_primeiros": False})
        self.assertEqual(r[0]["brawler"], 5, r[:3])
        self.assertGreater(r[0]["contra"]["9"][0], 5)

    def test_sinergia(self):
        r = self.m.recomendar({"mapa_id": 1, "nossos": [3], "deles": [], "bans": [1], "somos_primeiros": True})
        self.assertEqual(r[0]["brawler"], 4, r[:3])

    def test_so_os_meus(self):
        r = self.m.recomendar({"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "somos_primeiros": True,
                               "meus": [7, 8, 20]})
        self.assertEqual({x["brawler"] for x in r}, {7, 8, 20})
        self.assertEqual(r[-1]["brawler"], 20)

    def test_bans(self):
        r = self.m.recomendar({"mapa_id": 1, "fase": "ban"})
        self.assertEqual(r[0]["brawler"], 1)
        self.assertNotIn(20, [x["brawler"] for x in r])


if __name__ == "__main__":
    unittest.main()
