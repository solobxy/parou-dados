package pt.dinissousa.trunfo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.ByteBuffer

class EspreitaTest {
    /** Ecrã inteiro: 2400x1080 numa captura de 1200x540; vai a parte esquerda (712 px). */
    @Test
    fun cartaoNasMedidasDaImagemEnviada() {
        assertEquals("310,80,60,100", Espreita.tapa(intArrayOf(620, 160, 120, 200), 2400, 1080, 1200, 540, intArrayOf(0, 0, 712, 540)))
        // com o jogo numa janela, conta a partir do canto da janela, e só a parte que lá está dentro
        assertEquals("10,0,60,60", Espreita.tapa(intArrayOf(620, 160, 120, 200), 2400, 1080, 1200, 540, intArrayOf(300, 120, 400, 300)))
        // fora da parte enviada: não tapa nada
        assertNull(Espreita.tapa(intArrayOf(1800, 160, 120, 200), 2400, 1080, 1200, 540, intArrayOf(0, 0, 712, 540)))
        assertNull(Espreita.tapa(intArrayOf(0, 0, 0, 0), 2400, 1080, 1200, 540, intArrayOf(0, 0, 712, 540)))
    }

    private fun ecra(cor: (Int, Int) -> IntArray): ByteBuffer = ByteBuffer.allocateDirect(200 * 100 * 4).also { b ->
        for (y in 0 until 100) for (x in 0 until 200) { cor(x, y).forEach { b.put(it.toByte()) }; b.put(-1) }
    }

    /** Só se usa a imagem em que o cartão já não está; o relógio dele a andar não conta como ter saído. */
    @Test
    fun soUsaAImagemSemOCartao() {
        val r = intArrayOf(40, 20, 80, 60)
        val cartao = intArrayOf(12, 16, 26); val jogo = intArrayOf(30, 80, 210)
        fun a(b: ByteBuffer) = Espreita.amostra(b, 800, 4, 200, 100, r)
        val antes = a(ecra { _, _ -> cartao })
        assertFalse(Espreita.saiu(antes, a(ecra { _, _ -> cartao })))
        assertFalse(Espreita.saiu(antes, a(ecra { x, y -> if (x in 40..60 && y in 20..35) intArrayOf(255, 110, 130) else cartao })))
        assertTrue(Espreita.saiu(antes, a(ecra { _, _ -> jogo })))
        // metade por cima do cabeçalho preto do jogo: na mesma
        assertTrue(Espreita.saiu(antes, a(ecra { _, y -> if (y < 50) intArrayOf(0, 0, 0) else jogo })))
    }
}
