package pt.dinissousa.trunfo

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool

/**
 * Sons curtos (feitos com o ElevenLabs) nos momentos que contam: começam os bans, chega a tua vez, o plano está
 * pronto, ganhaste ou perdeste. Volume baixo, por cima do jogo, e nunca o mesmo som duas vezes em 8 s.
 * Desligam-se na app (Definições > Sons).
 */
class Sons(ctx: Context) {
    private val pool = SoundPool.Builder().setMaxStreams(2).setAudioAttributes(
        AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()
    ).build()
    private val ids = mapOf(
        "vez" to pool.load(ctx, R.raw.som_vez, 1),
        "ban" to pool.load(ctx, R.raw.som_ban, 1),
        "plano" to pool.load(ctx, R.raw.som_plano, 1),
        "vitoria" to pool.load(ctx, R.raw.som_vitoria, 1),
        "derrota" to pool.load(ctx, R.raw.som_derrota, 1),
    )
    private val ultimo = HashMap<String, Long>()
    private val prefs = Prefs(ctx)

    fun tocar(nome: String) {
        if (!prefs.sons || prefs.mudo) return
        val id = ids[nome] ?: return
        val agora = System.currentTimeMillis()
        if (agora - (ultimo[nome] ?: 0L) < 8_000) return
        ultimo[nome] = agora
        val v = if (nome == "vez") 0.7f else 0.5f
        pool.play(id, v, v, 1, 0, 1f)
    }

    fun libertar() = pool.release()

    companion object {
        /** O momento do draft que pede som, a partir do que o overlay mostra (null = nenhum). */
        fun momento(e: EstadoUi): String? {
            if (e.captura != Captura.ATIVA) return null
            val r = e.resposta
            val l = r?.leitura
            if (l?.draft == true) {
                if (r.plano != null) return "plano"
                return when (l.fase) { "ban" -> if (r.pronto) "ban" else "draft"; "minha_vez" -> "vez"; else -> "draft" }
            }
            val res = e.resumo
            if (e.posJogo == 2 && res != null) return "res:${res.resultado}:${res.jogos.size}"
            return null
        }

        /** O som da passagem de um momento para o outro. */
        fun somDe(momento: String?): String? = when {
            momento == null -> null
            momento.startsWith("res:vitoria") -> "vitoria"
            momento.startsWith("res:derrota") -> "derrota"
            momento in setOf("ban", "vez", "plano") -> momento
            else -> null
        }
    }
}
