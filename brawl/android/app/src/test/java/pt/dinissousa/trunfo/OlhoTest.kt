package pt.dinissousa.trunfo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.nio.ByteBuffer
import kotlin.math.abs

/** O olho no telemóvel: a vez, os vistos e a contagem, com um painel desenhado aqui (nada de capturas reais). */
class OlhoTest {
    private class Tela(val f: Float) {
        val w = (920 * f).toInt()
        val h = (1159 * f).toInt()
        val b: ByteBuffer = ByteBuffer.allocate(w * h * 4)

        fun caixa(y0: Int, y1: Int, x0: Int, x1: Int, cor: Int) {
            for (y in Math.round(y0 * f) until minOf(h, Math.round(y1 * f))) for (x in Math.round(x0 * f) until minOf(w, Math.round(x1 * f))) {
                val i = (y * w + x) * 4
                b.put(i, (cor shr 16).toByte()); b.put(i + 1, (cor shr 8).toByte()); b.put(i + 2, cor.toByte())
            }
        }

        init {
            caixa(133, 787, 0, 900, 0x1450FF); caixa(800, 1159, 0, 860, 0x9B0A00)
            for (x in intArrayOf(190, 412, 622)) caixa(882, 1042, x, x + 160, 0x600000)
        }

        fun caixas(vararg brancas: Boolean) = listOf(845 to 312, 828 to 532, 815 to 747).forEachIndexed { i, (cx, cy) ->
            caixa(cy - 32, cy + 32, cx - 30, cx + 32, if (brancas[i]) 0xFFFFFF else 0x000000)
        }

        fun moldNos(i: Int) {
            val t = intArrayOf(130, 349, 567, 785)
            caixa(t[i] - 4, t[i] + 5, 0, 900, 0xFFFFFF); caixa(t[i + 1] - 5, t[i + 1] + 4, 0, 900, 0xFFFFFF)
        }

        fun moldDeles(i: Int) {
            val x = intArrayOf(190, 412, 622)[i]
            caixa(868, 877, x - 14, x + 180, 0xFFF090)
            caixa(868, 1056, x - 14, x - 6, 0xFFF090); caixa(868, 1056, x + 172, x + 180, 0xFFF090)
        }

        fun vistoNos(i: Int) { val (cx, cy) = listOf(845 to 312, 828 to 532, 815 to 747)[i]; caixa(cy - 34, cy + 24, cx + 6, cx + 75, 0x2BE01A) }
        /** A lista de brawlers a correr por trás do painel, com um cartão verde encostado a cada número. */
        fun listaVerde() = listOf(845 to 312, 828 to 532, 815 to 747).forEach { (cx, cy) -> caixa(cy - 40, cy + 40, cx + 52, cx + 200, 0x2BE01A) }
        fun vistoDeles(i: Int) { val x = intArrayOf(190, 412, 622)[i]; caixa(995, 1035, x + 155, x + 195, 0x2BE01A) }
        fun ver() = Olho.ver(Quadro(b, w * 4, 4, 0, 0, w, h), Geo(f, 0f, 0f))
    }

    @Test fun deQuemEAVez() {
        for (f in floatArrayOf(1f, 0.466f, 0.39f, 0.26f)) {
            // Layer Cake, 23/12: 5.º pick, deles; eu sou o 6.º e ainda não é a minha vez
            val t = Tela(f).apply { caixas(false, false, false); vistoNos(0); vistoNos(1); vistoDeles(0); vistoDeles(1); moldDeles(2) }
            assertEquals("f=$f", Visto(listOf(true, true, false), listOf(true, true, false), 1 to 2, listOf(false, false, false)), t.ver())
            val m = Tela(f).apply { caixas(false, true, false); moldNos(1); vistoNos(0) }.ver()!!
            assertEquals(0 to 1, m.moldura); assertFalse(m.bans); assertEquals(listOf(true, false, false), m.nos)
            val b = Tela(f).apply { caixas(true, true, true); moldNos(2) }.ver()!!
            assertTrue(b.bans); assertEquals(0 to 2, b.moldura)
            // 24/12: ao correr a lista, os cartões verdes contavam como o visto do meu pick
            val l = Tela(f).apply { listaVerde(); caixas(false, true, false); moldNos(1); vistoNos(0) }.ver()!!
            assertEquals("lista f=$f", listOf(true, false, false), l.nos); assertTrue(l.caixas[1])
        }
        assertNull(Olho.ver(Quadro(ByteBuffer.allocate(400 * 540 * 4), 1600, 4, 0, 0, 400, 540), Geo(0.466f, 0f, 0f)))
    }

