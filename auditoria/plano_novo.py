"""Há um plano novo de um operador (UNIR, Carris Metropolitana) na plataforma da TML que os dados publicados ainda não têm?

As viagens em direto trazem o código do plano («[9PBPN][VZAS3]…»): enquanto a base tiver o plano anterior, nenhuma bate certo e a
app fica sem tempo real desse operador até à noite seguinte. A 31/12/2026 acabaram todos os planos da UNIR sem haver os de 2027.
Com plano novo pede-se logo a compilação dos dados (main.yml), no máximo uma vez por plano e de 2 em 2 horas.

Uso: python3 auditoria/plano_novo.py manifest.json [hora da última compilação pedida, ISO]   → escreve «refazer=sim|nao» em $GITHUB_OUTPUT"""
import datetime as dt
import json
import os
import sys
import urllib.request

LISTA = "https://go.tmlmobilidade.pt/hub/api/v1/Y4FLB/plans"
UNIR = {"KJTOU", "1H6XC", "OP1VZ", "VZAS3", "8NDX4", "0AMEO"}
CM = {"LA77N", "BNA17", "YA15B", "A2L1N"}
ADIANTE = 2  # dias: um plano que só começa na semana que vem entra na compilação da noite


def novos(planos, construida, agora, operadores=UNIR | CM):
    """Planos em vigor de hoje a depois de amanhã, criados depois da última base"""
    hoje = int(agora.strftime("%Y%m%d"))
    ate = int((agora + dt.timedelta(days=ADIANTE)).strftime("%Y%m%d"))
    r = []
    for p in planos:
        if p.get("agency_id") not in operadores or int(p["active_from"]) > ate or int(p["active_until"]) < hoje:
            continue
        criado = dt.datetime.fromtimestamp(int(p["created_at"]) / 1000, dt.timezone.utc)
        if criado > construida:
            r.append((p["_id"], p.get("agency_name") or p["agency_id"], int(p["active_from"]), int(p["active_until"])))
    return r


def sem_plano(planos, agora, operadores=UNIR):
    hoje = int(agora.strftime("%Y%m%d"))
    tem = {p["agency_id"] for p in planos if int(p["active_from"]) <= hoje <= int(p["active_until"])}
    return sorted({p.get("agency_name") or p["agency_id"] for p in planos if p.get("agency_id") in operadores} -
                  {p.get("agency_name") or p["agency_id"] for p in planos if p.get("agency_id") in tem})


if __name__ == "__main__":
    agora = dt.datetime.now(dt.timezone.utc)
    construida = dt.datetime.fromisoformat(json.load(open(sys.argv[1], encoding="utf-8"))["built_at"])
    pedida = dt.datetime.fromisoformat(sys.argv[2].replace("Z", "+00:00")) if len(sys.argv) > 2 and sys.argv[2] else None
    with urllib.request.urlopen(urllib.request.Request(LISTA, headers={"User-Agent": "PAROU.PT/conferir (+https://parou.pt)"}), timeout=60) as r:
        corpo = json.load(r)
    planos = corpo.get("data", corpo) if isinstance(corpo, dict) else corpo
    n = novos(planos, construida, agora)
    parado = sem_plano(planos, agora)
    if parado:
        print("Sem plano em vigor na plataforma (sem tempo real na fonte):", ", ".join(parado))
    refazer = bool(n) and not (pedida and agora - pedida < dt.timedelta(hours=2))
    print("Planos novos desde a última base:", n or "nenhum", "→", "refazer os dados" if refazer else "nada a fazer")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"refazer={'sim' if refazer else 'nao'}\n")
