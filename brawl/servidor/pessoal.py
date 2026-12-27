"""O que o Trunfo guarda de cada pessoa que usa a app (pela tag): cópia da conta e histórico de Ranked.

- Conta (brawlers, níveis, gadgets, rank): pedida à API oficial no máximo de 10 em 10 min e guardada em disco.
  Se a API falhar, usa-se a última cópia: os brawlers de cada um nunca se perdem (nem a app reinstalada).
- Histórico: os jogos de Ranked de cada pessoa, juntados de cada vez que o servidor vê o battlelog dela
  (o battlelog só mostra os últimos 25 jogos; o histórico cresce enquanto a pessoa usa a app). Até 400 jogos.
- Mestria: quanto a pessoa ganha com cada brawler acima ou abaixo do que o brawler costuma ganhar. Encolhida
  para zero com poucos jogos (12 jogos de prior), com metade do peso e limitada a ±0,3 em log-odds (~±7 %):
  um coach dá prioridade ao que o jogador domina, mas sem deixar o conforto apagar o mapa e os counters.
"""
import hashlib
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


def inicio_temporada(agora=None):
    """As temporadas do Ranked começam na 3.ª quinta-feira de cada mês, às 08:00 UTC (regra da Supercell desde
    fevereiro de 2025; a do Brawl Pass é que é na 1.ª). Com a 1.ª, a 23/12 os grátis da temporada anterior ainda
    contavam, e o Trunfo sugeriu o Mico a quem o tem no nível 1."""
    agora = agora or time.time()
    g = time.gmtime(agora)
    for ano, mes in ((g.tm_year, g.tm_mon), (g.tm_year - (g.tm_mon == 1), 12 if g.tm_mon == 1 else g.tm_mon - 1)):
        dia1 = calendar.timegm((ano, mes, 1, 8, 0, 0))
        quinta = dia1 + ((3 - time.gmtime(dia1).tm_wday) % 7 + 14) * 86400
        if quinta <= agora:
            return quinta
    return agora - 30 * 86400


