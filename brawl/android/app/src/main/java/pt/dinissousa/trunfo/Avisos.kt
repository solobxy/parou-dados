package pt.dinissousa.trunfo

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import kotlin.concurrent.thread

/** Uma notificação do servidor, guardada para a lista "Para ti" da app. */
data class Aviso(val id: String, val tipo: String, val titulo: String, val texto: String, val brawler: Int?, val ts: Long,
                 val rank: Int? = null)

/**
 * Notificações: dicas sobre o jogo de cada pessoa e buffs/nerfs que lhe importam.
 * O servidor decide o quê e quando (sem repetir, no máximo uma dica por dia); a app só pergunta de 3 em 3 horas
 * (JobScheduler do Android: sem bibliotecas, sobrevive a reinícios, respeita a poupança de bateria) e mostra.
 */
object Avisos {
    const val CANAL_DICAS = "dicas"
    const val CANAL_BALANCO = "balanco"
    const val CANAL_AMIGOS = "amigos"
    private const val TRABALHO = 4021
    private const val MAX_GUARDADAS = 20
    private const val INTERVALO = 3_600_000L

    fun canais(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java) ?: return
        nm.createNotificationChannel(NotificationChannel(CANAL_DICAS, "Dicas para ti", NotificationManager.IMPORTANCE_DEFAULT).apply {
            description = "O que subir a seguir, hypercharges, mapas novos e dicas sobre o teu jogo"
        })
        nm.createNotificationChannel(NotificationChannel(CANAL_BALANCO, "Buffs e nerfs", NotificationManager.IMPORTANCE_DEFAULT).apply {
            description = "Mudanças de balanço oficiais e o que mudaram nas vitórias do Ranked"
        })
        nm.createNotificationChannel(NotificationChannel(CANAL_AMIGOS, "Ranks dos amigos", NotificationManager.IMPORTANCE_DEFAULT).apply {
            description = "Quando um amigo com o Trunfo, com quem já jogaste Ranked, sobe ou desce de rank"
        })
    }

    /** Liga (ou desliga) a verificação periódica conforme a preferência e a tag. */
    fun agendar(ctx: Context) {
        val js = ctx.getSystemService(JobScheduler::class.java) ?: return
        val prefs = Prefs(ctx)
        if (!prefs.avisos || prefs.tag.isBlank()) {
            js.cancel(TRABALHO)
            return
        }
        // de hora a hora (as subidas de rank dos amigos chegam a tempo); quem tinha o trabalho antigo de 3 em 3 h
        // fica com o novo
        if (js.getPendingJob(TRABALHO)?.intervalMillis == INTERVALO) return
        val info = JobInfo.Builder(TRABALHO, ComponentName(ctx, AvisosJob::class.java))
            .setPeriodic(INTERVALO, 20 * 60_000L)
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setPersisted(true)
            .build()
        runCatching { js.schedule(info) }
    }

    fun podeNotificar(ctx: Context): Boolean {
        if (Build.VERSION.SDK_INT >= 33 &&
            ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return false
        return ctx.getSystemService(NotificationManager::class.java)?.areNotificationsEnabled() == true
    }

    /** Pergunta ao servidor se há novidades. notificar=false: só guarda (a app está aberta e mostra-as).
     *  Bloqueia: correr fora da thread principal. Devolve quantas chegaram. */
    fun verificar(ctx: Context, notificar: Boolean = true): Int {
        val prefs = Prefs(ctx)
        val tag = prefs.tag.removePrefix("#").trim()
        if (tag.isBlank() || !prefs.avisos) return 0
        val r = runCatching { Api.getJson("/api/notificacoes/$tag", mapOf("X-Disp" to prefs.dispositivo)) as JSONObject }.getOrNull() ?: return 0
        val a = r.optJSONArray("notificacoes") ?: return 0
        if (a.length() == 0) return 0
        canais(ctx)
        val nm = ctx.getSystemService(NotificationManager::class.java)
        val pode = notificar && podeNotificar(ctx)
        val novas = mutableListOf<Aviso>()
        for (i in 0 until a.length()) {
            val o = a.optJSONObject(i) ?: continue
            val n = Aviso(o.optString("id"), o.optString("tipo"), o.optString("titulo"), o.optString("texto"),
                if (o.has("brawler") && !o.isNull("brawler")) o.optInt("brawler") else null,
                o.optLong("ts", System.currentTimeMillis() / 1000),
                if (o.has("rank") && !o.isNull("rank")) o.optInt("rank") else null)
            if (n.titulo.isBlank()) continue
            novas += n
            if (!pode || nm == null) continue
            val canal = when (n.tipo) {
                "balanco", "impacto", "meta" -> CANAL_BALANCO
                "amigo" -> CANAL_AMIGOS
                else -> CANAL_DICAS
            }
            val abrir = PendingIntent.getActivity(ctx, 10,
                Intent(ctx, MainActivity::class.java).putExtra("novidades", true)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            val nt = Notification.Builder(ctx, canal)
                .setSmallIcon(R.drawable.ic_marca)
                .setColor(0xFF7420DE.toInt())
                .setContentTitle(n.titulo)
                .setContentText(n.texto)
                .setStyle(Notification.BigTextStyle().bigText(n.texto))
                .setContentIntent(abrir)
                .setAutoCancel(true)
                .apply { n.brawler?.let { b -> runCatching { Brawlers.imagem(ctx, b) }.getOrNull()?.let { setLargeIcon(it) } } }
                .build()
            runCatching { nm.notify(n.id.hashCode(), nt) }
        }
        prefs.juntarNovidades(novas)
        return novas.size
    }

    fun guardadas(ctx: Context): List<Aviso> = Prefs(ctx).novidades()

    internal fun paraJson(l: List<Aviso>): String = JSONArray().apply {
        l.forEach { n ->
            put(JSONObject().put("id", n.id).put("tipo", n.tipo).put("titulo", n.titulo).put("texto", n.texto)
                .put("brawler", n.brawler ?: JSONObject.NULL).put("ts", n.ts).put("rank", n.rank ?: JSONObject.NULL))
        }
    }.toString()

    internal fun deJson(s: String?): List<Aviso> = runCatching {
        val a = JSONArray(s ?: "[]")
        (0 until a.length()).mapNotNull { i ->
            a.optJSONObject(i)?.let { o ->
                Aviso(o.optString("id"), o.optString("tipo"), o.optString("titulo"), o.optString("texto"),
                    if (o.isNull("brawler")) null else o.optInt("brawler"), o.optLong("ts"),
                    if (!o.has("rank") || o.isNull("rank")) null else o.optInt("rank"))
            }
        }
    }.getOrDefault(emptyList())

    internal fun juntar(velhas: List<Aviso>, novas: List<Aviso>): List<Aviso> =
        (novas + velhas).distinctBy { it.id }.sortedByDescending { it.ts }.take(MAX_GUARDADAS)
}

/** Corre de 3 em 3 horas (o Android escolhe o momento, com rede). */
class AvisosJob : JobService() {
    @Volatile private var t: Thread? = null

    override fun onStartJob(params: JobParameters): Boolean {
        t = thread(name = "avisos") {
            // ligado pela pessoa mas fechado pelo Android (poupança de bateria): volta a ligar ou avisa
            runCatching { Arranque.religar(applicationContext) }
            runCatching { Avisos.verificar(applicationContext) }
            jobFinished(params, false)
        }
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean {
        t?.interrupt()
        return true
    }
}
