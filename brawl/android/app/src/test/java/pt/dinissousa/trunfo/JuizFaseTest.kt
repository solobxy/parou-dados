package pt.dinissousa.trunfo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Quem diz a fase: o olho do telemóvel ou o servidor (os casos de 25/12). */
class JuizFaseTest {
    private val nada = listOf(false, false, false)
    private fun so(i: Int) = List(3) { it == i }
    private val minha = Visto(nada, nada, 0 to 2, so(2))              // a minha vez, na linha 2

    @Test fun naMinhaVezNaoFicaEmEspera() {
        val j = JuizFase()
        // com a linha mal lida (0) viu-se o visto do colega 3 vezes; depois a minha linha volta a ser a 2
        val colega = Visto(so(0), nada, 0 to 0, nada)
        for (k in 0..2) { j.viu(colega, 0, k * 100L) }
        assertEquals("pick", j.olho(colega, 0 to 0, 0, 300))
        j.viu(minha, 2, 1_000)
        assertEquals("minha_vez", j.vale(j.olho(minha, 0 to 2, 2, 1_000), "minha_vez"))
    }

    @Test fun oMeuPickFeitoAguentaOPiscarMasExpira() {
        val j = JuizFase()
        val feito = Visto(so(2), nada, 0 to 2, nada)
        j.viu(feito, 2, 0); j.viu(feito, 2, 100)
        j.viu(minha, 2, 600)
        assertEquals("pick", j.olho(minha, 0 to 2, 2, 600))
        j.viu(minha, 2, 3_000)
        assertEquals("minha_vez", j.olho(minha, 0 to 2, 2, 3_000))
    }

    @Test fun nosBansOOlhoNaoMandaEscolher() {
        val j = JuizFase()
        j.viu(minha, 2, 0)                                            // ao voltar de minimizar só se viu 1 caixa branca
        val o = j.olho(minha, 0 to 2, 2, 0)
        assertEquals("minha_vez", o)
        assertNull(j.vale(o, "ban"))
        assertEquals("minha_vez", j.vale(o, "pick"))
    }

    @Test fun aSegundaVezQueOServidorDiscordaGanhaEle() {
        val j = JuizFase()
        val outro = Visto(nada, nada, 0 to 1, so(1))
        fun o(t: Long) = j.olho(outro, 0 to 1, 2, t)
        assertEquals("pick", o(1_000))
        j.servidor("minha_vez", 700, false)                           // captura de antes de o olho ver isto: não conta
        assertEquals("pick", j.vale(o(1_100), "minha_vez"))
        j.servidor("minha_vez", 1_200, false)
        j.servidor("minha_vez", 1_300, true)                          // com a lista por cima também não
        assertEquals("pick", j.vale(o(1_400), "minha_vez"))
        j.servidor("minha_vez", 1_700, false)
        assertNull(j.vale(o(1_800), "minha_vez"))
        // a vez mudou à vista: o olho volta a valer
        assertEquals("minha_vez", j.vale(j.olho(minha, 0 to 2, 2, 2_000), "pick"))
    }
}
