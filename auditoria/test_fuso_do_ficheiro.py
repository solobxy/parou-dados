"""Um GTFS feito noutro fuso (AUTNA: Europe/Madrid) passa para a hora de Portugal; os outros ficam como estão."""
import datetime, io, os, sys, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import construir_dados as C
erros = 0


def zf(*fusos):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("agency.txt", "agency_id,agency_name,agency_url,agency_timezone\n" + "".join(f"a{i},x,http://x,{f}\n" for i, f in enumerate(fusos)))
    return zipfile.ZipFile(io.BytesIO(b.getvalue()))


def ok(n, x):
    global erros
    erros += not x
    print("OK     " if x else "FALHOU ", n)


inv, ver = datetime.date(2026, 12, 31), datetime.date(2027, 7, 1)
ok("Madrid: menos uma hora, no inverno e no verão", C.desvio_de_fuso(zf("Europe/Madrid"), inv) == (-3600, "Europe/Madrid") and C.desvio_de_fuso(zf("Europe/Madrid"), ver)[0] == -3600)
ok("Lisboa, Madeira e Açores ficam como estão", all(C.desvio_de_fuso(zf(f), inv)[0] == 0 for f in ("Europe/Lisbon", "Atlantic/Madeira", "Atlantic/Azores", "")))
ok("sem agency.txt fica como está", C.desvio_de_fuso(zipfile.ZipFile(io.BytesIO(b"PK\x05\x06" + b"\0" * 18)), inv)[0] == 0)
ok("agências misturadas: não mexe", C.desvio_de_fuso(zf("Europe/Lisbon", "Europe/Madrid"), inv)[0] == 0)
sys.exit(1 if erros else 0)
