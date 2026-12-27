package pt.dinissousa.trunfo

import android.content.Context
import org.json.JSONObject

/** Só no aparelho. Uma previsão por draft, comparada com a primeira ronda decisiva se for a primeira da série.
 * A etiqueta do grupo conta telemóveis ligados, não identifica pessoas nem presume que seguiram a sugestão. */
object HistoricoDraft {
    fun registar(ctx: Context, tag: String, p: Plano, r: Resumo, dados: JSONObject): String? {
        val fim = dados.optLong("primeiro_fim", 0L)
        if (fim <= 0L || p.parcial || p.semMapa || p.mapaId <= 0 || p.mapaId != dados.optInt("mapa_id")) return null
        if (p.previsao !in 0.0..1.0 || p.grupo !in 1..3 || p.linhas.size != 3) return null
        if (p.linhas.map { it.brawler }.sorted() != r.nossos.map { it.brawler }.sorted()) return null
        if (!p.cego && p.rivaisLidos.sorted() != r.deles.map { it.brawler }.sorted()) return null
        val venceu = when (r.jogos.firstOrNull()) {
            "vitoria" -> 1
            "derrota" -> 0
            else -> return null
        }
        val loja = ctx.getSharedPreferences("trunfo", Context.MODE_PRIVATE)
        val chave = "draft2.${tag.trim().uppercase()}.${p.grupo}.${p.cego}"
        val linhas = loja.getString(chave, "").orEmpty().split(';').filter { it.isNotBlank() }.toMutableList()
        if (linhas.none { it.substringBefore(',') == fim.toString() }) {
            linhas.add("$fim,$venceu,${p.previsao}")
            while (linhas.size > 50) linhas.removeAt(0)
            loja.edit().putString(chave, linhas.joinToString(";")).apply()
        }
        val v = linhas.sumOf { it.split(',')[1].toInt() }
        val esperado = Math.round(100 * linhas.map { it.split(',')[2].toDouble() }.average())
        val formato = if (p.cego) "às cegas" else "por turnos"
        val grupo = when (p.grupo) { 3 -> "Trio"; 2 -> "Duo"; else -> "Solo" }
        return "$grupo no Trunfo · $formato · 1.ª ronda\n$v/${linhas.size} vitórias · média prevista $esperado%"
    }
}
