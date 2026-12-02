package pt.dinissousa.trunfo

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.graphics.Point
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.MotionEvent
import android.view.WindowManager
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.lifecycle.LifecycleService
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.setViewTreeLifecycleOwner
import androidx.lifecycle.setViewTreeViewModelStoreOwner
import androidx.savedstate.setViewTreeSavedStateRegistryOwner
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.util.UUID

/**
 * Serviço em primeiro plano do Trunfo:
 *  - vigia se o Brawl Stars está aberto (Acesso de utilização) e mostra/esconde o overlay;
 *  - depois de o Dinis aceitar a captura, tira uma imagem pequena do ecrã, envia ao servidor e mostra a resposta.
 * Nunca toca no jogo. Durante a partida não lê nada (pausa ~75 s depois de cada draft) e entre leituras a
 * captura fica desligada (sem custo de GPU). Fora do draft só envia a zona pequena do "VS" (~5 KB a cada 2 s),
 * para gastar poucos dados móveis; no draft envia a captura de 540 px.
 * Depois do jogo, vai buscar o resumo ao battlelog oficial (dados que a Supercell publica no fim da partida).
 */
class TrunfoService : LifecycleService() {

    companion object {
        const val LIGAR = "pt.dinissousa.trunfo.LIGAR"
        const val CAPTURA = "pt.dinissousa.trunfo.CAPTURA"
        const val SEM_CAPTURA = "pt.dinissousa.trunfo.SEM_CAPTURA"
        const val PARAR = "pt.dinissousa.trunfo.PARAR"
        const val EXTRA_CODIGO = "codigo"
        const val EXTRA_DADOS = "dados"
        private const val CANAL = "trunfo"
        private const val NOTIF = 7
        private const val ALTURA_CAPTURA = 540

        val ui = MutableStateFlow(EstadoUi())
        @Volatile var aCorrer = false
    }

    private lateinit var wm: WindowManager
    private lateinit var prefs: Prefs
    private var vista: ComposeView? = null
    private var dono: OverlayDono? = null
    private var params: WindowManager.LayoutParams? = null

    private var projecao: MediaProjection? = null
    private var vd: VirtualDisplay? = null
    private var leitor: ImageReader? = null
    private var capW = 0
    private var capH = 0
    private var bmReuso: Bitmap? = null

    private var jobVigia: Job? = null
    private var jobCaptura: Job? = null
    private var jobFechar: Job? = null
    @Volatile private var jobPlano: Job? = null
    @Volatile private var jobResumo: Job? = null
    private var ultimoBs = 0L
    private var ultimoPacote = ""
    private var ultimaConsulta = 0L
    private var sessao = UUID.randomUUID().toString()
    private var ultimoDraft = 0L
    private var semDraftSeguidos = 0
    private var pausaAte = 0L
    @Volatile private var forcarCompleto = false   // a sonda viu o "VS": a próxima captura vai inteira
    private var sondaFalsaAte = 0L
    private var aArrastar = false
    private val principal = Handler(Looper.getMainLooper())

    override fun onCreate() {
        super.onCreate()
        ui.value = EstadoUi()     // o estado é estático: limpa o que ficou de um serviço anterior
        wm = getSystemService(WINDOW_SERVICE) as WindowManager
        prefs = Prefs(this)
        BuildConfigLite.versao = runCatching { packageManager.getPackageInfo(packageName, 0).versionName ?: "1" }.getOrDefault("1")
        criarCanal()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        super.onStartCommand(intent, flags, startId)
        when (intent?.action) {
            PARAR -> {
                desligarTudo()
                prefs.ligado = false
                stopSelf()
                return START_NOT_STICKY
            }
            CAPTURA -> {
                val codigo = intent.getIntExtra(EXTRA_CODIGO, 0)
                @Suppress("DEPRECATION")
                val dados: Intent? = if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(EXTRA_DADOS, Intent::class.java)
                else intent.getParcelableExtra(EXTRA_DADOS)
                emPrimeiroPlano(true)
                if (dados != null) iniciarCaptura(codigo, dados) else ui.update { it.copy(captura = Captura.DESLIGADA) }
            }
            SEM_CAPTURA -> {
                emPrimeiroPlano(projecao != null)
                ui.update { it.copy(captura = if (projecao != null) Captura.ATIVA else Captura.DESLIGADA) }
            }
            else -> emPrimeiroPlano(projecao != null)
        }
        aCorrer = true
        if (jobVigia == null) iniciarVigia()
        return START_STICKY
    }

