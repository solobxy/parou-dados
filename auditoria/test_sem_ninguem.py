#!/usr/bin/env python3
"""A PAROU sem ninguém a tomar conta (25/12/2026): se um operador não renovar o ficheiro, a cidade não pode ficar vazia; se o
renovar com outro nome, tem de entrar sozinho. Uso: python auditoria/test_sem_ninguem.py (raiz do repositório)"""
import datetime, io, json, os, sqlite3, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd
falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond; print("OK     " if cond else "FALHOU ", nome, "" if cond else extra)
D, DT = datetime.date, datetime.datetime

def gtfs(ini, fim, agencia="", nome="x"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("agency.txt", f"agency_id,agency_name\n{agencia or 1},{nome}\n")
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,A,41.4,-8.3\nB,B,41.41,-8.31\n")
        z.writestr("routes.txt", f"route_id,agency_id,route_short_name,route_long_name,route_type\nR,{agencia or 1},1,{nome},3\n")
        z.writestr("calendar.txt", f"service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nU,1,1,1,1,1,0,0,{ini},{fim}\nF,0,0,0,0,0,1,1,{ini},{fim}\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id\nR,U,u1\nR,U,u2\nR,F,f1\n")
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n" + "".join(f"{t},08:00:00,08:00:00,A,1\n{t},08:10:00,08:10:00,B,2\n" for t in ("u1", "u2", "f1")))
    return b.getvalue()
def base():
    c = sqlite3.connect(":memory:"); c.executescript(cd.SCHEMA_TABLES); return c
def dias(corpo, hoje, **k):
    c = base(); cd.ingest_gtfs(c, "t", corpo, hoje, **k)
    return [cd.viagens_ativas(c, hoje.date() + datetime.timedelta(days=i)).get("t", 0) for i in range(8)]

ANO, VERAO = gtfs("20260101", "20261231"), gtfs("20260615", "20260915")
for hoje in (DT(2027, 1, 25, 6), DT(2027, 6, 1, 6), DT(2027, 12, 6, 6)):
    n = dias(ANO, hoje, ponte_dias=cd.PONTE_ANUAL_DIAS)
    ok(f"rede do ano todo que ninguém renovou, a {hoje:%d/%m/%Y}: há autocarros todos os dias", all(n), n)
ok("o mesmo para uma rede descoberta com mais de meio ano de horário", all(dias(ANO, DT(2027, 3, 1, 6))))
ok("uma rede só de verão continua a acabar", not any(dias(VERAO, DT(2026, 11, 2, 6))))
ok("10 de junho de 2027 (feriado) fica com o horário de domingo", dias(ANO, DT(2027, 6, 10, 6), ponte_dias=400)[0] == 1)

U = "https://minhoaccesspoint.eu/dataset/x/resource/{}/download/{}"
REC = [{"name": "GTFS da CIM Cávado 2025", "format": "ZIP", "url": U.format("a", "gtfs_cav.zip"), "last_modified": "2025-12-18"},
       {"name": "GTFS da CIM Cávado 2026 L1", "format": "ZIP", "url": U.format("b", "gtfs_cav_9.4.2_20251120_l1.zip"), "last_modified": "2026-05-19"},
       {"name": "GTFS da CIM Cávado 2026 L2", "format": "ZIP", "url": U.format("c", "gtfs_cav_v9.4.1_20251120_l2.zip"), "last_modified": "2026-05-19"},
       {"name": "GTFS da CIM Cávado 2027 L1", "format": "ZIP", "url": U.format("d", "gtfs_cav_10_l1.zip"), "last_modified": "2027-01-10"}]
mov = next(f for f in cd.SEED_FEEDS if f["id"] == "mov_cavado"); tra = next(f for f in cd.SEED_FEEDS if f["id"] == "transdev_cavado")
CORPOS = {REC[1]["url"]: gtfs("20230101", "20261231", "79", "velho"), REC[2]["url"]: gtfs("20230101", "20261231", "80", "lote2"),
          REC[3]["url"]: gtfs("20270104", "20271231", "79", "novo"), mov["url"]: gtfs("20230101", "20261231", "79", "velho"), tra["url"]: gtfs("20230101", "20261231", "80", "lote2")}
cd.http_get = lambda url, **k: (200, json.dumps({"result": {"resources": REC}}).encode())
cd.download_zip = lambda url: (CORPOS[url], 200, 1, None)
cd.log = lambda *_: None
def linha(feed, hoje):
    c = base(); cd.process_feed(c, feed, hoje, False)
    return [r[0] for r in c.execute("SELECT route_long_name FROM routes WHERE feed_id = ?", (feed["id"],))]
ok("ficheiro novo com outro nome entra sozinho", linha(mov, DT(2027, 1, 12, 6)) == ["novo"], linha(mov, DT(2027, 1, 12, 6)))
ok("mas só quando o horário dele começa", linha(mov, DT(2027, 1, 2, 6)) == ["velho"], linha(mov, DT(2027, 1, 2, 6)))
ok("o lote 2 não apanha o ficheiro do lote 1", linha(tra, DT(2027, 1, 12, 6)) == ["lote2"], linha(tra, DT(2027, 1, 12, 6)))

f = {"id": "esp", "operator_name": "Espelho", "url": "https://a/velho.zip", "mirror": "https://b/novo.zip"}
CORPOS.update({"https://a/velho.zip": gtfs("20250101", "20260630", nome="velho"), "https://b/novo.zip": gtfs("20260701", "20271231", nome="novo")})
ok("fonte principal parada: usa a outra fonte, que tem o horário em vigor", linha(f, DT(2026, 12, 25, 6)) == ["novo"])
CORPOS["https://b/novo.zip"] = gtfs("20240101", "20250630", nome="mais velho")
ok("as duas paradas: fica a mais recente", linha(f, DT(2026, 12, 25, 6)) == ["velho"], linha(f, DT(2026, 12, 25, 6)))

# Quase todos os horários acabam a 31/12, no meio das férias: a primeira semana de aulas não pode ficar com o horário das férias
def com_ferias(ini_aulas):
    b = io.BytesIO(gtfs("20260101", "20261231")); s_ = io.BytesIO()
    with zipfile.ZipFile(b) as a, zipfile.ZipFile(s_, "w") as z:
        for x in a.namelist():
            if x not in ("calendar.txt", "trips.txt", "stop_times.txt"): z.writestr(x, a.read(x))
        z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                   f"ESC,1,1,1,1,1,0,0,{ini_aulas},20261211\nFER,1,1,1,1,1,0,0,20261214,20261231\nF,0,0,0,0,0,1,1,{ini_aulas},20261231\n")
        n = {"ESC": 9, "FER": 4, "F": 2}
        z.writestr("trips.txt", "route_id,service_id,trip_id\n" + "".join(f"R,{k},{k}{i}\n" for k, v in n.items() for i in range(v)))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n" + "".join(
            f"{k}{i},08:0{i}:00,08:0{i}:00,A,1\n{k}{i},08:20:00,08:20:00,B,2\n" for k, v in n.items() for i in range(v)))
    return s_.getvalue()
