package pt.dinissousa.trunfo

import java.nio.ByteBuffer
import kotlin.math.abs
import kotlin.math.max

/**
 * O olho do Trunfo no próprio telemóvel: durante o draft (nunca na partida) olha ~10 vezes por segundo só para meia
 * dúzia de sítios do painel e vê, sem servidor, de quem é a vez (a moldura branca do jogo) e que picks já têm o visto
 * verde. O servidor diz onde está o painel (geo) e que brawler é cada um; o momento vem daqui. Assim "É a tua vez" e o
 * nome de quem trancou não esperam pela ida e volta à internet (0,3 a 1 s).
 * As contas são as mesmas do servidor (visao.py): as coordenadas são as do ecrã de referência, com 1159 px de altura.
 * Puro (sem Android) para se testar na JVM.
 */
class Geo(val f: Float, val dx: Float, val dy: Float) {
    companion object {
        /** f = escala; (x, y) = canto do emblema "VS" na captura enviada. */
        fun do_(f: Float, x: Float, y: Float) = Geo(f, x - 440f * f, y - 775f * f)
    }
}

/** Uma captura (ou a parte dela onde está o jogo), lida diretamente do buffer: não copia a imagem. */
class Quadro(private val buf: ByteBuffer, private val linha: Int, private val passo: Int,
             private val ox: Int, private val oy: Int, val w: Int, val h: Int) {
    /** 0xRRGGBB */
    fun px(x: Int, y: Int): Int {
        val i = (oy + y) * linha + (ox + x) * passo
        return ((buf.get(i).toInt() and 255) shl 16) or ((buf.get(i + 1).toInt() and 255) shl 8) or (buf.get(i + 2).toInt() and 255)
    }
}

data class Visto(
    val nos: List<Boolean>, val deles: List<Boolean>,
    val moldura: Pair<Int, Int>?,         // (0 = nós, 1 = eles) e a linha ou o quadrado
    val caixas: List<Boolean>,            // caixa do número branca, nas nossas 3 linhas
) {
    /** Nos bans as 3 caixas estão brancas e a moldura está na minha linha. */
    val bans get() = caixas.indices.count { caixas[it] } >= 2
}

object Olho {
    private val LINHAS_Y = intArrayOf(132, 352, 572)
    private val QUAD_X = intArrayOf(190, 412, 622)
    private const val QUAD_Y = 882
    private val NUM = arrayOf(intArrayOf(270, 790), intArrayOf(490, 790), intArrayOf(705, 770))
    private val CENTRO = arrayOf(intArrayOf(845, 312), intArrayOf(828, 532), intArrayOf(815, 747))
    private val FRONTEIRAS = intArrayOf(130, 349, 567, 785)

    private inline fun zona(q: Quadro, g: Geo, y0: Int, y1: Int, x0: Int, x1: Int, ver: (Int, Int, Int, Int) -> Unit) {
        val a = max(0, Math.round(y0 * g.f + g.dy)); val b = minOf(q.h, Math.round(y1 * g.f + g.dy))
        val c = max(0, Math.round(x0 * g.f + g.dx)); val d = minOf(q.w, Math.round(x1 * g.f + g.dx))
        if (b > a && d > c) ver(a, b, c, d)
    }

    private fun claro(p: Int) = (p shr 16 and 255) >= 120 && (p shr 8 and 255) >= 120

    /** Há uma linha (ou coluna) quase toda branca ou amarela nesta zona? */
    private fun risca(q: Quadro, g: Geo, deitada: Boolean, y0: Int, y1: Int, x0: Int, x1: Int): Boolean {
        var ha = false
        zona(q, g, y0, y1, x0, x1) { a, b, c, d ->
            if (deitada) {
                for (y in a until b) { var n = 0; for (x in c until d) if (claro(q.px(x, y))) n++; if (n >= 0.88f * (d - c)) { ha = true; break } }
            } else {
                for (x in c until d) { var n = 0; for (y in a until b) if (claro(q.px(x, y))) n++; if (n >= 0.88f * (b - a)) { ha = true; break } }
            }
        }
        return ha
    }

