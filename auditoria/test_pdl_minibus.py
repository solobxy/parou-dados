"""MiniBus de Ponta Delgada: ao sábado as horas são as da descrição da linha; nos dias úteis dá voltas das 7:30 às 19:30 e o nome diz que são aproximadas."""
import datetime, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import azoresbus as A
erros = 0


def ok(n, x):
    global erros
    erros += not x
    print("OK     " if x else "FALHOU ", n)


circ = [{"sequence": i, "stage": {"id": str(i), "name": f"P{i}"}, "departureTime": i * 60, "arrivalTime": i * 60} for i in range(21)]
linhas = [{"id": "3", "name": "LINHA C - AZUL", "nameShort": "C", "description": "DIAS ÚTEIS DAS 7:30 ÀS 19:30; SÁBADOS ÀS 9:00, 10:00, 11:00, 12:00, 13:00"}]
seg, sab = datetime.date(2027, 1, 4), datetime.date(2027, 1, 2)
por_dia = {("3", seg): [{"id": "3"}], ("3", sab): [{"id": "9"}]}
viagens = {("3", "3"): {"type": "frequency", "startTime": 27000, "endTime": 70200, "circulations": circ}, ("3", "9"): {"type": "frequency", "startTime": 32400, "endTime": 46800, "circulations": circ}}
A.voltas(linhas, por_dia, viagens)
h = lambda d: [viagens[("3", j["id"])]["circulations"][0]["departureTime"] // 60 for j in por_dia[("3", d)]]
ok("sábado: 9, 10, 11, 12 e 13 horas", h(sab) == [540, 600, 660, 720, 780])
ok("dia útil: começa às 7:30, de 25 em 25 minutos, não passa das 19:30", h(seg)[:2] == [450, 475] and h(seg)[-1] <= 1170)
ok("o nome diz que são aproximadas", linhas[0]["name"] == "Linha C – Azul (dias úteis 7:30–19:30, horas aproximadas)")
ok("não fica nenhuma viagem por abrir", all(v.get("id") for v in viagens.values()))
sys.exit(1 if erros else 0)