for ini_aulas in ("20261125", "20260914"):  # o Barreiro só publica desde 25/11: não há nenhuma terça-feira de aulas no ficheiro
    n = dias(com_ferias(ini_aulas), DT(2027, 1, 1, 6), ponte_dias=400)
    ok(f"ficheiro desde {ini_aulas}: sexta 1/1 feriado, fim de semana, e de 4 a 8/1 o horário das aulas", n == [2, 2, 2, 9, 9, 9, 9, 9], n)
n = dias(com_ferias("20260914"), DT(2027, 7, 19, 6), ponte_dias=400)
ok("em julho, o horário das férias", n == [4, 4, 4, 4, 4, 2, 2, 4], n)
adds = {}
D1 = D(2026, 9, 14)
for i in range(109):
    d = D1 + datetime.timedelta(days=i)
    if d.weekday() < 5 and not cd.feriado_nacional(d): adds[f"{d:%Y%m%d}"] = {"[P][OP]ESC" if cd.tuba_barcelos.dia_de_aulas(d) else "[P][OP]FER"}
rem, cdt = {}, []
cd.preencher_por_operador("unirh", DT(2027, 1, 4, 6), adds, rem, cdt, {"[P][OP]ESC": 953, "[P][OP]FER": 688}, lambda y, wd: adds.get(y, set()) - rem.get(y, set()))
ok("UNIR: um lote com o plano acabado a 31/12 volta ao horário das aulas a 4/1", all(adds[f"202701{x:02d}"] == {"[P][OP]ESC"} for x in (4, 5, 6, 7, 8)), adds.get("20270104"))

def por_datas(linhas):
    """linhas: {dia: serviço}; serviços ESC (sem viagens, como a STCP publicou), FER 4, VES 3, F 2."""
    b = io.BytesIO(com_ferias("20260914")); s_ = io.BytesIO()
    with zipfile.ZipFile(b) as a, zipfile.ZipFile(s_, "w") as z:
        for x in a.namelist():
            if x == "calendar.txt": continue
            t = a.read(x).decode()
            if x == "trips.txt": t = "".join(l for l in t.splitlines(True) if ",ESC," not in l) + "".join(f"R,VES,VES{i}\n" for i in range(3))
            if x == "stop_times.txt": t = "".join(l for l in t.splitlines(True) if not l.startswith("ESC")) + "".join(f"VES{i},08:0{i}:00,08:0{i}:00,A,1\nVES{i},08:20:00,08:20:00,B,2\n" for i in range(3))
            z.writestr(x, t)
        z.writestr("calendar_dates.txt", "service_id,date,exception_type\n" + "".join(f"{sv},{d:%Y%m%d},1\n" for d, sv in sorted(linhas.items())))
    return s_.getvalue()
