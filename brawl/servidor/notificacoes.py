"""Notificações para cada pessoa (pela tag): dicas sobre o jogo dela e buffs/nerfs que importam.

De onde vem cada uma (e o grau de confiança):
- rank: subida de rank (perfil oficial). Certo.
- balanco: buffs e nerfs das notas de versão oficiais (noticias.py). Primeiro os brawlers que a pessoa joga.
- impacto: o que cada buff/nerf mudou mesmo nas vitórias em Ranked (dias antes vs dias depois, nos nossos
  jogos recolhidos). Grau B: muitos jogos, mas não separa o balanceamento de outras mudanças do meta.
- meta: brawler a subir ou a descer muito sem mudança oficial (últimos 2 dias vs 7 antes, z >= 4). Grau B.
- melhoria: o que subir a seguir na conta dela (melhorias.py): um hypercharge acabado de desbloquear vale a pena ou
  não, um brawler que chegou ao nível 11 (e onde o usar) e, de 6 em 6 dias, o próximo da lista.
- mapa: um mapa que entrou no Ranked, com os melhores dela lá.
- amigo: só quando um amigo sobe (ou muda de liga). As idas e vindas entre I, II e III ficam no cartão do Trunfo.
- dica: sobre a pessoa, pelo histórico de Ranked dela (o seu trunfo, o que deve evitar, o modo onde perde,
  um brawler forte que tem e não joga) e séries de derrotas (pausa: convenção dos jogadores, grau C).

Sem repetir: cada notificação tem uma chave guardada por pessoa; no máximo uma dica por dia, uma de meta a
cada 3 dias. Na primeira vez de cada pessoa não se manda o que já é velho (só o que for novo daí para a frente).
"""
import hashlib
import json
import math
import os
import re
import threading
import time

RANKS = [None] + [f"{n} {r}" for n in ("Bronze", "Prata", "Ouro", "Diamante", "Mítico", "Lendário", "Masters")
                  for r in ("I", "II", "III")] + ["Pro"]
MODOS = {"gemGrab": "Gem Grab", "brawlBall": "Brawl Ball", "heist": "Heist", "bounty": "Bounty",
         "hotZone": "Hot Zone", "knockout": "Knockout", "wipeout": "Wipeout", "brawlHockey": "Brawl Hockey"}
PALAVRAS = [("Main Attack", "Ataque"), ("main attack", "ataque"), ("Health", "Vida"), ("health", "vida"),
            ("Damage", "Dano"), ("damage", "dano"), ("Reload", "Recarga"), ("reload", "recarga"),
            ("Range", "Alcance"), ("range", "alcance"), ("Movement speed", "Velocidade"), ("Speed", "Velocidade"),
            ("speed", "velocidade"), ("Projectile", "Projétil"), ("projectile", "projétil"), ("Duration", "Duração"),
            ("duration", "duração"), ("Cooldown", "Espera"), ("cooldown", "espera"), ("Charge rate", "Carga"),
            ("charge rate", "carga"), ("Shield", "Escudo"), ("shield", "escudo"), ("Star Power", "Star Power"),
            (" increased", " subiu"), (" reduced", " desceu"), (" decreased", " desceu"), (" from ", " de "),
            (" to ", " para "), ("Increased", "Subiu"), ("Reduced", "Desceu"), ("Decreased", "Desceu")]
DIA = 86400


def _pt(linha):
    for a, b in PALAVRAS:
        linha = linha.replace(a, b)
    return linha.strip().rstrip(".")


