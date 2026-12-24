package pt.dinissousa.trunfo

/**
 * Onde está o jogo dentro da captura. Com o ecrã inteiro devolve uma lista vazia (usa-se a captura toda, como
 * sempre). Com o ecrã dividido (o Brawl Stars numa metade, outra app na outra) a captura tem as duas apps e uma
 * barra escura entre elas: o jogo fica numa das metades, encolhido e com faixas pretas (o jogo é sempre deitado).
 * Devolve as zonas candidatas (no máximo 2), em frações da captura: [x0, y0, x1, y1].
 *
 * Só conta como divisão uma faixa quase toda preta que atravessa o ecrã de ponta a ponta, longe das margens,
 * e só fica como candidata uma metade cujo conteúdo (sem as faixas pretas) seja deitado como o jogo.
 * Pura (sem Android) para se poder testar na JVM.
 */
object Regiao {
    private const val ESCURO = 26          // luminância (0-255) abaixo da qual um píxel conta como preto
    private const val BARRA = 0.96f        // fração de píxeis pretos para uma coluna/linha ser divisória
    private const val FAIXA = 0.98f        // fração de pretos para uma coluna/linha ser faixa (letterbox: preto puro)
    const val DEITADO = 1.45f              // largura/altura a partir da qual o conteúdo é o jogo com faixas pretas

    private fun escuro(p: Int): Boolean {
        val r = (p shr 16) and 0xFF
        val g = (p shr 8) and 0xFF
        val b = p and 0xFF
        return (r * 3 + g * 6 + b) / 10 < ESCURO
    }

    fun detetar(px: IntArray, w: Int, h: Int): List<FloatArray> {
        if (w < 16 || h < 16 || px.size < w * h) return emptyList()
        val colPretos = IntArray(w)
        val linPretos = IntArray(h)
        for (y in 0 until h) {
            val o = y * w
            for (x in 0 until w) if (escuro(px[o + x])) { colPretos[x]++; linPretos[y]++ }
        }
        val achados = ArrayList<Pair<FloatArray, Boolean>>()
        // ecrã deitado: só lado a lado (divisória vertical); ao alto: só uma em cima da outra. Assim uma linha
        // preta de ponta a ponta no próprio jogo deitado (vista numa captura real do draft) nunca conta
        if (w >= h) {
            val dv = divisoria(colPretos, h, w)
            if (dv != null) {
                for ((a, b) in listOf(0 to dv.first, dv.second + 1 to w)) {
                    conteudo(px, w, h, a, b, 0, h)?.let { achados += it }
                }
            }
        } else {
            val dh = divisoria(linPretos, w, h)
            if (dh != null) {
                for ((a, b) in listOf(0 to dh.first, dh.second + 1 to h)) {
                    conteudo(px, w, h, 0, w, a, b)?.let { achados += it }
                }
            }
        }
        // uma metade com o jogo deitado e faixas pretas é o jogo de certeza; só sem nenhuma assim é que contam as
        // metades esticadas (aí pode ser o jogo ou a outra app: a app experimenta as duas)
        val fortes = achados.filter { it.second }.map { it.first }
        val out = ArrayList(if (fortes.isNotEmpty()) fortes else achados.map { it.first })
        if (out.size > 1) out.sortByDescending { (it[2] - it[0]) * w * (it[3] - it[1]) * h }
        return out
    }

    private fun vermelho(p: Int): Boolean {
        val r = (p shr 16) and 0xFF; val g = (p shr 8) and 0xFF; val b = p and 0xFF
        return r in 80..215 && g < 55 && b < 55 && r - maxOf(g, b) > 60
    }

    private fun azul(p: Int): Boolean {
        val r = (p shr 16) and 0xFF; val g = (p shr 8) and 0xFF; val b = p and 0xFF
        return b > 140 && b - r > 70 && b - g > 50
    }

    /**
     * O painel do draft, esteja onde estiver (janela flutuante de qualquer tamanho, metade do ecrã, teclado aberto):
     * o vermelho deles, com o azul nosso por cima. Devolve a zona do jogo a partir dele, em frações do ecrã, ou null
     * se não se vê. Só tem de ser aproximada: o servidor acerta-a pelo "VS". Medidas do draft em unidades de 1159 de
     * altura: o vermelho começa a 804 do topo e tem 742 de largura.
     * Até 24/12 uma janela com menos de ~65 % do ecrã nunca era lida, e maior só em alguns sítios.
     */
    fun painel(px: IntArray, w: Int, h: Int): FloatArray? {
        if (w < 16 || h < 16 || px.size < w * h) return null
        val visto = BooleanArray(w * h)
        val fila = IntArray(w * h)
        var melhor: FloatArray? = null
        var area = 0
        for (o in 0 until w * h) {
            if (visto[o] || !vermelho(px[o])) continue
            var a = 0; var b = 0
            fila[b++] = o; visto[o] = true
            var x0 = w; var x1 = 0; var y0 = h; var y1 = 0
            while (a < b) {
                val q = fila[a++]; val x = q % w; val y = q / w
                if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y
                if (x > 0 && !visto[q - 1] && vermelho(px[q - 1])) { visto[q - 1] = true; fila[b++] = q - 1 }
                if (x < w - 1 && !visto[q + 1] && vermelho(px[q + 1])) { visto[q + 1] = true; fila[b++] = q + 1 }
                if (y > 0 && !visto[q - w] && vermelho(px[q - w])) { visto[q - w] = true; fila[b++] = q - w }
                if (y < h - 1 && !visto[q + w] && vermelho(px[q + w])) { visto[q + w] = true; fila[b++] = q + w }
            }
            val lw = x1 - x0 + 1; val lh = y1 - y0 + 1
            if (b <= area || lw < 9 || lh < 5 || b < lw * lh * 0.35f || lh.toFloat() / lw !in 0.2f..1f) continue
            val f = lw / 742f
            val topo = y0 - 804 * f
            if (topo < -0.06f * h) continue
            // o azul das nossas 3 linhas por cima, à mesma largura
            var az = 0; var n = 0
            for (y in maxOf(0, (y0 - 650 * f).toInt()) until (y0 - 20 * f).toInt()) for (x in x0..x1) { n++; if (azul(px[y * w + x])) az++ }
            if (n == 0 || az < n * 0.35f) continue
            area = b
            val fim = maxOf((y1 + 1).toFloat(), topo + 1159 * f)
            melhor = floatArrayOf(
                ((x0 - 30 * f) / w).coerceIn(0f, 1f), ((topo - 30 * f) / h).coerceIn(0f, 1f),
                minOf(1f, (x0 - 30 * f + 1.33f * (fim - topo)) / w), minOf(1f, (fim + 10 * f) / h))
        }
        return melhor
    }

