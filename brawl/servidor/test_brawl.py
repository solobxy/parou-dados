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
        d = estatisticas.calcular(self.db, agora)
        self.assertEqual(d["faixas"]["alto"]["mapas"], {})  # rank 15 não entra na faixa alta
        t = d["faixas"]["todos"]
        m = t["mapas"]["15000001"]
        self.assertEqual(d["batalhas"], 2)
        self.assertGreater(m["bans"]["104"], 1.5)  # 2 bans com peso
        n1, w1 = m["brawlers"]["1"]
        self.assertAlmostEqual(w1 / n1, 0.5, delta=0.05)  # valores arredondados a 0.1
        self.assertAlmostEqual(m["brawlers"]["3"][1] / m["brawlers"]["3"][0], 1.0)
        self.assertAlmostEqual(m["brawlers"]["4"][1] / m["brawlers"]["4"][0], 0.5, delta=0.05)
        self.assertIn("1-4", t["global"]["contra"])
        self.assertIn("1-2", t["global"]["com"])
        json.dumps(d)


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
        self.assertEqual(r["serie"], {"v": 1, "d": 1})
        eu = [p for p in r["nossos"] if p["eu"]]
        self.assertEqual(len(eu), 1)
        txt = " ".join(x["texto"] for x in r["frases"])
        self.assertIn("7 eliminações", txt)
        self.assertIn("abaixo do normal", txt)
        self.assertIn("Morreste 6 vezes", txt)
        self.assertFalse(resumo.resumir({"items": [c]}, "#P", agora - 200)["pronto"])   # ainda não saiu
        # o jogo anterior da série (antes do fim do draft) nunca aparece como o jogo novo
        self.assertFalse(resumo.resumir({"items": [b, c]}, "#P", agora - 200)["pronto"])
        self.assertFalse(resumo.resumir({"items": [a, b]}, "#P", agora - 200, eu=99)["pronto"])   # outro brawler
        self.assertTrue(resumo.resumir({"items": [a, b]}, "#P", agora - 200, eu=1)["pronto"])
        self.assertFalse(resumo.resumir({"items": []}, "#P")["pronto"])
        json.dumps(r)

    def test_desempenho(self):
        tmp = tempfile.mkdtemp()
        db = base.abrir(os.path.join(tmp, "d.db"))
        agora = time.time()
        for i in range(6):
            eq = [[[1, 15, None, 3, 2, 40.5], [2, 15, None, 0, 0, 0], [3, 15, None, 0, 0, 0]],
                  [[4, 15, None, 0, 0, 0], [5, 15, None, 0, 0, 0], [6, 15, None, 0, 0, 0]]]
            base.guardar(db, {"id": str(i), "tempo": "", "ts": agora - 100 * i, "ranked": 1, "tipo": "soloRanked",
                              "modo": "gemGrab", "mapa": "M", "mapa_id": 1, "vencedor": 0, "duracao": 100,
                              "nivel": 15, "equipas": eq})
        d = estatisticas.calcular(db, agora)["faixas"]["todos"]["desempenho"]["gemGrab"]["1"]
        self.assertEqual(round(d[1]), 3)
        self.assertEqual(round(d[2]), 2)
        self.assertAlmostEqual(d[3], 40.5, delta=0.5)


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
            eq = [[[x, 15, None, 0, 0, 0] for x in a], [[x, 15, None, 0, 0, 0] for x in b]]
            base.guardar(db, {"id": str(i), "tempo": "", "ts": agora - rnd.random() * 86400 * 3, "ranked": 1,
                              "tipo": "soloRanked", "modo": "gemGrab", "mapa": "M", "mapa_id": 1,
                              "vencedor": venc, "duracao": 100, "nivel": 15, "equipas": eq})
        self.dados = estatisticas.calcular(db, agora)
        self.m = motor.Motor(self.dados["faixas"]["todos"])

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

    def test_dados_de_fora(self):
        # o SeeMeta conhece o 21 (muito forte neste mapa), que ainda não apareceu nos nossos jogos
        ext = {"mapas": {"1": {"brawlers": {"21": [4000.0, 2800.0], "22": [10.0, 5.0]}}},
               "contra": {"22-9": [300, 240.0]}, "com": {}}
        m = self.motor.Motor(self.dados["faixas"]["todos"], ext)
        r = m.recomendar({"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "somos_primeiros": True})
        self.assertEqual(r[0]["brawler"], 21, r[:3])
        # confronto que só os de fora conhecem também conta
        r2 = m.recomendar({"mapa_id": 1, "nossos": [], "deles": [9], "bans": [1, 5, 21], "somos_primeiros": True})
        self.assertEqual(r2[0]["brawler"], 22, r2[:3])
        # com muitos jogos nossos, os nossos mandam: o 15 (neutro nos nossos dados) não sobe por causa do SeeMeta
        m2 = self.motor.Motor(self.dados["faixas"]["todos"], {"mapas": {"1": {"brawlers": {"15": [4000.0, 2800.0]}}}})
        r3 = m2.recomendar({"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "somos_primeiros": True})
        self.assertNotEqual(r3[0]["brawler"], 15)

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

    def test_equipa(self):
        import equipa
        nomes = ["maiorpaidomundo", "slyr", "KHD"]
        m1, l1 = equipa.ligar("a", "Mapa X", nomes, "slyr", [7, 8, 20])
        m2, l2 = equipa.ligar("b", "Mapa X", ["maiorpaidomundo |", "slyr", "KHD"], "maiorpaidomundo", [7, 12, 13])
        self.assertEqual((l1, l2), (1, 0))
        self.assertEqual(len(m2), 2)
        base = {"mapa_id": 1, "nossos": [], "deles": [], "bans": [], "somos_primeiros": False}
        pl = equipa.plano_equipa(self.m, base, m2, [None, None, None], "pick", [])
        picks = {p["linha"]: p["pick"] for p in pl}
        self.assertNotEqual(picks[0], picks[1])                  # nunca o mesmo brawler para os dois
        self.assertIn(picks[1], [7, 8, 20])
        bans = equipa.plano_equipa(self.m, base, m2, [None] * 3, "ban", [{"brawler": 1}, {"brawler": 2}])
        self.assertEqual([b["ban"] for b in bans], [1, 2])
        self.assertEqual(len(equipa.ligar("c", "Outro mapa", nomes, "KHD", [1])[0]), 1)   # outro draft: só ele próprio

    def test_bans(self):
        r = self.m.recomendar({"mapa_id": 1, "fase": "ban"})
        self.assertEqual(r[0]["brawler"], 1)
        self.assertNotIn(20, [x["brawler"] for x in r])


if __name__ == "__main__":
    unittest.main()