    private fun visto(q: Quadro, g: Geo, y0: Int, y1: Int, x0: Int, x1: Int, larguraMin: Int): Boolean {
        var n = 0; var xa = Int.MAX_VALUE; var xb = -1; var ya = Int.MAX_VALUE; var yb = -1
        val pequeno = g.f <= 0.4f
        zona(q, g, y0, y1, x0, x1) { a, b, c, d ->
            for (y in a until b) for (x in c until d) {
                val p = q.px(x, y); val r = p shr 16 and 255; val v = p shr 8 and 255; val az = p and 255
                val sim = if (pequeno) v > 115 && v > r + 25 && v > az + 20 else v > 150 && v > r + 50 && v > az + 40
                if (sim) { n++; if (x < xa) xa = x; if (x > xb) xb = x; if (y < ya) ya = y; if (y > yb) yb = y }
            }
        }
        return n / (g.f * g.f) >= 150 && (xb - xa) / g.f >= larguraMin && (yb - ya) / g.f >= 25
    }

    private fun fracaoClara(q: Quadro, g: Geo, y0: Int, y1: Int, x0: Int, x1: Int): Float {
        var n = 0; var t = 0
        zona(q, g, y0, y1, x0, x1) { a, b, c, d ->
            for (y in a until b) for (x in c until d) { val p = q.px(x, y); t++; if (minOf(p shr 16 and 255, p shr 8 and 255, p and 255) > 105) n++ }
        }
        return if (t == 0) 0f else n.toFloat() / t
    }

    /** O painel do draft está à vista? Vermelho em baixo à esquerda e azul nas nossas linhas. */
    private fun painel(q: Quadro, g: Geo): Boolean {
        var v = 0; var t = 0; var az = 0; var ta = 0
        zona(q, g, 1040, 1140, 20, 160) { a, b, c, d ->
            for (y in a until b step 3) for (x in c until d step 3) { val p = q.px(x, y); t++; if ((p shr 16 and 255) > 70 && (p shr 8 and 255) < 60 && (p and 255) < 60) v++ }
        }
        for (y0 in LINHAS_Y) zona(q, g, y0 + 100, y0 + 200, 640, 740) { a, b, c, d ->
            for (y in a until b step 3) for (x in c until d step 3) { val p = q.px(x, y); ta++; if ((p and 255) > 100 && (p and 255) > (p shr 16 and 255) + 40) az++ }
        }
        return t > 0 && ta > 0 && v >= 0.35f * t && az >= 0.35f * ta
    }

    /** O que se vê nesta captura, ou null se o painel do draft não está à vista (lista aberta por cima, outro ecrã). */
    fun ver(q: Quadro, g: Geo): Visto? {
        if (g.f <= 0.05f || !painel(q, g)) return null
        // só dentro da caixa do número: à direita dela já é a lista de brawlers, e ao corrê-la os cartões verdes
        // contavam como visto (24/12: o cartão trocava entre "a tua vez" e "espera")
        val nos = List(3) { i -> visto(q, g, NUM[i][0] - 5, NUM[i][0] + 75, CENTRO[i][0] - 10, CENTRO[i][0] + 45, 25) }
        val deles = List(3) { i -> visto(q, g, QUAD_Y + 100, QUAD_Y + 168, QUAD_X[i] + 145, QUAD_X[i] + 205, 15) }
        val caixas = List(3) { i ->
            val (cx, cy) = CENTRO[i]
            fracaoClara(q, g, cy - 14, cy + 14, cx + 19, cx + 28) > 0.5f && fracaoClara(q, g, cy - 27, cy - 21, cx - 12, cx + 14) > 0.5f
        }
        val md = QUAD_X.indices.filter { i ->
            val x = QUAD_X[i]
            risca(q, g, true, QUAD_Y - 22, QUAD_Y - 3, x + 30, x + 125) &&
                (risca(q, g, false, QUAD_Y + 25, QUAD_Y + 95, x - 22, x - 2) || risca(q, g, false, QUAD_Y + 25, QUAD_Y + 95, x + 168, x + 190))
        }
        val r = FRONTEIRAS.map { y -> risca(q, g, true, y - 16, y + 16, 570, 740) }
        val mn = (0 until 3).filter { r[it] && r[it + 1] }
        val moldura = if (mn.size + md.size != 1) null else if (mn.isNotEmpty()) 0 to mn[0] else 1 to md[0]
        return Visto(nos, deles, moldura, caixas)
    }

