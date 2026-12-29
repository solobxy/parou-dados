"""Quanto a produção de alguém (eliminações, mortes, dano) está acima ou abaixo do habitual desse brawler.
Só entra no conforto pessoal (pessoal.py), com limite. A velocidade, a vida e o alcance, que aqui estiveram de 27 a
29/12, saíram: não melhoravam as escolhas em jogos que o modelo não viu (o mapa já as conta)."""


def producao(valores, ref):
    """Eliminações, sobrevivência e dano, saturados separadamente."""
    return sum(s * max(-1., min(1., (v-r)/max(1., r)))
               for s, v, r in zip((.025, -.035, .02), valores, ref[1:])
               if v is not None and r > 0)
