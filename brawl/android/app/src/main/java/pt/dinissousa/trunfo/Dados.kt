package pt.dinissousa.trunfo

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.ConcurrentHashMap

const val SERVIDOR = "https://brawl.2-31-13-85.sslip.io"
const val PACOTE_BRAWL = "com.supercell.brawlstars"

// ---------- preferências ----------
class Prefs(ctx: Context) {
    private val p = ctx.getSharedPreferences("trunfo", Context.MODE_PRIVATE)
    var tag: String
        get() = p.getString("tag", "#2UUJV8LJ2J") ?: ""
        set(v) = p.edit().putString("tag", v).apply()
    var ligado: Boolean
        get() = p.getBoolean("ligado", false)
        set(v) = p.edit().putBoolean("ligado", v).apply()
    var posX: Float
        get() = p.getFloat("posX", 0.57f)
        set(v) = p.edit().putFloat("posX", v).apply()
    var posY: Float
        get() = p.getFloat("posY", 0.0f)
        set(v) = p.edit().putFloat("posY", v).apply()
    var mostrarColegas: Boolean
        get() = p.getBoolean("colegas", true)
        set(v) = p.edit().putBoolean("colegas", v).apply()
}

// ---------- modelos ----------
data class Razao(val texto: String, val valor: String, val tipo: Int, val brawler: Int? = null) // tipo: 1 bom, -1 mau, 0 neutro

data class Sugestao(
    val brawler: Int,
    val prob: Double,
    val n: Int,
    val razoes: List<Razao> = emptyList(),
    val pickRate: Double? = null,
    val banRate: Double? = null,
)

data class Leitura(
    val draft: Boolean = false,
    val fase: String? = null,          // ban | pick | minha_vez
    val tempo: Int? = null,
    val mapa: String? = null,
    val nossos: List<Int?> = emptyList(),
    val deles: List<Int?> = emptyList(),
    val bans: List<Int> = emptyList(),
    val somosPrimeiros: Boolean? = null,
)

data class Resposta(
    val leitura: Leitura = Leitura(),
    val banir: List<Sugestao> = emptyList(),
    val melhores: List<Sugestao> = emptyList(),
    val paraTi: List<Sugestao> = emptyList(),
    val colegas: List<Sugestao> = emptyList(),
    val batalhas: Int? = null,
    val faixa: String? = null,
    val erro: String? = null,
)

private fun JSONObject.intOuNull(k: String): Int? = if (has(k) && !isNull(k)) optInt(k) else null

private fun sugestoes(a: JSONArray?, nomes: (Int) -> String): List<Sugestao> {
    if (a == null) return emptyList()
    val out = ArrayList<Sugestao>()
    for (i in 0 until a.length()) {
        val o = a.getJSONObject(i)
        val b = o.getInt("brawler")
        val razoes = ArrayList<Razao>()
        o.optJSONObject("contra")?.let { c ->
            c.keys().forEach { k ->
                val v = c.getJSONArray(k).getDouble(0)
                if (kotlin.math.abs(v) >= 0.5) razoes += Razao("contra ${nomes(k.toInt())}", pontos(v), if (v > 0) 1 else -1, k.toInt())
            }
        }
        o.optJSONObject("com")?.let { c ->
            c.keys().forEach { k ->
                val v = c.getJSONArray(k).getDouble(0)
                if (kotlin.math.abs(v) >= 0.5) razoes += Razao("com ${nomes(k.toInt())}", pontos(v), if (v > 0) 1 else -1, k.toInt())
            }
        }
        if (o.has("mapa")) {
            val pm = 50 + o.optDouble("mapa", 0.0)
            razoes += Razao("neste mapa", "${pm.toInt()}%", 0)
        }
        val risco = o.optDouble("risco", 0.0)
        if (risco >= 0.5) razoes += Razao("risco de counter", pontos(-risco), -1)
        out += Sugestao(
            brawler = b,
            prob = o.optDouble("prob", 0.5),
            n = o.optInt("n", 0),
            razoes = razoes,
            pickRate = if (o.has("pick_rate")) o.optDouble("pick_rate") else null,
            banRate = if (o.has("ban_rate")) o.optDouble("ban_rate") else null,
        )
    }
    return out
}

fun pontos(v: Double): String {
    val r = Math.round(v).toInt()
    return if (r > 0) "+$r%" else "−${-r}%"
}

