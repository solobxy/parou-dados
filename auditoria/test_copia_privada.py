"""A limpeza do servidor nunca apaga um dia sem a cópia confirmada (servidor/copia_privada.py). Cifra a sério, com age."""
import gzip
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "servidor"))
import copia_privada as C  # noqa: E402


class Srv(C.Servidor):
    """O servidor é uma pasta deste computador"""
    def __init__(self, raiz):
        self.raiz, self.gb = raiz, 13

    def correr(self, comando):
        return subprocess.run(["bash", "-c", comando.replace(C.RAIZ, self.raiz)], check=True, capture_output=True, text=True).stdout

    def livres_gb(self):
        return self.gb

    def tar(self, dia):
        return ["bash", "-c", super_tar(dia).replace(C.RAIZ, self.raiz)]


def super_tar(dia):
    s = C.Servidor("x")
    return s.tar(dia)[-1]


class Rel:
    def __init__(self, pasta):
        self.pasta, self.falha, self.estraga = pasta, set(), set()

    def dias(self):
        return {f[6:16] for f in os.listdir(self.pasta)}

    def enviar(self, dia, f):
        if dia in self.falha:
            raise RuntimeError("sem rede")
        b = open(f, "rb").read()
        open(os.path.join(self.pasta, f"bruto-{dia}.tar.age"), "wb").write(b[:len(b) // 2] if dia in self.estraga else b)

    def baixar(self, dia, pasta):
        return shutil.copy(os.path.join(self.pasta, f"bruto-{dia}.tar.age"), pasta)


@unittest.skipUnless(shutil.which("age"), "sem age")
class Limpeza(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.antes = os.getcwd()
        os.chdir(self.t)
        subprocess.run(["age-keygen", "-o", "chave"], check=True, capture_output=True)
        pub = subprocess.run(["age-keygen", "-y", "chave"], check=True, capture_output=True, text=True).stdout.strip()
        C.destinatarios = lambda: ["-r", pub]
        os.makedirs("s/dias")
        os.makedirs("r")
        self.srv, self.rel = Srv(os.path.join(self.t, "s")), Rel(os.path.join(self.t, "r"))
        for d in ("2026-12-30", "2026-12-31", "2027-01-20", "2027-02-13"):
            os.makedirs(f"s/bruto/{d}")
            for n in ("cm", "unir"):
                with gzip.open(f"s/bruto/{d}/{n}.jsonl.gz", "wb") as f:
                    f.write(os.urandom(50_000) + d.encode())
            open(f"s/dias/{d}.json", "w").write("{}")

    def tearDown(self):
        os.chdir(self.antes)
        shutil.rmtree(self.t)

    def corre(self, hoje="2027-02-14"):
        return C.correr(self.srv, self.rel, hoje, chave="chave")

    def test_copia_o_que_falta_e_so_apaga_o_antigo_conferido(self):
        self.assertEqual(self.corre(), [])
        self.assertEqual(self.rel.dias(), {"2026-12-30", "2026-12-31", "2027-01-20", "2027-02-13"})
        self.assertEqual(self.srv.dias(), ["2026-12-31", "2027-01-20", "2027-02-13"])  # 45 dias antes de 14/02 = 31/12
        self.assertEqual(self.corre("2027-02-14"), [])

    def test_disco_a_acabar_guarda_15_dias(self):
        self.srv.gb = 4
        self.assertEqual(self.corre(), [])
        self.assertEqual(self.srv.dias(), ["2027-02-13"])

    def test_sem_copia_nao_apaga(self):
        self.rel.falha = {"2026-12-30"}
        self.assertEqual(len(self.corre()), 2)
        self.assertIn("2026-12-30", self.srv.dias())

    def test_copia_cortada_nao_apaga(self):
        self.rel.estraga = {"2026-12-30"}
        self.assertTrue(any("não bate certo" in e for e in self.corre()))
        self.assertIn("2026-12-30", self.srv.dias())

    def test_copia_diferente_do_servidor_e_refeita_antes_de_apagar(self):
        self.corre("2027-01-01")
        with gzip.open("s/bruto/2026-12-30/tarde.jsonl.gz", "wb") as f:
            f.write(b"chegou depois")
        self.assertEqual(self.corre(), [])
        self.assertIn("tarde.jsonl.gz", C.somas_da_copia(self.rel, "2026-12-30", "chave"))
        self.assertNotIn("2026-12-30", self.srv.dias())

    def test_sem_resumo_nao_apaga(self):
        os.remove("s/dias/2026-12-30.json")
        self.assertTrue(self.corre())
        self.assertIn("2026-12-30", self.srv.dias())

    def test_copia_antiga_estragada_da_erro(self):
        self.corre()
        open("r/bruto-2026-12-30.tar.age", "wb").write(b"lixo")
        self.assertTrue(any("antiga não abre" in e for e in self.corre()))

    def test_dia_por_comprimir_espera(self):
        open("s/bruto/2027-02-13/x.jsonl", "w").write("{}")
        self.assertEqual(self.corre(), [])
        self.assertNotIn("2027-02-13", self.rel.dias())


if __name__ == "__main__":
    unittest.main()
