#!/usr/bin/env python3
"""Dia útil sem feriado em que uma empresa fica a 0 viagens, embora costume andar à semana.

O caso de 28/12/2026: a área 3 da Carris Metropolitana (YA15B) só tinha ESC_DU a partir de 4/1 e
FER_DU sem viagens; as outras áreas circulavam. O preenchimento do ficheiro inteiro não via o
buraco, e olhar só para trás também não, porque o único dia útil com viagens estava à frente.
Uso: python3 auditoria/test_dias_uteis_empresa.py   (a partir da raiz do repositório)"""
import datetime, io, os, sqlite3, sys, zipfile
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    falhas += not cond
    print(("OK     " if cond else "FALHOU "), nome, extra if not cond else "")

D = datetime.date
HOJE = datetime.datetime(2026, 12, 28, 6, 0)
ymd = lambda d: d.strftime("%Y%m%d")

def zip_gtfs(rotas, viagens, datas, calendar=""):
    """rotas: [(route_id, agency)]; viagens: [(trip, service, route)]; datas: [(service, ymd, type)]"""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,A,38.7,-9.1\nB,B,38.71,-9.11\n")
        z.writestr("routes.txt", "route_id,agency_id,route_short_name,route_long_name,route_type\n"
                   + "".join(f"{r},{a},{r},{r},3\n" for r, a in rotas))
        if calendar:
            z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n" + calendar)
        z.writestr("calendar_dates.txt", "service_id,date,exception_type\n" + "".join(f"{s},{d},{t}\n" for s, d, t in datas))
        z.writestr("trips.txt", "route_id,service_id,trip_id\n" + "".join(f"{r},{s},{t}\n" for t, s, r in viagens))
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                   + "".join(f"{t},08:00:00,08:00:00,A,1\n{t},08:10:00,08:10:00,B,2\n" for t, _, _ in viagens))
    return b.getvalue()

def base():
    c = sqlite3.connect(":memory:")
    c.executescript(cd.SCHEMA_TABLES)
    return c

def viagens(conn, feed, dia, marca=None):
    d = dia if isinstance(dia, datetime.date) else datetime.datetime.strptime(dia, "%Y%m%d").date()
    n = 0
    for sid, c in cd.viagens_por_servico(conn, feed, d):
        if marca is None or marca in (sid or ""):
            n += c
    return n

def cm_area3(fer_du_viagens=False, f31_viagens=False, retirar=False, so_frente=True):
    """Duas áreas: LA77N com dias úteis; YA15B oca a 28–31, ESC_DU a partir de 4/1."""
    rotas = [("r3", "YA15B"), ("r1", "LA77N")]
    viagens_ = []
    for i in range(5):
        viagens_.append((f"e{i}", "[NQL9S][YA15B]ESC_DU", "r3"))
        viagens_.append((f"a{i}", "[FNANW][LA77N]DU", "r1"))
    if fer_du_viagens:
        for i in range(4):
            viagens_.append((f"f{i}", "[S3LWY][YA15B]FER_DU", "r3"))
    else:
        viagens_.append(("fx", "[S3LWY][YA15B]FER_DU", "r3"))  # o serviço existe; as viagens é que não
        viagens_ = [v for v in viagens_ if v[1] != "[S3LWY][YA15B]FER_DU"]
    if f31_viagens:
        for i in range(3):
            viagens_.append((f"n{i}", "[S3LWY][YA15B]F31DEZ", "r3"))
    datas = []
    inicio = D(2026, 12, 28) if so_frente else D(2026, 12, 21)
    d = inicio
    while d <= D(2027, 1, 8):
        y = ymd(d)
        if d.weekday() < 5 and not cd.feriado_nacional(d):
            datas.append(("[FNANW][LA77N]DU", y, 1))
            if d >= D(2027, 1, 4):
                datas.append(("[NQL9S][YA15B]ESC_DU", y, 1))
            elif d == D(2026, 12, 31) and f31_viagens:
                datas.append(("[S3LWY][YA15B]F31DEZ", y, 1))
            elif fer_du_viagens or not so_frente:
                datas.append(("[S3LWY][YA15B]FER_DU", y, 1))
            if retirar and d == D(2026, 12, 29):
                datas.append(("[NQL9S][YA15B]ESC_DU", y, 2))
                datas.append(("[S3LWY][YA15B]FER_DU", y, 2))
        d += datetime.timedelta(days=1)
    if not so_frente and not fer_du_viagens:
        # 21–23 com FER_DU publicado mas 0 viagens, como no ficheiro oco
        pass
    return zip_gtfs(rotas, viagens_, datas)

# --- CM área 3: calendário só para a frente, FER_DU sem viagens, ESC_DU a 4/1
cd.DIAS_PREENCHIDOS = []
conn = base()
st = cd.ingest_gtfs(conn, "cmh", cm_area3(), HOJE)
for dia in ("20261228", "20261229", "20261230", "20261231"):
    ok(f"[CM YA15B] {dia} passa a ter as viagens de 4/1", viagens(conn, "cmh", dia, "YA15B") == 5, viagens(conn, "cmh", dia, "YA15B"))
