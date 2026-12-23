package pt.dinissousa.trunfo

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import org.json.JSONObject

/**
 * O comentador (voz feita com o ElevenLabs): diz o nome de cada brawler quando alguém o tranca, "Your turn" na tua vez e
 * "Three, two, one" nos últimos segundos. Os 115 sons vêm dentro da app e já descodificados na memória: tocam logo, sem
 * internet. Sai pelo volume de multimédia, como o jogo.
 */
class Voz(ctx: Context) {
    private val pool = SoundPool.Builder().setMaxStreams(2).setAudioAttributes(
        AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()
    ).build()
    private val ids = HashMap<String, Int>()
    private val dur = HashMap<String, Int>()
    private val prefs = Prefs(ctx)
    private val h = Handler(Looper.getMainLooper())
    private var livreEm = 0L
    private var canal = 0
    private val fila = ArrayList<Runnable>()

    init {
        runCatching {
            val j = JSONObject(ctx.assets.open("voz/duracoes.json").bufferedReader().use { it.readText() })
            for (k in j.keys()) {
                dur[k] = j.getInt(k)
                ctx.assets.openFd("voz/$k.ogg").use { ids[k] = pool.load(it, 1) }
            }
        }
    }

    val ligada get() = prefs.voz && !prefs.mudo

    private fun tocar(k: String) {
        val id = ids[k] ?: return
        if (!ligada) return
        canal = pool.play(id, 1f, 1f, 1, 0, 1f)
        livreEm = SystemClock.uptimeMillis() + (dur[k] ?: 600)
    }

    /** Nomes seguidos: um a seguir ao outro, sem se atropelarem. Um que já teria de esperar 1,6 s não se diz. */
    fun nome(brawler: Int) = h.post {
        val agora = SystemClock.uptimeMillis()
        val espera = (livreEm - agora - 60).coerceAtLeast(0)
        if (espera > 1_600) return@post
        por(brawler.toString(), espera)
    }

    fun tuaVez() = h.post { por("vez", (livreEm - SystemClock.uptimeMillis() - 60).coerceIn(0, 700)) }

    private fun por(k: String, espera: Long) {
        if (espera == 0L) { tocar(k); return }
        livreEm = SystemClock.uptimeMillis() + espera + (dur[k] ?: 600)
        lateinit var r: Runnable
        r = Runnable { fila.remove(r); tocar(k) }
        fila += r
        h.postDelayed(r, espera)
    }

    /** A contagem manda em tudo: cala o que estiver a tocar e sai no segundo certo. */
    fun numero(n: Int) = h.post {
        fila.forEach(h::removeCallbacks); fila.clear()
        if (canal != 0) pool.stop(canal)
        tocar(n.toString())
    }

    fun calar() = h.post { fila.forEach(h::removeCallbacks); fila.clear(); if (canal != 0) pool.stop(canal); livreEm = 0 }

    fun libertar() = pool.release()

    companion object {
        /** O som demora isto a sair do altifalante depois do pedido (SoundPool já carregado). */
        const val ATRASO_MS = 50L
    }
}
