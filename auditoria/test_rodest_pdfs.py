"""Barraqueiro Oeste, Boa Viagem e Ribatejana: quando o site não deixa ler, os PDFs da última vez são convertidos outra vez (com as datas de
hoje), e uma linha não desaparece porque só o PDF dela falhou. As cópias do repositório têm todas as linhas."""
import datetime, os, sys, tempfile, zipfile, csv, io
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rodest
erros = 0


def ok(nome, x, ver=""):
    global erros
    erros += not x
    print("OK     " if x else "FALHOU ", nome, "" if x else ver)


H = datetime.date(2026, 12, 31)
U = [("rb", "901", "A", "https://x/901.pdf"), ("rb", "902", "B", "https://x/902.pdf")]
rodest.time.sleep = lambda s: None
nada = lambda *a, **k: None


def conteudos(fs):
    return [(x[1], open(x[3], "rb").read()) for x in fs]


with tempfile.TemporaryDirectory() as base:
    rodest.COPIAS = base
    rodest.ligacoes = lambda s=None: U
    rodest._get = lambda u: b"%PDF-" + u.encode()
    with tempfile.TemporaryDirectory() as p:
        a = conteudos(rodest.descarregar(p, log=nada, sites=["rb"], hoje=H))
    ok("o site respondeu: 2 PDFs, guardados", len(a) == 2 and len(rodest.pdfs_guardados("rb", H)) == 2)

    def falha(*a, **k):
        raise ValueError("página de espera")
    rodest.ligacoes = falha
    with tempfile.TemporaryDirectory() as p:
        ok("site bloqueado 5 dias depois: os mesmos PDFs", conteudos(rodest.descarregar(p, log=nada, sites=["rb"], hoje=H + datetime.timedelta(5))) == a)
    with tempfile.TemporaryDirectory() as p:
        try:
            rodest.descarregar(p, log=nada, sites=["rb"], hoje=H + datetime.timedelta(40))
            ok("PDFs com 40 dias não servem", False)
        except ValueError:
            ok("PDFs com 40 dias não servem", True)
    rodest.ligacoes = lambda s=None: U
    rodest._get = lambda u: b"%PDF-novo" if "901" in u else falha()
    with tempfile.TemporaryDirectory() as p:
        b = conteudos(rodest.descarregar(p, log=nada, sites=["rb"], hoje=H + datetime.timedelta(1)))
    ok("um PDF falhou: fica o guardado, e o outro é o novo", b == [("901", b"%PDF-novo"), a[1]], b)
    ok("uma leitura com falhas não estraga a cópia", rodest.pdfs_guardados("rb", H)["https://x/901.pdf"][3] == a[0][1])

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "redes")
for site, linhas, paragens in (("bo", 45, 1050), ("bv", 34, 840), ("rb", 25, 435)):
    with zipfile.ZipFile(os.path.join(R, f"rodest_{site}.zip")) as z:
        n = {f: len(list(csv.reader(io.TextIOWrapper(z.open(f), "utf-8-sig")))) - 1 for f in ("routes.txt", "stops.txt")}
    ok(f"cópia {site}: {n}", n["routes.txt"] >= linhas and n["stops.txt"] >= paragens)
print("tudo certo" if not erros else f"{erros} falhas")
sys.exit(1 if erros else 0)