    /** O relógio do jogo: cada número, em vários tamanhos, com a moeda ao lado, sobre preto e sobre o vermelho do fim. */
    @Test fun relogioDoJogo() {
        val pontos = ModelosRelogio.PONTOS.split('/').map { t ->
            val o = StringBuilder(); var i = 0
            while (i < t.length) if (t[i] == '.' || t[i] == '*') { repeat(Character.digit(t[i + 1], 36)) { o.append(if (t[i] == '.') '0' else 'f') }; i += 2 } else o.append(t[i++])
            o.toString()
        }
        assertEquals(31, pontos.size)
        for (f in floatArrayOf(1f, 0.466f, 0.39f, 0.35f)) for (fundo in intArrayOf(0, 0x3C0000, 0x9B0000)) for (n in 0..30) {
            val t = Tela(f); t.caixa(0, 128, 0, 920, fundo); t.caixa(57, 107, 725, 776, 0xF5AA28)
            val soma = FloatArray(t.w * t.h); val conta = IntArray(t.w * t.h)          // média do desenho em cada píxel
            for (y in 57 * 8 until 107 * 8) for (x in 787 * 8 until 923 * 8) {
                val i = (y / 8f * f).toInt() * t.w + (x / 8f * f).toInt()
                val l = Math.floorDiv(((y / 8f - 58) / 2.4f * 100).toInt(), 100); val c = Math.floorDiv(((x / 8f - 788) / 2.4f * 100).toInt(), 100)
                if (l in 0..19 && c in 0..55 && y >= 58 * 8 && x >= 788 * 8) soma[i] += Character.digit(pontos[n][l * 56 + c], 16) / 15f
                conta[i]++
            }
            for (i in soma.indices) if (conta[i] > 0) {
                val a = soma[i] / conta[i]; val fr = fundo shr 16
                t.b.put(i * 4, (fr + (255 - fr) * a).toInt().toByte()); t.b.put(i * 4 + 1, (255 * a).toInt().toByte()); t.b.put(i * 4 + 2, 0)
            }
            assertEquals("f=$f fundo=$fundo", n, Olho.relogio(Quadro(t.b, t.w * 4, 4, 0, 0, t.w, t.h), Geo(f, 0f, 0f)))
        }
        val vazia = Tela(0.4f)
        assertNull(Olho.relogio(Quadro(vazia.b, vazia.w * 4, 4, 0, 0, vazia.w, vazia.h), Geo(0.4f, 0f, 0f)))
    }

    @Test fun cadaPickDizSeUmaVez() {
        val n = Narrador()
        val nada = List(3) { false }
        val c = List(3) { false }
        val livre = Visto(nada, nada, 1 to 0, c)
        val um = Visto(nada, listOf(true, false, false), 0 to 0, c)
        val vazio = listOf<Int?>(null, null, null)
        assertEquals(emptyList<Int>(), n.resposta(vazio, vazio, nada, nada, 0))
        n.olhar(livre, 10) { _, _ -> 7 }
        assertEquals(emptyList<Int>(), n.olhar(um, 100) { _, _ -> 7 }.first)       // 1.ª captura com o visto: espera pela 2.ª
        assertEquals(listOf(7), n.olhar(um, 190) { _, _ -> 7 }.first)
        assertEquals(0 to 0, n.vez())
        assertEquals(emptyList<Int>(), n.olhar(um, 280) { _, _ -> 7 }.first)
        assertEquals(emptyList<Int>(), n.resposta(vazio, listOf(7, null, null), nada, listOf(true, false, false), 600))
        // trancou sem se saber quem é: pede ao servidor e diz-se quando ele responder
        val dois = Visto(listOf(true, false, false), listOf(true, false, false), 0 to 1, c)
        n.olhar(dois, 1000) { _, _ -> null }
        assertTrue(n.olhar(dois, 1090) { _, _ -> null }.second)
        assertEquals(listOf(9), n.resposta(listOf(9, null, null), listOf(7, null, null), listOf(true, false, false), listOf(true, false, false), 1500))
        // ligar o Trunfo a meio do draft não diz os picks antigos todos de seguida
        n.recomecar()
        assertEquals(emptyList<Int>(), n.resposta(listOf(9, null, null), listOf(7, null, null), listOf(true, false, false), listOf(true, false, false), 2000))
    }

    @Test fun contagemAcertaNoRelogio() {
        val rnd = java.util.Random(4)
        repeat(50) {
            val zero = 100_000L + rnd.nextInt(1000)
            val c = Contagem()
            c.amostra(zero - 26_000, 1)                       // o relógio do turno anterior
            var t = zero - 19_800L
            while (t < zero - 3_200) {
                val s = Math.ceil((zero - t) / 1000.0).toInt()
                c.amostra(t, if (rnd.nextInt(25) == 0) 1 else s)       // de vez em quando um número mal lido
                t += 300 + rnd.nextInt(350)
            }
            val q = c.quando(3)
            assertNotNull(q)
            // o jogo passa a mostrar 3 quando faltam 3 s
            assertTrue("erro ${q!! - (zero - 3_000)}", abs(q - (zero - 3_000)) < 160)
        }
    }

    /** Só no computador de quem desenvolve: capturas reais em bruto (nunca vão para o repositório). */
    @Test fun capturasLocais() {
        val pasta = System.getenv("TRUNFO_CAPTURAS")?.let(::File) ?: return
        for (m in pasta.listFiles()!!.filter { it.extension == "txt" }.sorted()) {
            val (w, h, f, dx, dy) = m.readText().trim().split(" ")
            val b = ByteBuffer.wrap(File(m.path.removeSuffix("txt") + "rgba").readBytes())
            val q = Quadro(b, w.toInt() * 4, 4, 0, 0, w.toInt(), h.toInt())
            val g = Geo(f.toFloat(), dx.toFloat(), dy.toFloat())
            val t = System.nanoTime()
            val v = Olho.ver(q, g)
            val ms = (System.nanoTime() - t) / 1e6
            println("OLHO ${m.nameWithoutExtension} ${v?.nos?.map { if (it) 1 else 0 }} ${v?.deles?.map { if (it) 1 else 0 }} ${v?.moldura} ${v?.caixas?.map { if (it) 1 else 0 }} ${"%.1f".format(ms)}")
        }
    }
}
