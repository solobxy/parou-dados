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
    /** Tag de quem usa a app (cada pessoa a sua). Fica na cópia de segurança do Android: volta depois de reinstalar.
     *  Sem tag guardada, nenhuma: antes uma instalação antiga sem tag ficava com a do Dinis (um amigo com uma
     *  versão antiga via o perfil, os brawlers e as notificações dele). */
    var tag: String
        get() = p.getString("tag", null) ?: ""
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
    /** Notificações com dicas e buffs/nerfs (ligadas por defeito; o Android pede a autorização). */
    var avisos: Boolean
        get() = p.getBoolean("avisos", true)
        set(v) = p.edit().putBoolean("avisos", v).apply()
    /** Sons do overlay (bans, a tua vez, plano, resultado). Ligados por defeito. */
    /** Ligar sozinho ao abrir o jogo e manter a leitura 10 min fora dele. Desligado (por defeito): a bolha fica
     *  discreta e liga-se com um toque; fora do jogo a leitura pára ao fim de 20 s (enquanto o ecrã está a ser lido,
     *  o Android 15 esconde o texto das notificações e não deixa responder a partir delas) */
    var autoLigar: Boolean
        get() = p.getBoolean("auto_ligar", false)
        set(v) = p.edit().putBoolean("auto_ligar", v).apply()
    var sons: Boolean
        get() = p.getBoolean("sons", true)
        set(v) = p.edit().putBoolean("sons", v).apply()
    /** O comentador: diz os picks, a tua vez e a contagem final. */
    var voz: Boolean
        get() = p.getBoolean("voz", true)
        set(v) = p.edit().putBoolean("voz", v).apply()
    /** Botão de silêncio do overlay: nem voz nem sons. */
    var mudo: Boolean
        get() = p.getBoolean("mudo", false)
        set(v) = p.edit().putBoolean("mudo", v).apply()
    /** Identificador deste aparelho (aleatório, sem nada pessoal): cada aparelho recebe as suas notificações. */
    val dispositivo: String
        get() = p.getString("disp", null) ?: java.util.UUID.randomUUID().toString().replace("-", "").take(16).also {
            p.edit().putString("disp", it).apply()
        }
    fun novidades(): List<Aviso> = Avisos.deJson(p.getString("novidades", null))
    @Synchronized fun juntarNovidades(novas: List<Aviso>) {
        if (novas.isEmpty()) return
        p.edit().putString("novidades", Avisos.paraJson(Avisos.juntar(novidades(), novas))).apply()
    }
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
    val pior: Double? = null,            // 1 em cada 10 equipas deles deixa-vos abaixo disto
    val melhor: Double? = null,          // e 1 em cada 10 acima disto
    val cenarios: Int = 0,               // quantas equipas deles foram avaliadas
    val perigos: List<Provavel> = emptyList(),   // quem lhe ganha e é provável aparecer
    val presas: List<Provavel> = emptyList(),    // a quem ganha e é provável aparecer
    val ganhaAoTeu: Confronto? = null,   // bans: o teu melhor pick aqui, a quem este ganha
    val dono: String? = null,            // bans com amigos: o nome no jogo de quem bane este
    val reserva: Boolean = false,        // ... ou o que sobra, se alguém vos tirar um
    val ban: Int? = null,                // bans: quanto vale este ban (100 = o melhor)
    val notaDraft: Int? = null,
    val notaMapa: Int? = null,
    val ajustePessoal: Double? = null,
    val planoComum: Boolean = false,
    val solo: Boolean = false,
    val duo: Boolean = false,
    val ganhaA: Int? = null,             // bans: a qual do vosso trio este mais ganha
    val motivo: Motivo? = null,          // porquê, em palavras (as regras dos profissionais ou o que mais conta aqui)
)

/** Porque se sugere: em 2 ou 3 palavras (carta pequena), numa frase e, se houver, o cuidado a ter. */
data class Motivo(val curto: String?, val frase: String?, val aviso: String?)

/** Um inimigo que ainda não se viu: a hipótese de aparecer e os pontos do confronto. */
data class Provavel(val brawler: Int, val pontos: Double, val prob: Double)

