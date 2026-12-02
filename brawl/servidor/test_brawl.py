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


if __name__ == "__main__":
    unittest.main()