def tipo(d):
    if d.weekday() >= 5 or cd.feriado_nacional(d): return "F"
    return "VES" if (d.month, d.day) in ((12, 24), (12, 31)) else "FER"
L = {D(2026, 12, 23) + datetime.timedelta(days=i): tipo(D(2026, 12, 23) + datetime.timedelta(days=i)) for i in range(9)}
STCP = {**L, **{d: ("ESC" if d.weekday() < 5 and d.year == 2027 and d.day > 1 else tipo(d)) for d in (D(2027, 1, 1) + datetime.timedelta(days=i) for i in range(21))}}
n = dias(por_datas(STCP), DT(2027, 1, 25, 6), ponte_dias=400, extend_calendar=True)
ok("STCP com os dias de aulas sem viagens: quinta e sexta não ficam com a véspera nem com o feriado", n == [4, 4, 4, 4, 4, 2, 2, 4], n)
n = dias(por_datas(STCP), DT(2027, 1, 4, 6), ponte_dias=400, extend_calendar=False)
ok("STCP na 1.ª semana de janeiro, ainda dentro das datas dela: todos os dias úteis têm autocarros", n == [4, 4, 4, 4, 4, 2, 2, 4], n)
n = dias(por_datas(L), DT(2027, 1, 4, 6), ponte_dias=400, preencher_buracos=False)
ok("Santa Maria e Pico: a única sexta publicada é o Natal; a sexta normal não fica sem autocarros", n == [4, 4, 4, 4, 4, 2, 2, 4], n)
sem_terca = {d: x for d, x in {D(2026, 12, 1) + datetime.timedelta(days=i): tipo(D(2026, 12, 1) + datetime.timedelta(days=i)) for i in range(31)}.items() if d.weekday() != 1}
n = dias(por_datas(sem_terca), DT(2027, 1, 4, 6), ponte_dias=400, preencher_buracos=False)
ok("Porto Santo: sem barco à terça, não se inventa um barco à terça", n[1] == 0 and n[0] == 4 and n[2] == 4, n)

# Redes que publicam só datas: um dia que não está na lista não tem serviço (navio do Porto Santo, AzoresBus, Mobiave)
navio = {d: x for d, x in STCP.items() if (d.month, d.day) not in ((12, 25), (1, 1)) and x != "ESC"}
n = dias(por_datas(navio), DT(2026, 12, 25, 6), ponte_dias=-400, preencher_buracos=False)
ok("Natal e Ano Novo fora da lista: nenhum barco inventado", n[0] == 0 and n[7] == 0 and all(n[1:7]), n)
n = dias(por_datas({d: x for d, x in navio.items() if d < D(2027, 1, 4)}), DT(2027, 1, 3, 6), ponte_dias=-400, preencher_buracos=False)
ok("navio parado a partir de 4/1: nenhuma viagem depois da última", n[0] == 2 and not any(n[1:]), n)
psl = next(f for f in cd.SEED_FEEDS if f["id"] == "porto_santo_line")
ok("o navio está marcado para nunca se prolongar", psl.get("sem_ponte") and psl.get("sem_preencher"))

# O endereço do operador morre de vez: a base de ontem só tem duas semanas de viagens, a cópia do ficheiro chega para mais de um ano
import tempfile
os.chdir(tempfile.mkdtemp()); cd.COPIAS_ATIVAS = True
def viagens(feed, hoje):
    c = base(); linha_ = cd.process_feed(c, feed, hoje, False)
    return [cd.viagens_ativas(c, hoje.date() + datetime.timedelta(days=i)).get(feed["id"], 0) for i in range(8)], linha_
m = {"id": "morto", "operator_name": "Morto", "url": "https://m/x.zip"}
CORPOS[m["url"]] = gtfs("20260101", "20261231")
antes = viagens(m, DT(2026, 12, 25, 6))[0]
def morto(url): raise OSError("404")
cd.download_zip = morto
for hoje in (DT(2026, 12, 26, 6), DT(2027, 2, 15, 6), DT(2027, 9, 20, 6)):
    n, l = viagens(m, hoje)
    ok(f"endereço morto, a {hoje:%d/%m/%Y}: continua a haver autocarros todos os dias", all(n), n)
    ok("  e fica dito que são dados antigos (o aviso por email depende disto)", l["last_error"].startswith("Hoje falhou, mantidos os dados de 2026-12-25") and l["last_ok"].startswith("2026-12-25"), l)