data class Leitura(
    val draft: Boolean = false,
    val fase: String? = null,          // ban | pick | minha_vez
    val tempo: Int? = null,
    val mapa: String? = null,
    val modoNome: String? = null,      // modo pelo ícone (igual em todas as línguas), quando o mapa ainda não se sabe
    val nossos: List<Int?> = emptyList(),
    val deles: List<Int?> = emptyList(),
    val bans: List<Int> = emptyList(),
    val somosPrimeiros: Boolean? = null,
    val prep: Boolean = false,         // ecrã FINAL PREPARATION (logo a seguir ao último pick)
    val aVista: Boolean = false,       // ... e está mesmo nesta captura (ou o de carregar a partida): o plano pode ficar
    val trancadosNos: List<Boolean> = emptyList(),
    val trancadosDeles: List<Boolean> = emptyList(),
    val coberto: Boolean = false,                // ecrã tapado: vem o que se mostrava antes (o relógio não conta)
    val geo: List<Float> = emptyList(),          // escala e sítio do "VS" na captura (para o olho no telemóvel)
)

data class Membro(val linha: Int, val nome: String, val pick: Int?, val ban: Int?, val feito: Boolean)

data class Confronto(val brawler: Int, val pontos: Double)

data class LinhaPlano(
    val brawler: Int,
    val eu: Boolean,
    val classe: String,
    val posicao: String,       // meio | lado
    val intensidade: String,   // agressivo | equilibrado | recuado
    val estilo: String,
    val colega: String,
    val adversario: Int?,
    val vs: List<Confronto>,
    val procura: Confronto? = null,   // o confronto que mais ganhas
    val evita: Confronto? = null,     // o que mais te ganha
    val ajuda: Int? = null,           // quem da equipa fica com ele
    val faz: String = "",
    val evitar: String = "",
    val nome: String? = null,         // amigo com o Trunfo nesta linha (os desconhecidos ficam sem nome)
)

/** Um amigo com o Trunfo está a escolher agora: o que o Trunfo dele lhe sugere neste momento. */
data class AmigoAgora(val nome: String, val recs: List<Int>)

data class ItemBuild(val id: Int, val nome: String, val wr: Double, val n: Int)
data class Build(
    val gadget: List<ItemBuild>, val difGadget: Double?,
    val star: List<ItemBuild>, val difStar: Double?,
    val gears: List<ItemBuild>, val difGears: Double?,
    val hyper: String?,
)

data class Plano(val previsao: Double, val linhas: List<LinhaPlano>, val objetivo: String?, val foco: Confronto? = null,
                 val build: Build? = null,
                 // escolhas ao mesmo tempo: os picks deles não se veem, o plano é feito com o que é provável
                 val cego: Boolean = false, val pior: Double? = null, val melhor: Double? = null, val cenarios: Int = 0,
                 val provaveis: List<Provavel> = emptyList(), val piorEquipa: List<Int> = emptyList(),
                 val melhorEquipa: List<Int> = emptyList(),
                 val lidos: Int = 0, val esperados: Int = 6, val parcial: Boolean = false,
                 val personalizado: Boolean = false, val semMapa: Boolean = false,
                 val previsaoBase: Double? = null, val mapaId: Int = 0,
                 val rivaisLidos: List<Int> = emptyList(), val grupo: Int = 1)

fun buildDe(o: JSONObject?): Build? {
    if (o == null) return null
    fun parte(k: String): Pair<List<ItemBuild>, Double?> {
        val p = o.optJSONObject(k) ?: return Pair(emptyList(), null)
        val a = p.optJSONArray("itens")
        val l = if (a == null) emptyList() else (0 until a.length()).mapNotNull { i ->
            a.optJSONObject(i)?.let { x -> ItemBuild(x.optInt("id"), x.optString("nome"), x.optDouble("wr", 0.5), x.optInt("n")) }
        }
        return Pair(l, if (p.isNull("dif") || !p.has("dif")) null else p.optDouble("dif"))
    }
    val (g, dg) = parte("gadget")
    val (s, ds) = parte("star")
    val (e, de) = parte("gears")
    val h = o.optString("hyper").takeIf { it.isNotBlank() && it != "null" }
    if (g.isEmpty() && s.isEmpty() && e.isEmpty() && h == null) return null
    return Build(g, dg, s, ds, e, de, h)
}

/** Um brawler do vosso trio e quem o joga. */
data class Guardado(val brawler: Int, val nome: String)

