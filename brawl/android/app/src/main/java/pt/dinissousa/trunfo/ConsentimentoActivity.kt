package pt.dinissousa.trunfo

import android.app.Activity
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Bundle

/** Ecrã invisível que só pede ao Android autorização para ler o ecrã e passa a resposta ao serviço. */
class ConsentimentoActivity : Activity() {
    private val pedido = 41

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val mpm = getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        @Suppress("DEPRECATION")
        startActivityForResult(mpm.createScreenCaptureIntent(), pedido)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        val i = Intent(this, TrunfoService::class.java)
        if (requestCode == pedido && resultCode == RESULT_OK && data != null) {
            i.action = TrunfoService.CAPTURA
            i.putExtra(TrunfoService.EXTRA_CODIGO, resultCode)
            i.putExtra(TrunfoService.EXTRA_DADOS, data)
        } else {
            i.action = TrunfoService.SEM_CAPTURA
        }
        startForegroundService(i)
        finish()
        @Suppress("DEPRECATION")
        overridePendingTransition(0, 0)
    }
}
