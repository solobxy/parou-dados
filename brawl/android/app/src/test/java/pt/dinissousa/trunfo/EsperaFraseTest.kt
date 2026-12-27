package pt.dinissousa.trunfo

import org.junit.Assert.assertEquals
import org.junit.Test

/** As frases do cartão não piscam: cada uma fica à vista o tempo de se ler (27/12). */
class EsperaFraseTest {
    @Test fun acabadaDeAparecerFicaOTempoTodo() = assertEquals(2_200L, esperaFrase(0))
    @Test fun aMeioEsperaSoOQueFalta() = assertEquals(700L, esperaFrase(1_500))
    @Test fun jaLidaTrocaQuaseLogoMasNaoPorUmaLeituraSolta() = assertEquals(300L, esperaFrase(60_000))
}