    /** Os modelos do relógio, cada um com 3 posições (-1, 0, +1 pontos), sem média e com norma 1. */
    private val relogios: Array<Array<FloatArray>> by lazy {
        ModelosRelogio.PONTOS.split('/').map { t ->
            val v = FloatArray(ModelosRelogio.H * ModelosRelogio.W); var k = 0; var i = 0
            while (i < t.length) {
                if (t[i] == '.' || t[i] == '*') {
                    val x = if (t[i] == '.') 0f else 15f
                    repeat(Character.digit(t[i + 1], 36)) { v[k++] = x }
                    i += 2
                } else v[k++] = Character.digit(t[i++], 16).toFloat()
            }
            Array(3) { d ->
                val r = FloatArray(v.size)
                for (y in 0 until ModelosRelogio.H) for (x in 0 until ModelosRelogio.W)
                    r[y * ModelosRelogio.W + (x + d - 1 + ModelosRelogio.W) % ModelosRelogio.W] = v[y * ModelosRelogio.W + x]
                centrar(r)
                r
            }
        }.toTypedArray()
    }

    private fun centrar(v: FloatArray): Boolean {
        val m = v.average().toFloat(); var s = 0f
        for (i in v.indices) { v[i] -= m; s += v[i] * v[i] }
        val n = kotlin.math.sqrt(s)
        if (n < 1e-6f) return false
        for (i in v.indices) v[i] /= n
        return true
    }

    /** Os segundos que o relógio do jogo mostra (0 a 30), ou null se não se lê com certeza. As contas são as do servidor
     *  (_relogio e _numero_relogio, em visao.py): a forma vem do brilho, a cor só separa o número amarelo da moeda. */
    fun relogio(q: Quadro, g: Geo): Int? {
        val z = numeroRelogio(q, g) ?: return null
        if (!centrar(z)) return null
        var a = -1f; var b = -1f; var n = -1
        relogios.forEachIndexed { i, ms ->
            var m = -1f
            for (t in ms) { var s = 0f; for (k in z.indices) s += t[k] * z[k]; if (s > m) m = s }
            if (m > a) { b = a; a = m; n = i } else if (m > b) b = m
        }
        return if (a >= 0.82f && a - b >= 0.015f) n else null
    }

    private class Forma(val id: Int, val xa: Int, val ya: Int, val xb: Int, val yb: Int, val cor: Float, val forca: Float) {
        val h get() = yb - ya + 1
        val w get() = xb - xa + 1
    }