ok("[CM LA77N] a outra área não muda", viagens(conn, "cmh", "20261228", "LA77N") == 5)
ok("[CM] 1/1 feriado continua vazio na YA15B", viagens(conn, "cmh", "20270101", "YA15B") == 0, viagens(conn, "cmh", "20270101", "YA15B"))
ok("[CM] 4/1 continua com o ESC_DU publicado", viagens(conn, "cmh", "20270104", "YA15B") == 5)
pre = st.get("dias_preenchidos_empresa") or []
ok("[manifest] cada dia preenchido diz feed, empresa, dia e copiado_de",
   {(p["feed"], p["empresa"], p["dia"], p["copiado_de"]) for p in pre}
   == {("cmh", "YA15B", "2026-12-28", "2027-01-04"), ("cmh", "YA15B", "2026-12-29", "2027-01-05"),
       ("cmh", "YA15B", "2026-12-30", "2027-01-06"), ("cmh", "YA15B", "2026-12-31", "2027-01-07")}, pre)
saude = cd.verificar_saude(conn, HOJE)
ok("[saude] YA15B já não aparece nos dias úteis em falta", "cmh YA15B" not in (saude.get("empresas_sem_dia_util") or {}),
   saude.get("empresas_sem_dia_util"))

# --- FER_DU com viagens: prefere o padrão não escolar, mesmo sem estar no calendário desses dias
conn = base()
st = cd.ingest_gtfs(conn, "cmh", cm_area3(fer_du_viagens=True), HOJE)
ok("[FER_DU] 28/12 usa o dia útil não escolar (4 viagens), não o ESC_DU de 4/1",
   viagens(conn, "cmh", "20261228", "YA15B") == 4, viagens(conn, "cmh", "20261228", "YA15B"))
ok("[FER_DU] 31/12 também, se a véspera não tiver serviço próprio",
   viagens(conn, "cmh", "20261231", "YA15B") == 4, viagens(conn, "cmh", "20261231", "YA15B"))

# --- 31/12 com o serviço da véspera publicado: não se substitui
conn = base()
cd.ingest_gtfs(conn, "cmh", cm_area3(f31_viagens=True), HOJE)
ok("[31/12] o F31DEZ publicado mantém-se", viagens(conn, "cmh", "20261231", "YA15B") == 3, viagens(conn, "cmh", "20261231", "YA15B"))
ok("[31/12] 28/12 continua a ser preenchido", viagens(conn, "cmh", "20261228", "YA15B") == 5)

# --- o operador retirou o dia: não se inventa
conn = base()
cd.ingest_gtfs(conn, "cmh", cm_area3(retirar=True), HOJE)
ok("[retirado] 29/12 fica vazio porque o operador o retirou", viagens(conn, "cmh", "20261229", "YA15B") == 0,
   viagens(conn, "cmh", "20261229", "YA15B"))
ok("[retirado] 28/12, que ele não retirou, é preenchido", viagens(conn, "cmh", "20261228", "YA15B") == 5)

# --- feriado nacional: não se preenche
conn = base()
cd.ingest_gtfs(conn, "cmh", cm_area3(), HOJE)
ok("[feriado] 1/1 não ganha o dia útil", viagens(conn, "cmh", "20270101", "YA15B") == 0)

# --- rede sem preenchimento (barco que pára no inverno)
conn = base()
st = cd.ingest_gtfs(conn, "porto_santo_line", cm_area3(), HOJE, preencher_buracos=False)
ok("[sem_preencher] não se inventam dias úteis", viagens(conn, "porto_santo_line", "20261228", "YA15B") == 0,
   viagens(conn, "porto_santo_line", "20261228", "YA15B"))
ok("[sem_preencher] o manifest não regista preenchimento", not st.get("dias_preenchidos_empresa"))

# --- empresa que só anda ao fim-de-semana
rotas = [("r", "FDS")]
viagens_fds = [(f"s{i}", "[P][FDS]SAB", "r") for i in range(3)]
datas = []
d = D(2026, 12, 26)
while d <= D(2027, 1, 10):
    if d.weekday() == 5:
        datas.append(("[P][FDS]SAB", ymd(d), 1))
    d += datetime.timedelta(days=1)
conn = base()
cd.ingest_gtfs(conn, "cmh", zip_gtfs(rotas, viagens_fds, datas), HOJE)
ok("[só sábado] um dia útil continua vazio", viagens(conn, "cmh", "20261228", "FDS") == 0)

