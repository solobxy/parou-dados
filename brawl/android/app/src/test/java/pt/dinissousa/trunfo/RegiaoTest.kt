package pt.dinissousa.trunfo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

/** Deteção do ecrã dividido: nunca muda nada com o jogo no ecrã inteiro; com o jogo numa metade, encontra-o. */
class RegiaoTest {
    private val r = Random(3)

    private fun jogo(w: Int, h: Int): IntArray {
        val a = IntArray(w * h)
        for (y in 0 until h) for (x in 0 until w) {
            val v = ((x * 7 + y * 3) % 200) + 30
            a[y * w + x] = (0xFF shl 24) or (v shl 16) or (((v * 3) % 255) shl 8) or (255 - v)
        }
        repeat(25) {
            val x0 = r.nextInt(w); val y0 = r.nextInt(h); val ww = r.nextInt(1, w / 6); val hh = r.nextInt(1, h / 4)
            for (y in y0 until minOf(h, y0 + hh)) for (x in x0 until minOf(w, x0 + ww)) a[y * w + x] = 0xFF050505.toInt()
        }
        return a
    }
    private fun app(w: Int, h: Int) = IntArray(w * h) { i -> if ((i / w) % 9 == 0) 0xFF333333.toInt() else 0xFFF5F5F5.toInt() }
    private fun video(w: Int, h: Int): IntArray {
        val a = IntArray(w * h) { 0xFF000000.toInt() }
        val vh = (w / 1.78f).toInt(); val y0 = (h - vh) / 2
        for (y in y0 until y0 + vh) for (x in 0 until w) a[y * w + x] = 0xFF8040A0.toInt()
        return a
    }
    private fun colar(d: IntArray, dw: Int, s: IntArray, sw: Int, sh: Int, ox: Int, oy: Int) {
        for (y in 0 until sh) for (x in 0 until sw) d[(oy + y) * dw + ox + x] = s[y * sw + x]
    }
    private fun metadeJogo(w: Int, h: Int): IntArray {
        val a = IntArray(w * h) { 0xFF000000.toInt() }
        val gh = w / 2
        colar(a, w, jogo(w, gh), w, gh, 0, (h - gh) / 2)
        return a
    }
    private fun ecra(w: Int, h: Int) = IntArray(w * h) { 0xFF000000.toInt() }

    @Test fun ecraInteiroNuncaMuda() {
        repeat(200) {
            val w = r.nextInt(120, 220); val h = (w / r.nextDouble(1.6, 2.3)).toInt()
            assertTrue(Regiao.detetar(jogo(w, h), w, h).isEmpty())
        }
    }

    @Test fun jogoAEsquerda() {
        val a = ecra(200, 125); colar(a, 200, metadeJogo(98, 125), 98, 125, 0, 0); colar(a, 200, app(98, 125), 98, 125, 102, 0)
        val res = Regiao.detetar(a, 200, 125)
        assertEquals(1, res.size)
        assertTrue(res[0][0] < 0.05f && res[0][2] in 0.45f..0.5f && res[0][1] > 0.2f)
    }

    @Test fun jogoADireita() {
        val a = ecra(200, 125); colar(a, 200, app(98, 125), 98, 125, 0, 0); colar(a, 200, metadeJogo(98, 125), 98, 125, 102, 0)
        val res = Regiao.detetar(a, 200, 125)
        assertEquals(1, res.size)
        assertTrue(res[0][0] > 0.5f)
    }

    @Test fun jogoEVideoDuasCandidatas() {
        val a = ecra(200, 125); colar(a, 200, metadeJogo(98, 125), 98, 125, 0, 0); colar(a, 200, video(98, 125), 98, 125, 102, 0)
        assertEquals(2, Regiao.detetar(a, 200, 125).size)
    }

    @Test fun emCimaEmBaixo() {
        val a = ecra(90, 200); colar(a, 90, jogo(90, 45), 90, 45, 0, 25); colar(a, 90, app(90, 96), 90, 96, 0, 104)
        val res = Regiao.detetar(a, 90, 200)
        assertEquals(1, res.size)
        assertTrue(res[0][3] < 0.55f)
    }

    @Test fun colunaPretaQueNaoAtravessa() {
        val a = jogo(200, 100)
        for (y in 0 until 90) for (x in 95..100) a[y * 200 + x] = 0xFF000000.toInt()
        assertTrue(Regiao.detetar(a, 200, 100).isEmpty())
    }
}