    private fun numeroRelogio(q: Quadro, g: Geo): FloatArray? {
        if (g.f < 0.25f) return null
        val y0 = max(0, Math.round(12 * g.f + g.dy)); val y1 = minOf(q.h, Math.round(124 * g.f + g.dy))
        val x0 = max(0, Math.round(770 * g.f + g.dx)); val x1 = minOf(q.w, Math.round(925 * g.f + g.dx))
        val cw = x1 - x0; val ch = y1 - y0
        if (cw < 12 || ch < 8) return null
        // amplia as janelas pequenas (os algarismos têm 15-20 px): as formas não se colam nem se partem
        val f = max(0.6f, g.f); val e = f / g.f
        val w = Math.round(cw * e); val h = Math.round(ch * e)
        val br = FloatArray(w * h); val am = FloatArray(w * h); val amarelo = BooleanArray(w * h)
        val cor = FloatArray(3)
        for (y in 0 until h) {
            val sy = ((y + 0.5f) / e - 0.5f).coerceIn(0f, ch - 1f); val ya = sy.toInt(); val yb = minOf(ch - 1, ya + 1); val fy = sy - ya
            for (x in 0 until w) {
                val sx = ((x + 0.5f) / e - 0.5f).coerceIn(0f, cw - 1f); val xa = sx.toInt(); val xb = minOf(cw - 1, xa + 1); val fx = sx - xa
                val p = q.px(x0 + xa, y0 + ya); val p2 = q.px(x0 + xb, y0 + ya); val p3 = q.px(x0 + xa, y0 + yb); val p4 = q.px(x0 + xb, y0 + yb)
                for (c in 0..2) {
                    val d = 16 - 8 * c
                    cor[c] = ((p shr d and 255) * (1 - fx) + (p2 shr d and 255) * fx) * (1 - fy) +
                        ((p3 shr d and 255) * (1 - fx) + (p4 shr d and 255) * fx) * fy
                }
                val i = y * w + x
                br[i] = 0.299f * cor[0] + 0.587f * cor[1] + 0.114f * cor[2]
                am[i] = max(0f, minOf(cor[0], cor[1]) - cor[2])
                amarelo[i] = am[i] > 45f && cor[1] >= 0.8f * cor[0]
            }
        }
        val ord = br.copyOf().also { it.sort() }
        val fundo = ord[(0.2f * (ord.size - 1)).toInt()]
        val lum = FloatArray(br.size); var na = 0
        for (i in br.indices) if (amarelo[i]) lum[na++] = br[i]
        if (na < 12) return null
        java.util.Arrays.sort(lum, 0, na)
        val topo = lum[(0.9f * (na - 1)).toInt()]
        if (topo - fundo < 40f) return null
        for (i in br.indices) br[i] = ((br[i] - fundo) / (topo - fundo)).coerceIn(0f, 1f)
        // formas ligadas (também em diagonal): a caixa, o tamanho e quanto têm de amarelo
        val lab = IntArray(br.size); val pilha = IntArray(br.size)
        val formas = ArrayList<Forma>()
        for (ini in br.indices) {
            if (lab[ini] != 0 || br[ini] <= 0.5f) continue
            val id = formas.size + 1; var k = 0; pilha[k++] = ini; lab[ini] = id
            var n = 0; var nc = 0; var s = 0f; var xa = w; var xb = -1; var ya = h; var yb = -1
            while (k > 0) {
                val i = pilha[--k]; val x = i % w; val y = i / w
                n++; s += am[i]; if (amarelo[i]) nc++
                if (x < xa) xa = x; if (x > xb) xb = x; if (y < ya) ya = y; if (y > yb) yb = y
                for (yy in max(0, y - 1)..minOf(h - 1, y + 1)) for (xx in max(0, x - 1)..minOf(w - 1, x + 1)) {
                    val j = yy * w + xx
                    if (lab[j] == 0 && br[j] > 0.5f) { lab[j] = id; pilha[k++] = j }
                }
            }
            formas += Forma(id, xa, ya, xb, yb, nc.toFloat() / n, s / n)
        }
        val cand = formas.filter { it.cor >= 0.3f && it.h >= 18 * f }
        val forte = cand.maxOfOrNull { it.forca } ?: return null
        val bons = cand.filter { it.forca >= 0.72f * forte }          // a moeda é bem menos amarela
        // o algarismo mais à esquerda e o que está à direita dele na mesma linha de base
        val p = bons.filter { it.h >= 34 * f && it.h <= 62 * f && it.w <= 130 * f }.minByOrNull { it.xa } ?: return null
        val sim = BooleanArray(formas.size + 1)
        bons.forEach { if (it.xa >= p.xa && abs(it.yb - p.yb) <= 6 * f + 1 && it.ya >= p.ya - 4 * f - 1) sim[it.id] = true }
        val num = FloatArray(br.size)                                 // só o número e a orla dele
        for (y in 0 until h) for (x in 0 until w) {
            val i = y * w + x
            var ok = sim[lab[i]]
            if (!ok && lab[i] == 0) for (yy in max(0, y - 1)..minOf(h - 1, y + 1)) for (xx in max(0, x - 1)..minOf(w - 1, x + 1))
                if (sim[lab[yy * w + xx]]) ok = true
            if (ok) num[i] = br[i]
        }
        val ls = (0 until h).filter { l -> (0 until w).count { num[l * w + it] > 0.5f } >= 2 }
        val cs = (0 until w).filter { c -> (0 until h).count { num[it * w + c] > 0.5f } >= 2 }
        if (ls.size < 6 || cs.size < 4) return null
        val a0 = ls.first(); val a1 = ls.last() + 1; val c0 = cs.first(); val c1 = cs.last() + 1
        val mh = ModelosRelogio.H; val mw = ModelosRelogio.W
        val nw = max(3, Math.round((c1 - c0) * mh.toFloat() / (a1 - a0)))
        if (nw > mw) return null
        val o = FloatArray(mh * mw); val ey = (a1 - a0).toFloat() / mh; val ex = (c1 - c0).toFloat() / nw
        for (l in 0 until mh) for (c in 0 until nw) {
            var s = 0f; var t = 0f                                    // média por área de cada ponto da grelha
            val ya = l * ey; val yb = ya + ey; val xa = c * ex; val xb = xa + ex
            var yy = ya.toInt()
            while (yy < yb && a0 + yy < a1) {
                val py = minOf(yb, yy + 1f) - max(ya, yy.toFloat()); var xx = xa.toInt()
                while (xx < xb && c0 + xx < c1) {
                    val pp = py * (minOf(xb, xx + 1f) - max(xa, xx.toFloat()))
                    s += pp * num[(a0 + yy) * w + c0 + xx]; t += pp; xx++
                }
                yy++
            }
            o[l * mw + c] = if (t > 0f) s / t else 0f
        }
        return o
    }

