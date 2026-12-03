"""O que o Trunfo guarda de cada pessoa que usa a app (pela tag): cópia da conta e histórico de Ranked.

- Conta (brawlers, níveis, gadgets, rank): pedida à API oficial no máximo de 10 em 10 min e guardada em disco.
  Se a API falhar, usa-se a última cópia: os brawlers de cada um nunca se perdem (nem a app reinstalada).
- Histórico: os jogos de Ranked de cada pessoa, juntados de cada vez que o servidor vê o battlelog dela
  (o battlelog só mostra os últimos 25 jogos; o histórico cresce enquanto a pessoa usa a app). Até 400 jogos.
- Mestria: quanto a pessoa ganha com cada brawler acima ou abaixo do que o brawler costuma ganhar. Encolhida
  para zero com poucos jogos (12 jogos de prior), com metade do peso e limitada a ±0,3 em log-odds (~±7 %):
  um coach dá prioridade ao que o jogador domina, mas sem deixar o conforto apagar o mapa e os counters.
"""
import calendar
import json
import math
import os
import threading
import time

PRIOR = 12
PESO = 0.5
LIMITE = 0.3
MAX_JOGOS = 400


def _ts(t):
    try:
        return float(calendar.timegm(time.strptime((t or "")[:15], "%Y%m%dT%H%M%S")))
    except ValueError:
        return 0.0


class Pessoal:
    def __init__(self, pasta):
        self.pasta = pasta
        os.makedirs(os.path.join(pasta, "perfis"), exist_ok=True)
        os.makedirs(os.path.join(pasta, "historico"), exist_ok=True)
        self.lock = threading.Lock()

    def _caminho(self, tipo, tag):
        return os.path.join(self.pasta, tipo, tag.lstrip("#").upper() + ".json")

    def _ler(self, caminho):
        try:
            with open(caminho) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _escrever(self, caminho, obj):
        with open(caminho + ".novo", "w") as f:
            json.dump(obj, f, separators=(",", ":"))
        os.replace(caminho + ".novo", caminho)

    # --- conta ------------------------------------------------------------------------------------
    def guardar_perfil(self, tag, perfil):
        if perfil and perfil.get("brawlers"):
            with self.lock:
                self._escrever(self._caminho("perfis", tag), perfil)

    def perfil_guardado(self, tag):
        return self._ler(self._caminho("perfis", tag))

    # --- histórico ----------------------------------------------------------------------------------
    def juntar(self, tag, battlelog):
        """Junta os jogos de Ranked do battlelog ao histórico da pessoa. Devolve quantos eram novos."""
        if not battlelog:
            return 0
        tag = "#" + tag.lstrip("#").upper()
        with self.lock:
            c = self._caminho("historico", tag)
            h = self._ler(c) or {"jogos": {}}
            novos = 0
            for it in battlelog.get("items", []):
                bt = it.get("battle") or {}
                if bt.get("type") not in ("soloRanked", "teamRanked"):
                    continue
                eu = next((p for eq in bt.get("teams") or [] for p in eq if p.get("tag") == tag), None)
                if not eu:
                    continue
                res = {"victory": 1, "defeat": 0}.get(bt.get("result"))
                if res is None:
                    continue
                chave = it.get("battleTime", "")
                if chave in h["jogos"]:
                    continue
                st = eu.get("stats") or {}
                ev = it.get("event") or {}
                h["jogos"][chave] = [int(_ts(chave)), (eu.get("brawler") or {}).get("id"), res, ev.get("mode"),
                                     ev.get("id"), st.get("kills"), st.get("deaths"), st.get("damageDealt")]
                novos += 1
            if novos:
                if len(h["jogos"]) > MAX_JOGOS:
                    for k in sorted(h["jogos"])[:len(h["jogos"]) - MAX_JOGOS]:
                        h["jogos"].pop(k)
                self._escrever(c, h)
            return novos

    def historico(self, tag):
        return (self._ler(self._caminho("historico", tag)) or {}).get("jogos", {})

    def mestria(self, tag, forca_base, dias=90):
        """{brawler: [delta em log-odds, vitórias, jogos]} — forca_base(b) = % de vitórias normal do brawler."""
        limite = time.time() - dias * 86400
        cont = {}
        for ts, b, res, *_ in self.historico(tag).values():
            if ts < limite or b is None:
                continue
            v, n = cont.get(b, (0, 0))
            cont[b] = (v + res, n + 1)
        out = {}
        for b, (v, n) in cont.items():
            p0 = min(0.95, max(0.05, forca_base(b)))
            p = (v + PRIOR * p0) / (n + PRIOR)
            d = (math.log(p / (1 - p)) - math.log(p0 / (1 - p0))) * PESO
            out[b] = [round(max(-LIMITE, min(LIMITE, d)), 3), v, n]
        return out
