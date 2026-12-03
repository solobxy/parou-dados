package pt.dinissousa.trunfo

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * O Trunfo liga-se sozinho depois de o telemóvel reiniciar e depois de cada atualização da app (a atualização
 * fecha o serviço e, antes, ficava desligado sem dizer nada). Se o Android não deixar, aparece uma notificação
 * para o ligar com um toque.
 */
object Arranque {
    private const val CANAL = "estado"
    private const val NOTIF = 4031

    /** Liga o serviço se a pessoa o tinha ligado. Devolve false se o Android não deixou. */
    fun religar(ctx: Context): Boolean {
        val prefs = Prefs(ctx)
        if (!prefs.ligado || prefs.tag.isBlank() || TrunfoService.aCorrer) return true
        val ok = runCatching {
            ctx.startForegroundService(Intent(ctx, TrunfoService::class.java).setAction(TrunfoService.LIGAR))
        }.isSuccess
        if (!ok) avisarDesligado(ctx)
        return ok
    }

    fun avisarDesligado(ctx: Context) {
        if (!Avisos.podeNotificar(ctx)) return
        val nm = ctx.getSystemService(NotificationManager::class.java) ?: return
        nm.createNotificationChannel(NotificationChannel(CANAL, "Trunfo desligado", NotificationManager.IMPORTANCE_DEFAULT).apply {
            description = "Avisa quando o Android desligou o Trunfo"
        })
        val abrir = PendingIntent.getActivity(ctx, 30,
            Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = Notification.Builder(ctx, CANAL)
            .setSmallIcon(R.drawable.ic_marca)
            .setColor(0xFFFFC83D.toInt())
            .setContentTitle("O Trunfo foi desligado")
            .setContentText("O Android fechou-o. Toca para voltar a ligar.")
            .setContentIntent(abrir)
            .setAutoCancel(true)
            .build()
        runCatching { nm.notify(NOTIF, n) }
    }

    fun limparAviso(ctx: Context) {
        runCatching { ctx.getSystemService(NotificationManager::class.java)?.cancel(NOTIF) }
    }
}

class ArranqueReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        when (intent.action) {
            Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED -> {
                runCatching { Avisos.agendar(ctx) }
                Arranque.religar(ctx)
            }
        }
    }
}
