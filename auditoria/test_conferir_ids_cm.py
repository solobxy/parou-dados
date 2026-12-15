"""O GTFS da Carris Metropolitana renumerou ~5000 paragens (360005, legacy_ids=060005) e a app usa os ids da API
(060005). A conferência das horas tem de pedir à app o id que ela conhece, senão conta tudo como «em falta»."""
import os
import sys
import tempfile

sys.argv = [sys.argv[0], tempfile.mkdtemp()]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conferir_horarios as ch  # noqa: E402


def test_renumerada_usa_o_id_da_api():
    assert ch.id_cm("360005", {"360005": ["060005"]}, {"060005", "110113"}) == "060005"


def test_id_igual_fica():
    assert ch.id_cm("110113", {}, {"060005", "110113"}) == "110113"
    assert ch.id_cm("110113", {"110113": ["010113"]}, {"110113"}) == "110113"


def test_sem_par_na_api_fica_de_fora():
    assert ch.id_cm("999999", {"999999": ["099999"]}, {"060005"}) is None


def test_api_em_baixo_prefere_o_antigo():
    assert ch.id_cm("360005", {"360005": ["060005"]}, None) == "060005"
    assert ch.id_cm("110113", {}, None) == "110113"


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("OK", n)