    /** Cores médias do retrato (4 x 4): serve para saber se o brawler que o servidor leu ainda é o que lá está. */
    fun assinatura(q: Quadro, g: Geo, lado: Int, i: Int): IntArray {
        val o = IntArray(48)
        val (y0, x0, a) = if (lado == 0) Triple(LINHAS_Y[i] + 30, 140, 150) else Triple(QUAD_Y + 8, QUAD_X[i] + 10, 96)
        for (j in 0 until 16) {
            val yy = y0 + (j / 4) * a / 4; val xx = x0 + (j % 4) * a / 4
            var r = 0; var v = 0; var b = 0; var n = 0
            zona(q, g, yy, yy + a / 4, xx, xx + a / 4) { c, d, e, h ->
                for (y in c until d) for (x in e until h) { val p = q.px(x, y); r += p shr 16 and 255; v += p shr 8 and 255; b += p and 255; n++ }
            }
            if (n > 0) { o[j * 3] = r / n; o[j * 3 + 1] = v / n; o[j * 3 + 2] = b / n }
        }
        return o
    }

    fun iguais(a: IntArray?, b: IntArray?): Boolean {
        if (a == null || b == null) return false
        var s = 0
        for (k in a.indices) s += abs(a[k] - b[k])
        return s / a.size < 20
    }
}

/**
 * O que mudou no draft, a partir das capturas seguidas do olho e das respostas do servidor. Cada pick anuncia-se uma vez.
 * Um visto só conta à 2.ª captura seguida (~0,1 s) e nunca volta atrás.
 */
class Narrador {
    private val seguidas = Array(2) { IntArray(3) }
    private val feitos = Array(2) { BooleanArray(3) }
    private val ditos = Array(2) { BooleanArray(3) }
    private val porDizer = Array(2) { LongArray(3) }
    private var comecou = false
    private var vezAntes: Pair<Int, Int>? = null
    private var vezSeguidas = 0

    @Synchronized fun recomecar() {
        for (l in 0..1) for (i in 0..2) { seguidas[l][i] = 0; feitos[l][i] = false; ditos[l][i] = false; porDizer[l][i] = 0 }
        comecou = false; vezAntes = null; vezSeguidas = 0
    }

    /** nome(lado, i): o brawler desse lugar, se se tem a certeza de que é o que está no ecrã. Devolve os que se dizem já
     *  e se algum trancou sem se saber quem é (pede-se logo uma leitura ao servidor). */
    @Synchronized fun olhar(v: Visto, agora: Long, nome: (Int, Int) -> Int?): Pair<List<Int>, Boolean> {
        val dizer = ArrayList<Int>(); var falta = false
        for (l in 0..1) for (i in 0..2) {
            seguidas[l][i] = if ((if (l == 0) v.nos else v.deles)[i]) seguidas[l][i] + 1 else 0
            if (feitos[l][i] || seguidas[l][i] < 2) continue
            feitos[l][i] = true
            if (!comecou || ditos[l][i]) { ditos[l][i] = true; continue }
            val b = nome(l, i)
            if (b != null) { ditos[l][i] = true; dizer += b } else { porDizer[l][i] = agora; falta = true }
        }
        vezSeguidas = if (v.moldura != null && v.moldura == vezAntes) vezSeguidas + 1 else 0
        vezAntes = v.moldura
        return dizer to falta
    }

    /** De quem é a vez, visto 2 capturas seguidas (null = não se sabe agora). */
    @Synchronized fun vez(): Pair<Int, Int>? = if (vezSeguidas >= 1) vezAntes else null

    /** Resposta do servidor: picks confirmados com nome. Os que já estavam feitos quando se começou a ver não se dizem. */
    @Synchronized fun resposta(nos: List<Int?>, deles: List<Int?>, tn: List<Boolean>, td: List<Boolean>, agora: Long): List<Int> {
        val dizer = ArrayList<Int>()
        for (l in 0..1) for (i in 0..2) {
            val t = (if (l == 0) tn else td).getOrElse(i) { false }
            val b = (if (l == 0) nos else deles).getOrNull(i)
            if (!t || ditos[l][i]) continue
            if (!comecou) { ditos[l][i] = true; feitos[l][i] = true; continue }
            if (b == null) { if (porDizer[l][i] == 0L) porDizer[l][i] = agora; continue }
            ditos[l][i] = true
            // um nome que chega mais de 3 s depois já não é notícia
            if (porDizer[l][i] == 0L || agora - porDizer[l][i] < 3_000) dizer += b
        }
        comecou = true
        return dizer
    }
}