data class Resposta(
    val leitura: Leitura = Leitura(),
    val euLinha: Int? = null,
    val amigos: List<String> = emptyList(),
    val equipa: List<Membro> = emptyList(),
    val plano: Plano? = null,
    val banir: List<Sugestao> = emptyList(),
    val bansEquipa: List<Sugestao> = emptyList(),   // com amigos no draft: um ban para cada um, o meu primeiro
    val melhores: List<Sugestao> = emptyList(),
    val paraTi: List<Sugestao> = emptyList(),
    val colegas: List<Sugestao> = emptyList(),
    val batalhas: Int? = null,
    val faixa: String? = null,
    val erro: String? = null,
    val meuSlot: Int? = null,
    val local: Boolean = false,        // a fase veio do olho no telemóvel: as sugestões são ainda as da leitura anterior
    val recuperado: Boolean = false,   // o draft que se tinha perdido voltou, com tudo o que já se sabia
    val novo: Boolean = false,         // começou outro draft (alguém saiu do anterior): esquece o que era dele
    val pronto: Boolean = true,        // o servidor já leu tudo o que conta: o que se mostra não muda a seguir
    val falta: String? = null,         // ... senão, o que falta ler: mapa, equipa, ordem, bans ou picks
    val simultaneo: Boolean = false,   // Diamante: todos escolhem ao mesmo tempo
    val aviso: String? = null,          // "mapa": mapa por reconhecer (ex.: jogo noutra língua); usa o modo
    val fim: String? = null,            // fora do draft: "completo" (preparação) ou "cancelado" (alguém saiu)
    val comentarios: List<Comentario> = emptyList(),   // ao vivo, pela ordem dos picks (o último é o mais novo)
    val draftPct: Double? = null,       // probabilidade de vitória do draft até agora
    val colegasBanem: List<Int> = emptyList(),   // na fase de bans: o que os colegas já estão a banir
    val trio: List<Guardado> = emptyList(),      // bans, com amigos: o melhor trio que vocês podem jogar (não se bane)
    val colegaBaneOTeu: Int? = null,             // ... e é um dos teus 2 melhores neste mapa
    val amigoAgora: AmigoAgora? = null,          // um amigo com o Trunfo está a escolher (e o que lhe sugere)
    val pedirClasse: String? = null,             // a jogar com desconhecidos: classe a pedir no quick chat
    val delesPorLer: Int = 0,                    // picks deles confirmados que ficaram por reconhecer (skins)
)

/** Comentário ao vivo do draft. tipo: bom | mau | prev (previsão) | info. */
data class Comentario(val chave: String, val texto: String, val tipo: String, val brawler: Int?)

// resumo depois do jogo (battlelog oficial, depois da partida)
data class JogadorResumo(val nome: String, val brawler: Int, val k: Int?, val d: Int?, val dano: Int?, val eu: Boolean)
data class FraseResumo(val texto: String, val tipo: Int, val brawler: Int?)
data class Resumo(
    val resultado: String,            // vitoria | derrota | empate (deste jogo)
    val modo: String?,
    val mapa: String?,
    val nossos: List<JogadorResumo>,
    val deles: List<JogadorResumo>,
    val bem: List<FraseResumo>,
    val mal: List<FraseResumo>,
    val serieV: Int,
    val serieD: Int,
    val jogos: List<String>,          // resultados da série, por ordem
    val fim: Boolean,                 // a série acabou
    val melhorDe: Int,
    val serieResultado: String?,
    val proxima: String?,             // dica para a ronda seguinte (a meio da série)
    val estrela: String?,
    val estrelaNossa: Boolean,
    val balancoDraft: String? = null,
)

private fun JSONObject.intOuNull(k: String): Int? = if (has(k) && !isNull(k)) optInt(k) else null

