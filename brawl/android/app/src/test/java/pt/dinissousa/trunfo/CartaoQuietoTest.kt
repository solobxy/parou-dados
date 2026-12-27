package pt.dinissousa.trunfo

import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.unit.IntSize
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** 27/12: "o texto pisca muito, muda de tamanho". O cartão fica quieto enquanto o que se lê vai mudando. */
@RunWith(RobolectricTestRunner::class)
@org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)          // mede o texto a sério
@Config(sdk = [34], qualifiers = "w1200dp-h800dp-land-hdpi")
class CartaoQuietoTest {
    @get:Rule val compose = createComposeRule()
    private val curta = "Banidos: Mico."
    private val longa = "Eles: Gale (49% aqui). Ganha ao vosso El Primo e ao vosso Rico, e quase todos os que ainda podem escolher perdem com ele neste mapa."

    private fun com(texto: String?, amigo: Boolean = false): EstadoUi {
        val e = (if (amigo) Exemplos.amigoEscolhe else Exemplos.vezDosOutros).copy(expandido = false)
        val r = e.resposta!!
        return if (texto == null) e else e.copy(resposta = r.copy(amigoAgora = null,
            comentarios = listOf(Comentario(texto.take(12), texto, "bom", null))))
    }

    @Test fun oCartaoNaoMudaDeTamanhoNemPiscaEntreFrases() {
        val ctx = ApplicationProvider.getApplicationContext<android.content.Context>()
        if (Brawlers.nomes.isEmpty()) Brawlers.carregarNomes(ctx)
        val estado = mutableStateOf(com(curta))
        val tamanhos = mutableListOf<IntSize>()
        compose.mainClock.autoAdvance = false
        compose.setContent { Box(Modifier.onSizeChanged { tamanhos.add(it) }) { Overlay(estado.value, {}, {}, {}, { _, _ -> }, {}) } }
        compose.mainClock.advanceTimeBy(1_500)
        tamanhos.clear()
        var trocas = 0
        var vista = curta
        // durante 6 s, de meio em meio segundo, a leitura muda de ideias; depois fica na longa
        for (k in 0 until 16) {
            estado.value = if (k < 12 && k % 2 == 1 || k >= 12) com(longa) else com(curta)
            repeat(5) {
                compose.mainClock.advanceTimeBy(100)
                val v = listOf(curta, longa).filter { compose.onAllNodesWithText(it).fetchSemanticsNodes().isNotEmpty() }
                if (k < 11 && v.size == 1 && v[0] != vista) { trocas++; vista = v[0] }
            }
        }
        compose.mainClock.advanceTimeBy(3_000)
        println("QUIETO tamanhos=${tamanhos.distinct().size} mudancas=${tamanhos.size} trocas=$trocas")
        assertEquals("o cartão mudou de tamanho: $tamanhos", 0, tamanhos.size)
        assertEquals("frases a piscar", 0, trocas)
        assertEquals("a frase nova acaba por aparecer", 1, compose.onAllNodesWithText(longa).fetchSemanticsNodes().size)
        estado.value = com(null, amigo = true)
        compose.mainClock.advanceTimeBy(4_000)
        assertEquals("com a sugestão a um amigo: $tamanhos", 0, tamanhos.size)
    }
}
