"""A comparação semanal: uma linha do mapa que a PAROU não tem dá aviso; uma já vista não; uma coberta também não."""
import os, sqlite3, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import comparar_redes as c
erros = 0


def ok(nome, x, ver=""):
    global erros
    erros += not x
    print("OK     " if x else "FALHOU ", nome, "" if x else ver)


b = sqlite3.connect(":memory:")
b.executescript("""CREATE TABLE routes(route_id,feed_id,route_short_name,route_long_name); CREATE TABLE stops(stop_id,stop_lat,stop_lon);
CREATE TABLE stop_routes(stop_id,route_id); CREATE TABLE trips(trip_id,route_id); CREATE TABLE stop_times(trip_id,stop_id);""")
pontos = [(40.0 + i / 100, -8.0) for i in range(10)]
b.executemany("INSERT INTO stops VALUES (?,?,?)", [(f"cm:{i}", *p) for i, p in enumerate(pontos)])
b.execute("INSERT INTO routes VALUES ('cm:1','carris_metropolitana','1','Linha 1')")
b.execute("INSERT INTO trips VALUES ('t','cmh:1')")  # só pelas viagens, com o outro prefixo
b.executemany("INSERT INTO stop_times VALUES ('t',?)", [(f"cmh:{i}",) for i in range(10)])
r = c.Rede(b)
ok("a mesma linha: 100%", r.cobertura(pontos, 200) == (1.0, "cm:1"), r.cobertura(pontos, 200))
ok("paragens a 150 m contam, a 400 m não", r.cobertura([(p[0] + 150 / c.K_LAT, p[1]) for p in pontos], 200)[0] == 1.0 and r.cobertura([(p[0] + 400 / c.K_LAT, p[1]) for p in pontos], 200)[0] == 0)
longe = [(38.0 + i / 100, -8.0) for i in range(5)]
listas = [("mapa", [("osm:1", "coberta", pontos, 200), ("osm:2", "nova", longe, 200), ("osm:3", "já vista", longe, 200)])]
x = c.comparar(r, listas, {"osm:3": "linha de verão"})["mapa"]
ok("1 coberta, 1 nova, 1 conhecida", (x[0], x[1], [a[0] for a in x[2]], [a[0] for a in x[3]]) == (3, 1, ["osm:2"], ["osm:3"]), x)
import datetime
ok("o relatório diz a nova", "**1 novas**" in c.relatorio({"mapa": x}, datetime.date(2027, 1, 4)) and "`osm:2` nova" in c.relatorio({"mapa": x}, datetime.date(2027, 1, 4)))
sys.exit(1 if erros else 0)
