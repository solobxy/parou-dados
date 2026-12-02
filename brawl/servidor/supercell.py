"""Cliente da API oficial do Brawl Stars (api.brawlstars.com).

A chave só funciona a partir do IP do servidor (2.31.13.85), por isso tudo o que fala com a
Supercell corre no servidor. Os pedidos saem sempre por IPv4 (a chave não tem IPv6 autorizado).
Limita o ritmo sozinho: começa devagar, sobe enquanto não houver 429 e desce para metade quando há.
"""
import json
import os
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.brawlstars.com/v1"
_HOST = "api.brawlstars.com"

# Força IPv4 só para a API da Supercell
_getaddrinfo = socket.getaddrinfo


def _so_ipv4(host, *args, **kwargs):
    if host == _HOST:
        args = list(args)
        if len(args) >= 2:
            args[1] = socket.AF_INET
        else:
            kwargs["family"] = socket.AF_INET
    return _getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _so_ipv4


class ErroAPI(Exception):
    def __init__(self, estado, motivo, mensagem=""):
        super().__init__(f"{estado} {motivo} {mensagem}".strip())
        self.estado = estado
        self.motivo = motivo


def tag_limpa(tag):
    """'#2pp' / '2PP' / ' #2pp ' -> '#2PP'. Troca O por 0 (erro comum ao escrever a tag)."""
    t = (tag or "").strip().upper().replace("O", "0").lstrip("#")
    if not t or any(c not in "0289PYLQGRJCUV" for c in t):
        raise ValueError("tag inválida")
    return "#" + t


class Cliente:
    def __init__(self, token=None, ritmo_inicial=4.0, ritmo_max=24.0):
        self.token = token or os.environ.get("BRAWL_TOKEN", "")
        self.ritmo = ritmo_inicial          # pedidos por segundo
        self.ritmo_max = ritmo_max
        self._ultimo = 0.0
        self._lock = threading.Lock()
        self.pedidos = 0
        self.erros = {}
        self.ultimo_erro = ""

    def _esperar_vez(self):
        with self._lock:
            agora = time.monotonic()
            espera = self._ultimo + 1.0 / self.ritmo - agora
            if espera > 0:
                time.sleep(espera)
            self._ultimo = time.monotonic()

    def get(self, caminho, params=None, tentativas=3):
        if not self.token:
            raise ErroAPI(0, "sem-token")
        url = BASE + caminho
        if params:
            url += "?" + urllib.parse.urlencode(params)
        for n in range(tentativas):
            self._esperar_vez()
            req = urllib.request.Request(url, headers={
                "Authorization": "Bearer " + self.token,
                "Accept": "application/json",
                "User-Agent": "dinis-draft/1",
            })
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    self.pedidos += 1
                    dados = json.loads(r.read().decode("utf-8"))
                    if self.ritmo < self.ritmo_max:
                        self.ritmo = min(self.ritmo_max, self.ritmo * 1.01)
                    return dados
            except urllib.error.HTTPError as e:
                corpo = e.read().decode("utf-8", "replace")[:300]
                try:
                    j = json.loads(corpo)
                except ValueError:
                    j = {}
                motivo = j.get("reason", "")
                self.erros[e.code] = self.erros.get(e.code, 0) + 1
                self.ultimo_erro = f"{e.code} {motivo} {j.get('message', '')[:120]}"
                if e.code == 429 or e.code >= 500:
                    if e.code == 429:
                        self.ritmo = max(0.5, self.ritmo / 2)
                    time.sleep(2 * (n + 1))
                    continue
                raise ErroAPI(e.code, motivo, j.get("message", ""))
            except (urllib.error.URLError, TimeoutError, ConnectionError, socket.timeout) as e:
                self.erros["rede"] = self.erros.get("rede", 0) + 1
                self.ultimo_erro = f"rede {e}"[:200]
                time.sleep(2 * (n + 1))
        raise ErroAPI(-1, "falhou-depois-de-tentar", self.ultimo_erro)

    # Atalhos
    def jogador(self, tag):
        return self.get("/players/" + urllib.parse.quote(tag_limpa(tag)))

    def batalhas(self, tag):
        return self.get("/players/" + urllib.parse.quote(tag_limpa(tag)) + "/battlelog")

    def brawlers(self):
        return self.get("/brawlers")

    def rotacao(self):
        return self.get("/events/rotation")

    def ranking_jogadores(self, pais="global", limite=200):
        return self.get(f"/rankings/{pais}/players", {"limit": limite})

    def ranking_brawler(self, brawler_id, pais="global", limite=200):
        return self.get(f"/rankings/{pais}/brawlers/{brawler_id}", {"limit": limite})