fun resumoDe(j: JSONObject): Resumo? {
    if (!j.optBoolean("pronto", false)) return null
    fun jogadores(k: String): List<JogadorResumo> {
        val a = j.optJSONArray(k) ?: return emptyList()
        return (0 until a.length()).mapNotNull { i ->
            val o = a.optJSONObject(i) ?: return@mapNotNull null
            JogadorResumo(o.optString("nome"), o.optInt("brawler"), o.intOuNull("k"), o.intOuNull("d"), o.intOuNull("dano"), o.optBoolean("eu"))
        }
    }
    fun frases(k: String): List<FraseResumo> {
        val a = j.optJSONArray(k) ?: return emptyList()
        return (0 until a.length()).mapNotNull { i -> a.optJSONObject(i)?.let { o -> FraseResumo(o.optString("texto"), o.optInt("tipo"), o.intOuNull("brawler")) } }
    }
    val serie = j.optJSONObject("serie")
    val est = j.optJSONObject("estrela")
    val nossos = jogadores("nossos")
    if (nossos.isEmpty()) return null
    val jogos = serie?.optJSONArray("jogos")?.let { a -> (0 until a.length()).map { a.optString(it) } } ?: listOf(j.optString("resultado", "empate"))
    return Resumo(
        resultado = j.optString("resultado", "empate"),
        modo = j.optString("modo_nome").takeIf { it.isNotBlank() },
        mapa = j.optString("mapa").takeIf { it.isNotBlank() && it != "null" },
        nossos = nossos,
        deles = jogadores("deles"),
        bem = frases("bem"),
        mal = frases("mal"),
        serieV = serie?.optInt("v") ?: 0,
        serieD = serie?.optInt("d") ?: 0,
        jogos = jogos,
        fim = serie?.optBoolean("fim", true) ?: true,
        melhorDe = serie?.optInt("melhor_de", 1) ?: 1,
        serieResultado = serie?.optString("resultado")?.takeIf { it.isNotBlank() },
        proxima = j.optString("proxima").takeIf { it.isNotBlank() && it != "null" },
        estrela = est?.optString("nome")?.takeIf { it.isNotBlank() },
        estrelaNossa = est?.optBoolean("nossa") == true,
    )
}

private fun JSONArray.inteiros(): List<Int> = (0 until length()).map { optInt(it) }.filter { it > 0 }

/** [[brawler, pontos, hipótese], ...] */
private fun provaveis(a: JSONArray?): List<Provavel> = if (a == null) emptyList() else (0 until a.length()).mapNotNull { i ->
    a.optJSONArray(i)?.let { x -> Provavel(x.optInt(0), x.optDouble(1, 0.0), x.optDouble(2, 0.0)) }
}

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
        o.optJSONArray("mestria")?.let { m ->
            // o teu histórico com este brawler (vitórias e derrotas em Ranked)
            val pts = m.optDouble(0, 0.0)
            val v = m.optInt(1); val n = m.optInt(2)
            if (n >= 3 && kotlin.math.abs(pts) >= 0.5) razoes.add(0, Razao("contigo: ${v}V ${n - v}D", pontos(pts), if (pts > 0) 1 else -1, b))
        }
        val av = o.optJSONObject("avaliacao")
        out += Sugestao(
            notaDraft = av?.optDouble("nota")?.takeIf { it.isFinite() }?.let { Math.round(it).toInt() },
            notaMapa = av?.optDouble("mapa")?.takeIf { it.isFinite() }?.let { Math.round(it).toInt() },
            ajustePessoal = av?.optDouble("pessoal")?.takeIf { it.isFinite() },
            planoComum = av?.optBoolean("plano") == true,
            solo = av?.optBoolean("solo") == true,
            duo = av?.optBoolean("duo") == true,
            brawler = b,
            prob = o.optDouble("prob", 0.5),
            n = o.optInt("n", 0),
            razoes = razoes,
            pickRate = if (o.has("pick_rate")) o.optDouble("pick_rate") else null,
            banRate = if (o.has("ban_rate")) o.optDouble("ban_rate") else null,
            pior = if (o.has("pior")) o.optDouble("pior") else null,
            melhor = if (o.has("melhor")) o.optDouble("melhor") else null,
            cenarios = o.optInt("cenarios", 0),
            perigos = provaveis(o.optJSONArray("perigos")),
            presas = provaveis(o.optJSONArray("presas")),
            ganhaAoTeu = o.optJSONArray("ganha_ao_teu")?.let { x -> Confronto(x.optInt(0), x.optDouble(1, 0.0)) },
            dono = o.optString("nome").ifBlank { null },
            motivo = motivoDe(o.optJSONObject("motivo"), nomes),
            ban = o.intOuNull("ban"), ganhaA = o.intOuNull("ganha_a"), reserva = o.optBoolean("reserva", false),
        )
    }
    return out
}

private fun motivoDe(o: JSONObject?, nomes: (Int) -> String): Motivo? {
    if (o == null) return null
    fun txt(k: String) = o.optString(k).takeIf { it.isNotBlank() && it != "null" }
        ?.let { t -> Regex("\\{b(\\d+)\\}").replace(t) { m -> nomes(m.groupValues[1].toInt()) } }
    val m = Motivo(txt("curto"), txt("frase"), txt("aviso"))
    return m.takeIf { it.curto != null || it.aviso != null }
}