/**
 * A fase que se mostra: o olho é mais rápido, o servidor é quem sabe. Regras (25/12, na vez dele com 9 s o cartão dizia
 * "ESPERA", e ao voltar de minimizar nos bans dizia para escolher):
 * - nos bans o olho nunca muda a fase sozinho: só pede uma leitura já;
 * - "o meu pick já está feito" vale 2,5 s desde a última vez que se viu, e só para a minha linha de agora;
 * - se 2 respostas seguidas do servidor, de capturas em que o olho já dizia outra coisa, não concordam, ganha o servidor
 *   até o olho ver a vez mudar.
 */
class JuizFase {
    private var eu: Int? = null
    private var feitos = 0
    private var feitoT = 0L
    private var opiniao: String? = null
    private var opiniaoT = 0L
    private var contra = 0

    @Synchronized fun recomecar() { eu = null; feitos = 0; feitoT = 0; opiniao = null; opiniaoT = 0; contra = 0 }

    /** Uma captura vista pelo olho. */
    @Synchronized fun viu(v: Visto, linha: Int?, agora: Long) {
        if (linha != eu || agora - feitoT > MEMORIA_MS) { eu = linha; feitos = 0 }
        if (linha != null && v.moldura == 0 to linha && v.nos[linha] && !v.caixas[linha]) { feitos++; feitoT = agora }
    }

    /** O que o olho diz agora, ou null. vez: de quem é a vez (narrador). servidor: a última fase que o servidor disse. */
    @Synchronized fun olho(v: Visto, vez: Pair<Int, Int>?, linha: Int?, agora: Long): String? {
        val feito = feitos >= 2 && linha == eu && agora - feitoT <= MEMORIA_MS
        val f = when {
            v.bans || vez == null -> null
            vez.first == 1 -> "pick"
            linha == null -> null
            vez.second != linha -> "pick"
            // a caixa do número branca é o que distingue a minha vez de um draft às cegas (aí a moldura é sempre minha)
            // (escolhido o meu, o jogo pisca entre o visto e o número até a vez mudar: já não é a minha vez)
            v.nos[linha] || feito -> "pick"
            v.caixas[linha] -> "minha_vez"
            else -> null
        }
        if (f != opiniao) { opiniao = f; opiniaoT = agora; contra = 0 }
        return f
    }

    /** Resposta do servidor a uma captura tirada em t. */
    @Synchronized fun servidor(fase: String?, t: Long, coberto: Boolean) {
        if (coberto || fase == null) return
        if (opiniao == null || opiniao == fase) contra = 0 else if (t >= opiniaoT) contra++
    }

    /** A fase a mostrar: a do olho se puder valer, senão a do servidor (null: fica a do servidor). */
    @Synchronized fun vale(olho: String?, servidor: String?): String? =
        if (olho == null || servidor == "ban" || contra >= 2) null else olho

    companion object { const val MEMORIA_MS = 2_500L }
}

/**
 * Quando é que o relógio do jogo muda de segundo. Cada leitura (instante da captura, número mostrado) diz que o relógio
 * chega a 0 entre t + (s - 1) e t + s segundos; ao fim de algumas leituras o intervalo fica com poucas décimas. A
 * contagem 3, 2, 1 sai daí, no relógio do telemóvel, e por isso não espera pela rede.
 */
class Contagem {
    private var lo = Long.MIN_VALUE
    private var hi = Long.MAX_VALUE
    private var ultimo = -1
    private var fora = 0

    @Synchronized fun recomecar() { lo = Long.MIN_VALUE; hi = Long.MAX_VALUE; ultimo = -1; fora = 0 }

    @Synchronized fun amostra(t: Long, s: Int) {
        if (s < 0 || s > 60) return
        val a = t + (s - 1) * 1000L; val b = t + s * 1000L
        if (ultimo >= 0 && (a > hi + 120 || b < lo - 120)) {
            // não bate com o que se sabia: um número mal lido, ou outro turno. À 2.ª seguida recomeça
            if (++fora < 2 && s <= ultimo) return
            lo = a; hi = b
        } else { lo = maxOf(lo, a); hi = minOf(hi, b); if (lo > hi) { val m = (lo + hi) / 2; lo = m; hi = m } }
        fora = 0; ultimo = s
    }

    /** Instante em que o relógio passa a mostrar n (null se ainda não se sabe com menos de meio segundo de erro). */
    @Synchronized fun quando(n: Int): Long? = if (ultimo < 0 || hi - lo > 1000) null else (lo + hi) / 2 - n * 1000L
}
