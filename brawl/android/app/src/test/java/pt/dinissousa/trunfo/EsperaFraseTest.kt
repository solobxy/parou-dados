package pt.dinissousa.trunfo

import org.junit.Assert.assertEquals
import org.junit.Test

/** As frases do cartão não piscam: cada uma fica à vista o tempo de se ler (27/12). */
class EsperaFraseTest {
    @Test fun acabadaDeAparecerFicaOTempoTodo() = assertEquals(2_200L, esperaFrase(0))
    @Test fun aMeioEsperaSoOQueFalta() = assertEquals(700L, esperaFrase(1_500))
    @Test fun jaLidaTrocaQuaseLogoMasNaoPorUmaLeituraSolta() = assertEquals(300L, esperaFrase(60_000))
}

class RitmoLeituraTest {
    @Test fun rajadasSemBloquearOServidor() {
        val ritmo = RitmoLeitura()
        var t = 0L
        val tempos = (0..1000).map {
            t += ritmo.reservar(t)
            val envio = t
            t += 45L
            envio
        }
        assertEquals(450L, tempos[10])
        check(tempos.indices.drop(240).all { tempos[it] - tempos[it - 240] >= 60000L })
        assertEquals(0L, ritmo.reservar(t + 10000L))
    }
}
