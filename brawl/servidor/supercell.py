"""Cliente da API oficial do Brawl Stars (api.brawlstars.com).

A chave só funciona a partir do IP do servidor (2.31.13.85), por isso tudo o que fala com a
Supercell corre no servidor. Os pedidos saem sempre por IPv4 (a chave não tem IPv6 autorizado).
Limita o ritmo sozinho: começa devagar, sobe enquanto não houver 429 e desce para metade quando há.
"""
import http.client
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
        self._local = threading.local()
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

    def _ligacao(self):
        """Uma ligação HTTPS por thread, reutilizada (keep-alive): poupa o aperto de mão TLS em cada pedido."""
        c = getattr(self._local, "c", None)
        if c is None:
            c = http.client.HTTPSConnection(_HOST, timeout=20)
            self._local.c = c
        return c

    def _fechar(self):
        c = getattr(self._local, "c", None)
        if c is not None:
            try:
                c.close()
            except Exception:
                pass
        self._local.c = None

    def get(self, caminho, params=None, tentativas=3):
        if not self.token:
            raise ErroAPI(0, "sem-token")
        caminho_q = "/v1" + caminho + ("?" + urllib.parse.urlencode(params) if params else "")
        cab = {"Authorization": "Bearer " + self.token, "Accept": "application/json", "User-Agent": "dinis-draft/1"}
        for n in range(tentativas):
            self._esperar_vez()
            try:
                c = self._ligacao()
                c.request("GET", caminho_q, headers=cab)
                r = c.getresponse()
                corpo = r.read()
            except (http.client.HTTPException, OSError, TimeoutError) as e:
                # ligação velha fechada pelo outro lado, rede, tempo esgotado: liga de novo e tenta outra vez
                self._fechar()
                self.erros["rede"] = self.erros.get("rede", 0) + 1
                self.ultimo_erro = f"rede {e!r}"[:200]
                if n:
                    time.sleep(2 * n)
                continue
            if r.status == 200:
                self.pedidos += 1
                if self.ritmo < self.ritmo_max:
                    self.ritmo = min(self.ritmo_max, self.ritmo * 1.01)
                return json.loads(corpo.decode("utf-8"))
            try:
                j = json.loads(corpo.decode("utf-8", "replace")[:2000])
            except ValueError:
                j = {}
            motivo = j.get("reason", "")
            self.erros[r.status] = self.erros.get(r.status, 0) + 1
            self.ultimo_erro = f"{r.status} {motivo} {j.get('message', '')[:120]}"
            if r.status == 429 or r.status >= 500:
                if r.status == 429:
                    self.ritmo = max(0.5, self.ritmo / 2)
                time.sleep(2 * (n + 1))
                continue
            raise ErroAPI(r.status, motivo, j.get("message", ""))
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