fun pontos(v: Double): String {
    val r = Math.round(v).toInt()
    return if (r > 0) "+$r" else if (r < 0) "−${-r}" else "0"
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
            modoNome = l.optString("modo_nome").takeIf { it.isNotBlank() && it != "null" },
            nossos = lista("nossos"),
            deles = lista("deles"),
            bans = bans,
            somosPrimeiros = if (l.has("somos_primeiros") && !l.isNull("somos_primeiros")) l.getBoolean("somos_primeiros") else null,
            prep = l.optBoolean("prep", false),
            aVista = l.optBoolean("a_vista", false),
            trancadosNos = l.optJSONArray("trancados_nos")?.let { a -> (0 until a.length()).map { a.optBoolean(it) } } ?: emptyList(),
            trancadosDeles = l.optJSONArray("trancados_deles")?.let { a -> (0 until a.length()).map { a.optBoolean(it) } } ?: emptyList(),
            coberto = l.optBoolean("coberto", false),
            geo = l.optJSONArray("geo")?.let { a -> (0 until a.length()).map { a.optDouble(it).toFloat() } } ?: emptyList(),
        )
    }
    val equipa = ArrayList<Membro>()
    j.optJSONArray("equipa")?.let { a ->
        for (i in 0 until a.length()) {
            val o = a.getJSONObject(i)
            equipa += Membro(o.optInt("linha"), o.optString("nome"), o.intOuNull("pick"), o.intOuNull("ban"), o.optBoolean("feito", false))
        }
    }
    val amigos = ArrayList<String>()
    j.optJSONArray("amigos")?.let { a -> for (i in 0 until a.length()) amigos += a.optString(i) }
    val plano = j.optJSONObject("plano")?.let { p ->
        val linhas = ArrayList<LinhaPlano>()
        p.optJSONArray("linhas")?.let { a ->
            for (i in 0 until a.length()) {
                val o = a.getJSONObject(i)
                val vs = ArrayList<Confronto>()
                o.optJSONArray("vs")?.let { v -> for (k in 0 until v.length()) { val x = v.getJSONArray(k); vs += Confronto(x.getInt(0), x.getDouble(1)) } }
                val procura = o.optJSONArray("procura")?.let { x -> Confronto(x.getInt(0), x.getDouble(1)) }
                val ev = o.optJSONArray("evita")
                val evita = ev?.let { x -> Confronto(x.getInt(0), x.getDouble(1)) }
                val ajuda = ev?.let { x -> if (x.length() > 2 && !x.isNull(2)) x.getInt(2) else null }
                linhas += LinhaPlano(o.getInt("brawler"), o.optBoolean("eu"), o.optString("classe"), o.optString("posicao"),
                    o.optString("intensidade"), o.optString("estilo"), o.optString("colega"), o.intOuNull("adversario"), vs,
                    procura, evita, ajuda, o.optString("faz"), o.optString("evitar"),
                    o.optString("nome").takeIf { it.isNotBlank() && it != "null" })
            }
        }
        val obj = if (p.isNull("objetivo")) null else p.optString("objetivo").let { t ->
            Regex("\\{b(\\d+)\\}").replace(t) { m -> nomes(m.groupValues[1].toInt()) }
        }
        val foco = p.optJSONArray("foco")?.let { x -> Confronto(x.getInt(0), x.getDouble(1)) }
        Plano(p.optDouble("previsao", 0.5), linhas, obj, foco, buildDe(p.optJSONObject("build")),
            mapaId = p.optInt("mapa_id", 0), grupo = p.optInt("grupo", 1),
            rivaisLidos = p.optJSONArray("rivais_lidos")?.inteiros() ?: emptyList(),
            lidos = p.optInt("lidos", 0), esperados = p.optInt("esperados", 6),
            parcial = p.optBoolean("parcial", true) || !p.has("previsao"),
            semMapa = p.optBoolean("sem_mapa"), personalizado = p.optBoolean("personalizado"),
            previsaoBase = if (p.has("previsao_base")) p.optDouble("previsao_base") else null,
            cego = p.optBoolean("cego", false),
            pior = if (p.has("pior")) p.optDouble("pior") else null, melhor = if (p.has("melhor")) p.optDouble("melhor") else null,
            cenarios = p.optInt("cenarios", 0),
            // aqui vem [brawler, hipótese, pontos]
            provaveis = provaveis(p.optJSONArray("provaveis")).map { Provavel(it.brawler, it.prob, it.pontos) },
            piorEquipa = p.optJSONArray("pior_equipa")?.inteiros() ?: emptyList(),
            melhorEquipa = p.optJSONArray("melhor_equipa")?.inteiros() ?: emptyList())
    }
    return Resposta(
        leitura = leitura,
        euLinha = j.intOuNull("eu_linha"),
        amigos = amigos,
        equipa = equipa,
        plano = plano,
        banir = sugestoes(j.optJSONArray("banir"), nomes),
        bansEquipa = sugestoes(j.optJSONArray("bans_equipa"), nomes),
        melhores = sugestoes(j.optJSONArray("os_teus_melhores"), nomes),
        paraTi = sugestoes(j.optJSONArray("para_ti"), nomes),
        colegas = sugestoes(j.optJSONArray("para_colegas"), nomes),
        batalhas = j.intOuNull("batalhas"),
        faixa = if (j.has("faixa")) j.optString("faixa") else null,
        erro = if (j.has("erro")) j.optString("erro") else null,
        pronto = j.optBoolean("pronto", true),
        novo = j.optBoolean("novo", false),
        recuperado = j.optBoolean("recuperado", false),
        falta = if (j.has("falta")) j.optString("falta") else null,
        meuSlot = j.intOuNull("meu_slot"),
        simultaneo = j.optBoolean("simultaneo", false),
        aviso = j.optString("aviso").takeIf { it.isNotBlank() && it != "null" },
        fim = j.optString("fim").takeIf { it.isNotBlank() && it != "null" },
        comentarios = j.optJSONArray("comentarios")?.let { a ->
            (0 until a.length()).mapNotNull { i ->
                val o = a.optJSONObject(i) ?: return@mapNotNull null
                val t = Regex("\\{b(\\d+)\\}").replace(o.optString("txt")) { m -> nomes(m.groupValues[1].toInt()) }
                if (t.isBlank()) null else Comentario(o.optString("k"), t, o.optString("tipo", "info"), o.intOuNull("b"))
            }
        } ?: emptyList(),
        draftPct = if (j.has("draft_pct") && !j.isNull("draft_pct")) j.optDouble("draft_pct") else null,
        colegaBaneOTeu = j.intOuNull("colega_bane_o_teu"),
        trio = j.optJSONArray("trio")?.let { t -> (0 until t.length()).mapNotNull { i -> t.optJSONObject(i)?.let { o ->
            Guardado(o.optInt("brawler"), if (o.optBoolean("eu")) "tu" else o.optString("nome", "").ifBlank { "amigo" }) } } } ?: emptyList(),
        colegasBanem = j.optJSONArray("colegas_banem")?.let { a -> (0 until a.length()).map { a.optInt(it) }.filter { it > 0 } } ?: emptyList(),
        amigoAgora = j.optJSONObject("amigo_agora")?.let { o ->
            val recs = o.optJSONArray("recs")?.let { a -> (0 until a.length()).map { a.optInt(it) }.filter { it > 0 } } ?: emptyList()
            val nome = o.optString("nome")
            if (nome.isBlank() || recs.isEmpty()) null else AmigoAgora(nome, recs)
        },
        pedirClasse = j.optString("pedir_classe").takeIf { it.isNotBlank() && it != "null" },
        delesPorLer = j.optInt("deles_por_ler", 0),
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

    /** Corpo da resposta (também em erro HTTP: o servidor responde sempre em JSON). */
    private fun corpo(c: HttpURLConnection): String {
        val s = (if (c.responseCode in 200..299) c.inputStream else c.errorStream) ?: throw java.io.IOException("HTTP ${c.responseCode}")
        return s.bufferedReader().use { it.readText() }
    }

    // A ligação só se fecha quando há erro: com a resposta lida até ao fim, fica aberta e o pedido seguinte
    // reaproveita-a (sem novo aperto de mão TLS, ~100-300 ms a menos por leitura em dados móveis).
    fun getJson(caminho: String, cabecalhos: Map<String, String> = emptyMap()): Any {
        val c = abrir(caminho)
        cabecalhos.forEach { (k, v) -> c.setRequestProperty(k, v) }
        try {
            val txt = corpo(c)
            return if (txt.trimStart().startsWith("[")) JSONArray(txt) else JSONObject(txt)
        } catch (e: Exception) {
            c.disconnect()
            throw e
        }
    }

    /** sonda = altura da captura inteira quando a imagem é só a zona pequena do "VS" (fora do draft). */
    fun ler(jpeg: ByteArray, sessao: String, tag: String, sonda: Int? = null, movimento: String? = null,
            cartao: String? = null, medida: String? = null, tapa: String? = null, toque: Boolean = false,
            espreita: Boolean = false, quadro: Long? = null): JSONObject {
        val c = abrir("/api/ler", "POST")
        // Há apenas um pedido de imagem em curso. Um bloqueio não pode gastar o turno inteiro.
        c.connectTimeout = 2400
        c.readTimeout = if (sonda == null) 3500 else 2200
        c.doOutput = true
        c.setRequestProperty("Content-Type", "image/jpeg")
        c.setRequestProperty("X-Sessao", sessao)
        c.setRequestProperty("X-Tag", tag)
        if (sonda != null) c.setRequestProperty("X-Sonda", sonda.toString())
        if (movimento != null) c.setRequestProperty("X-Mov", movimento)
        if (cartao != null) c.setRequestProperty("X-Cartao", cartao)
        if (medida != null) c.setRequestProperty("X-Medida", medida)
        if (tapa != null) c.setRequestProperty("X-Tapa", tapa)
        if (toque) c.setRequestProperty("X-Toque", "1")
        if (espreita) c.setRequestProperty("X-Espreita", "1")
        if (quadro != null) c.setRequestProperty("X-Quadro", quadro.toString())
        c.setFixedLengthStreamingMode(jpeg.size)
        try {
            c.outputStream.use { it.write(jpeg) }
            return JSONObject(corpo(c))
        } catch (e: Exception) {
            c.disconnect()
            throw e
        }
    }

    fun resumo(tag: String, desde: Long, eu: Int?, prev: Double?): JSONObject {
        val t = tag.trim().uppercase().removePrefix("#")
        return getJson("/api/resumo/$t?desde=$desde" + (eu?.let { "&eu=$it" } ?: "") +
                (prev?.let { "&prev=" + String.format(java.util.Locale.ROOT, "%.3f", it) } ?: "")) as JSONObject
    }

    fun bytes(caminho: String): ByteArray? {
        val c = abrir(caminho)
        return try {
            if (c.responseCode == 200) c.inputStream.use { it.readBytes() } else { c.disconnect(); null }
        } catch (e: Exception) {
            c.disconnect()
            null
        }
    }
}

