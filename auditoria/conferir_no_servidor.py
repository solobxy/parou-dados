"""Parte 2 da conferência das horas (corre no servidor): pede à app as partidas das paragens escolhidas em
esperado.json (auditoria/conferir_horarios.py) e compara com as horas dos ficheiros oficiais.

Para cada paragem: partidas que o ficheiro oficial tem e a app não mostra («faltam») e partidas que a app mostra e o
ficheiro não tem («a mais»), com 1 minuto de folga (arredondamentos dos segundos). Uso: python3 conferir_no_servidor.py esperado.json
"""
import datetime
import json
import re
import sys
import time
import unicodedata
import urllib.request
from zoneinfo import ZoneInfo

BASE = "http://127.0.0.1:3000"
esp = json.load(open(sys.argv[1], encoding="utf-8"))
gerado = datetime.datetime.fromisoformat(esp["gerado"])
ini0 = gerado + datetime.timedelta(minutes=esp["inicio_min"])
fim0 = ini0 + datetime.timedelta(minutes=esp["duracao_min"])


def minutos(hhmm, ref):
    """HH:MM -> datetime no dia certo (perto de ref)."""
    h, m = map(int, hhmm.split(":"))
    d = ref.replace(hour=h, minute=m, second=0, microsecond=0)
    if (d - ref).total_seconds() < -12 * 3600:
        d += datetime.timedelta(days=1)
    elif (d - ref).total_seconds() > 12 * 3600:
        d -= datetime.timedelta(days=1)
    return d


def hora_da_app(d, agora):
    """A app diz também daqui a quantos minutos: sem isso, os autocarros de amanhã às 16:30 contavam como de hoje (25/12/2026)."""
    c = d.get("countdown_minutes")
    if not isinstance(c, (int, float)):
        return minutos(d["scheduled_time"], agora)
    return minutos(d["scheduled_time"], agora + datetime.timedelta(minutes=c))


def pedir(caminho):
    for _ in range(3):
        try:
            with urllib.request.urlopen(BASE + caminho, timeout=30) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(2)
    return None


def simples(x):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", str(x or "")).encode("ascii", "ignore").decode().lower())


def perto(t, lista, folga=1):
    return any(abs((t - x).total_seconds()) <= folga * 60 for x in lista)


resumo = []
total_ok = total_falta = total_mais = 0
for fid, op in sorted(esp["operadoras"].items()):
    if not op.get("paragens"):
        motivo = op.get("erro") or op.get("erro_leitura") or ("sem ficheiro" if op.get("sem_ficheiro") else "sem partidas nas próximas 2 horas")
        resumo.append({"op": fid, "estado": "não conferida", "motivo": motivo, "formato": op.get("formato")})
        continue
    r_ok = r_falta = r_mais = 0
    exemplos = []
    inexistentes = []
    sem_resposta = 0
    em_greve = renumeradas = 0
    for p in op["paragens"]:
        agora = datetime.datetime.now(ZoneInfo("Europe/Lisbon"))
        ini = max(ini0, agora + datetime.timedelta(minutes=3))
        fim = fim0
        j = pedir(f"/api/stops/{urllib.request.quote(p['id'], safe=':')}/departures?n=40")
        time.sleep(0.15)
        if j is None:
            sem_resposta += 1
            exemplos.append(f"{p['id']}: a app não respondeu")
            continue
        deps = j.get("departures") or []
        # uma paragem que a app não conhece responde {"stop_name": "Paragem", "departures": []} (nome genérico)
        if not deps and (j.get("stop_name") or "").strip() in ("", "Paragem"):
            inexistentes.append(p["id"])
            continue
        # Redes lidas de PDF (Portalegre): as paragens são numeradas por ordem e um ficheiro mais curto dá o mesmo número a outra paragem
        if re.search(r"_p\d+$", p["id"]) and simples(j.get("stop_name")) != simples(p.get("nome")):
            renumeradas += 1
            continue
        # Em greve a app mostra só uma partida por linha e destino, marcada «sem serviço» (grevesPartidas.ts): as outras não
        # estão em falta. A 23/12/2026 a greve do Metro Sul do Tejo dava «12 % certas» e mandava um email por dia.
        if any((d.get("greve") or {}).get("estado") in ("sem-servico", "reduzido") for d in deps):
            em_greve += 1
            continue
        app = [hora_da_app(d, agora) for d in deps if d.get("scheduled_time")]
        if len(deps) >= 40 and app:
            fim = min(fim, max(app))
        deve = [t for t in (minutos(h, agora) for h in p["deve"]) if ini <= t <= fim]
        pode = [minutos(h, agora) for h in p["pode"]]
        app_j = [t for t in app if ini <= t <= fim]
        falta = [t for t in deve if not perto(t, app)]
        mais = [t for t in app_j if not perto(t, pode)]
        r_ok += len(deve) - len(falta)
        r_falta += len(falta)
        r_mais += len(mais)
        if falta or mais:
            linhas = p.get("linhas", {})
            f_txt = ", ".join(f"{t:%H:%M}({'/'.join(linhas.get(f'{t:%H:%M}', []))})" for t in falta[:6])
            m_txt = ", ".join(f"{t:%H:%M}" for t in mais[:6])
            exemplos.append(f"{p['id']} «{p['nome']}»: faltam {len(falta)} [{f_txt}] · a mais {len(mais)} [{m_txt}]")
    total_ok += r_ok
    total_falta += r_falta
    total_mais += r_mais
    n = r_ok + r_falta
    resumo.append({"op": fid, "formato": op.get("formato"), "paragens": len(op["paragens"]), "certas": r_ok, "faltam": r_falta,
                   "a_mais": r_mais, "pct": round(100 * r_ok / n, 1) if n else None, "inexistentes": inexistentes,
                   "sem_resposta": sem_resposta, "exemplos": exemplos[:8], "em_greve": em_greve, "renumeradas": renumeradas})

print(f"Conferência das horas · ficheiros lidos às {gerado:%H:%M} · janela {ini0:%H:%M}–{fim0:%H:%M} (hora de Lisboa)")
print(f"TOTAL: {total_ok} partidas certas, {total_falta} em falta, {total_mais} a mais\n")
for r in sorted(resumo, key=lambda x: (x.get("pct") is None, x.get("pct") if x.get("pct") is not None else 0)):
    if r.get("estado") == "não conferida":
        print(f"--  {r['op']:<24} não conferida: {str(r['motivo'])[:160]}")
        continue
    marca = "OK " if not r["faltam"] and not r["a_mais"] and not r["inexistentes"] and not r["sem_resposta"] else "!! "
    print(f"{marca} {r['op']:<24} {r['paragens']:>2} paragens · {r['certas']} certas · {r['faltam']} em falta · {r['a_mais']} a mais"
          + (f" · {r['pct']}%" if r["pct"] is not None else "") + (f" · {len(r['inexistentes'])} paragens não existem na app" if r["inexistentes"] else "")
          + (f" · {r['em_greve']} paragens em greve (não contam)" if r.get("em_greve") else "")
          + (f" · {r['renumeradas']} paragens com outro número na app (não contam)" if r.get("renumeradas") else "")
          + (f" · a app não respondeu em {r['sem_resposta']}" if r["sem_resposta"] else ""))
    for e in r["exemplos"]:
        print("       ", e)
    if r["inexistentes"]:
        print("        não existem na app:", ", ".join(r["inexistentes"][:6]))
json.dump(resumo, open("resumo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
