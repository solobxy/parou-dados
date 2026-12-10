package pt.dinissousa.trunfo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Os sons tocam só na passagem de um momento para o seguinte do draft. */
class SonsTest {
    private fun estado(fase: String?, plano: Boolean = false) = EstadoUi(
        captura = Captura.ATIVA,
        resposta = Resposta(leitura = Leitura(draft = fase != null, fase = fase),
            plano = if (plano) Plano(0.5, emptyList(), null) else null),
    )

    @Test fun momentos() {
        assertEquals("ban", Sons.momento(estado("ban")))
        assertEquals("vez", Sons.momento(estado("minha_vez")))
        assertEquals("draft", Sons.momento(estado("pick")))
        assertEquals("plano", Sons.momento(estado("pick", plano = true)))
        assertNull(Sons.momento(EstadoUi(captura = Captura.DESLIGADA)))
    }

    @Test fun sons() {
        assertEquals("vez", Sons.somDe("vez"))
        assertNull(Sons.somDe("draft"))
        assertEquals("vitoria", Sons.somDe("res:vitoria:1"))
        assertEquals("derrota", Sons.somDe("res:derrota:2"))
        assertNull(Sons.somDe(null))
    }
}