/** Imagens pequenas do servidor (ícones de rank e de perfil), guardadas no telemóvel durante 14 dias. */
object Imagens {
    private val memoria = ConcurrentHashMap<String, Bitmap>()

    fun carregar(ctx: Context, caminho: String): Bitmap? {
        memoria[caminho]?.let { return it }
        val f = File(ctx.cacheDir, "i_" + caminho.trim('/').replace('/', '_') + ".png")
        val bytes = if (f.exists() && System.currentTimeMillis() - f.lastModified() < 14L * 86400_000) f.readBytes()
        else Api.bytes(caminho)?.also { runCatching { f.writeBytes(it) } } ?: f.takeIf { it.exists() }?.readBytes()
        val bm = bytes?.let { BitmapFactory.decodeByteArray(it, 0, it.size) } ?: return null
        bm.setHasMipMap(true)          // desenhadas pequenas ficam lisas, sem serrilha
        memoria[caminho] = bm
        return bm
    }
}

object BuildConfigLite {
    var versao = "1"
}

// ---------- nomes e imagens dos brawlers ----------
object Brawlers {
    @Volatile var nomes: Map<Int, String> = emptyMap()
    /** Tipo de brawler com o nome que o jogo lhe dá na lista de escolha (é por ele que se procura). */
    @Volatile var classes: Map<Int, String> = emptyMap()
    private val imagens = ConcurrentHashMap<Int, Bitmap>()