# --- STCP: um só operador, dia útil oco, o escolar à frente tem viagens
rotas = [("R", "STCP")]
viagens_stcp = [(f"f{i}", "FERIAS", "R") for i in range(6)] + [("e", "ESCOLAR", "R")]
# ESCOLAR sem viagens a 28–31; FERIAS só a partir de 4/1 (segunda)
viagens_stcp = [(f"f{i}", "FERIAS", "R") for i in range(6)]
datas = [("ESCOLAR", y, 1) for y in ("20261228", "20261229", "20261230", "20261231")]
datas += [("FERIAS", y, 1) for y in ("20270104", "20270105", "20270106", "20270107", "20270108")]
conn = base()
st = cd.ingest_gtfs(conn, "stcp", zip_gtfs(rotas, viagens_stcp, datas), HOJE)
ok("[STCP] 28/12 oco passa a ter o dia útil de 4/1", viagens(conn, "stcp", "20261228") == 6, viagens(conn, "stcp", "20261228"))
ok("[STCP] o manifest aponta a STCP", any(p["feed"] == "stcp" and p["dia"] == "2026-12-28" for p in st.get("dias_preenchidos_empresa") or []),
   st.get("dias_preenchidos_empresa"))

# --- UNIR: um operador oco, o outro a andar
rotas = [("r1", "NEX"), ("r2", "DOURO")]
viagens_u = [(f"n{i}", "[P1][NEX]U", "r1") for i in range(4)] + [(f"d{i}", "[P2][DOURO]U", "r2") for i in range(3)]
datas = []
d = D(2026, 12, 28)
while d <= D(2027, 1, 8):
    if d.weekday() < 5 and not cd.feriado_nacional(d):
        datas.append(("[P1][NEX]U", ymd(d), 1))
        if d >= D(2027, 1, 4):
            datas.append(("[P2][DOURO]U", ymd(d), 1))
        else:
            datas.append(("[P2][DOURO]VAZIO", ymd(d), 1))
    d += datetime.timedelta(days=1)
conn = base()
cd.ingest_gtfs(conn, "unirh", zip_gtfs(rotas, viagens_u, datas), HOJE)
ok("[UNIR] Beira Douro oca a 28/12 recupera o dia útil", viagens(conn, "unirh", "20261228", "DOURO") == 3,
   viagens(conn, "unirh", "20261228", "DOURO"))
ok("[UNIR] NEX, que já andava, não muda", viagens(conn, "unirh", "20261228", "NEX") == 4)

# --- mais tarde na mesma semana ganha a um dia mais cedo
rotas = [("r", "OP")]
viagens_m = [(f"t{i}", "[P][OP]U", "r") for i in range(2)] + [(f"q{i}", "[P][OP]Q", "r") for i in range(7)]
# 28/12 oco; 23/12 (mais cedo) tem 2; 30/12 (mais tarde na mesma semana) tem 7
datas = [("[P][OP]U", "20261223", 1), ("[P][OP]Q", "20261230", 1),
         ("[P][OP]U", "20270104", 1), ("[P][OP]U", "20270105", 1)]
conn = base()
cd.ingest_gtfs(conn, "stcp", zip_gtfs(rotas, viagens_m, datas), HOJE)
ok("[mesma semana] 28/12 copia 30/12 (mais tarde na semana), não 23/12",
   viagens(conn, "stcp", "20261228") == 7, viagens(conn, "stcp", "20261228"))

# --- os planos acabam a 31/12, a meio das férias, e as aulas voltam a 4/1: copia-se uma semana de aulas, não a última (de férias)
rotas = [("r1", "FEIRA"), ("r2", "OUTRA")]
viagens_j = [(f"t{i}", "[P][FEIRA]T", "r1") for i in range(5)] + [(f"f{i}", "[P][FEIRA]F", "r1") for i in range(2)] + [("o1", "[Q][OUTRA]U", "r2")]
datas, d = [], D(2026, 11, 30)
while d <= D(2027, 1, 15):
    if d.weekday() < 5 and not cd.feriado_nacional(d):
        datas.append(("[Q][OUTRA]U", ymd(d), 1))
        if d <= D(2026, 12, 31):
            datas.append(("[P][FEIRA]T" if d <= D(2026, 12, 18) else "[P][FEIRA]F", ymd(d), 1))
    d += datetime.timedelta(days=1)
conn = base()
cd.ingest_gtfs(conn, "unirh", zip_gtfs(rotas, viagens_j, datas), datetime.datetime(2026, 12, 31, 6, 0), ponte_dias=cd.PONTE_ANUAL_DIAS)
v = {dia: viagens(conn, "unirh", f"202701{dia:02d}", "FEIRA") for dia in (4, 5, 6, 7, 8, 11, 12, 13)}
ok("[UNIR] de 4 a 13/1 fica o horário das aulas em todos os dias", set(v.values()) == {5}, v)
ok("[UNIR] 31/12 continua com o das férias", viagens(conn, "unirh", "20261231", "FEIRA") == 2)

print("Tudo certo" if not falhas else f"{falhas} falhas")
sys.exit(1 if falhas else 0)
