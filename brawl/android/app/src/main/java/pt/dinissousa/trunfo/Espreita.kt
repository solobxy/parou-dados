package pt.dinissousa.trunfo

import java.nio.ByteBuffer
import kotlin.math.abs

/**
 * A captura do Android apanha também o cartão do Trunfo, por cima do jogo: o que ele tapar não se vê. (25/12: o Dinis baniu
 * o Bo, o cartão estava em cima do ícone do ban dele e o Trunfo não soube.) Quando falta saber alguma coisa que está por
 * baixo, o cartão fica invisível só para uma imagem, ~0,1 s.
 */
object Espreita {
    const val MINIMO_MS = 45L          // antes disto a imagem ainda pode ser a de quando o cartão estava à vista
    const val DESISTE_MS = 260L

    /** O cartão (px do ecrã) nas medidas da parte da captura que vai para o servidor: "x,y,largura,altura", ou null se
     *  não toca nela. zona: [x, y, largura, altura] dessa parte dentro da captura. */
    fun tapa(cartao: IntArray, ecraW: Int, ecraH: Int, capW: Int, capH: Int, zona: IntArray): String? {
        val r = naCaptura(cartao, ecraW, ecraH, capW, capH) ?: return null
        val x0 = maxOf(r[0] - zona[0], 0)
        val y0 = maxOf(r[1] - zona[1], 0)
        val x1 = minOf(r[0] + r[2] - zona[0], zona[2])
        val y1 = minOf(r[1] + r[3] - zona[1], zona[3])
        return if (x1 - x0 < 2 || y1 - y0 < 2) null else "$x0,$y0,${x1 - x0},${y1 - y0}"
    }

    /** O cartão nas medidas da captura inteira. */
    fun naCaptura(cartao: IntArray, ecraW: Int, ecraH: Int, capW: Int, capH: Int): IntArray? {
        if (ecraW <= 0 || ecraH <= 0 || cartao[2] <= 0 || cartao[3] <= 0) return null
        val ex = capW.toFloat() / ecraW
        val ey = capH.toFloat() / ecraH
        return intArrayOf((cartao[0] * ex).toInt(), (cartao[1] * ey).toInt(), (cartao[2] * ex).toInt(), (cartao[3] * ey).toInt())
    }

    /** 48 pontos (8 x 6) dentro do cartão: as cores do que lá se vê. */
    fun amostra(b: ByteBuffer, linha: Int, pixel: Int, capW: Int, capH: Int, r: IntArray): IntArray {
        val s = IntArray(144)
        var k = 0
        for (j in 0 until 6) for (i in 0 until 8) {
            val x = (r[0] + r[2] * (2 * i + 1) / 16).coerceIn(0, capW - 1)
            val y = (r[1] + r[3] * (2 * j + 1) / 12).coerceIn(0, capH - 1)
            val p = y * linha + x * pixel
            for (c in 0 until 3) s[k++] = b.get(p + c).toInt() and 255
        }
        return s
    }

    /** O cartão já não está nesta imagem? (8 dos 48 pontos mudaram bem de cor; o relógio dele a andar muda 2 ou 3) */
    fun saiu(antes: IntArray, agora: IntArray): Boolean {
        var n = 0
        for (i in 0 until 48) if ((0 until 3).sumOf { abs(antes[i * 3 + it] - agora[i * 3 + it]) } > 45) n++
        return n >= 8
    }
}