    fun nome(id: Int): String = nomes[id] ?: "#$id"

    /** Curto, para caber na carta: "Damage Dealer" fica "Damage". */
    fun classe(id: Int): String? = classes[id]?.let { if (it.startsWith("Damage")) "Damage" else it }

    fun bonito(n: String): String = n.lowercase().split(" ").joinToString(" ") { p ->
        p.split("-").joinToString("-") { s -> s.replaceFirstChar { it.uppercase() } }
    }

    @Volatile private var ultimaCarga = 0L

    /** Lê os nomes do servidor (e guarda uma cópia); sem rede usa a cópia. Repete sozinho se ficar sem nomes. */
    fun carregarNomes(ctx: Context) {
        ultimaCarga = System.currentTimeMillis()
        val f = File(ctx.filesDir, "brawlers.json")
        try {
            val a = Api.getJson("/api/brawlers") as JSONArray
            if (a.length() > 0) f.writeText(a.toString())
        } catch (_: Exception) {
        }
        try {
            val a = JSONArray(f.readText())
            val m = HashMap<Int, String>()
            val cl = HashMap<Int, String>()
            for (i in 0 until a.length()) {
                val o = a.getJSONObject(i)
                m[o.getInt("id")] = bonito(o.getString("nome"))
                o.optString("classe").takeIf { it.isNotBlank() && it != "null" }?.let { cl[o.getInt("id")] = it }
            }
            nomes = m
            classes = cl
        } catch (_: Exception) {
        }
    }

