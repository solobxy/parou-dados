package pt.dinissousa.trunfo

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class HistoricoDraftTest {
    @Test fun primeiraRondaUmaVezPorDraft() {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val dados = JSONObject("""{"mapa_id":12,"primeiro_fim":400,"pronto":true,
            "nossos":[{"brawler":3},{"brawler":1},{"brawler":2}],
            "deles":[{"brawler":6},{"brawler":4},{"brawler":5}],
            "serie":{"jogos":["vitoria","derrota"]}}""")
        val r = resumoDe(dados)!!
        val plano = respostaDe(JSONObject("""{"plano":{"mapa_id":12,"previsao":0.55,
            "parcial":false,"grupo":3,"lidos":6,"linhas":[{"brawler":1},{"brawler":2},{"brawler":3}],
            "rivais_lidos":[4,5,6]}}""")) { it.toString() }.plano!!
        fun guardar(p: Plano) = HistoricoDraft.registar(ctx, "#ABC", p, r, dados)
        assertTrue(guardar(plano)!!.contains("1/1"))
        assertTrue(guardar(plano)!!.contains("1/1"))
        assertNull(guardar(plano.copy(parcial = true)))
        assertNull(guardar(plano.copy(mapaId = 99)))
        assertNull(guardar(plano.copy(rivaisLidos = listOf(4, 5, 7))))
        dados.put("primeiro_fim", 500L)
        assertTrue(guardar(plano)!!.contains("2/2"))
        assertTrue(guardar(plano.copy(cego = true, rivaisLidos = emptyList()))!!.contains("1/1"))
        assertTrue(guardar(plano.copy(grupo = 1))!!.contains("1/1"))
    }
}
