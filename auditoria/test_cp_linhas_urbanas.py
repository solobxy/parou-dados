#!/usr/bin/env python3
"""CP: desde dezembro de 2026 o ficheiro oficial traz as linhas urbanas só como «U», sem nome. A app mostrava «Urbano» e as
páginas /linhas/cp/linha-de-sintra-… davam 404. Regra: o nome da linha sai das estações das pontas do route_id.
Também corre contra o ficheiro real da CP quando há rede (todas as linhas «U» têm de ficar com nome).
A parte do ficheiro real só avisa: uma linha nova da CP sem nome aparece como «Urbano», e isso não pode parar os horários do
país inteiro (parou a 23/12/2026, com Alcântara-Terra – Alverca). Com ESTRITO=1 (guarda-testes.yml) falha, para se dar por ela.
Uso: python auditoria/test_cp_linhas_urbanas.py   (a partir da raiz do repositório; falha com exit 1)"""
import io, os, sqlite3, sys, zipfile, datetime, urllib.request
sys.path.insert(0, os.getcwd())
import construir_dados as cd

falhas = 0
def ok(nome, cond, extra=""):
    global falhas
    if not cond: falhas += 1
    print(("OK     " if cond else "FALHOU "), nome, extra)

def carregar(body):
    conn = sqlite3.connect(":memory:")
    conn.executescript(cd.SCHEMA_TABLES)
    cd.ingest_gtfs(conn, "cp", body, datetime.datetime(2026, 12, 15, 6, 0))
    return conn

b = io.BytesIO()
with zipfile.ZipFile(b, "w") as z:
    z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\n94_59006,Lisboa Rossio,38.71,-9.14\n94_61101,Sintra,38.80,-9.38\n"
               "94_31187,Alverca,38.89,-9.03\n94_69005,Cais do Sodre,38.70,-9.14\n94_69260,Cascais,38.70,-9.42\n94_67025,Alcantara - Terra,38.70,-9.17\n94_2006,Porto Campanha,41.15,-8.58\n94_36004,Coimbra-B,40.22,-8.44\n94_35006,Granja do Ulmeiro - Alfarelos,40.16,-8.62\n94_30007,Lisboa Santa Apolonia,38.71,-9.12\n")
    z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type\n25-94_59006-94_61101,U,,109\n25-94_61101-94_31187,U,,109\n"
               "25-94_36004-94_35006,U,,109\n25-94_69005-94_69260,U,,109\n25-94_67025-94_31187,U,,109\n22-94_2006-94_30007,IC,,2\n")
    z.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nS,1,1,1,1,1,1,1,20260101,20271231\n")
    rotas = [("25-94_59006-94_61101", "94_59006", "94_61101"), ("25-94_61101-94_31187", "94_61101", "94_31187"),
             ("25-94_69005-94_69260", "94_69005", "94_69260"), ("22-94_2006-94_30007", "94_2006", "94_30007"),
             ("25-94_67025-94_31187", "94_67025", "94_31187")]
    z.writestr("trips.txt", "route_id,service_id,trip_id,trip_headsign\n" + "".join(f"{r},S,T{i},x\n" for i, (r, a, c) in enumerate(rotas)))
    z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n" + "".join(f"T{i},08:00:00,08:00:00,{a},1\nT{i},08:40:00,08:40:00,{c},2\n" for i, (r, a, c) in enumerate(rotas)))
conn = carregar(b.getvalue())
curto = dict(conn.execute("SELECT route_id, route_short_name FROM routes").fetchall())
ok("[Rossio – Sintra] Linha de Sintra", curto.get("cp:25-94_59006-94_61101") == "Linha de Sintra", repr(curto.get("cp:25-94_59006-94_61101")))
ok("[Sintra – Alverca] também é a Linha de Sintra", curto.get("cp:25-94_61101-94_31187") == "Linha de Sintra", repr(curto.get("cp:25-94_61101-94_31187")))
ok("[Cais do Sodré – Cascais] Linha de Cascais", curto.get("cp:25-94_69005-94_69260") == "Linha de Cascais", repr(curto.get("cp:25-94_69005-94_69260")))
ok("[Alcântara-Terra – Alverca] Linha da Azambuja", curto.get("cp:25-94_67025-94_31187") == "Linha da Azambuja", repr(curto.get("cp:25-94_67025-94_31187")))
ok("[percurso novo, Coimbra-B – Alfarelos] fica com o nome da rede, nunca «U»", curto.get("cp:25-94_36004-94_35006") == "Urbanos de Coimbra", repr(curto.get("cp:25-94_36004-94_35006")))
nomes = dict(conn.execute("SELECT stop_id, stop_name FROM stops").fetchall())
ok("[acentos] Porto Campanhã", nomes.get("cp:94_2006") == "Porto Campanhã", repr(nomes.get("cp:94_2006")))
ok("[acentos] Lisboa Santa Apolónia e Cais do Sodré", nomes.get("cp:94_30007") == "Lisboa Santa Apolónia" and nomes.get("cp:94_69005") == "Cais do Sodré")
ok("[acentos] Sintra fica igual", nomes.get("cp:94_61101") == "Sintra")
ok("[Intercidades] fica IC", curto.get("cp:22-94_2006-94_30007") == "IC", repr(curto.get("cp:22-94_2006-94_30007")))

try:
    real = urllib.request.urlopen(urllib.request.Request(cd.SEED_FEEDS[[f["id"] for f in cd.SEED_FEEDS].index("cp")]["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
except Exception as e:  # sem rede: só o teste acima
    print("NOTA    ficheiro real da CP não descarregado:", str(e)[:80]); real = None
if real:
    c2 = carregar(real)
    sem = [r for (r,) in c2.execute("SELECT route_id FROM routes WHERE route_short_name = 'U'")]
    antes = falhas
    ok("[ficheiro real] nenhuma linha urbana fica só «U»", not sem, ", ".join(sem[:6]))
    n = c2.execute("SELECT COUNT(*) FROM routes WHERE route_short_name = 'Linha de Sintra'").fetchone()[0]
    ok("[ficheiro real] há linhas da Linha de Sintra", n >= 2, n)
    sb = c2.execute("SELECT stop_name FROM stops WHERE stop_name LIKE 'Porto S%Bento'").fetchone()
    ok("[ficheiro real] Porto São Bento com acento", sb and sb[0] == "Porto São Bento", sb)
    if falhas > antes and os.environ.get("ESTRITO") != "1":
        print("AVISO   o ficheiro real da CP mudou; os horários seguem na mesma"); falhas = antes
sys.exit(1 if falhas else 0)
