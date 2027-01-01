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
import org.json.JSONObject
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
        private const val LIMIAR_MOVIMENTO = 6     // diferença média de luz (0–255) entre duas sondas
        @Volatile var aCorrer = false
    }

    private lateinit var wm: WindowManager
    private lateinit var prefs: Prefs
    private var vista: android.view.View? = null
    private var dono: OverlayDono? = null
    private var params: WindowManager.LayoutParams? = null

    private var projecao: MediaProjection? = null
    private var vd: VirtualDisplay? = null
    private var leitor: ImageReader? = null
    private var capW = 0
    private var capH = 0
    private var bmReuso: Bitmap? = null
    // ecrã dividido: onde está o jogo dentro da captura (vazio = ecrã inteiro) e a ampliação da captura para o
    // jogo encolhido continuar com ~540 px de altura (o servidor lê a essa altura)
    @Volatile private var regioes: List<FloatArray> = emptyList()
    private var regioesNovas: List<FloatArray>? = null
    private var regiaoDoPainel = false               // a zona veio do painel do draft (e não da barra do ecrã dividido)
    private var regiaoQuando = 0L
    @Volatile private var candTrancado: Int? = null    // com 2 candidatas (jogo + vídeo), a que deu o draft
    @Volatile private var candUsado = 0
    private var candVez = 0
    @Volatile private var fatorCaptura = 1f
    @Volatile private var fatorDesejado = 1f

    private var jobVigia: Job? = null
    private var jobCaptura: Job? = null
    private var jobFechar: Job? = null
    @Volatile private var jobResumo: Job? = null
    // depois do draft (thread principal)
    @Volatile private var fimDraft = 0L
    /** Escolhas ao mesmo tempo: segundos que ainda faltavam no relógio quando o draft saiu do ecrã (o plano fica mais
     *  esse bocado, para ainda lá estar quando se escolhe o gadget e a star power). */
    @Volatile private var folgaPlano = 0L
    private var prepFechada = false          // tocou no plano no ecrã de preparação
    private var lembreteFechado = false      // tocou no lembrete do plano (volta na pausa seguinte)
    private var resumoVisivelDesde = 0L
    private var aPedidoAte = 0L              // tocou na bolha a meio da partida (ex.: morreu): plano à vista 15 s
    // movimento no ecrã (thread da captura)
    private var miniAnterior: IntArray? = null
    private var miniT = 0L
    private val difs = ArrayDeque<Int>()
    private var ultimoBs = 0L
    private val jogo = JogoVisivel(Build.VERSION.SDK_INT < 29)
    private val bsVisivel: Boolean get() = jogo.visivel
    private var ultimaConsulta = 0L
    @Volatile private var sessao = UUID.randomUUID().toString()
    private var ultimoDraft = 0L
    /** Última leitura inteira que deu draft (não volta a 0 quando o draft é cancelado, ao contrário de ultimoDraft). */
    private var vistoDraft = 0L
    /** Onde está o cartão do Trunfo, em px da captura ("x,y,l,a"): o servidor regista se tapa o painel do draft. */
    @Volatile private var cartao: String? = null
    /** Já se pediu a autorização da captura nesta abertura do jogo (não insiste se a pessoa recusar). */
    private var pedidoAuto = false
    /** A sessão ainda não foi usada por nenhum draft (pode receber já o próximo sem trocar). */
    private var sessaoPronta = true
    private var semDraftSeguidos = 0
    private var pausaAte = 0L
    @Volatile private var forcarCompleto = false   // a sonda viu o "VS": a próxima captura vai inteira
    private var draftNaPausa = 0
    private var sondaFalsaAte = 0L
    private var sondasFalsas = 0
    private var sondasSeguidas = 0
    @Volatile private var movimentoDesde = 0L
    private var aArrastar = false
    private val principal = Handler(Looper.getMainLooper())
    private var sons: Sons? = null
    private var voz: Voz? = null
    // o olho: no draft vê aqui, sem servidor, de quem é a vez e quem trancou
    private val narrador = Narrador()
    private val contagem = Contagem()
    private var jobContagem: Job? = null
    /** Capturas a caminho do servidor. Com a rede encravada vai uma segunda, mais nova, sem esperar pela primeira. */
    private val envios = java.util.concurrent.CopyOnWriteArrayList<Job>()
    private val caminho = Caminho()
    private val janela = JanelaPlano()
    @Volatile private var voltaEm = 0L               // última volta do ciclo de leitura (para o cão de guarda)
    private var semImagemDesde = 0L
    @Volatile private var calmoDesde = 0L            // o ecrã está parado desde (0: a mexer)
    private val ritmo = RitmoLeitura()
    private var ultimoEnvio = 0L
    private var superficieLigada = false
    @Volatile private var pedirJa = false            // aconteceu alguma coisa: a próxima leitura não espera
    @Volatile private var geo: Geo? = null           // onde está o painel (dado pelo servidor)...
    @Volatile private var geoMedida = 0 to 0         // ... numa captura deste tamanho
    @Volatile private var lidas: Array<Array<IntArray>>? = null   // retratos da última captura que o servidor leu
    @Volatile private var ultimaMedida = 0 to 0
    @Volatile private var ultimoVisto: Visto? = null
    @Volatile private var ultimoVistoT = 0L
    @Volatile private var ultimoTempoT = 0L          // quando o olho leu o relógio do jogo pela última vez
    private val juiz = JuizFase()                    // o olho ou o servidor: quem diz a fase
    @Volatile private var faseServidor: String? = null
    @Volatile private var pediuFase = 0L

    override fun onCreate() {
        super.onCreate()
        ui.value = EstadoUi()     // o estado é estático: limpa o que ficou de um serviço anterior
        wm = getSystemService(WINDOW_SERVICE) as WindowManager
        prefs = Prefs(this)
        ui.value = EstadoUi(mudo = prefs.mudo)
        BuildConfigLite.versao = runCatching { packageManager.getPackageInfo(packageName, 0).versionName ?: "1" }.getOrDefault("1")
        criarCanal()
        // enquanto o Trunfo está ligado (a pessoa está a jogar): novidades de 30 em 30 min (ex.: uma série de
        // derrotas, uma subida de rank), além da verificação normal de 3 em 3 h
        runCatching { Avisos.canais(this); Avisos.agendar(this) }
        // sons: tocam quando o momento do draft muda (não ao arrancar com um estado já a meio)
        sons = runCatching { Sons(this) }.getOrNull()
        voz = runCatching { Voz(this) }.getOrNull()
        lifecycleScope.launch {
            var antes: String? = Sons.momento(ui.value)
            ui.collect { e ->
                val m = Sons.momento(e)
                if (m != antes) {
                    Sons.somDe(m)?.let { som ->
                        // na tua vez fala o comentador; sem ele, o toque
                        if (som == "vez" && voz?.ligada == true) voz?.tuaVez() else runCatching { sons?.tocar(som) }
                    }
                    antes = m
                    jobContagem?.cancel()
                    if (m == "vez") jobContagem = launch { contarAteAoFim() }
                }
            }
        }
        lifecycleScope.launch(Dispatchers.IO) {
            delay(90_000)
            while (true) {
                runCatching { Avisos.verificar(applicationContext) }
                delay(30 * 60_000L)
            }
        }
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
        Arranque.limparAviso(this)
        if (jobVigia == null) iniciarVigia()
        return START_STICKY
    }

    override fun onDestroy() {
        runCatching { sons?.libertar() }
        runCatching { voz?.libertar() }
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
        try {
            when {
                Build.VERSION.SDK_INT >= 34 -> {
                    val tipo = ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE or
                            (if (comCaptura) ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION else 0)
                    startForeground(NOTIF, n, tipo)
                }
                Build.VERSION.SDK_INT >= 29 -> startForeground(NOTIF, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
                else -> startForeground(NOTIF, n)
            }
        } catch (e: Exception) {
            // o Android não deixou (ligado em segundo plano numa versão que não permite): avisa em vez de rebentar
            Arranque.avisarDesligado(this)
            stopSelf()
        }
    }

    // ---------------- Brawl Stars em primeiro plano? ----------------
    /** O Brawl Stars está à vista? Pelos eventos do próprio jogo, e não pela última app aberta: com o ecrã
     *  dividido (o jogo numa metade e outra app na outra) a outra app passava a ser "a última" e o Trunfo parava
     *  de ler com o jogo à vista (8/12). Só deixa de estar à vista quando o jogo é parado (minimizado, outra app
     *  no ecrã inteiro); antes do Android 10 não há esse evento e conta a pausa. */
    @Synchronized private fun brawlVisivel(): Boolean {
        val usm = getSystemService(Context.USAGE_STATS_SERVICE) as UsageStatsManager
        val agora = System.currentTimeMillis()
        // na 1.ª consulta (Trunfo acabado de ligar, ou o Android voltou a abri-lo depois de o fechar) olha para a
        // última hora: com o jogo já aberto há mais tempo, a bolha tem de aparecer na mesma
        val desde = if (ultimaConsulta == 0L) agora - 3_600_000 else ultimaConsulta - 2_000
        ultimaConsulta = agora
        val ev = usm.queryEvents(desde, agora)
        val e = UsageEvents.Event()
        while (ev.hasNextEvent()) {
            ev.getNextEvent(e)
            if (e.packageName != PACOTE_BRAWL && e.eventType < JogoVisivel.DESLIGAR) continue
            if (e.packageName != PACOTE_BRAWL && e.eventType > JogoVisivel.REINICIO) continue
            jogo.evento(e.eventType, e.className, e.timeStamp)
        }
        return bsVisivel
    }

    private fun iniciarVigia() {
        jobVigia = lifecycleScope.launch {
            launch(Dispatchers.IO) { Brawlers.carregarNomes(this@TrunfoService) }
            // a bolha fica invisível durante a partida: aí a janela deixa passar todos os toques para o jogo
            launch { ui.collect { atualizarToque(it) } }
            while (isActive) {
                if (Brawlers.precisaCarregar()) launch(Dispatchers.IO) { Brawlers.carregarNomes(this@TrunfoService) }
                val bs = runCatching { brawlVisivel() }.getOrDefault(false)
                val agora = System.currentTimeMillis()
                if (bs) ultimoBs = agora
                val visivel = agora - ultimoBs < 2_500
                ui.update { it.copy(bsAberto = visivel) }
                if (visivel) mostrarOverlay() else esconderOverlay()
                // no jogo sem captura (acabou de abrir, ou o Android parou-a ao bloquear o ecrã): pede logo a
                // autorização, uma vez por cada vez que se abre o jogo (antes era preciso tocar na bolha)
                if (visivel) {
                    // (só nos primeiros segundos do jogo: se o Android desligar a captura a meio, a pergunta dele aparecia por
                    // cima da partida. Aí fica a bolha a pedir um toque)
                    if (projecao == null && ui.value.captura == Captura.DESLIGADA && !pedidoAuto && prefs.ligado && prefs.autoLigar &&
                            agora - jogo.abriuEm < 25_000) {
                        pedidoAuto = true
                        pedirCaptura()
                    }
                } else if (agora - ultimoBs > 5_000) pedidoAuto = false
                // fora do jogo há mais de 10 min: larga a captura (antes eram 30 s, e minimizar um bocado obrigava a
                // autorizar outra vez; com o jogo fechado a captura não faz nada)
                // sem "ligar sozinho" pára aos 20 s: com a leitura ativa o Android 15 esconde o texto das notificações
                val largar = if (prefs.autoLigar) 10 * 60_000L else 20_000L
                if (!visivel && projecao != null && agora - ultimoBs > largar) pararCaptura()
                guardar(agora)
                atualizarPos()
                delay(if (ui.value.resposta?.leitura?.draft == true) 500 else 1_200)
            }
        }
    }

    /** Cão de guarda: o ciclo que lê o ecrã nunca pode ficar parado, e um draft que já não está no ecrã não fica no cartão. */
    private fun guardar(agora: Long) {
        if (projecao != null && ui.value.bsAberto && bsVisivel) {
            val parado = jobCaptura?.isActive != true || voltaEm > 0 && agora - voltaEm > 15_000
            if (parado) {
                voltaEm = agora
                jobCaptura?.cancel()
                envios.forEach { it.cancel() }; envios.clear()
                superficieLigada = false
                refazerLeitor()
                jobCaptura = lifecycleScope.launch(Dispatchers.Default) { cicloCaptura() }
            }
        } else voltaEm = 0L
        // sem servidor (rede em baixo, atualização): a 30/12 o servidor esteve parado 8 min a meio de um draft e o cartão ficou
        // por cima da partida inteira
        val up = android.os.SystemClock.uptimeMillis()
        if (ui.value.resposta?.leitura?.draft == true && bsVisivel && draftEsquecido(up, caminho.boa, ultimoVistoT)) largarDraft()
    }

    /** Deixa de mostrar o draft sem o dar por acabado: se ele voltar a aparecer, o servidor continua onde estava. */
    private fun largarDraft() {
        geo = null
        pedirJa = false
        desde(0)
        ui.update { e -> e.copy(resposta = e.resposta?.let { it.copy(leitura = it.leitura.copy(draft = false), plano = null) },
            expandido = false, emMovimento = true, aviso = if (e.aviso == "cancelado") null else e.aviso) }
        principal.post { atualizarPos() }
    }

    private fun desde(n: Int) { semDraftSeguidos = n; draftNaPausa = 0 }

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
        // a janela tem a largura do que lá está dentro, até à do ecrã: sem isto o Android media-a com no máximo 580 dp nos
        // tablets e a 3.ª sugestão ficava espremida ("5 6 %" na vertical, 23/12)
        val v = object : android.widget.FrameLayout(this) {
            override fun onMeasure(larguraSpec: Int, alturaSpec: Int) = super.onMeasure(
                MeasureSpec.makeMeasureSpec(maxOf(tamanhoEcra().x, MeasureSpec.getSize(larguraSpec)), MeasureSpec.AT_MOST), alturaSpec)
        }.apply {
            setViewTreeLifecycleOwner(d)
            setViewTreeSavedStateRegistryOwner(d)
            setViewTreeViewModelStoreOwner(d)
            addView(ComposeView(context).apply {
            setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
            setContent {
                val e by ui.collectAsState()
                Overlay(
                    e,
                    onLigar = { pedirCaptura() },
                    onAlternar = { longo -> alternarCartao(longo) },
                    onInicioArrasto = { inicioArrasto() },
                    onArrastar = { dx, dy -> arrastar(dx, dy) },
                    onFimArrasto = { guardarPosicao() },
                    onMudo = { alternarSom() },
                )
            }
            })
            setOnTouchListener { _, ev ->
                if (ev.action == MotionEvent.ACTION_OUTSIDE) {
                    tocouNoJogo = true
                    if (ui.value.expandido) ui.update { it.copy(expandido = false) }
                }
                false
            }
            // o cartão abre para a direita e para baixo: se não couber, encosta a janela ao ecrã
            addOnLayoutChangeListener { _, esq, cima, dir, baixo, esqA, cimaA, dirA, baixoA ->
                if (dir - esq != dirA - esqA || baixo - cima != baixoA - cimaA) principal.post { reposicionar() }
                principal.post { atualizarCartao() }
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
        cartao = null; cartaoEcra = null; corCartao = null; pedeEspreitar = false
    }

    /** Posição e tamanho do cartão na escala da captura (a captura tem 540 px no lado mais curto do ecrã). */
    private fun atualizarCartao() {
        val p = params ?: run { cartao = null; cartaoEcra = null; return }
        val v = vista ?: run { cartao = null; cartaoEcra = null; return }
        val t = tamanhoEcra()
        cartaoEcra = intArrayOf(p.x, p.y, v.width, v.height)
        val esc = ALTURA_CAPTURA.toFloat() / minOf(t.x, t.y).coerceAtLeast(1)
        cartao = "${(p.x * esc).toInt()},${(p.y * esc).toInt()},${(v.width * esc).toInt()},${(v.height * esc).toInt()}"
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
        atualizarCartao()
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
        atualizarCartao()
    }

    private fun atualizarToque(e: EstadoUi) {
        val p = params ?: return
        val v = vista ?: return
        // a bolha fica sempre tocável (fica discreta durante a partida, para dar para ler o plano quando morres)
        val invisivel = false
        val flags = if (invisivel) p.flags or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
        else p.flags and WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE.inv()
        if (flags == p.flags) return
        p.flags = flags
        runCatching { wm.updateViewLayout(v, p) }
    }

    private fun alternarSom() {
        prefs.mudo = !prefs.mudo
        if (prefs.mudo) voz?.calar()
        ui.update { it.copy(mudo = prefs.mudo) }
    }

    /** [longo]: carregou meio segundo. A meio da partida só assim se abre alguma coisa: um toque sem querer na bolha, a lutar,
     *  abria o plano ou o último jogo por cima do ecrã. */
    private fun alternarCartao(longo: Boolean) {
        val e = ui.value
        val emDraft = e.resposta?.leitura?.draft == true
        if (!longo && !emDraft && e.posJogo == 0 && !e.infoAberto && (e.emMovimento || e.emPausa) && aPedidoAte < System.currentTimeMillis()) {
            ui.update { it.copy(segurar = true) }
            principal.postDelayed({ ui.update { it.copy(segurar = false) } }, 1_300)
            return
        }
        // fim do draft com os 6 picks: o toque mostra/esconde o plano de jogo
        if (emDraft && e.resposta?.plano != null) {
            ui.update { it.copy(planoEscondido = !it.planoEscondido, expandido = false) }
            return
        }
        if (!emDraft) {
            var tratado = true
            val agora = System.currentTimeMillis()
            if (aPedidoAte > agora && e.posJogo != 0) {
                aPedidoAte = 0            // estava aberto a pedido: fecha
            } else if (e.posJogo == 0 && (e.emMovimento || e.emPausa) && (e.plano != null || e.resumo != null)) {
                aPedidoAte = agora + 15_000   // a meio da partida (ex.: morreste): mostra o plano durante 15 s
            } else if (e.posJogo == 1) {
                if (janela.mostra(System.currentTimeMillis())) prepFechada = true else lembreteFechado = true
            } else if (e.posJogo == 2) {
                ui.update { it.copy(resumoVisto = true) }
            } else if (e.resumo != null && e.resumoVisto && fimDraft > 0 && agora - fimDraft < 20 * 60_000) {
                // análise guardada na bolha: tocar mostra-a outra vez
                resumoVisivelDesde = 0
                ui.update { it.copy(resumoVisto = false) }
            } else tratado = false
            if (tratado) { atualizarPos(); return }
            // nada a mostrar do draft: o cartão do Trunfo com o último jogo e as novidades
            if (e.captura == Captura.ATIVA) {
                abrirInfo(!e.infoAberto)
                return
            }
        }
        val abrir = !e.expandido
        ui.update { it.copy(expandido = abrir) }
        jobFechar?.cancel()
        if (abrir) jobFechar = lifecycleScope.launch {
            delay(12_000)
            ui.update { it.copy(expandido = false) }
        }
    }

    private var novidadesEm = 0L
    private var jobInfo: kotlinx.coroutines.Job? = null

    private fun abrirInfo(abrir: Boolean) {
        ui.update { it.copy(infoAberto = abrir) }
        atualizarPos()
        jobInfo?.cancel()
        if (!abrir) return
        jobInfo = lifecycleScope.launch {
            val tag = prefs.tag
            if (tag.isNotBlank() && System.currentTimeMillis() - novidadesEm > 3 * 60_000) {
                if (ui.value.novidades == null || System.currentTimeMillis() - novidadesEm > 3 * 60_000) {
                    val j = withContext(Dispatchers.IO) {
                        runCatching { Api.getJson("/api/novidades/${tag.removePrefix("#")}") as JSONObject }.getOrNull()
                    }
                    if (j != null) {
                        novidadesEm = System.currentTimeMillis()
                        ui.update { it.copy(novidades = novidadesDe(j)) }
                    } else if (ui.value.novidades == null) ui.update { it.copy(novidades = emptyList()) }
                }
            }
            delay(25_000)
            ui.update { it.copy(infoAberto = false) }
            atualizarPos()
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
        ui.update { it.copy(captura = Captura.A_PEDIR, aviso = null) }
        val ok = runCatching {
            startActivity(Intent(this, ConsentimentoActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }.isSuccess
        if (!ok) ui.update { it.copy(captura = Captura.DESLIGADA, aviso = "Abre o Trunfo e liga outra vez.") }
    }

    private fun tamanhoCaptura(): Pair<Int, Int> {
        val t = tamanhoEcra()
        val curto = minOf(t.x, t.y).coerceAtLeast(1)
        val escala = ALTURA_CAPTURA * fatorCaptura / curto
        return Pair((t.x * escala).toInt() / 2 * 2, (t.y * escala).toInt() / 2 * 2)
    }

    private fun iniciarCaptura(codigo: Int, dados: Intent) {
        // limpa a captura anterior SEM tirar o serviço do tipo "captura de ecrã": no Android 14+ o
        // getMediaProjection() falha se, nesse momento, o serviço em primeiro plano não for desse tipo
        pararCaptura(rebaixar = false)
        val mpm = getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        val p = runCatching { mpm.getMediaProjection(codigo, dados) }.getOrNull()
        if (p == null) {
            ui.update { it.copy(captura = Captura.DESLIGADA, aviso = "Não deu para ler o ecrã. Toca para tentar outra vez.") }
            runCatching { emPrimeiroPlano(false) }
            return
        }
        projecao = p
        p.registerCallback(object : MediaProjection.Callback() {
            override fun onStop() {
                // só se for a captura atual (parar uma antiga também chama isto, e não pode matar a nova)
                principal.post { if (projecao === p) pararCaptura() }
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
            ui.update { it.copy(aviso = "Não deu para ler o ecrã. Toca para tentar outra vez.") }
            return
        }
        sessao = UUID.randomUUID().toString()
        sessaoPronta = true
        ui.update { it.copy(captura = Captura.ATIVA, aviso = null) }
        jobCaptura = lifecycleScope.launch(Dispatchers.Default) { cicloCaptura() }
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        principal.post { reposicionar() }
        // rodou o ecrã: a captura passa a ter o formato novo
        ajustarCaptura()
    }

    /** Põe a captura no tamanho certo (rodou o ecrã, ou o jogo ficou numa metade e precisa de mais píxeis). */
    private fun ajustarCaptura() {
        val v = vd ?: return
        val (w, h) = tamanhoCaptura()
        if (w == capW && h == capH) return
        refazerLeitor()
    }

    private fun refazerLeitor() {
        val v = vd ?: return
        val (w, h) = tamanhoCaptura()
        val antigo = leitor
        val r = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 2)
        leitor = r
        capW = w; capH = h
        v.surface = null
        superficieLigada = false
        v.resize(w, h, resources.displayMetrics.densityDpi)
        antigo?.close()
        bmReuso = null
    }

    private suspend fun cicloCaptura() {
        while (projecao != null) {
            try {
                val agora = System.currentTimeMillis()
                voltaEm = agora
                val e = ui.value
                if (!e.bsAberto || (e.resposta?.leitura?.draft == true && !bsVisivel)) {
                    // minimizado a meio do draft: ao voltar lê logo (o servidor guarda o que já se sabia do draft)
                    desligarSuperficie()
                    delay(if (e.resposta?.leitura?.draft == true) 250 else 1_000); continue
                }
                // na pausa depois do draft só vão sondas (a zona do "VS", pequena) mais frequentes nos primeiros segundos: se o draft afinal foi
                // cancelado e começou outra ranked, o Trunfo dá por isso logo
                val emPausa = agora < pausaAte
                val emDraft = !emPausa && e.resposta?.leitura?.draft == true
                val completo = emDraft || forcarCompleto
                if (fatorDesejado != fatorCaptura) withContext(Dispatchers.Main) {
                    fatorCaptura = fatorDesejado
                    ajustarCaptura()
                }
                if (emDraft && geo != null) { voltaDraft(); continue }
                desligarSuperficie()
                envios.toList().forEach { it.join() }
                envios.clear()
                if (!emDraft && janela.aVer(agora)) {
                    // acabou o draft: o plano só fica enquanto a preparação estiver no ecrã, e é isto que o confirma
                    val t = android.os.SystemClock.uptimeMillis()
                    withContext(Dispatchers.Main) { capturarUma(true) }?.let { enviar(it.first, null, t) }
                    delay(900); continue
                }
                if (candTrancado != null && agora - vistoDraft > 180_000 && !completo) candTrancado = null
                val cap = withContext(Dispatchers.Main) { capturarUma(completo) }
                // numa partida (ecrã a mexer há mais de 40 s) não pode começar um draft: das sondas só vai 1 em
                // cada 3 ao servidor (o movimento continua a medir-se aqui em todas). ~2/3 menos dados a jogar
                sondasSeguidas = if (completo) 0 else sondasSeguidas + 1
                val recente = agora - vistoDraft < 12_000
                val emPartida = !recente && !completo && ui.value.emMovimento && movimentoDesde > 0 &&
                        System.currentTimeMillis() - movimentoDesde > 40_000
                if (cap != null && (!emPartida || sondasSeguidas % 3 == 0)) enviar(cap.first, cap.second, android.os.SystemClock.uptimeMillis())
                // a sonda acabou de ver o draft: a leitura inteira vai já (antes esperava 1,5 s pela volta seguinte,
                // o atraso maior no início de cada draft). No draft: leitura atrás de leitura (o servidor responde em
                // ~0,15 s). Fora dele, sondas pequenas: 1 s nos menus, 1,5 s com o jogo a mexer, 3 s na pausa
                val espera = when {
                    forcarCompleto && !completo -> 0L
                    ui.value.aviso == "cancelado" -> 300L
                    completo -> 250L
                    recente -> 500L
                    emPausa -> 3_000L
                    ui.value.emMovimento -> 1_500L
                    else -> 1_000L
                }
                if (espera > 0) delay(espera)
            } catch (c: CancellationException) {
                throw c
            } catch (t: Throwable) {
                // uma captura ou resposta estranha nunca pode parar o Trunfo
                delay(2_000)
            }
        }
    }

    private suspend fun desligarSuperficie() {
        if (!superficieLigada) return
        superficieLigada = false
        withContext(Dispatchers.Main) { runCatching { vd?.surface = null } }
    }

    /** Uma volta durante o draft (~10 por segundo): a captura fica ligada (o draft é um menu, não a partida), o olho vê
     *  a vez e os vistos nesta imagem, e a cada 0,25 a 0,4 s (ou logo, se mudou alguma coisa) vai uma para o servidor, sem
     *  parar de olhar enquanto a resposta não chega. */
    private suspend fun voltaDraft() {
        val inicio = android.os.SystemClock.uptimeMillis()
        envios.removeAll { !it.isActive }
        if (pedeEspreitar && superficieLigada && !aArrastar && envios.isEmpty()) {
            pedeEspreitar = false
            if (espreitar()) return
        }
        val im = withContext(Dispatchers.Main) {
            val v = vd; val r = leitor
            if (v == null || r == null) null else {
                if (!superficieLigada) {
                    runCatching { r.acquireLatestImage()?.close() }
                    v.surface = r.surface; superficieLigada = true
                    delay(60)
                }
                runCatching { r.acquireLatestImage() }.getOrNull()
            }
        }
        if (im != null) try {
            val t = android.os.SystemClock.uptimeMillis()
            val z = recorte(im.width, im.height, true)
            val p = im.planes[0]
            val q = Quadro(p.buffer, p.rowStride, p.pixelStride, z[0], z[1], z[2], z[3])
            val g = geo?.takeIf { geoMedida == z[2] to z[3] }
            if (g != null) olhar(q, g, t)
            semImagemDesde = 0L
            envios.removeAll { !it.isActive }
            if (caminho.pode(envios.size, ultimoEnvio, t) && (pedirJa || t - ultimoEnvio >= intervaloEnvio())) {
                pedirJa = false; ultimoEnvio = t
                val retratos = g?.let { Array(2) { l -> Array(3) { i -> Olho.assinatura(q, it, l, i) } } }
                val c = cartaoEcra
                val e = tamanhoEcra()
                val tapa = c?.let { Espreita.tapa(it, e.x, e.y, im.width, im.height, z) } ?: "0,0,0,0"
                corCartao = c?.let { Espreita.naCaptura(it, e.x, e.y, im.width, im.height) }?.let { r ->
                    r to Espreita.amostra(p.buffer, p.rowStride, p.pixelStride, im.width, im.height, r) }
                val (jpeg, _) = paraJpeg(im, true)
                envios += lifecycleScope.launch(Dispatchers.Default) {
                    try { enviar(jpeg, null, t, retratos, z[2] to z[3], tapa) } catch (c: CancellationException) { throw c } catch (_: Throwable) { }
                }
            }
        } finally {
            runCatching { im.close() }
        } else if (android.os.SystemClock.uptimeMillis() - ultimoEnvio > 900) {
            // ecrã parado (a captura só dá imagens quando alguma coisa mexe): volta a ligá-la para vir uma
            ultimoEnvio = android.os.SystemClock.uptimeMillis()
            desligarSuperficie()
            // e se nem assim vier nenhuma, a captura encravou: começa uma nova
            if (semImagemDesde == 0L) semImagemDesde = ultimoEnvio
            else if (ultimoEnvio - semImagemDesde > 3_500) {
                semImagemDesde = 0L
                withContext(Dispatchers.Main) { refazerLeitor() }
            }
        }
        // à espera de uma resposta que falta, volta logo; senão ~10 vezes por segundo chegam
        val passo = if (pedirJa || ui.value.resposta?.pronto == false) 45 else 90
        delay((passo - (android.os.SystemClock.uptimeMillis() - inicio)).coerceAtLeast(15))
    }

    @Volatile private var pedeEspreitar = false     // o servidor precisa de ver o que o cartão tapa
    @Volatile private var tocouNoJogo = false       // houve um toque no jogo desde o último envio (a escolher o ban)
    private var cartaoEcra: IntArray? = null        // onde está o cartão, em px do ecrã
    private var corCartao: Pair<IntArray, IntArray>? = null      // o cartão na última captura: sítio e cores

    /** Esconde o cartão só para uma imagem e manda-a. O cartão volta sempre, aconteça o que acontecer. Devolve false se não
     *  se conseguiu uma imagem sem ele (segue a leitura normal). */
    private suspend fun espreitar(): Boolean {
        val antes = corCartao ?: return false
        if (ui.value.resposta?.leitura?.coberto == true) return false
        var envio: Triple<ByteArray, Long, Pair<Int, Int>>? = null
        withContext(Dispatchers.Main) {
            val v = vista; val p = params; val r = leitor
            if (v == null || p == null || r == null) return@withContext
            try {
                p.alpha = 0f
                runCatching { wm.updateViewLayout(v, p) }
                val t0 = android.os.SystemClock.uptimeMillis()
                while (envio == null && android.os.SystemClock.uptimeMillis() - t0 < Espreita.DESISTE_MS) {
                    delay(16)
                    val im = runCatching { r.acquireLatestImage() }.getOrNull() ?: continue
                    try {
                        val t = android.os.SystemClock.uptimeMillis()
                        val pl = im.planes[0]
                        if (t - t0 >= Espreita.MINIMO_MS && Espreita.saiu(antes.second, Espreita.amostra(
                                pl.buffer, pl.rowStride, pl.pixelStride, im.width, im.height, antes.first))) {
                            // o cartão volta já; a imagem está guardada e prepara-se com ele outra vez à vista
                            p.alpha = 1f
                            runCatching { wm.updateViewLayout(v, p) }
                            val z = recorte(im.width, im.height, true)
                            envio = Triple(withContext(Dispatchers.Default) { paraJpeg(im, true).first }, t, z[2] to z[3])
                        }
                    } finally {
                        runCatching { im.close() }
                    }
                }
            } finally {
                p.alpha = 1f
                runCatching { if (vista === v) wm.updateViewLayout(v, p) }
            }
        }
        val (jpeg, t, medida) = envio ?: return false
        ultimoEnvio = android.os.SystemClock.uptimeMillis()
        envios += lifecycleScope.launch(Dispatchers.Default) {
            try { enviar(jpeg, null, t, null, medida, null, true) } catch (c: CancellationException) { throw c } catch (_: Throwable) { }
        }
        return true
    }

    @Volatile private var medidaAnterior: String? = null
    @Volatile private var pensaDesde = 0L        // 1.ª vez que se pediu para esperar na minha vez (0: ainda não, neste draft)
    @Volatile private var vezDesde = 0L          // quando o olho viu começar a minha vez (0: já respondida)

    /** Na minha vez só se pede para esperar uma vez por draft, e no máximo 1,5 s: a 24/12 cada leitura falhada recomeçava
     *  a espera e as sugestões ficaram escondidas até faltarem 3 s. */
    private fun podeEsperar(t: Long): Boolean {
        if (pensaDesde == 0L) pensaDesde = t
        return t - pensaDesde < 1500
    }

    /** Enquanto falta ler alguma coisa (o mapa a aparecer, um pick acabado de sair) vai uma atrás da outra. */
    private fun intervaloEnvio(): Int {
        val r = ui.value.resposta
        return when {
            r?.pronto == false || r?.local == true -> 100
            r?.leitura?.fase == "ban" && (tocouNoJogo || (r.leitura.tempo ?: 99) <= 3) -> 120
            r?.leitura?.fase == "minha_vez" -> 180
            r?.leitura?.fase == "ban" -> 260
            else -> 400
        }
    }

    private fun olhar(q: Quadro, g: Geo, t: Long) {
        val s = Olho.relogio(q, g)
        if (s != null) {
            ultimoTempoT = t
            val l = ui.value.resposta?.leitura
            if (l?.draft == true) {
                if (l.fase == "minha_vez") contagem.amostra(t, s)
                if (l.tempo != s) ui.update { e -> e.resposta?.let { e.copy(resposta = it.copy(leitura = it.leitura.copy(tempo = s))) } ?: e }
            }
        }
        val v = Olho.ver(q, g) ?: return
        ultimoVisto = v; ultimoVistoT = t
        val r = ui.value.resposta ?: return
        juiz.viu(v, r.euLinha, t)
        val (dizer, falta) = narrador.olhar(v, t) { l, i ->
            val b = (if (l == 0) r.leitura.nossos else r.leitura.deles).getOrNull(i)
            if (b != null && Olho.iguais(lidas?.get(l)?.get(i), Olho.assinatura(q, g, l, i))) b else null
        }
        dizer.forEach { voz?.nome(it) }
        if (falta || dizer.isNotEmpty()) pedirJa = true
        val opina = opiniaoDoOlho(r, t)
        if (opina != null && faseServidor == "ban" && t - pediuFase > 900) { pediuFase = t; pedirJa = true }
        val fase = juiz.vale(opina, faseServidor) ?: return
        if (r.leitura.draft && r.leitura.fase != fase) {
            pedirJa = true
            vezDesde = if (fase == "minha_vez") t else 0
            val espera = fase != "minha_vez" || podeEsperar(t) || r.paraTi.isEmpty()
            ui.update { e ->
                val a = e.resposta
                if (a?.leitura?.draft != true) e else e.copy(resposta = a.copy(local = espera, leitura = a.leitura.copy(fase = fase)))
            }
        }
    }

    /** A fase pela moldura que o olho está a ver (null: não se vê, bans, ou todos a escolher ao mesmo tempo). */
    private fun opiniaoDoOlho(r: Resposta, agora: Long): String? {
        val v = ultimoVisto ?: return null
        if (agora - ultimoVistoT > 500 || r.simultaneo) return null
        return juiz.olho(v, narrador.vez(), r.euLinha, agora)
    }

    /** "Three, two, one" quando o relógio do jogo mostra 3, 2 e 1, só na minha vez. */
    private suspend fun contarAteAoFim() {
        contagem.recomecar()
        var n = 3
        while (n > 0) {
            val q = contagem.quando(n)
            val agora = android.os.SystemClock.uptimeMillis()
            if (q != null && agora >= q - Voz.ATRASO_MS) {
                if (agora < q + 200) voz?.numero(n)
                n--
            } else delay(12)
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
        atualizarRegiao(bm, img.width, img.height)
        val (gx, gy, corte, h) = recorte(img.width, img.height, completo)
        val idx = candUsado
        val out = ByteArrayOutputStream(if (completo) 80_000 else 8_000)
        if (completo) {
            ultimaMedida = corte to h
            val parte = Bitmap.createBitmap(bm, gx, gy, corte, h)
            parte.compress(Bitmap.CompressFormat.JPEG, 62, out)   // ~20% menos dados, leitura igual (testado até 50)
            parte.recycle()
            return Pair(out.toByteArray(), null)
        }
        // sonda: metade esquerda da parte de baixo (onde aparece o "VS"), a metade do tamanho
        val y0 = (h * 0.45f).toInt()
        val parte = Bitmap.createBitmap(bm, gx, gy + y0, maxOf(1, corte / 2), h - y0)
        val peq = Bitmap.createScaledBitmap(parte, maxOf(1, parte.width / 2), maxOf(1, parte.height / 2), true)
        peq.compress(Bitmap.CompressFormat.JPEG, 60, out)
        // com 2 zonas a alternar (jogo + vídeo) o movimento compararia zonas diferentes: só conta numa zona fixa
        if (idx == 0 || candTrancado != null) registarMovimento(peq)
        if (peq !== parte) peq.recycle()
        parte.recycle()
        return Pair(out.toByteArray(), h / 2)
    }

    /** A parte da captura que interessa: [x, y, largura, altura]. */
    private fun recorte(imgW: Int, imgH: Int, completo: Boolean): IntArray {
        // a zona do jogo: o ecrã inteiro, ou a metade onde ele está (ecrã dividido)
        val rs = regioes
        // com o jogo numa zona, 1 sonda em cada 4 vai ao ecrã inteiro (índice rs.size): se a zona estiver errada
        // (um ecrã do jogo que parece uma metade), o draft é visto na mesma e a escolha fica trancada nessa
        val tranca = candTrancado
        val idx = when {
            rs.isEmpty() -> 0
            tranca != null -> tranca
            completo -> candUsado
            else -> { val n = candVez++; if (n % 4 == 3) rs.size else (n - n / 4) % rs.size }
        }.coerceIn(0, rs.size)
        candUsado = idx
        val rg = rs.getOrNull(idx)
        val gx = if (rg == null) 0 else (rg[0] * imgW).toInt().coerceIn(0, imgW - 2)
        val gy = if (rg == null) 0 else (rg[1] * imgH).toInt().coerceIn(0, imgH - 2)
        val gw = if (rg == null) imgW else ((rg[2] - rg[0]) * imgW).toInt().coerceIn(2, imgW - gx)
        val h = if (rg == null) imgH else ((rg[3] - rg[1]) * imgH).toInt().coerceIn(2, imgH - gy)
        // só a parte esquerda interessa (painel do draft e cabeçalho com o mapa): ~1,32 x a altura
        return intArrayOf(gx, gy, minOf(gw, (h * 1.32f).toInt()), h)
    }

    /** A cada 0,7 s vê se o jogo está no ecrã inteiro ou numa metade (ecrã dividido). Uma mudança só conta à 2.ª
     *  vez seguida, para uma imagem estranha (transição, carregamento) nunca mudar o recorte. */
    private fun atualizarRegiao(bm: Bitmap, w: Int, h: Int) {
        val agora = System.currentTimeMillis()
        // com o draft a falhar (a janela mudou de sítio ou de tamanho) procura-se já, sem esperar
        val l = ui.value.resposta?.leitura
        val perdido = l?.draft == true && (l.coberto || semDraftSeguidos > 0)
        if (agora - regiaoQuando < if (perdido) 150 else 700) return
        regiaoQuando = agora
        val sw = 160
        val sh = maxOf(16, h * sw / maxOf(1, w))
        val inteira = if (bm.width == w) bm else Bitmap.createBitmap(bm, 0, 0, w, h)
        val peq = Bitmap.createScaledBitmap(inteira, sw, sh, true)
        val px = IntArray(sw * sh)
        peq.getPixels(px, 0, sw, 0, 0, sw, sh)
        if (peq !== inteira) peq.recycle()
        if (inteira !== bm) inteira.recycle()
        // o painel do draft à vista numa janela ou metade manda; sem ele, as metades do ecrã dividido como sempre
        val metades = Regiao.detetar(px, sw, sh)
        val painel = Regiao.painel(px, sw, sh)
        val novas = when {
            painel == null -> if (regiaoDoPainel && agora - vistoDraft < 40_000) regioes else metades
            Regiao.inteira(painel) -> emptyList()
            else -> regioes.firstOrNull { Regiao.serve(it, painel) }?.let { regioes }
                ?: metades.firstOrNull { Regiao.serve(it, painel) }?.let { listOf(it) } ?: listOf(painel)
        }
        fun iguais(a: List<FloatArray>, b: List<FloatArray>) = a.size == b.size &&
            a.indices.all { i -> (0 until 4).all { k -> kotlin.math.abs(a[i][k] - b[i][k]) < 0.03f } }
        if (iguais(novas, regioes)) { regioesNovas = null; return }
        val antes = regioesNovas
        if (antes == null || !iguais(antes, novas)) { regioesNovas = novas; return }
        regioesNovas = null
        regioes = novas
        regiaoDoPainel = painel != null && novas.isNotEmpty()
        candTrancado = null
        candVez = 0
        candUsado = 0
        geo = null                  // o olho espera pela posição nova, senão via vistos onde não há
        // o jogo encolhido precisa de mais píxeis: amplia a captura até o jogo ter ~540 px de altura (no máximo 2x)
        val alturaJogo = novas.maxOfOrNull { it[3] - it[1] } ?: 1f
        fatorDesejado = if (novas.isEmpty()) 1f else (ALTURA_CAPTURA * fatorCaptura / (alturaJogo * maxOf(1, h))).coerceIn(1f, 2f)
    }

    /** t: instante da captura; retratos: as cores dos 6 retratos nela; medida: o tamanho da parte enviada. */
    private suspend fun enviar(jpeg: ByteArray, sonda: Int?, t: Long, retratos: Array<Array<IntArray>>? = null, medida: Pair<Int, Int>? = null,
                               tapa: String? = null, espreita: Boolean = false) {
        // nas sondas vai também o movimento medido (para afinar no servidor o que é "ecrã parado")
        val mov = if (sonda != null) synchronized(difs) { difs.joinToString(",") }.takeIf { it.isNotEmpty() } else null
        // a 1.ª captura inteira de um possível draft novo já vai numa sessão nova: antes ia na antiga e só depois se
        // trocava, e o servidor começava do zero duas vezes (~2 s cada; medido nos registos de 3/12)
        if (sonda == null && !sessaoPronta && ui.value.resposta?.leitura?.draft != true && !janela.aVer(System.currentTimeMillis()) &&
                (fimDraft > 0 || System.currentTimeMillis() - ultimoDraft > 90_000)) {
            sessao = UUID.randomUUID().toString()
            sessaoPronta = true
        }
        val enviada = sessao
        val esperaRede = ritmo.reservar(android.os.SystemClock.elapsedRealtime())
        if (esperaRede > 0) delay(esperaRede)
        if (sessao != enviada) return
        val inicio = android.os.SystemClock.uptimeMillis()
        // a 1.ª imagem de um draft vem de outra captura: o cartão também lá está
        val porCima = if (sonda != null || espreita) null else tapa ?: cartaoEcra?.let {
            val e = tamanhoEcra()
            Espreita.tapa(it, e.x, e.y, capW, capH, recorte(capW, capH, true))
        } ?: "0,0,0,0"
        val toque = porCima != null && tocouNoJogo
        if (toque) tocouNoJogo = false
        val j = withContext(Dispatchers.IO) {
            runCatching { Api.ler(jpeg, enviada, prefs.tag, sonda, mov, if (sonda == null) cartao else null,
                if (sonda == null) medidaAnterior else null, porCima, toque, espreita,
                if (sonda == null) android.os.SystemClock.elapsedRealtime() - (android.os.SystemClock.uptimeMillis() - t) else null) }.getOrNull()
        }
        if (enviada != sessao) return
        if (j?.optString("erro") == "atrasada") return            // já lá tinha chegado uma mais nova
        if (sonda == null && j?.has("leitura") == true && !caminho.aceita(t, android.os.SystemClock.uptimeMillis())) return
        if (sonda == null) pedeEspreitar = j?.optBoolean("espreitar") == true
        if (j == null || !j.has("leitura")) {
            // sem resposta, ou o servidor a arrancar (cada atualização reinicia-o ~20 s) ou ocupado: não diz nada
            // sobre o ecrã. Antes contava como "sem draft" e, a meio de um draft, 3 seguidas davam-no por acabado
            // (plano, pausa de 75 s e análise de um jogo que ainda não tinha começado)
            ui.update { it.copy(semLigacao = true) }
            return
        }
        val lida = runCatching { respostaDe(j, Brawlers::nome) }.getOrNull() ?: return
        val r = if (lida.leitura.fase == "minha_vez" && !lida.pronto && lida.paraTi.isNotEmpty() &&
            !podeEsperar(android.os.SystemClock.uptimeMillis())) lida.copy(pronto = true) else lida
        val agora = System.currentTimeMillis()
        if (sonda == null) {
            // quanto custou esta volta (vai com a próxima): só assim se sabe a demora que se sente, e não só a do servidor
            val fim = android.os.SystemClock.uptimeMillis()
            var vez = -1L
            if (vezDesde > 0 && r.leitura.fase == "minha_vez" && r.pronto) { vez = fim - vezDesde; vezDesde = 0 }
            medidaAnterior = "${inicio - t},${fim - inicio},${j.optInt("ms_total", j.optInt("ms_leitura", -1))},$vez"
        }
        if (sonda != null) {
            // a sonda só diz se pode ser o draft: confirma com uma captura inteira já a seguir
            if (!r.leitura.draft) { sondasFalsas = 0; sondaFalsaAte = 0L }
            forcarCompleto = r.leitura.draft && agora >= sondaFalsaAte
            if (r.leitura.draft && regioes.isNotEmpty()) candTrancado = candUsado
            if (ui.value.semLigacao) ui.update { it.copy(semLigacao = false) }
            return
        }
        if (forcarCompleto && !r.leitura.draft && agora - vistoDraft > 120_000) {
            // Limitar falsos positivos sem perder o início da próxima ranked.
            sondasFalsas++
            sondaFalsaAte = agora + minOf(3, sondasFalsas) * 1_000L
        }
        if (r.leitura.draft) {
            sondasFalsas = 0; sondaFalsaAte = 0L; vistoDraft = agora
            if (regioes.isNotEmpty()) candTrancado = candUsado
        } else if (regioes.isNotEmpty() && agora - vistoDraft > 120_000) candTrancado = null
        forcarCompleto = false
        janela.captura(agora, r.leitura.aVista)
        if (r.leitura.draft) {
            janela.acabar()
            if (agora < pausaAte && !r.recuperado) {
                // na pausa a seguir ao draft: só conta como draft novo à 2.ª leitura seguida (nunca por engano no
                // ecrã de carregamento da partida)
                draftNaPausa++
                if (draftNaPausa < 2) { forcarCompleto = true; return }
            }
            draftNaPausa = 0
            if (r.novo) novoDraft(manterSessao = true)     // alguém saiu e já começou outro (25/12)
            else if (fimDraft > 0 || agora - ultimoDraft > 90_000) {
                // draft novo (o anterior acabou ou foi cancelado): esquece o anterior e volta a ler tudo
                novoDraft(manterSessao = sessaoPronta)
            }
            ultimoDraft = agora
            semDraftSeguidos = 0
            val antes = ui.value.resposta?.takeUnless { r.novo }
            if (r.leitura.geo.size == 3 && !r.leitura.coberto) {
                geo = Geo.do_(r.leitura.geo[0], r.leitura.geo[1], r.leitura.geo[2])
                geoMedida = medida ?: ultimaMedida
                if (retratos != null) lidas = retratos
            }
            val visto = android.os.SystemClock.uptimeMillis()
            narrador.resposta(r.leitura.nossos, r.leitura.deles, r.leitura.trancadosNos, r.leitura.trancadosDeles, visto).forEach { voz?.nome(it) }
            // a resposta é de uma captura de há umas décimas: a vez é a que o olho está a ver agora
            val opina = opiniaoDoOlho(r, visto)
            if (opina != null) juiz.servidor(r.leitura.fase, t, r.leitura.coberto)
            faseServidor = r.leitura.fase
            val fase = juiz.vale(opina, r.leitura.fase)
            // o relógio também: o do servidor só serve enquanto o olho não o lê (janela muito pequena)
            val olho = visto - ultimoTempoT < 1_500
            val tempo = if (olho) antes?.leitura?.tempo else r.leitura.tempo
            val atual = r.copy(leitura = r.leitura.copy(fase = fase ?: r.leitura.fase, tempo = tempo))
            if (atual.leitura.fase == "minha_vez" && !r.leitura.coberto && !olho) tempo?.let { contagem.amostra(t, it) }
            ui.update { it.copy(resposta = estabilizar(atual, antes), semLigacao = false, emMovimento = false) }
        } else {
            // o jogo acabou de ser minimizado (o aviso do Android chega umas décimas depois): o que se vê é outra app, e não
            // o fim do draft. Ao voltar continua onde estava
            if (ui.value.resposta?.leitura?.draft == true && !runCatching { brawlVisivel() }.getOrDefault(true)) return
            semDraftSeguidos++
            draftNaPausa = 0
            val estava = ui.value.resposta?.leitura?.draft == true
            if (estava && r.fim == "cancelado") {
                // alguém saiu e o draft foi cancelado: sem pausa, sem plano, sem análise; à espera do próximo já
                novoDraft()
                ultimoDraft = 0
                ui.update { it.copy(resposta = r, semLigacao = false, expandido = false) }
                // só se diz que foi cancelado quando já se tem a certeza de que não volta
                val cancelada = sessao
                principal.postDelayed({
                    if (sessao == cancelada && ui.value.resposta?.leitura?.draft != true && ui.value.emMovimento.not()) {
                        ui.update { it.copy(aviso = "cancelado") }
                        principal.postDelayed({ ui.update { if (it.aviso == "cancelado") it.copy(aviso = null) else it } }, 2_500)
                    }
                }, 2_000)
                principal.post { atualizarPos() }
                return
            }
            // fim do draft: o ecrã FINAL PREPARATION (o servidor reconhece-o e manda o plano final) ou 3 leituras sem draft
            val l0 = ui.value.resposta?.leitura
            val feitos = (l0?.trancadosNos?.count { it } ?: 0) + (l0?.trancadosDeles?.count { it } ?: 0)
            val quase = feitos >= 5 || ui.value.resposta?.simultaneo == true && (l0?.trancadosNos?.count { it } ?: 0) >= 2
            if (estava && !r.leitura.prep && r.fim == null && semDraftSeguidos >= 3 && !quase) {
                // o servidor já não sabe deste draft (reiniciou) e ele não está à vista: não é um fim, é um draft perdido
                largarDraft()
                return
            }
            if (estava && (r.leitura.prep || r.fim == "completo" || (semDraftSeguidos >= 3 && agora - ultimoDraft > 1_500))) {
                // acabou o draft: plano no ecrã de preparação; durante 75 s não lê nada (a partida dura mais do que isso)
                pausaAte = agora + 75_000
                fimDraft = agora
                folgaPlano = if (ui.value.resposta?.simultaneo == true)
                    (ui.value.resposta?.leitura?.tempo ?: 0).coerceIn(0, 8) * 1000L else 0L
                janela.comecar(agora, folgaPlano)
                janela.captura(agora, r.leitura.aVista)
                synchronized(difs) { difs.clear() }
                miniAnterior = null
                val anterior = ui.value.resposta
                val planoFinal = r.plano ?: anterior?.plano
                ui.update {
                    it.copy(resposta = r, plano = planoFinal, resumo = null, resumoVisto = false, emMovimento = true,
                        expandido = false, semLigacao = false, planoEscondido = false)
                }
                // a análise conta os jogos desde a última leitura do draft: se a pessoa saiu do jogo a meio e só
                // voltou no fim da partida, o jogo que acabou de jogar entra na mesma
                val fimLido = if (ultimoDraft > 0) minOf(agora, ultimoDraft) else agora
                iniciarResumo(fimLido, anterior?.let { a -> a.copy(plano = planoFinal, euLinha = a.euLinha ?: r.euLinha) })
                principal.post { prepFechada = false; lembreteFechado = false; resumoVisivelDesde = 0; atualizarPos() }
            } else if (!estava) {
                ui.update { it.copy(resposta = r, semLigacao = false) }
            }
        }
    }

    /** Começa do zero (draft novo ou cancelado): sessão nova no servidor, sem pausa, sem plano antigo.
     *  A análise do último jogo fica guardada na bolha. */
    private fun novoDraft(manterSessao: Boolean = false) {
        if (!manterSessao) sessao = UUID.randomUUID().toString()
        pedeEspreitar = false
        corCartao = null
        tocouNoJogo = false
        sondaFalsaAte = 0L
        sondasFalsas = 0
        draftNaPausa = 0
        vezDesde = 0L
        pedirJa = true
        sessaoPronta = !manterSessao       // por estrear (cancelado) ou já em uso pelo draft que começou
        jobResumo?.cancel(); jobResumo = null
        narrador.recomecar(); lidas = null; ultimoVisto = null; juiz.recomecar(); faseServidor = null; pensaDesde = 0; ultimoTempoT = 0
        fimDraft = 0
        pausaAte = 0
        semDraftSeguidos = 0
        janela.acabar()
        caminho.recomecar(android.os.SystemClock.uptimeMillis())
        principal.post { prepFechada = false; lembreteFechado = false; aPedidoAte = 0; resumoVisivelDesde = 0 }
        ui.update {
            it.copy(plano = null, resumo = it.resumo?.takeIf { _ -> it.resumoVisto }, posJogo = 0, planoEscondido = false,
                emPausa = false, planoLembrete = false, aviso = if (it.aviso == "cancelado") null else it.aviso)
        }
    }

    /** Na minha vez, a sugestão principal não salta por causa de um hover: só muda se a nova for claramente melhor. */
    private fun estabilizar(r: Resposta, antes: Resposta?): Resposta {
        // O servidor já estabiliza a nota. Não voltar a ordenar pela previsão coletiva.
        if (r.paraTi.firstOrNull()?.notaDraft != null) return r
        if (r.novo || r.leitura.fase != "minha_vez" || antes?.leitura?.fase != "minha_vez" || antes.local) return r
        // Uma confirmação, um ban ou uma decisão de equipa invalida a ordenação anterior.
        if (r.equipa.isNotEmpty() || r.leitura.bans != antes.leitura.bans ||
            r.leitura.mapa != antes.leitura.mapa || r.leitura.trancadosNos != antes.leitura.trancadosNos ||
            r.leitura.trancadosDeles != antes.leitura.trancadosDeles || r.leitura.deles != antes.leitura.deles) return r
        val topo = antes.paraTi.firstOrNull() ?: return r
        val i = r.paraTi.indexOfFirst { it.brawler == topo.brawler }
        if (i <= 0 || r.paraTi[0].prob >= r.paraTi[i].prob + 0.03) return r
        val l = r.paraTi.toMutableList()
        l.add(0, l.removeAt(i))
        return r.copy(paraTi = l)
    }

    // ---------------- movimento: há uma partida a decorrer? ----------------
    /** Compara a sonda com a anterior (24x20 tons de cinzento). Ecrã parado 3 sondas seguidas (~6 s) = fora da
     *  partida (half, resultados, menus); a mexer = partida, e aí o Trunfo não mostra nada. */
    private fun registarMovimento(peq: Bitmap) {
        val m = Bitmap.createScaledBitmap(peq, 24, 20, true)
        val px = IntArray(24 * 20)
        m.getPixels(px, 0, 24, 0, 0, 24, 20)
        if (m !== peq) m.recycle()
        val mini = IntArray(px.size) { i -> val c = px[i]; ((c shr 16 and 255) * 299 + (c shr 8 and 255) * 587 + (c and 255) * 114) / 1000 }
        val agora = System.currentTimeMillis()
        val ant = miniAnterior
        val calmo = synchronized(difs) {
            if (ant == null || agora - miniT > 5_000) difs.clear()
            else {
                var soma = 0
                for (i in mini.indices) soma += kotlin.math.abs(mini[i] - ant[i])
                difs.addLast(soma / mini.size)
                while (difs.size > 4) difs.removeFirst()
            }
            difs.size >= 3 && difs.toList().takeLast(3).all { it < LIMIAR_MOVIMENTO }
        }
        miniAnterior = mini
        miniT = agora
        // desde quando o ecrã não pára (o estado também é posto noutros sítios: aqui conta o que se mede)
        if (calmo) movimentoDesde = 0L else if (movimentoDesde == 0L) movimentoDesde = agora
        if (!calmo) calmoDesde = 0L else if (calmoDesde == 0L) calmoDesde = agora
        if (ui.value.emMovimento == calmo) {
            ui.update { it.copy(emMovimento = !calmo) }
            principal.post { atualizarPos() }
        }
    }

    // ---------------- depois do draft: plano, lembretes e análise ----------------
    /** Decide o que aparece fora do draft. Nunca por cima da partida: só no ecrã de preparação e quando o ecrã
     *  está parado (half entre rondas, resultados, menus). Corre na thread principal. */
    private fun atualizarPos() {
        val e = ui.value
        val agora = System.currentTimeMillis()
        if (fimDraft > 0 && agora - fimDraft > 30 * 60_000) {
            fimDraft = 0
            ui.update { it.copy(plano = null, resumo = null, posJogo = 0) }
            return
        }
        val emDraft = e.resposta?.leitura?.draft == true
        val emPausa = fimDraft > 0 && agora < pausaAte
        if (e.emMovimento) lembreteFechado = false     // a partida recomeçou: na próxima pausa volta a lembrar
        val desdeFim = if (fimDraft > 0) agora - fimDraft else Long.MAX_VALUE
        val pedido = aPedidoAte > agora
        var pos = when {
            emDraft -> 0
            // tocar na bolha depois da partida mostra o resultado; o plano só enquanto o jogo não acabou
            pedido && e.resumo != null && (e.resumo.jogos.isNotEmpty() || e.plano == null) -> 2
            pedido && e.plano != null -> 1
            pedido && e.resumo != null -> 2
            e.plano != null && !prepFechada && janela.mostra(agora) -> 1
            emPausa || e.emMovimento -> 0
            // a análise só se abre sozinha com a série acabada e o ecrã parado há uns segundos: entre rondas (e a meio de uma luta
            // em que se está quieto) fica só o ponto na bolha
            e.resumo != null && !e.resumoVisto && e.resumo.fim && calmoDesde > 0 && agora - calmoDesde > 4_000 -> 2
            else -> 0
        }
        // a análise fica 30 s à vista; depois passa para a bolha (ponto dourado)
        var visto = e.resumoVisto
        if (pos == 2 && !pedido) {
            if (resumoVisivelDesde == 0L) resumoVisivelDesde = agora
            else if (agora - resumoVisivelDesde > 30_000) { visto = true; pos = 0 }
        } else resumoVisivelDesde = 0
        val lembrete = pos == 1 && !janela.mostra(agora) && !pedido
        if (pos != e.posJogo || emPausa != e.emPausa || visto != e.resumoVisto || lembrete != e.planoLembrete) {
            ui.update {
                it.copy(posJogo = pos, emPausa = emPausa, resumoVisto = visto, planoLembrete = lembrete,
                    expandido = if (pos != 0) false else it.expandido)
            }
        }
    }

    /** A análise vem do battlelog oficial, que mostra cada jogo ~1 min depois do fim (medido: 7 a 140 s).
     *  Pede de 5 em 5 s a partir de 40 s depois do draft, até a série acabar (melhor de 3). */
    private fun iniciarResumo(fim: Long, draft: Resposta?) {
        jobResumo?.cancel()
        val tag = prefs.tag
        if (tag.isBlank()) return
        val eu = draft?.let { d -> d.euLinha?.let { d.leitura.nossos.getOrNull(it) } ?: d.plano?.linhas?.firstOrNull { it.eu }?.brawler }
        val prev = draft?.plano?.takeUnless { it.parcial || it.semMapa }?.previsao
        jobResumo = lifecycleScope.launch {
            delay(40_000)
            var jogos = 0
            // até 14 min depois do draft; cada jogo novo da série dá mais 6 min (uma melhor de 3 com jogos longos e
            // o battlelog atrasado até ~2 min passava dos 14 e o resultado final nunca aparecia)
            var ate = fim + 14 * 60_000L
            while (isActive && System.currentTimeMillis() < ate) {
                val j = withContext(Dispatchers.IO) { runCatching { Api.resumo(tag, fim / 1000, eu, prev) }.getOrNull() }
                val res = j?.let { runCatching { resumoDe(it) }.getOrNull() }
                if (res != null && res.jogos.size > jogos) {
                    jogos = res.jogos.size
                    ate = maxOf(ate, System.currentTimeMillis() + 6 * 60_000L)
                    resumoVisivelDesde = 0
                    val balanco = if (draft?.plano != null && j != null && prefs.tag == tag) {
                        runCatching { HistoricoDraft.registar(this@TrunfoService, tag, draft.plano, res, j) }.getOrNull()
                    } else null
                    ui.update { it.copy(resumo = res.copy(balancoDraft = balanco), resumoVisto = false) }
                    atualizarPos()
                }
                if (res?.fim == true) break
                delay(5_000)
            }
        }
    }

    private fun pararCaptura(rebaixar: Boolean = true) {
        jobCaptura?.cancel(); jobCaptura = null
        envios.forEach { it.cancel() }; envios.clear()
        voltaEm = 0L; janela.acabar()
        superficieLigada = false; geo = null
        runCatching { vd?.release() }; vd = null
        runCatching { leitor?.close() }; leitor = null
        val p = projecao
        projecao = null
        runCatching { p?.stop() }
        bmReuso = null
        ui.update { it.copy(captura = Captura.DESLIGADA, resposta = null, expandido = false, emMovimento = false) }
        if (aCorrer && rebaixar) runCatching { emPrimeiroPlano(false) }
    }

    private fun desligarTudo() {
        jobVigia?.cancel(); jobVigia = null
        pararCaptura()
        esconderOverlay()
    }
}

/** A API aceita 240 imagens por minuto. Permite rajadas curtas, sem bloquear a sessão
 * se o leitor local insistir em pedir a mesma imagem em todos os ciclos. */
internal class RitmoLeitura {
    private var proximo = -14L * 280

    @Synchronized fun reservar(agora: Long): Long {
        val inicio = maxOf(agora - 14L * 280, proximo)
        proximo = inicio + 280L
        return (inicio - agora).coerceAtLeast(0L)
    }
}