fun respostaDe(j: JSONObject, nomes: (Int) -> String): Resposta {
    val l = j.optJSONObject("leitura")
    val leitura = if (l == null) Leitura() else {
        fun lista(k: String): List<Int?> {
            val a = l.optJSONArray(k) ?: return emptyList()
            return (0 until a.length()).map { i -> a.getJSONObject(i).intOuNull("brawler") }
        }
        val bans = ArrayList<Int>()
        for (k in listOf("bans_nossos", "bans_deles")) {
            l.optJSONArray(k)?.let { a -> for (i in 0 until a.length()) if (!a.isNull(i)) bans += a.getInt(i) }
        }
        Leitura(
            draft = l.optBoolean("draft", false),
            fase = if (l.isNull("fase")) null else l.optString("fase", null),
            tempo = l.intOuNull("tempo"),
            mapa = if (l.isNull("mapa")) null else l.optString("mapa", null),
            nossos = lista("nossos"),
            deles = lista("deles"),
            bans = bans,
            somosPrimeiros = if (l.has("somos_primeiros") && !l.isNull("somos_primeiros")) l.getBoolean("somos_primeiros") else null,
        )
    }
    return Resposta(
        leitura = leitura,
        banir = sugestoes(j.optJSONArray("banir"), nomes),
        melhores = sugestoes(j.optJSONArray("os_teus_melhores"), nomes),
        paraTi = sugestoes(j.optJSONArray("para_ti"), nomes),
        colegas = sugestoes(j.optJSONArray("para_colegas"), nomes),
        batalhas = j.intOuNull("batalhas"),
        faixa = if (j.has("faixa")) j.optString("faixa") else null,
        erro = if (j.has("erro")) j.optString("erro") else null,
    )
}

// ---------- rede ----------
object Api {
    private fun abrir(caminho: String, metodo: String = "GET"): HttpURLConnection {
        val c = URL(SERVIDOR + caminho).openConnection() as HttpURLConnection
        c.requestMethod = metodo
        c.connectTimeout = 6000
        c.readTimeout = 15000
        c.setRequestProperty("User-Agent", "Trunfo/${BuildConfigLite.versao}")
        return c
    }

    fun getJson(caminho: String): Any {
        val c = abrir(caminho)
        try {
            val txt = (if (c.responseCode in 200..299) c.inputStream else c.errorStream).bufferedReader().readText()
            return if (txt.trimStart().startsWith("[")) JSONArray(txt) else JSONObject(txt)
        } finally {
            c.disconnect()
        }
    }

    fun ler(jpeg: ByteArray, sessao: String, tag: String): JSONObject {
        val c = abrir("/api/ler", "POST")
        c.doOutput = true
        c.setRequestProperty("Content-Type", "image/jpeg")
        c.setRequestProperty("X-Sessao", sessao)
        c.setRequestProperty("X-Tag", tag)
        c.setFixedLengthStreamingMode(jpeg.size)
        try {
            c.outputStream.use { it.write(jpeg) }
            val txt = (if (c.responseCode in 200..299) c.inputStream else c.errorStream).bufferedReader().readText()
            return JSONObject(txt)
        } finally {
            c.disconnect()
        }
    }

    fun bytes(caminho: String): ByteArray? {
        val c = abrir(caminho)
        return try {
            if (c.responseCode == 200) c.inputStream.readBytes() else null
        } catch (e: Exception) {
            null
        } finally {
            c.disconnect()
        }
    }
}

object BuildConfigLite {
    var versao = "1"
}

// ---------- nomes e imagens dos brawlers ----------
object Brawlers {
    @Volatile var nomes: Map<Int, String> = emptyMap()
    private val imagens = ConcurrentHashMap<Int, Bitmap>()

    fun nome(id: Int): String = nomes[id] ?: "#$id"

    fun bonito(n: String): String = n.lowercase().split(" ").joinToString(" ") { p ->
        p.split("-").joinToString("-") { s -> s.replaceFirstChar { it.uppercase() } }
    }

    fun carregarNomes(ctx: Context) {
        val f = File(ctx.filesDir, "brawlers.json")
        try {
            val a = Api.getJson("/api/brawlers") as JSONArray
            f.writeText(a.toString())
        } catch (_: Exception) {
        }
        try {
            val a = JSONArray(f.readText())
            val m = HashMap<Int, String>()
            for (i in 0 until a.length()) {
                val o = a.getJSONObject(i)
                m[o.getInt("id")] = bonito(o.getString("nome"))
            }
            nomes = m
        } catch (_: Exception) {
        }
    }

    fun imagem(ctx: Context, id: Int): Bitmap? {
        imagens[id]?.let { return it }
        val f = File(ctx.cacheDir, "b$id.png")
        val bytes = if (f.exists() && System.currentTimeMillis() - f.lastModified() < 14L * 86400_000) f.readBytes()
        else Api.bytes("/api/img/$id")?.also { f.writeBytes(it) }
        val bm = bytes?.let { BitmapFactory.decodeByteArray(it, 0, it.size) } ?: return null
        imagens[id] = bm
        return bm
    }
}