def _dia(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def _ddmm(ts):
    return time.strftime("%d/%m", time.gmtime(ts))


def _moedas(n):
    return f"{int(n):,}".replace(",", " ")


def _pct(p):
    return f"{round(p * 100)}%"


def _wr(dias, b, d0, d1):
    """Vitórias e jogos de b entre os dias d0 (incl.) e d1 (excl.), em 'YYYY-MM-DD'."""
    n = v = 0.0
    for dia, x in (dias or {}).items():
        if d0 <= dia < d1:
            y = x.get("b", {}).get(str(b))
            if y:
                n += y[0]
                v += y[1]
    return (v / n if n else None), n


def _z(p1, n1, p2, n2):
    p = (p1 * n1 + p2 * n2) / (n1 + n2)
    se = math.sqrt(max(p * (1 - p) * (1 / n1 + 1 / n2), 1e-12))
    return (p2 - p1) / se


class Notificacoes:
    def __init__(self, pasta):
        self.pasta = os.path.join(pasta, "notif")
        os.makedirs(self.pasta, exist_ok=True)
        self.lock = threading.Lock()

    def _f(self, tag, disp=None):
        # por aparelho (o tablet e o telemóvel recebem cada um as suas; ninguém "gasta" as notificações de outro
        # só por pedir com a tag dele)
        sufixo = f"-{disp[:16]}" if disp and re.fullmatch(r"[a-z0-9]{8,40}", disp) else ""
        return os.path.join(self.pasta, tag.lstrip("#").upper() + sufixo + ".json")

    def _estado(self, tag, disp=None):
        try:
            with open(self._f(tag, disp)) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _guardar(self, tag, st, disp=None):
        limite = time.time() - 90 * DIA
        st["enviadas"] = {k: t for k, t in st.get("enviadas", {}).items() if t >= limite}
        f = self._f(tag, disp)
        with open(f + ".novo", "w") as fh:
            json.dump(st, fh, separators=(",", ":"))
        os.replace(f + ".novo", f)

    # ------------------------------------------------------------------------------------------------
    def gerar(self, tag, perfil, hist, battlelog, dados, balanco, nomes, agora=None, maximo=3, disp=None, amigos=None,
              extra=None):
        """Notificações novas para esta pessoa neste aparelho (e marca-as como enviadas).
        amigos: eventos de rank dos amigos com o Trunfo que já jogaram Ranked com ela (pessoal.mudanca_rank).
        extra: {"melhorias": melhorias.aconselhar(...), "mapas": [{id, nome, modo, desde, teus: [ids]}]}."""
        agora = agora or time.time()
        with self.lock:
            st = self._estado(tag, disp)
            primeira = st is None
            st = st or {"enviadas": {}, "ult": {}}
            cand = self._conta(tag, perfil or {}, extra or {}, nomes or {}, st, agora) + \
                self._amigos(amigos or [], st, agora) + \
                self._candidatas(tag, perfil or {}, hist or {}, battlelog or {}, dados or {}, balanco or [],
                                 nomes or {}, st, agora, primeira, (extra or {}).get("melhorias"))
            out = []
            for c in cand:
                if len(out) >= maximo or (primeira and len(out) >= 1):
                    break
                if c["chave"] in st["enviadas"]:
                    continue
                if c["tipo"] == "dica" and c.get("brawler") and any(
                        x["tipo"] == "melhoria" and x.get("brawler") == c["brawler"] for x in out):
                    continue                      # duas notificações seguidas sobre o mesmo brawler
                if primeira and c.get("data") and agora - c["data"] > 2 * DIA:
                    continue                      # na 1.ª vez, nada de notícias com mais de 2 dias
                st["enviadas"][c["chave"]] = int(agora)
                if c.get("chave_base"):
                    st["enviadas"][c["chave_base"]] = int(agora)
                if c.get("grupo"):
                    st.setdefault("ult", {})[c["grupo"]] = int(agora)
                out.append({k: c[k] for k in ("id", "tipo", "titulo", "texto", "brawler", "rank") if k in c} | {"ts": int(agora)})
            # um hypercharge ou um nível 11 que não coube nesta leva fica para a próxima
            for c in cand:
                m = re.fullmatch(r"(hc|p11)-(\d+)", c["chave"])
                if m and c["chave"] not in st["enviadas"] and int(m.group(2)) in st.get(m.group(1), []):
                    st[m.group(1)].remove(int(m.group(2)))
            if primeira:
                # o que já existia antes da 1.ª vez fica como visto (não chega tudo de uma vez)
                for c in cand:
                    if c["tipo"] in ("balanco", "impacto", "meta", "mapa"):
                        st["enviadas"].setdefault(c["chave"], int(agora))
            self._guardar(tag, st, disp)
            return out

    def _amigos(self, eventos, st, agora):
        """Subidas de rank dos amigos, e descidas só quando mudam de liga (Mítico → Diamante). A mais recente de cada um
        (as anteriores ficam como vistas), das últimas 12 h, no máximo uma por amigo a cada 12 h: a 1/1 um amigo à volta
        da fronteira entre Mítico I e II tinha dado 9 avisos numa semana."""
        ult_por = {}
        for e in sorted(eventos, key=lambda e: e.get("ts", 0)):
            if isinstance(e.get("para"), int) and isinstance(e.get("de"), int) and 0 < e["para"] < len(RANKS):
                ant = ult_por.get(e["tag"])
                if ant:
                    st["enviadas"].setdefault(f"amigo-{ant['id']}", int(agora))
                ult_por[e["tag"]] = e
        cand = []
        for t, e in ult_por.items():
            grupo = f"amigo{t}"
            if agora - e["ts"] > 12 * 3600 or agora - st.get("ult", {}).get(grupo, 0) < 12 * 3600:
                continue
            subiu = e["para"] > e["de"]
            if not subiu and (e["para"] - 1) // 3 == (e["de"] - 1) // 3:
                st["enviadas"].setdefault(f"amigo-{e['id']}", int(agora))
                continue
            de = RANKS[e["de"]] if 0 < e["de"] < len(RANKS) else "?"
            cand.append({"chave": f"amigo-{e['id']}", "id": hashlib.sha1(f"amigo-{e['id']}".encode()).hexdigest()[:12],
                         "tipo": "amigo", "grupo": grupo, "data": e["ts"], "rank": e["para"],
                         "titulo": f"{e.get('nome') or t} {'subiu' if subiu else 'desceu'} para {RANKS[e['para']]}",
                         "texto": f"Estava em {de}. Já jogaram Ranked juntos e também usa o Trunfo."})
        return cand

    def _conta(self, tag, perfil, extra, nomes, st, agora):
        """O que fazer à conta: hypercharges acabados de desbloquear, brawlers que chegaram ao 11, o próximo a subir, e os
        mapas que entraram no Ranked."""
        nome = lambda b: nomes.get(int(b)) or nomes.get(str(b)) or "?"
        mel = extra.get("melhorias") or {}
        bs = {int(b["id"]): b for b in perfil.get("brawlers", []) if b.get("id")}
        cand = []
        if bs and mel.get("em100") is not None:
            hc = sorted(i for i, b in bs.items() if b.get("hyperCharges"))
            p11 = sorted(i for i, b in bs.items() if b.get("power", 0) >= 11)
            antes_hc, antes_11 = st.get("hc"), st.get("p11")
            st["hc"], st["p11"] = hc, p11
            por_id = {x["brawler"]: x for x in mel.get("subir") or []}
            f100 = lambda i: mel["em100"].get(str(i), 0)
            for i in (set(hc) - set(antes_hc) if antes_hc is not None else ()):
                if i in p11:
                    txt = f"Está no nível 11 e é das tuas 3 sugestões em {f100(i)} de cada 100 drafts. Já o podes usar completo."
                elif i in por_id:
                    txt = f"Vale a pena subi-lo já. {por_id[i]['porque']} Faltam {_moedas(por_id[i]['moedas'])} moedas."
                else:
                    txt = (f"Ainda não é prioridade: no nível 11 entrava nas tuas 3 sugestões em {f100(i)} de cada 100 drafts. "
                           + (f"Primeiro o {mel['subir'][0]['nome']}." if mel.get("subir") else ""))
                cand.append({"chave": f"hc-{i}", "tipo": "melhoria", "titulo": f"Tens o hypercharge do {nome(i)}",
                             "texto": txt.strip(), "brawler": i})
            for i in (set(p11) - set(antes_11) if antes_11 is not None else ()):
                cand.append({"chave": f"p11-{i}", "tipo": "melhoria", "titulo": f"O {nome(i)} já conta para o Ranked",
                             "texto": f"Chegou ao nível 11. Fica nas tuas 3 sugestões em {f100(i)} de cada 100 drafts."
                                      + ("" if bs[i].get("hyperCharges") else " Falta-lhe o hypercharge."), "brawler": i})
            if agora - st.get("ult", {}).get("melhoria", 0) > 6 * DIA:
                for x in mel.get("subir") or []:
                    base = f"subir-{x['brawler']}"
                    if agora - st.get("enviadas", {}).get(base, 0) < 25 * DIA:
                        continue
                    cand.append({"chave": f"{base}-{_dia(agora)}", "chave_base": base, "grupo": "melhoria", "tipo": "melhoria",
                                 "titulo": f"Sobe o {x['nome']} a seguir",
                                 "texto": ("Já tens o hypercharge dele. " if x.get("hyper") else "")
                                          + f"{x['porque']} Faltam {_moedas(x['moedas'])} moedas.", "brawler": x["brawler"]})
                    break
        for m in extra.get("mapas") or []:
            teus = [nome(b) for b in m.get("teus") or []]
            cand.append({"chave": f"mapa-{m['id']}-{_dia(m['desde'])}", "tipo": "mapa", "data": m["desde"],
                         "titulo": f"Mapa novo no Ranked: {m['nome']}",
                         "texto": f"É de {MODOS.get(m.get('modo'), 'Ranked')}." + (
                             f" Os teus melhores lá: {', '.join(teus[:-1]) + ' e ' + teus[-1] if len(teus) > 1 else teus[0]}."
                             if teus else ""), "brawler": (m.get("teus") or [None])[0]})
        for c in cand:
            c["id"] = hashlib.sha1((tag + c["chave"]).encode()).hexdigest()[:12]
        return cand

    def _candidatas(self, tag, perfil, hist, battlelog, dados, balanco, nomes, st, agora, primeira, mel=None):
        nome = lambda b: nomes.get(int(b)) or nomes.get(str(b)) or "?"
        tem = {int(b["id"]): b.get("power", 0) for b in perfil.get("brawlers", []) if b.get("id")}
        limite60 = agora - 60 * DIA
        jogos = [j for j in hist.values() if j and j[0] >= limite60 and j[1]]
        jogados = {}
        for j in jogos:
            v, n = jogados.get(j[1], (0, 0))
            jogados[j[1]] = (v + j[2], n + 1)
        meus = sorted(jogados, key=lambda b: -jogados[b][1])
        glob = (dados.get("global") or {}).get("brawlers", {})
        dias = dados.get("dias") or {}
        meta_wr = lambda b: (lambda x: (x[1] / x[0], x[0]) if x and x[0] else (None, 0))(glob.get(str(b)))
        cand = []

        # 1) subida de rank -------------------------------------------------------------------------
        r = perfil.get("rankedRank") or 0
        antes = st.get("rank")
        if r and 0 < r < len(RANKS):
            if antes and r > antes:
                extra = ""
                if antes < 13 <= r:
                    extra = " A partir de agora as sugestões usam os jogos de quem está no Mítico ou acima."
                elif antes < 16 <= r:
                    extra = " As sugestões passam a usar os jogos do Lendário para cima."
                cand.append({"chave": f"rank-{r}-{_dia(agora)}", "tipo": "rank", "titulo": f"Subiste para {RANKS[r]}!",
                             "texto": f"Boa! Estás em {RANKS[r]} no Ranked.{extra}"})
            st["rank"] = r

        # 2) série de derrotas (agora mesmo) ---------------------------------------------------------
        itens = [it for it in battlelog.get("items", []) if isinstance(it, dict)
                 and (it.get("battle") or {}).get("type") in ("soloRanked", "teamRanked")]
        seguidas = 0
        for it in itens:
            if (it.get("battle") or {}).get("result") == "defeat":
                seguidas += 1
            else:
                break
        if itens and seguidas >= 4:
            t0 = _ts(itens[0].get("battleTime"))
            if agora - t0 < 3 * 3600:
                cand.append({"chave": f"serie-{_dia(agora)}", "tipo": "dica", "titulo": f"{seguidas} jogos perdidos seguidos",
                             "texto": "Faz uma pausa de 15 minutos antes do próximo Ranked. A seguir a várias derrotas é "
                                      "fácil jogar com pressa e perder mais (dica de jogadores, não é medida nossa)."})

        # 3) buffs e nerfs oficiais --------------------------------------------------------------------
        grupos = {}
        for x in balanco:
            if agora - x.get("data", 0) > 10 * DIA or x.get("data", 0) > agora + DIA:
                continue
            grupos.setdefault((x.get("fonte", ""), _dia(x["data"])), []).append(x)
        ordem = {b: i for i, b in enumerate(meus)}
        for k, xs in list(grupos.items()):
            # o mesmo brawler em duas secções da mesma nota (ex.: hipercarga e depois balanço): um só
            um = {}
            for x in xs:
                y = um.get(x["brawler"])
                if y is None:
                    um[x["brawler"]] = dict(x, linhas=list(x.get("linhas") or []))
                else:
                    y["linhas"] += x.get("linhas") or []
                    y["id"] = min(y["id"], x["id"]) + "+" + max(y["id"], x["id"])
                    if y["tipo"] != x["tipo"]:
                        y["tipo"] = "mudanca"
            grupos[k] = list(um.values())
        for (fonte, dia), xs in sorted(grupos.items(), key=lambda g: g[0][1], reverse=True):
            xs.sort(key=lambda x: (ordem.get(x["brawler"], 999), 0 if tem.get(x["brawler"], 0) >= 9 else 1))
            chave = "bal-" + hashlib.sha1("|".join(sorted(x["id"] for x in xs)).encode()).hexdigest()[:10]
            teus = [x for x in xs if x["brawler"] in jogados or tem.get(x["brawler"], 0) >= 9]
            outros = [x for x in xs if x not in teus]
            pal = {"buff": "buff", "nerf": "nerf", "mudanca": "mudou"}
            partes = []
            for x in teus[:3]:
                det = _pt(x["linhas"][0]) if x.get("linhas") else ""
                partes.append(f"{nome(x['brawler'])} {pal[x['tipo']]}" + (f" ({det})" if det else ""))
            if outros or len(teus) > 3:
                resto = teus[3:] + outros
                partes.append("Também: " + ", ".join(f"{nome(x['brawler'])} {pal[x['tipo']]}" for x in resto[:6])
                              + (f" e mais {len(resto) - 6}" if len(resto) > 6 else ""))
            principal = (teus or xs)[0]
            titulo = f"Buffs e nerfs de {_ddmm(principal['data'])}"
            if teus and teus[0]["brawler"] == (meus[0] if meus else None):
                titulo = f"O teu {nome(teus[0]['brawler'])} levou {pal[teus[0]['tipo']]}"
            cand.append({"chave": chave, "tipo": "balanco", "titulo": titulo, "texto": ". ".join(partes) + ".",
                         "brawler": principal["brawler"], "data": principal["data"]})

            # 4) o que mudou mesmo (2 a 12 dias depois) ------------------------------------------------
            d0 = principal["data"]
            if 2 * DIA <= agora - d0 <= 12 * DIA and dias:
                med = []
                for x in xs:
                    if x["tipo"] not in ("buff", "nerf"):
                        continue
                    p1, n1 = _wr(dias, x["brawler"], _dia(d0 - 8 * DIA), _dia(d0))
                    p2, n2 = _wr(dias, x["brawler"], _dia(d0 + DIA), _dia(agora))
                    if p1 is None or p2 is None or n1 < 1500 or n2 < 1500 or abs(p2 - p1) < 0.015:
                        continue
                    med.append((0 if x in teus else 1, -abs(p2 - p1), x, p1, p2, n2))
                med.sort(key=lambda m: m[:2])
                if med:
                    frases = [f"{nome(x['brawler'])} {_pct(p1)} → {_pct(p2)}" for _, _, x, p1, p2, _ in med[:3]]
                    _, _, x0, p1, p2, _ = med[0]
                    cand.append({"chave": "imp-" + chave, "tipo": "impacto",
                                 "titulo": f"O {pal[x0['tipo']]} ao {nome(x0['brawler'])} {'resultou' if (p2 > p1) == (x0['tipo'] == 'buff') else 'quase não se nota'}",
                                 "texto": "Vitórias em Ranked antes e depois de " + _ddmm(d0) + ": " + ", ".join(frases)
                                          + ". (jogos recolhidos pelo Trunfo)", "brawler": x0["brawler"], "data": d0})

        # 5) meta a mexer sem mudança oficial ---------------------------------------------------------
        if dias and agora - st.get("ult", {}).get("meta", 0) > 3 * DIA:
            com_patch = {x["brawler"] for x in balanco if agora - x.get("data", 0) < 10 * DIA}
            hoje = _dia(agora)
            mexe = []
            for b in glob:
                bi = int(b)
                if bi in com_patch:
                    continue
                p1, n1 = _wr(dias, b, _dia(agora - 9 * DIA), _dia(agora - 2 * DIA))
                p2, n2 = _wr(dias, b, _dia(agora - 2 * DIA), _dia(agora + DIA))
                if p1 is None or p2 is None or n1 < 3000 or n2 < 1500:
                    continue
                z = _z(p1, n1, p2, n2)
                if abs(p2 - p1) >= 0.03 and abs(z) >= 4:
                    mexe.append((0 if (bi in jogados or tem.get(bi, 0) >= 11) else 1, -abs(p2 - p1), bi, p1, p2))
            mexe.sort()
            if mexe and (mexe[0][0] == 0 or -mexe[0][1] >= 0.04):
                _, _, b, p1, p2 = mexe[0]
                sobe = p2 > p1
                cand.append({"chave": f"meta-{b}-{hoje}", "grupo": "meta", "tipo": "meta", "brawler": b,
                             "titulo": f"{nome(b)} está a {'subir' if sobe else 'descer'} no Ranked",
                             "texto": f"{_pct(p1)} → {_pct(p2)} de vitórias nos últimos 2 dias, sem mudanças oficiais: "
                                      f"{'os jogadores descobriram como o usar' if sobe else 'o meta virou-se contra ele'}."
                                      + (" Tens-o pronto." if sobe and tem.get(b, 0) >= 11 else "")})

        # 6) resumo da semana (domingo à noite ou segunda, com 5 jogos ou mais) --------------------------
        wd = time.gmtime(agora).tm_wday              # 0 = segunda
        sem = time.strftime("%G-%V", time.gmtime(agora - (DIA if wd == 0 else 0)))   # a semana que acabou no domingo
        if wd in (6, 0) and f"semana-{sem}" not in st.get("enviadas", {}):
            da_semana = [j for j in jogos if j[0] >= agora - 7 * DIA]
            if len(da_semana) >= 5:
                v = sum(j[2] for j in da_semana)
                por_b = {}
                for j in da_semana:
                    a, n = por_b.get(j[1], (0, 0))
                    por_b[j[1]] = (a + j[2], n + 1)
                bom = max(por_b.items(), key=lambda x: (x[1][0] / x[1][1] if x[1][1] >= 3 else -1, x[1][1]))
                extra = (f" O teu melhor: {nome(bom[0])} ({bom[1][0]} de {bom[1][1]})." if bom[1][1] >= 3 else "")
                cand.append({"chave": f"semana-{sem}", "tipo": "resumo", "titulo": "A tua semana no Ranked",
                             "texto": f"{len(da_semana)} jogos, {_pct(v / len(da_semana))} de vitórias.{extra}",
                             "brawler": bom[0] if bom[1][1] >= 3 else None})

        # 7) dicas sobre a pessoa (no máximo uma por dia) ---------------------------------------------
        if agora - st.get("ult", {}).get("dica", 0) > 20 * 3600:
            dicas = []
            for b, (v, n) in sorted(jogados.items(), key=lambda x: -x[1][1]):
                p = v / n
                pm, nm = meta_wr(b)
                if n >= 8 and p >= 0.6 and (pm is None or pm >= 0.49):
                    dicas.append((1, f"melhor-{b}", f"O {nome(b)} é o teu trunfo",
                                  f"Ganhas {_pct(p)} com ele no Ranked ({n} jogos)"
                                  + (f", acima dos {_pct(pm)} normais dele" if pm else "")
                                  + ". Quando estiver livre no draft, escolhe-o.", b))
                elif n >= 8 and p <= 0.40 and pm and p < pm - 0.08:
                    dicas.append((4, f"evitar-{b}", f"O {nome(b)} não está a resultar",
                                  f"Ganhas {_pct(p)} com ele no Ranked ({n} jogos), abaixo dos {_pct(pm)} normais dele. "
                                  "Treina-o fora do Ranked ou escolhe outro.", b))
            por_modo = {}
            for j in jogos:
                if j[3]:
                    v, n = por_modo.get(j[3], (0, 0))
                    por_modo[j[3]] = (v + j[2], n + 1)
            for modo, (v, n) in por_modo.items():
                if n >= 10 and v / n <= 0.40:
                    mb = ((dados.get("modos") or {}).get(modo) or {}).get("brawlers", {})
                    bons = sorted((x[1] / x[0], int(b)) for b, x in mb.items() if x[0] >= 300 and tem.get(int(b), 0) >= 11)
                    bons = [b for _, b in bons[::-1][:2]]
                    dicas.append((3, f"modo-{modo}", f"No {MODOS.get(modo, modo)} ganhas {_pct(v / n)}",
                                  f"Em {n} jogos de {MODOS.get(modo, modo)} no Ranked ganhaste {v}."
                                  + (f" Os que mais ganham lá e tu tens: {', '.join(nome(b) for b in bons)}." if bons else ""),
                                  bons[0] if bons else None))
            fortes = sorted(((x[1] / x[0], int(b)) for b, x in glob.items() if x[0] >= 1500), reverse=True)[:8]
            n_exp = 0
            if mel and mel.get("em100"):
                # os que o Trunfo lhe ia sugerir mais vezes e ela quase não joga: pela conta dela, não pela % geral
                fortes = []
                for b, f in sorted(((int(i), f) for i, f in mel["em100"].items()), key=lambda x: -x[1])[:8]:
                    if f >= 15 and tem.get(b, 0) >= 11 and jogados.get(b, (0, 0))[1] < 3 and n_exp < 3:
                        n_exp += 1
                        dicas.append((2, f"experimenta-{b}", f"Tens o {nome(b)} e quase não o jogas",
                                      f"É das tuas 3 melhores opções em {f} de cada 100 drafts do teu rank. Treina-o em "
                                      "amigáveis e usa-o quando o Trunfo o sugerir.", b))
            for p, b in fortes:
                if p >= 0.52 and tem.get(b, 0) >= 11 and jogados.get(b, (0, 0))[1] < 3 and n_exp < 3:
                    n_exp += 1
                    dicas.append((2, f"experimenta-{b}", f"Tens o {nome(b)} e quase não o jogas",
                                  f"Está entre os que mais ganham no Ranked agora ({_pct(p)}) e tens-o no nível {tem[b]}. "
                                  "Experimenta-o nos mapas onde ele aparece nas sugestões.", b))
            for modo, (v, n) in por_modo.items():
                if n >= 6 and v / n >= 0.6:
                    dicas.append((2, f"modoforte-{modo}", f"És forte no {MODOS.get(modo, modo)}",
                                  f"Ganhas {_pct(v / n)} no {MODOS.get(modo, modo)} no Ranked ({n} jogos). "
                                  "Quando a rotação o trouxer, é a altura de jogar mais.", None))
            dicas.sort(key=lambda d: d[0])
            for _, chave, titulo, texto, b in dicas:
                if agora - st.get("enviadas", {}).get(chave, 0) < 14 * DIA:
                    continue
                if chave.startswith("experimenta") and agora - st.get("enviadas", {}).get(f"p11-{b}", 0) < 7 * DIA:
                    continue                      # chegou ao 11 há dias: ainda nem teve tempo de o jogar
                cand.append({"chave": chave + "-" + _dia(agora), "chave_base": chave, "grupo": "dica", "tipo": "dica",
                             "titulo": titulo, "texto": texto, "brawler": b})
                break

        prio = {"rank": 0, "dica": 3, "balanco": 1, "impacto": 2, "resumo": 3, "meta": 4}
        cand.sort(key=lambda c: (prio.get(c["tipo"], 9) if not c["chave"].startswith("serie") else -1))
        for c in cand:
            c["id"] = hashlib.sha1((tag + c["chave"]).encode()).hexdigest()[:12]
            if c.get("brawler") is not None:
                c["brawler"] = int(c["brawler"])
        return cand


def _ts(t):
    import calendar
    try:
        return float(calendar.timegm(time.strptime((t or "")[:15], "%Y%m%dT%H%M%S")))
    except (ValueError, TypeError):
        return 0.0
