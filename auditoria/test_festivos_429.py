#!/usr/bin/env python3
"""O leitor dos avisos festivos volta a pedir a página da UNIR quando o site responde 429 ou 5xx.
Uso: python3 auditoria/test_festivos_429.py   (a partir da raiz do repositório)"""
import os, sys
sys.path.insert(0, os.getcwd())
import festivos_leitor as fl

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond
    print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)

ok("User-Agent parece um browser", "Mozilla/5.0" in fl.UA and "Chrome/" in fl.UA, fl.UA)

pausas = []
respostas = [
    (b"", b"\n429"),
    (b"", b"\n503"),
    (b"<html>ok</html>", b"\n200"),
]
chamadas = {"n": 0}

class R:
    def __init__(self, corpo, estado):
        self.returncode = 0
        self.stdout = corpo + estado
        self.stderr = b""

def correr(cmd, **k):
    chamadas["n"] += 1
    ok("curl leva o User-Agent de browser", "-A" in cmd and fl.UA in cmd, cmd)
    corpo, estado = respostas[min(chamadas["n"] - 1, len(respostas) - 1)]
    return R(corpo, estado)

fl.subprocess.run = correr
fl._ultimo_pedido = 0.0
corpo = fl._pedir("https://www.transportes-online.info/2026/12/", dormir=lambda s: pausas.append(s))
ok("depois de 429 e 503 acaba por ler a página", corpo == b"<html>ok</html>", corpo)
ok("fez três pedidos", chamadas["n"] == 3, chamadas)
ok("esperou entre tentativas (backoff)", any(p >= 1 for p in pausas), pausas)
ok("há pausa de educação entre pedidos", fl.PAUSA_PEDIDOS_S > 0)

# 404 não insiste
chamadas["n"] = 0
def correr404(cmd, **k):
    chamadas["n"] += 1
    return R(b"", b"\n404")
fl.subprocess.run = correr404
try:
    fl._pedir("https://www.transportes-online.info/missing", dormir=lambda s: None)
    erro = ""
except RuntimeError as e:
    erro = str(e)
ok("404 falha já, sem fingir que leu", "404" in erro and chamadas["n"] == 1, (erro, chamadas))

sys.exit(1 if falhas else 0)