    fun precisaCarregar(): Boolean = nomes.isEmpty() && System.currentTimeMillis() - ultimaCarga > 30_000

    fun imagem(ctx: Context, id: Int): Bitmap? {
        imagens[id]?.let { return it }
        val f = File(ctx.cacheDir, "b$id.png")
        val bytes = if (f.exists() && System.currentTimeMillis() - f.lastModified() < 14L * 86400_000) f.readBytes()
        else Api.bytes("/api/img/$id")?.also { runCatching { f.writeBytes(it) } } ?: f.takeIf { it.exists() }?.readBytes()
        val bm = bytes?.let { BitmapFactory.decodeByteArray(it, 0, it.size) } ?: return null
        imagens[id] = bm
        return bm
    }
}

/** Uma novidade do cartão do Trunfo fora do draft (o teu dia, amigos, brawlers, buffs e nerfs, meta). */
data class NovidadeInfo(val tipo: String, val titulo: String, val texto: String, val brawler: Int?, val rank: Int?)

fun novidadesDe(j: JSONObject): List<NovidadeInfo> {
    val a = j.optJSONArray("itens") ?: return emptyList()
    return (0 until a.length()).mapNotNull { i ->
        val o = a.optJSONObject(i) ?: return@mapNotNull null
        val t = o.optString("titulo").takeIf { it.isNotBlank() } ?: return@mapNotNull null
        NovidadeInfo(o.optString("tipo"), t, o.optString("texto"), o.intOuNull("brawler"), o.intOuNull("rank"))
    }
}

// ---------- o que subir a seguir (/api/melhorias) ----------
/** [nível] 0 = não tens o brawler. em100: em quantos de cada 100 drafts do teu rank entrava nas tuas 3 sugestões. */
data class Subida(val brawler: Int, val nome: String, val nivel: Int, val hyper: Boolean, val em100: Int, val moedas: Int, val pontos: Int,
                  val porque: String)
data class Peca(val brawler: Int, val nome: String, val item: Int, val itemNome: String, val tipo: String, val moedas: Int, val porque: String)
data class Fraco(val modo: String, val pontos: Double, val brawler: Int?, val brawlerNome: String?)
data class Melhorias(val subir: List<Subida>, val hyper: List<Subida>, val pecas: List<Peca>, val novos: List<Subida>, val fraco: Fraco?,
                     val prontos: Int, val drafts: Int) {
    val vazio get() = subir.isEmpty() && hyper.isEmpty() && pecas.isEmpty() && novos.isEmpty()
}

fun melhoriasDe(j: JSONObject): Melhorias? {
    if (!j.has("subir")) return null
    fun subidas(k: String): List<Subida> = j.optJSONArray(k)?.let { a ->
        (0 until a.length()).mapNotNull { i ->
            a.optJSONObject(i)?.let { o ->
                Subida(o.optInt("brawler"), o.optString("nome"), o.optInt("nivel"), o.optBoolean("hyper"), o.optInt("em100"), o.optInt("moedas"),
                    o.optInt("pontos"), o.optString("porque"))
            }
        }
    } ?: emptyList()
    val pecas = j.optJSONArray("pecas")?.let { a ->
        (0 until a.length()).mapNotNull { i ->
            a.optJSONObject(i)?.let { o ->
                Peca(o.optInt("brawler"), o.optString("nome"), o.optInt("item"), o.optString("item_nome"), o.optString("tipo"), o.optInt("moedas"),
                    o.optString("porque"))
            }
        }
    } ?: emptyList()
    val f = j.optJSONObject("fraco")?.let {
        Fraco(it.optString("nome"), it.optDouble("pontos"), it.intOuNull("brawler"),
            if (it.isNull("brawler_nome")) null else it.optString("brawler_nome"))
    }
    return Melhorias(subidas("subir"), subidas("hyper"), pecas, subidas("novos"), f, j.optInt("prontos"), j.optInt("drafts"))
}