    override fun onDestroy() {
        desligarTudo()
        aCorrer = false
        super.onDestroy()
    }

    // ---------------- notificação e primeiro plano ----------------
    private fun criarCanal() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CANAL, "Trunfo ligado", NotificationManager.IMPORTANCE_LOW).apply {
            description = "Mostra que o Trunfo está à espera do draft"
            setShowBadge(false)
        })
    }

    private fun notificacao(texto: String): Notification {
        val abrir = PendingIntent.getActivity(this, 1, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val parar = PendingIntent.getService(this, 2, Intent(this, TrunfoService::class.java).setAction(PARAR), PendingIntent.FLAG_IMMUTABLE)
        return Notification.Builder(this, CANAL)
            .setSmallIcon(R.drawable.ic_marca)
            .setContentTitle("Trunfo")
            .setContentText(texto)
            .setContentIntent(abrir)
            .setOngoing(true)
            .addAction(Notification.Action.Builder(null, "Desligar", parar).build())
            .build()
    }

    private fun emPrimeiroPlano(comCaptura: Boolean) {
        val n = notificacao(if (comCaptura) "A ler o draft quando abrires o Ranked" else "À espera do Brawl Stars")
        when {
            Build.VERSION.SDK_INT >= 34 -> {
                val tipo = ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE or
                        (if (comCaptura) ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION else 0)
                startForeground(NOTIF, n, tipo)
            }
            Build.VERSION.SDK_INT >= 29 -> startForeground(NOTIF, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
            else -> startForeground(NOTIF, n)
        }
    }

    // ---------------- Brawl Stars em primeiro plano? ----------------
    private fun pacoteAtual(): String {
        val usm = getSystemService(Context.USAGE_STATS_SERVICE) as UsageStatsManager
        val agora = System.currentTimeMillis()
        val desde = if (ultimaConsulta == 0L) agora - 60_000 else ultimaConsulta - 2_000
        ultimaConsulta = agora
        val ev = usm.queryEvents(desde, agora)
        val e = UsageEvents.Event()
        while (ev.hasNextEvent()) {
            ev.getNextEvent(e)
            if (e.eventType == UsageEvents.Event.ACTIVITY_RESUMED) {
                val p = e.packageName ?: continue
                // o nosso diálogo e o do sistema (pedido de captura) não contam como "saiu do jogo"
                if (p == packageName || p == "com.android.systemui") continue
                ultimoPacote = p
            }
        }
        return ultimoPacote
    }

    private fun iniciarVigia() {
        jobVigia = lifecycleScope.launch {
            launch(Dispatchers.IO) { Brawlers.carregarNomes(this@TrunfoService) }
            // a bolha fica invisível durante a partida: aí a janela deixa passar todos os toques para o jogo
            launch { ui.collect { atualizarToque(it) } }
            while (isActive) {
                if (Brawlers.precisaCarregar()) launch(Dispatchers.IO) { Brawlers.carregarNomes(this@TrunfoService) }
                val bs = runCatching { pacoteAtual() == PACOTE_BRAWL }.getOrDefault(false)
                val agora = System.currentTimeMillis()
                if (bs) ultimoBs = agora
                val visivel = agora - ultimoBs < 2_500
                ui.update { it.copy(bsAberto = visivel) }
                if (visivel) mostrarOverlay() else esconderOverlay()
                // fora do jogo há mais de 30 s: larga a captura (no regresso volta a pedir)
                if (!visivel && projecao != null && agora - ultimoBs > 30_000) pararCaptura()
                delay(1_200)
            }
        }
    }

    // ---------------- overlay ----------------
    private fun mostrarOverlay() {
        if (vista != null) return
        val tamanho = tamanhoEcra()
        val p = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                    WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or
                    WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH or
                    WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = (prefs.posX * tamanho.x).toInt()
            y = (prefs.posY * tamanho.y).toInt()
            if (Build.VERSION.SDK_INT >= 28) layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
        }
        val d = OverlayDono().also { it.criar() }
        val v = ComposeView(this).apply {
            setViewTreeLifecycleOwner(d)
            setViewTreeSavedStateRegistryOwner(d)
            setViewTreeViewModelStoreOwner(d)
            setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
            setContent {
                val e by ui.collectAsState()
                Overlay(
                    e,
                    onLigar = { pedirCaptura() },
                    onAlternar = { alternarCartao() },
                    onInicioArrasto = { inicioArrasto() },
                    onArrastar = { dx, dy -> arrastar(dx, dy) },
                    onFimArrasto = { guardarPosicao() },
                )
            }
            setOnTouchListener { _, ev ->
                if (ev.action == MotionEvent.ACTION_OUTSIDE && ui.value.expandido) ui.update { it.copy(expandido = false) }
                false
            }
            // o cartão abre para a direita e para baixo: se não couber, encosta a janela ao ecrã
            addOnLayoutChangeListener { _, esq, cima, dir, baixo, esqA, cimaA, dirA, baixoA ->
                if (dir - esq != dirA - esqA || baixo - cima != baixoA - cimaA) principal.post { reposicionar() }
            }
        }
        runCatching { wm.addView(v, p) }.onSuccess {
            vista = v; dono = d; params = p
            atualizarToque(ui.value)
        }.onFailure { d.destruir() }
    }

    private fun esconderOverlay() {
        val v = vista ?: return
        runCatching { wm.removeViewImmediate(v) }
        dono?.destruir()
        vista = null; dono = null; params = null
    }

    private var inicioX = 0
    private var inicioY = 0

    private fun inicioArrasto() {
        val p = params ?: return
        inicioX = p.x; inicioY = p.y
    }

    /** dx, dy: deslocamento do dedo desde que tocou, em px do ecrã. */
    private fun arrastar(dx: Float, dy: Float) {
        val p = params ?: return
        val v = vista ?: return
        aArrastar = true
        val t = tamanhoEcra()
        p.x = (inicioX + dx).toInt().coerceIn(0, maxOf(0, t.x - v.width))
        p.y = (inicioY + dy).toInt().coerceIn(0, maxOf(0, t.y - v.height))
        runCatching { wm.updateViewLayout(v, p) }
    }

    private fun guardarPosicao() {
        if (!aArrastar) return      // foi só um toque: a posição guardada não muda
        aArrastar = false
        val p = params ?: return
        val t = tamanhoEcra()
        prefs.posX = p.x.toFloat() / t.x.coerceAtLeast(1)
        prefs.posY = p.y.toFloat() / t.y.coerceAtLeast(1)
    }

    /** Volta à posição guardada, mas sempre dentro do ecrã (cartão aberto, ecrã rodado, ecrãs pequenos). */
    private fun reposicionar() {
        if (aArrastar) return
        val p = params ?: return
        val v = vista ?: return
        val t = tamanhoEcra()
        val x = (prefs.posX * t.x).toInt().coerceIn(0, maxOf(0, t.x - v.width))
        val y = (prefs.posY * t.y).toInt().coerceIn(0, maxOf(0, t.y - v.height))
        if (x == p.x && y == p.y) return
        p.x = x; p.y = y
        runCatching { wm.updateViewLayout(v, p) }
    }

    private fun atualizarToque(e: EstadoUi) {
        val p = params ?: return
        val v = vista ?: return
        val invisivel = e.captura == Captura.ATIVA && e.emPartida && !e.mostrarPlano && e.resumo == null &&
                e.resposta?.leitura?.draft != true
        val flags = if (invisivel) p.flags or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
        else p.flags and WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE.inv()
        if (flags == p.flags) return
        p.flags = flags
        runCatching { wm.updateViewLayout(v, p) }
    }

    private fun alternarCartao() {
        val e = ui.value
        // plano de jogo e resumo: tocar fecha-os de vez
        if (e.mostrarPlano && e.resposta?.leitura?.draft != true) {
            jobPlano?.cancel()
            ui.update { it.copy(mostrarPlano = false) }
            return
        }
        if (e.resumo != null && e.resposta?.leitura?.draft != true) {
            fecharResumo()
            return
        }
        val abrir = !e.expandido
        ui.update { it.copy(expandido = abrir) }
        jobFechar?.cancel()
        if (abrir) jobFechar = lifecycleScope.launch {
            delay(12_000)
            ui.update { it.copy(expandido = false) }
        }
    }

    private fun tamanhoEcra(): Point {
        return if (Build.VERSION.SDK_INT >= 30) {
            val b = wm.currentWindowMetrics.bounds
            Point(b.width(), b.height())
        } else {
            val p = Point()
            @Suppress("DEPRECATION") wm.defaultDisplay.getRealSize(p)
            p
        }
    }

    // ---------------- captura ----------------
    private fun pedirCaptura() {
        ui.update { it.copy(captura = Captura.A_PEDIR) }
        startActivity(Intent(this, ConsentimentoActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    private fun tamanhoCaptura(): Pair<Int, Int> {
        val t = tamanhoEcra()
        val curto = minOf(t.x, t.y).coerceAtLeast(1)
        val escala = ALTURA_CAPTURA.toFloat() / curto
        return Pair((t.x * escala).toInt() / 2 * 2, (t.y * escala).toInt() / 2 * 2)
    }

    private fun iniciarCaptura(codigo: Int, dados: Intent) {
        pararCaptura()
        val mpm = getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        val p = runCatching { mpm.getMediaProjection(codigo, dados) }.getOrNull()
        if (p == null) {
            ui.update { it.copy(captura = Captura.DESLIGADA, aviso = "A captura não foi autorizada") }
            return
        }
        projecao = p
        p.registerCallback(object : MediaProjection.Callback() {
            override fun onStop() {
                principal.post { pararCaptura() }
            }
        }, principal)
        val (w, h) = tamanhoCaptura()
        capW = w; capH = h
        val r = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 2)
        leitor = r
        vd = runCatching {
            p.createVirtualDisplay("trunfo", w, h, resources.displayMetrics.densityDpi,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, null, null, principal)
        }.getOrNull()
        if (vd == null) {
            pararCaptura()
            ui.update { it.copy(aviso = "Não deu para começar a captura") }
            return
        }
        sessao = UUID.randomUUID().toString()
        ui.update { it.copy(captura = Captura.ATIVA, aviso = null) }
        jobCaptura = lifecycleScope.launch(Dispatchers.Default) { cicloCaptura() }
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        principal.post { reposicionar() }
        // rodou o ecrã: a captura passa a ter o formato novo
        val v = vd ?: return
        val (w, h) = tamanhoCaptura()
        if (w == capW && h == capH) return
        val antigo = leitor
        val r = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 2)
        leitor = r
        capW = w; capH = h
        v.surface = null
        v.resize(w, h, resources.displayMetrics.densityDpi)
        antigo?.close()
        bmReuso = null
    }

    private suspend fun cicloCaptura() {
        while (projecao != null) {
            try {
                val agora = System.currentTimeMillis()
                val e = ui.value
                if (!e.bsAberto || agora < pausaAte) {
                    delay(1_000); continue
                }
                val emDraft = e.resposta?.leitura?.draft == true
                val completo = emDraft || forcarCompleto
                val cap = withContext(Dispatchers.Main) { capturarUma(completo) }
                if (cap != null) enviar(cap.first, cap.second)
                delay(if (emDraft || forcarCompleto) 600 else 2_000)
            } catch (c: CancellationException) {
                throw c
            } catch (t: Throwable) {
                // uma captura ou resposta estranha nunca pode parar o Trunfo
                delay(2_000)
            }
        }
    }

    /** Liga a captura só o tempo de apanhar uma imagem e volta a desligar. Devolve o JPEG e, na sonda, a altura. */
    private suspend fun capturarUma(completo: Boolean): Pair<ByteArray, Int?>? {
        val v = vd ?: return null
        val r = leitor ?: return null
        // deita fora imagens antigas que tenham ficado na fila (senão podia enviar um ecrã de há segundos)
        runCatching { r.acquireLatestImage()?.close() }
        v.surface = r.surface
        var img: android.media.Image? = null
        try {
            for (i in 0 until 8) {
                delay(60)
                img = runCatching { r.acquireLatestImage() }.getOrNull()
                if (img != null) break
            }
        } finally {
            if (vd === v) runCatching { v.surface = null }
        }
        val im = img ?: return null
        return try {
            withContext(Dispatchers.Default) { paraJpeg(im, completo) }
        } finally {
            runCatching { im.close() }
        }
    }

    private fun paraJpeg(img: android.media.Image, completo: Boolean): Pair<ByteArray, Int?> {
        val plano = img.planes[0]
        val larguraLinha = plano.rowStride / plano.pixelStride
        var bm = bmReuso
        if (bm == null || bm.width != larguraLinha || bm.height != img.height) {
            bm = Bitmap.createBitmap(larguraLinha, img.height, Bitmap.Config.ARGB_8888)
            bmReuso = bm
        }
        plano.buffer.rewind()
        bm.copyPixelsFromBuffer(plano.buffer)
        val h = img.height
        // só a parte esquerda interessa (painel do draft e cabeçalho com o mapa): ~1,32 x a altura
        val corte = minOf(img.width, (h * 1.32f).toInt())
        val out = ByteArrayOutputStream(if (completo) 80_000 else 8_000)
        if (completo) {
            val parte = Bitmap.createBitmap(bm, 0, 0, corte, h)
            parte.compress(Bitmap.CompressFormat.JPEG, 72, out)
            parte.recycle()
            return Pair(out.toByteArray(), null)
        }
        // sonda: metade esquerda da parte de baixo (onde aparece o "VS"), a metade do tamanho
        val y0 = (h * 0.45f).toInt()
        val parte = Bitmap.createBitmap(bm, 0, y0, corte / 2, h - y0)
        val peq = Bitmap.createScaledBitmap(parte, maxOf(1, parte.width / 2), maxOf(1, parte.height / 2), true)
        peq.compress(Bitmap.CompressFormat.JPEG, 60, out)
        if (peq !== parte) peq.recycle()
        parte.recycle()
        return Pair(out.toByteArray(), h / 2)
    }

    private suspend fun enviar(jpeg: ByteArray, sonda: Int?) {
        val j = withContext(Dispatchers.IO) { runCatching { Api.ler(jpeg, sessao, prefs.tag, sonda) }.getOrNull() }
        if (j == null) {
            ui.update { it.copy(semLigacao = true) }
            return
        }
        val r = runCatching { respostaDe(j, Brawlers::nome) }.getOrNull() ?: return
        val agora = System.currentTimeMillis()
        if (sonda != null) {
            // a sonda só diz se pode ser o draft: confirma com uma captura inteira já a seguir
            forcarCompleto = r.leitura.draft && agora >= sondaFalsaAte
            if (ui.value.semLigacao) ui.update { it.copy(semLigacao = false) }
            return
        }
        if (forcarCompleto && !r.leitura.draft) sondaFalsaAte = agora + 10_000   // a sonda enganou-se: espera um pouco
        forcarCompleto = false
        if (r.leitura.draft) {
            if (agora - ultimoDraft > 90_000) sessao = UUID.randomUUID().toString()
            ultimoDraft = agora
            semDraftSeguidos = 0
            jobPlano?.cancel()
            fecharResumo(manterPartida = true)
            ui.update { it.copy(resposta = r, semLigacao = false, emPartida = false, mostrarPlano = false) }
        } else {
            semDraftSeguidos++
            val estava = ui.value.resposta?.leitura?.draft == true
            if (estava && semDraftSeguidos >= 3) {
                // acabou o draft: a partida dura pelo menos ~2 min; não lê nada durante 75 s
                pausaAte = agora + 75_000
                val anterior = ui.value.resposta
                iniciarResumo(agora, anterior)
                if (anterior?.plano != null) {
                    // mostra o plano de jogo durante o ecrã de preparação e o carregamento (~25 s)
                    ui.update { it.copy(emPartida = true, expandido = false, semLigacao = false, mostrarPlano = true) }
                    jobPlano?.cancel()
                    jobPlano = lifecycleScope.launch {
                        delay(25_000)
                        ui.update { it.copy(mostrarPlano = false, resposta = r) }
                    }
                } else {
                    ui.update { it.copy(resposta = r, emPartida = true, expandido = false, semLigacao = false) }
                }
            } else if (!estava) {
                ui.update { it.copy(resposta = r, semLigacao = false) }
            }
        }
    }

    // ---------------- resumo depois do jogo ----------------
    /** O battlelog oficial só mostra o jogo quando ele acaba: tenta de 20 em 20 s entre 1 e 9 min depois do draft. */
    private fun iniciarResumo(fimDraft: Long, draft: Resposta?) {
        jobResumo?.cancel()
        val tag = prefs.tag
        val eu = draft?.let { d -> d.euLinha?.let { d.leitura.nossos.getOrNull(it) } }
        jobResumo = lifecycleScope.launch {
            if (tag.isBlank()) {
                delay(4 * 60_000)    // sem tag não há resumo: a bolha volta quando a partida já acabou
                fecharResumo()
                return@launch
            }
            delay(60_000)
            var mostrado = false
            while (isActive && System.currentTimeMillis() - fimDraft < 9 * 60_000) {
                val j = withContext(Dispatchers.IO) { runCatching { Api.resumo(tag, fimDraft / 1000, eu) }.getOrNull() }
                val res = j?.let { runCatching { resumoDe(it) }.getOrNull() }
                if (res != null) {
                    if (ui.value.resposta?.leitura?.draft != true) {
                        jobPlano?.cancel()
                        ui.update { it.copy(resumo = res, mostrarPlano = false, expandido = false) }
                        mostrado = true
                    }
                    break
                }
                delay(20_000)
            }
            if (mostrado) delay(30_000)
            fecharResumo()
        }
    }

    /** Esconde o resumo; a bolha volta a aparecer (a partida já acabou). */
    private fun fecharResumo(manterPartida: Boolean = false) {
        val atual = jobResumo
        jobResumo = null
        ui.update { it.copy(resumo = null, emPartida = if (manterPartida) it.emPartida else false) }
        atual?.cancel()
    }

    private fun pararCaptura() {
        jobCaptura?.cancel(); jobCaptura = null
        runCatching { vd?.release() }; vd = null
        runCatching { leitor?.close() }; leitor = null
        val p = projecao
        projecao = null
        runCatching { p?.stop() }
        bmReuso = null
        ui.update { it.copy(captura = Captura.DESLIGADA, resposta = null, expandido = false) }
        if (aCorrer) runCatching { emPrimeiroPlano(false) }
    }

    private fun desligarTudo() {
        jobVigia?.cancel(); jobVigia = null
        pararCaptura()
        esconderOverlay()
    }
}