    /** A zona ocupa o ecrã quase todo: não há janela nenhuma, lê-se a captura inteira como sempre. */
    fun inteira(z: FloatArray): Boolean = z[0] < 0.04f && z[1] < 0.06f && z[3] - z[1] > 0.84f

    /** A zona z já está bem dentro de r (não vale a pena trocar o recorte). */
    fun serve(r: FloatArray, z: FloatArray): Boolean =
        z[0] >= r[0] - 0.03f && z[1] >= r[1] - 0.03f && z[3] <= r[3] + 0.06f && (z[3] - z[1]) >= (r[3] - r[1]) * 0.8f &&
            z[0] - r[0] < (r[3] - r[1]) * 0.12f

    /** A barra divisória: colunas (ou linhas) seguidas quase todas pretas, com conteúdo dos dois lados. */
    private fun divisoria(pretos: IntArray, comprimento: Int, n: Int): Pair<Int, Int>? {
        val lim = (comprimento * BARRA).toInt()
        var melhor: Pair<Int, Int>? = null
        var i = 0
        while (i < n) {
            if (pretos[i] >= lim) {
                var j = i
                while (j + 1 < n && pretos[j + 1] >= lim) j++
                // pode ser larga (as faixas pretas do jogo encostadas à barra juntam-se a ela), mas não pode tocar
                // nas pontas (isso são faixas do próprio ecrã) e tem de deixar dos dois lados pelo menos 15 %
                val meio = (i + j) / 2f / n
                if (i > 0 && j < n - 1 && i >= n * 0.15f && j <= n * 0.85f && meio in 0.15f..0.85f) {
                    if (melhor == null || kotlin.math.abs(meio - 0.5f) <
                        kotlin.math.abs((melhor.first + melhor.second) / 2f / n - 0.5f)) melhor = i to j
                }
                i = j + 1
            } else i++
        }
        return melhor
    }

    /** O retângulo com conteúdo (sem faixas pretas) dentro de [x0,x1) x [y0,y1), se for deitado como o jogo. */
    private fun conteudo(px: IntArray, w: Int, h: Int, x0: Int, x1: Int, y0: Int, y1: Int): Pair<FloatArray, Boolean>? {
        val lw = x1 - x0
        val lh = y1 - y0
        if (lw < 8 || lh < 8) return null
        fun colPreta(x: Int): Boolean {
            var n = 0
            for (y in y0 until y1) if (escuro(px[y * w + x])) n++
            return n >= lh * FAIXA
        }
        fun linPreta(y: Int): Boolean {
            var n = 0
            val o = y * w
            for (x in x0 until x1) if (escuro(px[o + x])) n++
            return n >= lw * FAIXA
        }
        var a = x0; var b = x1 - 1; var c = y0; var d = y1 - 1
        while (a < b && colPreta(a)) a++
        while (b > a && colPreta(b)) b--
        while (c < d && linPreta(c)) c++
        while (d > c && linPreta(d)) d--
        val cw = b - a + 1
        val ch = d - c + 1
        if (cw < lw * 0.5f || ch < 8) return null
        if (cw.toFloat() / ch >= DEITADO) {
            return floatArrayOf(a.toFloat() / w, c.toFloat() / h, (b + 1).toFloat() / w, (d + 1).toFloat() / h) to true
        }
        // metade mais alta do que larga sem faixas pretas: o Brawl Stars estica-se para a ocupar e põe o draft em
        // cima, com o tamanho que teria num ecrã com a largura desta metade (visto no tablet do Dinis a 10/12).
        // A zona do jogo é então a largura da metade por (largura / formato do ecrã) de altura, a partir de cima;
        // com 10 % de folga, o "VS" deu 0,98 (antes, com o ecrã inteiro, 0,56: o draft nunca era visto)
        if (cw < w * 0.4f) return null
        val formato = w.toFloat() / h
        val alt = minOf(ch, (cw / formato * 1.1f).toInt())
        return floatArrayOf(a.toFloat() / w, c.toFloat() / h, (b + 1).toFloat() / w, (c + alt).toFloat() / h) to false
    }
}