# Os 6 grátis de cada temporada, anunciados pela Supercell (a API não os diz). Os que se veem nos jogos de quem usa o Trunfo
# juntam-se a estes (gratis_ver), para a temporada em que a lista ainda não esteja aqui. A 25/12 só se conheciam 3 dos 6
GRATIS = {"2026-12": (16000043, 16000016, 16000057, 16000083, 16000028, 16000080)}   # Edgar, Pam, Janet, Clancy, Sandy, Draco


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
        """Junta os jogos de Ranked do battlelog ao histórico da pessoa. Devolve quantos eram novos.
        Guarda também os colegas de equipa desses jogos (para as notificações de rank dos amigos)."""
        if not battlelog:
            return 0
        tag = "#" + tag.lstrip("#").upper()
        with self.lock:
            c = self._caminho("historico", tag)
            h = self._ler(c) or {"jogos": {}}
            colegas = h.setdefault("colegas", {})
            novos = colegas_novos = 0
            for it in battlelog.get("items", []):
                bt = it.get("battle") or {}
                if bt.get("type") not in ("soloRanked", "teamRanked"):
                    continue
                eq_eu = next((eq for eq in bt.get("teams") or [] if any(p.get("tag") == tag for p in eq)), None)
                eu = next((p for p in eq_eu or [] if p.get("tag") == tag), None)
                if not eu:
                    continue
                ts_jogo = int(_ts(it.get("battleTime", "")))
                for p in eq_eu:
                    ct = str(p.get("tag") or "").upper()
                    if ct and ct != tag and colegas.get(ct, 0) < ts_jogo:
                        colegas[ct] = ts_jogo
                        colegas_novos += 1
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
            if novos or colegas_novos:
                if len(h["jogos"]) > MAX_JOGOS:
                    for k in sorted(h["jogos"])[:len(h["jogos"]) - MAX_JOGOS]:
                        h["jogos"].pop(k)
                if len(colegas) > 2000:                  # os mais antigos saem
                    for k in sorted(colegas, key=colegas.get)[:len(colegas) - 2000]:
                        colegas.pop(k)
                self._escrever(c, h)
            return novos

    # --- brawlers grátis do Ranked desta temporada ------------------------------------------------------
    def gratis_ver(self, tag, perfil, battlelog, agora=None):
        """Um só perfil desatualizado não deve alterar a rotação de todos."""
        if not perfil or not battlelog or not perfil.get("brawlers"):
            return []
        tag = "#" + tag.lstrip("#").upper()
        poder = {b.get("id"): b.get("power", 0) for b in perfil["brawlers"]}
        t0 = inicio_temporada(agora)
        achados = set()
        for it in battlelog.get("items", []):
            bt = it.get("battle") or {}
            if bt.get("type") not in ("soloRanked", "teamRanked") or _ts(it.get("battleTime")) < t0:
                continue
            eu = next((p for eq in bt.get("teams") or [] for p in eq if p.get("tag") == tag), None)
            b = ((eu or {}).get("brawler") or {}).get("id")
            if b and poder.get(b, 0) < 11:
                achados.add(int(b))
        if not achados:
            return []
        chave = str(int(t0))
        conta = hashlib.sha256((chave + tag).encode()).hexdigest()
        with self.lock:
            f = os.path.join(self.pasta, "gratis-confirmados.json")
            atual = (self._ler(f) or {}).get(chave, {})
            novos = []
            mudou = False
            for b in sorted(achados):
                fontes = atual.setdefault(str(b), [])
                if conta not in fontes and len(fontes) < 2:
                    fontes.append(conta)
                    mudou = True
                    if len(fontes) == 2:
                        novos.append(b)
            if mudou:
                self._escrever(f, {chave: atual})
        return novos

    def gratis(self, agora=None):
        """A lista fechada de seis prevalece. Noutras épocas exigimos duas contas distintas."""
        t0 = inicio_temporada(agora)
        fixos = set(GRATIS.get(time.strftime("%Y-%m", time.gmtime(t0)), ()))
        if len(fixos) == 6:
            return sorted(fixos)
        g = self._ler(os.path.join(self.pasta, "gratis-confirmados.json")) or {}
        vistos = {int(b) for b, fontes in g.get(str(int(t0)), {}).items() if len(set(fontes)) >= 2}
        return sorted(fixos | vistos) if len(fixos | vistos) <= 6 else sorted(fixos)


    def colegas(self, tag):
        """Tags de quem já jogou Ranked na mesma equipa que esta pessoa (visto nos battlelogs dela)."""
        return set((self._ler(self._caminho("historico", tag)) or {}).get("colegas", {}))

    # --- quem usa o Trunfo e as mudanças de rank ------------------------------------------------------
    def registar(self, tag):
        """Esta tag usa o Trunfo (leitura do draft, notificações ou pós-jogo). Grava no máximo a cada 10 min."""
        tag = "#" + tag.lstrip("#").upper()
        agora = time.time()
        with self.lock:
            f = os.path.join(self.pasta, "utilizadores.json")
            u = self._ler(f) or {}
            if agora - u.get(tag, 0) < 600:
                return
            u[tag] = int(agora)
            self._escrever(f, u)

    def utilizadores(self, dias=14):
        u = self._ler(os.path.join(self.pasta, "utilizadores.json")) or {}
        limite = time.time() - dias * 86400
        return {t for t, v in u.items() if v >= limite}

    def amigos(self, tag):
        """Amigos com o Trunfo: usam a app e já jogaram Ranked na mesma equipa (visto do lado de um ou do outro)."""
        tag = "#" + tag.lstrip("#").upper()
        us = self.utilizadores() - {tag}
        meus = self.colegas(tag)
        return {f for f in us if f in meus or tag in self.colegas(f)}

    def mudanca_rank(self, tag, perfil, battlelog=None, agora=None):
        """Compara o rank do perfil acabado de pedir com o último visto e, se mudou, regista o evento (para as
        notificações dos amigos). Devolve o evento ou None.
        - Subida: conta logo (o fim da temporada nunca sobe ninguém).
        - Descida entre duas vezes vistas com o início de uma temporada pelo meio: é o reset (desde novembro de 2026
          desce 2 ranks, antes 6): não conta. Descida de 3 ou mais de uma vez também não (reset antigo).
        - Descida de 1 ou 2: só com uma derrota de Ranked no battlelog desde a última vez. O battlelog mostra o
          jogo até ~2 min depois do fim e o rank muda logo: sem a derrota ainda, fica pendente e confirma-se na
          volta seguinte; ao fim de 30 min sem derrota (reset de quem está abaixo do Diamante) passa sem aviso."""
        novo = (perfil or {}).get("rankedRank")
        if not isinstance(novo, int) or novo <= 0:
            return None
        agora = agora or time.time()
        tag = "#" + tag.lstrip("#").upper()
        ev = None
        with self.lock:
            f = os.path.join(self.pasta, "ranks_vistos.json")
            vistos = self._ler(f) or {}
            ant = vistos.get(tag)
            if not ant or not isinstance(ant.get("rank"), int):
                vistos[tag] = {"rank": novo, "t": int(agora)}
                self._escrever(f, vistos)
                return None
            r0, t0 = ant["rank"], ant.get("t", 0)
            if novo == r0:
                if agora - t0 > 300 or ant.get("pendente"):
                    vistos[tag] = {"rank": novo, "t": int(agora)}
                    self._escrever(f, vistos)
                return None
            if novo < r0 and t0 < inicio_temporada(agora) <= agora:
                # começou uma temporada desde a última vez: a descida é o reset de temporada, não um jogo perdido
                vistos[tag] = {"rank": novo, "t": int(agora)}
                self._escrever(f, vistos)
                return None
            if novo < r0 and novo > r0 - 3:
                derrota = False
                for it in (battlelog or {}).get("items", []) if isinstance(battlelog, dict) else []:
                    bt = it.get("battle") or {}
                    if bt.get("type") in ("soloRanked", "teamRanked") and bt.get("result") == "defeat" and \
                            _ts(it.get("battleTime", "")) >= t0 - 900 and \
                            any(p.get("tag") == tag for eq in bt.get("teams") or [] for p in eq):
                        derrota = True
                        break
                if not derrota:
                    pend = ant.get("pendente") or agora
                    if agora - pend < 1800:
                        vistos[tag] = dict(ant, pendente=int(pend))
                        self._escrever(f, vistos)
                        return None
                    novo_sem_aviso = True
                else:
                    novo_sem_aviso = False
            else:
                novo_sem_aviso = novo <= r0 - 3
            vistos[tag] = {"rank": novo, "t": int(agora)}
            self._escrever(f, vistos)
            if novo_sem_aviso:
                return None
            ev = {"id": f"{tag.lstrip('#')}-{int(agora)}", "tag": tag, "nome": (perfil or {}).get("name") or tag,
                  "de": r0, "para": novo, "ts": int(agora)}
            fe = os.path.join(self.pasta, "ranks.json")
            evs = [e for e in (self._ler(fe) or []) if e.get("ts", 0) >= agora - 7 * 86400][-500:]
            evs.append(ev)
            self._escrever(fe, evs)
        return ev

    def eventos_rank(self, desde=0):
        return [e for e in (self._ler(os.path.join(self.pasta, "ranks.json")) or []) if e.get("ts", 0) >= desde]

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

    def por_draft(self, tag, motor, mapa, modo):
        """Uma observação por partida. Mais peso ao mesmo mapa e ao passado recente.
        Mantém V/J reais para o overlay. Não usa partidas sem estatísticas como zeros.
        """
        from impacto import producao
        agora = time.time()
        cont = {}
        for ts, b, res, *resto in self.historico(tag).values():
            idade = (agora-ts)/86400
            if not 0 <= idade <= 90 or b is None or res not in (0, 1):
                continue
            md, mid, k, d, dano = (resto + [None]*5)[:5]
            mesmo = mapa is not None and mid == mapa
            peso = (2 if mesmo else 1 if modo and md == modo else .5) * .5**(idade/45)
            p0 = motor.forca(motor._niveis(mid, md), b)[0]
            tabela = motor.metricas
            ref = (tabela.get("por_mapa", {}).get(str(mid), {}).get(str(b)) or
                   tabela.get("desempenho", {}).get(md, {}).get(str(b)))
            v = cont.setdefault(b, [0, 0, 0., 0., 0., 0., 0])
            v[0] += res
            v[1] += 1
            v[2] += peso
            v[3] += peso*(res-p0)
            v[6] += int(mesmo)
            if ref and ref[0] >= 40 and None not in (k, d, dano):
                v[4] += peso*producao((k, d, dano/1000), ref)
                v[5] += peso
        out = {}
        for b, (v,n,w,s,prod,wp,nm) in cont.items():
            # Limites independentes. Uma vitória isolada não satura o ajuste.
            resultados = max(-.10, min(.10, 1.2*s/(w+24)))
            execucao = prod/(wp+12)
            out[b] = [round(resultados+execucao,4), v, n, nm, round(execucao,4)]
        return out