n, l = viagens(m, DT(2028, 3, 1, 6))
ok("ao fim de mais de um ano deixa de inventar", not any(n) and l["status"] == "ERROR", l)
ok("um operador sem cópia nem fonte dá erro, não rebenta", viagens({"id": "nunca", "operator_name": "N", "url": "https://n/x.zip"}, DT(2027, 1, 5, 6))[1]["status"] == "ERROR")
CORPOS[m["url"]] = b"lixo"
cd.download_zip = lambda url: (CORPOS[url], 200, 1, None)
ok("ficheiro estragado: usa a cópia", all(viagens(m, DT(2027, 1, 5, 6))[0]))
CORPOS[m["url"]] = gtfs("20270101", "20271231", nome="voltou")
ok("quando o operador volta, volta a usar o dele", viagens(m, DT(2027, 1, 6, 6))[1]["last_error"] is None)

# Endereço principal em baixo por uns dias e reserva mais antiga: vale a nossa cópia; ao fim de 3 semanas, a reserva
f2 = {"id": "dois", "operator_name": "Dois", "url": "https://d/novo.zip", "mirror": "https://d/antigo.zip"}
CORPOS.update({f2["url"]: gtfs("20260101", "20271231", nome="novo"), f2["mirror"]: gtfs("20260101", "20271231", nome="antigo")})
cd.download_zip = lambda url: (CORPOS[url], 200, 1, None)
viagens(f2, DT(2026, 12, 25, 6))
def so_reserva(url):
    if url == f2["url"]: raise OSError("em baixo")
    return CORPOS[url], 200, 1, None
cd.download_zip = so_reserva
ok("principal em baixo há 5 dias: a cópia dele", linha(f2, DT(2026, 12, 30, 6)) == ["novo"])
ok("principal em baixo há um mês: a reserva", linha(f2, DT(2027, 1, 30, 6)) == ["antigo"])
# Metro Mondego: o servidor da AGIT e o dados.gov.pt em baixo ao mesmo tempo
cd.download_zip = morto
def cai_(url, **k): raise OSError("em baixo")
cd.http_get = cai_
mm = next(f for f in cd.SEED_FEEDS if f["id"] == "metro_mondego")
n, l = viagens(mm, DT(2027, 1, 25, 6))
ok("metrobus de Coimbra sem nenhuma fonte: continua com o horário completo", n[:5] == [452] * 5 and n[5] and n[6], (n, l.get("last_error")))

# Redes lidas dia a dia por API (Açores, Mobiave): só 17 dias publicados de cada vez
def por_dias(ini, n):
    b = io.BytesIO(gtfs("20260101", "20261231")); s_ = io.BytesIO()
    with zipfile.ZipFile(b) as a, zipfile.ZipFile(s_, "w") as z:
        for x in a.namelist():
            if x != "calendar.txt": z.writestr(x, a.read(x))
        z.writestr("calendar_dates.txt", "service_id,date,exception_type\n" + "".join(
            f"{'F' if (ini + datetime.timedelta(days=i)).weekday() >= 5 else 'U'},{ini + datetime.timedelta(days=i):%Y%m%d},1\n" for i in range(n)))
    return s_.getvalue()
a = {"id": "ilha", "operator_name": "Ilha", "url": "https://i/x.zip"}
cd.download_zip = lambda url: (CORPOS[url], 200, 1, None)
CORPOS[a["url"]] = por_dias(D(2027, 1, 7), 17); viagens(a, DT(2027, 1, 7, 6)); cd.download_zip = morto
n, _ = viagens(a, DT(2027, 5, 11, 6))
ok("API de uma ilha morta há 4 meses: dias úteis e fins de semana certos", n == [2, 2, 2, 2, 1, 1, 2, 2], n)

# Catálogo mundial (de onde vêm as redes descobertas) em baixo
CAT = "id,data_type,location.country_code,provider,name,status,urls.latest\n" + "".join(f"mdb-{i},gtfs,PT,Op {i},,,https://c/{i}.zip\n" for i in range(120))
cd.http_get = lambda url, **k: (200, CAT.encode())
n = len(cd.load_catalog(D(2026, 12, 25)))
def cai(url, **k): raise OSError("em baixo")
cd.http_get = cai
ok("catálogo em baixo: as redes descobertas não desaparecem", n == 120 and len(cd.load_catalog(D(2028, 1, 1))) == 120)
sys.exit(1 if falhas else 0)
