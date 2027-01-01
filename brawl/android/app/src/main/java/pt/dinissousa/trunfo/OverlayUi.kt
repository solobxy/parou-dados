package pt.dinissousa.trunfo

import android.content.Context
import android.graphics.Bitmap
import android.os.PowerManager
import android.provider.Settings
import android.view.MotionEvent
import android.view.ViewConfiguration
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.SizeTransform
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FiniteAnimationSpec
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.input.pointer.pointerInteropFilter
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

enum class Captura { DESLIGADA, A_PEDIR, ATIVA }

data class EstadoUi(
    val bsAberto: Boolean = false,
    val captura: Captura = Captura.DESLIGADA,
    val resposta: Resposta? = null,
    val semLigacao: Boolean = false,
    val expandido: Boolean = false,
    val aviso: String? = null,
    val emMovimento: Boolean = false,     // a sonda vê o ecrã a mexer: há uma partida a decorrer
    val emPausa: Boolean = false,         // logo a seguir ao draft (a partida está a começar)
    val plano: Plano? = null,             // plano de jogo da série (guardado no fim do draft)
    val planoLembrete: Boolean = false,   // o plano aparece outra vez numa pausa a meio da série
    val planoEscondido: Boolean = false,  // tocou para esconder o plano no fim do draft
    val posJogo: Int = 0,                 // depois do draft: 0 nada, 1 plano, 2 análise
    val resumo: Resumo? = null,           // análise do último jogo (fica guardada na bolha)
    val resumoVisto: Boolean = false,
    val infoAberto: Boolean = false,      // tocou no Trunfo fora do draft: cartão com o último jogo e novidades
    val novidades: List<NovidadeInfo>? = null, // null = ainda a carregar
    val segurar: Boolean = false,         // tocou na bolha a meio da partida: diz que é para segurar
    val mudo: Boolean = false,            // sem voz nem sons (botão dentro do cartão)
)

/** Animações curtas, ou nenhumas com "remover animações" ou poupança de bateria ligadas. */
fun animacoesLigadas(ctx: Context): Boolean {
    val escala = Settings.Global.getFloat(ctx.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f)
    val pm = ctx.getSystemService(Context.POWER_SERVICE) as PowerManager
    return escala > 0f && !pm.isPowerSaveMode
}

private fun <T> anim(animar: Boolean, ms: Int, entrar: Boolean = true): FiniteAnimationSpec<T> =
    if (animar) tween(ms, easing = if (entrar) Mov.entrar else Mov.sair) else snap()

@Composable
fun ImagemBrawler(id: Int, tamanho: Int, raio: Int, modifier: Modifier = Modifier) {
    val ctx = LocalContext.current
    val bm by produceState<Bitmap?>(initialValue = null, id) {
        value = withContext(Dispatchers.IO) { runCatching { Brawlers.imagem(ctx, id) }.getOrNull() }
    }
    val forma = RoundedCornerShape(raio.dp)
    Box(modifier.size(tamanho.dp).clip(forma).background(Cor.Sup3)) {
        bm?.let {
            Image(it.asImageBitmap(), contentDescription = Brawlers.nome(id), contentScale = ContentScale.Crop,
                modifier = Modifier.size(tamanho.dp))
        }
    }
}

@Composable
private fun Marca(tamanho: Int = 32, cor: Color = Cor.Ouro) {
    // a espada sem quadrado atrás (tapa menos jogo); o estado vê-se num ponto (vitória, derrota, sem ligação) ou a cinzento
    val desligado = cor == Cor.Txt2
    Box(Modifier.size(tamanho.dp)) {
        Image(painterResource(R.drawable.marca_solta), contentDescription = "Trunfo", contentScale = ContentScale.Fit,
            colorFilter = if (desligado) androidx.compose.ui.graphics.ColorFilter.colorMatrix(
                androidx.compose.ui.graphics.ColorMatrix().apply { setToSaturation(0f) }) else null,
            modifier = Modifier.matchParentSize())
        if (!desligado && cor != Cor.Ouro) Box(Modifier.align(Alignment.BottomEnd).size((tamanho * 0.36f).dp).clip(CircleShape)
            .background(Cor.Tinta).padding(2.dp).clip(CircleShape).background(cor))
    }
}

/**
 * Toque e arrasto da bolha com as coordenadas do ecrã (rawX/rawY). Com coordenadas locais, a janela que se mexe
 * debaixo do dedo "come" metade do movimento e a bolha fica para trás.
 */
class Gesto(private val slop: Float) {
    var onInicio: () -> Unit = {}
    var onMover: (Float, Float) -> Unit = { _, _ -> }
    var onFim: () -> Unit = {}
    private var x0 = 0f
    private var y0 = 0f
    private var arrastou = false
    private var t0 = 0L

    /** onTap recebe se foi um toque longo. */
    @OptIn(ExperimentalComposeUiApi::class)
    fun modificador(onTap: (Boolean) -> Unit): Modifier = Modifier
        .semantics { role = Role.Button; onClick { onTap(true); true } }
        .pointerInteropFilter { ev ->
            when (ev.actionMasked) {
                MotionEvent.ACTION_DOWN -> { x0 = ev.rawX; y0 = ev.rawY; t0 = ev.eventTime; arrastou = false; onInicio(); true }
                MotionEvent.ACTION_MOVE -> {
                    val dx = ev.rawX - x0
                    val dy = ev.rawY - y0
                    if (!arrastou && dx * dx + dy * dy > slop * slop) arrastou = true
                    if (arrastou) onMover(dx, dy)
                    true
                }
                MotionEvent.ACTION_UP -> { onFim(); if (!arrastou) onTap(ev.eventTime - t0 >= LONGO_MS); true }
                MotionEvent.ACTION_CANCEL -> { onFim(); true }
                else -> false
            }
        }

    private companion object { const val LONGO_MS = 350L }
}

private fun pct(p: Double) = "${Math.round(p * 100)}%"

private fun faixaTexto(f: String?) = when (f) {
    "masters" -> "Masters"
    "alto" -> "Lendário+"
    "mitico" -> "Mítico+"
    else -> "todos os ranks"
}

private fun jogosTexto(n: Int): String = if (n >= 2_000_000) "${n / 1_000_000} milhões de jogos" else "${milhares(n)} jogos"

private fun milhares(n: Int): String {
    val s = n.toString()
    val sb = StringBuilder()
    for (i in s.indices) {
        if (i > 0 && (s.length - i) % 3 == 0) sb.append(' ')
        sb.append(s[i])
    }
    return sb.toString()
}

/**
 * Escala do overlay pelo tamanho do aparelho (menor lado do ecrã, em dp): em telemóveis pequenos fica um pouco
 * mais compacto, em tablets um pouco maior (o tablet fica mais longe dos olhos). O tamanho de letra do sistema
 * conta, mas limitado a 1,3x para nada rebentar por cima do jogo.
 */
fun escalaOverlay(menorLadoDp: Int): Float = when {
    menorLadoDp < 360 -> 0.9f
    menorLadoDp < 600 -> 1.0f
    menorLadoDp < 840 -> 1.2f
    else -> 1.28f
}

/** Pílula + cartão. onArrastar recebe o deslocamento do dedo desde o toque, em px do ecrã. */
@Composable
fun Overlay(
    e: EstadoUi,
    onLigar: () -> Unit,
    onAlternar: (Boolean) -> Unit,
    onInicioArrasto: () -> Unit,
    onArrastar: (Float, Float) -> Unit,
    onFimArrasto: () -> Unit,
    onMudo: () -> Unit = {},
) {
    val d = LocalDensity.current
    val escala = escalaOverlay(LocalConfiguration.current.smallestScreenWidthDp)
    CompositionLocalProvider(LocalDensity provides Density(d.density * escala, minOf(d.fontScale, 1.3f)),
        LocalSom provides (e.mudo to onMudo)) {
        OverlayConteudo(e, onLigar, onAlternar, onInicioArrasto, onArrastar, onFimArrasto)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun OverlayConteudo(
    e: EstadoUi,
    onLigar: () -> Unit,
    onAlternar: (Boolean) -> Unit,
    onInicioArrasto: () -> Unit,
    onArrastar: (Float, Float) -> Unit,
    onFimArrasto: () -> Unit,
) {
    val ctx = LocalContext.current
    val animar = remember { animacoesLigadas(ctx) }
    val slop = remember { ViewConfiguration.get(ctx).scaledTouchSlop.toFloat() }
    val gesto = remember { Gesto(slop) }
    gesto.onInicio = onInicioArrasto; gesto.onMover = onArrastar; gesto.onFim = onFimArrasto
    val draft = e.resposta?.leitura?.draft == true && e.captura == Captura.ATIVA
    // plano: logo que os 6 picks estão feitos (ainda no draft) e depois, no ecrã de preparação e nas pausas
    val planoDraft = if (draft && !e.planoEscondido) e.resposta?.plano else null
    val planoPos = if (!draft && e.posJogo == 1) e.plano else null
    val plano = planoDraft ?: planoPos
    val resumo = !draft && e.posJogo == 2 && e.resumo != null

    val modo = when {
        plano != null -> 3
        draft -> 2
        resumo -> 4
        e.captura != Captura.ATIVA -> 0
        else -> 1
    }
    // o cartão que sai continua a mostrar o que tinha (sem trocar de conteúdo a meio da animação)
    val tipoCartao = when {
        resumo -> 2; plano != null -> 1; draft && e.expandido && !e.aPensar -> 0
        modo == 1 && e.infoAberto -> 3
        else -> -1
    }
    val memo = remember { MemoCartao() }
    if (tipoCartao >= 0) { memo.e = e; memo.tipo = tipoCartao; memo.plano = plano }
    val eCartao = memo.e ?: e
    val tipoMemo = memo.tipo
    val planoMemo = memo.plano
    val lembrete = planoPos != null && e.planoLembrete

    Column(Modifier.padding(6.dp)) {
        AnimatedContent(
            targetState = modo to e,
            contentKey = { it.first },
            transitionSpec = {
                (fadeIn(anim(animar, Mov.medio)) + scaleIn(anim(animar, Mov.medio), initialScale = 0.86f,
                    transformOrigin = TransformOrigin(0f, 0.5f)) + slideInHorizontally(anim(animar, Mov.medio)) { -it / 8 })
                    .togetherWith(fadeOut(anim(animar, Mov.rapido, false)))
                    .using(SizeTransform(clip = false) { _, _ -> if (animar) spring(dampingRatio = 0.85f, stiffness = 420f) else snap() })
            },
            label = "modo",
        ) { (m, est) ->
            when (m) {
                0 -> BolhaLigar(est, gesto.modificador { onLigar() })
                1 -> BolhaEspera(est, gesto.modificador(onAlternar))
                3 -> PilulaPlano(planoDraft ?: est.plano, lembrete, gesto.modificador(onAlternar))
                4 -> PilulaResumo(est, gesto.modificador(onAlternar))
                else -> Pilula(est, animar, gesto.modificador(onAlternar))
            }
        }
        AnimatedVisibility(
            visible = tipoCartao >= 0,
            enter = fadeIn(anim(animar, Mov.medio)) + expandVertically(anim(animar, Mov.lento), expandFrom = Alignment.Top) +
                scaleIn(anim(animar, Mov.lento), initialScale = 0.96f, transformOrigin = TransformOrigin(0f, 0f)),
            exit = fadeOut(anim(animar, Mov.rapido, false)) + shrinkVertically(anim(animar, Mov.rapido, false), shrinkTowards = Alignment.Top),
        ) {
            when (tipoMemo) {
                2 -> eCartao.resumo?.let { CartaoResumo(it) { onAlternar(true) } }
                3 -> CartaoInfo(eCartao) { onAlternar(true) }
                1 -> planoMemo?.let { CartaoPlano(it, if (eCartao.resposta?.leitura?.draft == true) null else eCartao.resumo?.proxima) { onAlternar(true) } }
                else -> Cartao(eCartao, animar) { onAlternar(true) }
            }
        }
    }
}

/** A sugestão ainda não está decidida (falta ler o ecrã, ou a vez acabou de mudar e a resposta vem a caminho). */
private val EstadoUi.aPensar: Boolean
    get() {
        val r = resposta ?: return false
        if (semLigacao) return false                       // sem rede: mais vale o que já se sabia
        return when (r.leitura.fase) { "ban" -> !r.pronto; "minha_vez" -> !r.pronto || r.local; else -> false }
    }

private class MemoCartao {
    var e: EstadoUi? = null
    var tipo = 0
    var plano: Plano? = null
}

/** Duas colunas quando há largura (telemóvel deitado, tablet): tudo à vista sem rolar. Ao alto ficam uma por baixo da
 *  outra. Antes o cartão era sempre uma coluna de 324 dp e, deitado, metade ficava de fora com 15 s para escolher. */
private val LocalLarga = androidx.compose.runtime.compositionLocalOf { false }

/** Se está em silêncio, e o que fazer quando se toca no botão. */
private val LocalSom = androidx.compose.runtime.compositionLocalOf<Pair<Boolean, () -> Unit>> { false to {} }

@Composable
private fun BotaoSom(soIcone: Boolean = false) {
    val (mudo, trocar) = LocalSom.current
    Row(Modifier.clip(Forma.carta).background(if (mudo) Cor.Sup3 else Cor.Sup2)
        .semantics { contentDescription = if (mudo) "Som desligado" else "Som ligado" }
        .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, role = Role.Switch, onClick = trocar)
        .height(if (soIcone) 34.dp else 40.dp).padding(horizontal = if (soIcone) 10.dp else 12.dp), verticalAlignment = Alignment.CenterVertically) {
        Image(painterResource(if (mudo) R.drawable.ic_mudo else R.drawable.ic_som), null, modifier = Modifier.size(20.dp),
            colorFilter = androidx.compose.ui.graphics.ColorFilter.tint(if (mudo) Cor.Mau else Cor.Ouro))
        if (!soIcone) {
            Spacer(Modifier.width(7.dp))
            Text(if (mudo) "Sem som" else "Som ligado", style = Txt.chip, color = if (mudo) Cor.Txt2 else Cor.Txt)
        }
    }
}

@Composable
private fun Colunas(esq: @Composable androidx.compose.foundation.layout.ColumnScope.() -> Unit,
                    dir: @Composable androidx.compose.foundation.layout.ColumnScope.() -> Unit) {
    if (LocalLarga.current) Row {
        Column(Modifier.weight(1f), content = esq)
        Spacer(Modifier.width(18.dp))
        Column(Modifier.weight(1f), content = dir)
    } else {
        Column(content = esq)
        Spacer(Modifier.height(12.dp))
        Column(content = dir)
    }
}

/** Título de um bloco dentro de um cartão. */
@Composable
private fun Bloco(texto: String, cor: Color = Cor.Txt2, cima: Int = 0) {
    Text(texto, style = Txt.rotulo, color = cor, modifier = Modifier.cascata().padding(top = cima.dp, bottom = 6.dp))
}

/** O que pode acontecer: do cenário difícil (1 em cada 10) ao melhor, com a média marcada. */
@Composable
private fun Alcance(p: Double, pior: Double, melhor: Double) {
    val f = { x: Double -> ((x - 0.25) / 0.6).coerceIn(0.0, 1.0).toFloat() }
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text("pior ${pct(pior)}", style = Txt.apoio, color = Cor.Txt2, maxLines = 1)
        androidx.compose.foundation.Canvas(Modifier.weight(1f).padding(horizontal = 9.dp).height(8.dp)) {
            val r = androidx.compose.ui.geometry.CornerRadius(size.height / 2)
            drawRoundRect(Cor.Sup3, cornerRadius = r)
            val a = size.width * f(pior); val b = size.width * f(melhor); val m = size.width * f(p)
            drawRoundRect(Cor.Ouro, androidx.compose.ui.geometry.Offset(a, 0f), androidx.compose.ui.geometry.Size(b - a, size.height), r)
            // a linha dos 50 %
            val meio = size.width * f(0.5)
            drawRect(Cor.Tinta, androidx.compose.ui.geometry.Offset(meio - 1.dp.toPx(), 0f),
                androidx.compose.ui.geometry.Size(2.dp.toPx(), size.height))
            drawCircle(Cor.Tinta, size.height * 0.95f, androidx.compose.ui.geometry.Offset(m, size.height / 2))
            drawCircle(Cor.Txt, size.height * 0.68f, androidx.compose.ui.geometry.Offset(m, size.height / 2))
        }
        Text("melhor ${pct(melhor)}", style = Txt.apoio, color = Cor.Txt2, maxLines = 1)
    }
}

/** Fundo comum dos cartões: cabe sempre no ecrã (rola se for preciso, em telemóveis baixos ao alto ou deitados). */
@Composable
private fun CaixaCartao(onToque: () -> Unit, conteudo: @Composable androidx.compose.foundation.layout.ColumnScope.() -> Unit) {
    // altura do ecrã nas unidades do overlay (que pode estar escalado): o cartão nunca passa do ecrã, rola
    val alturaMax = (LocalContext.current.resources.displayMetrics.heightPixels / LocalDensity.current.density - 122)
        .toInt().coerceAtLeast(160)
    // deitado: a largura que sobra à direita do painel do draft (o painel do jogo ocupa ~0,76 x a altura), para nunca
    // tapar o que o Trunfo está a ler
    val dm = LocalContext.current.resources.displayMetrics
    val ecraL = dm.widthPixels / LocalDensity.current.density
    val ecraA = dm.heightPixels / LocalDensity.current.density
    val largura = if (ecraL > ecraA && ecraL > 510f) (ecraL - 0.76f * ecraA - 14f).coerceIn(486f, 600f) else 324f   // 486: a pílula
    val larga = largura >= 420f
    val forma = Forma.cartao
    val ctx = LocalContext.current
    val cascata = remember { Cascata(animacoesLigadas(ctx)) }
    CompositionLocalProvider(LocalCascata provides cascata, LocalLarga provides larga) {
        Column(
            Modifier.padding(top = 8.dp).width(largura.dp).heightIn(max = alturaMax.dp).shadow(18.dp, forma).laje(Cor.Tinta, Cor.Sup3, forma)
                .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = onToque),
        ) {
            val rolar = rememberScrollState()
            Box(Modifier.weight(1f, fill = false)) {
                Column(Modifier.verticalScroll(rolar).padding(start = 14.dp, top = 14.dp, bottom = 14.dp, end = if (larga) 52.dp else 14.dp), content = conteudo)
                // há mais em baixo: o texto desvanece em vez de ficar cortado a meio
                if (rolar.canScrollForward) Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(28.dp)
                    .background(androidx.compose.ui.graphics.Brush.verticalGradient(listOf(Color.Transparent, Cor.Tinta))))
                if (larga) Box(Modifier.align(Alignment.TopEnd).padding(6.dp)) { BotaoSom(soIcone = true) }
            }
            if (!larga) Row(Modifier.fillMaxWidth().padding(start = 14.dp, end = 14.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                BotaoSom()
                Spacer(Modifier.weight(1f))
                Text("toca para fechar", style = Txt.apoio, color = Cor.Txt2)
            }
        }
    }
}

private fun resultadoTexto(r: Resumo) = when (r.resultado) { "vitoria" -> "Vitória"; "derrota" -> "Derrota"; else -> "Empate" }
private fun resultadoCor(r: Resumo) = when (r.resultado) { "vitoria" -> Cor.Ouro; "derrota" -> Cor.Mau; else -> Cor.Txt }

private fun milDano(d: Int?): String = when {
    d == null -> "—"
    d >= 1000 -> "${Math.round(d / 1000.0)} mil"
    else -> "$d"
}

@Composable
private fun PilulaResumo(e: EstadoUi, toque: Modifier) {
    val r = e.resumo ?: return
    val forma = Forma.cartao
    val eu = r.nossos.firstOrNull { it.eu }
    val ctxA = LocalContext.current
    val animar = remember { animacoesLigadas(ctxA) }
    Row(
        toque.shadow(14.dp, forma).laje(Cor.Tinta, resultadoCor(r), forma, 4.dp)
            .reflexo(animar, r.jogos.size to r.resultado, resultadoCor(r))
            .padding(start = 8.dp, top = 6.dp, bottom = 6.dp, end = 16.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Box(Modifier.salto(animar, r.jogos.size to r.resultado, 0.2f)) { Marca(cor = resultadoCor(r)) }
        Column(Modifier.widthIn(min = 84.dp, max = 150.dp)) {
            Text(resultadoTexto(r).uppercase(), style = Txt.titulo, color = resultadoCor(r), maxLines = 1)
            val sub = when {
                r.jogos.size > 1 && r.fim -> "Série ${if (r.serieV > r.serieD) "ganha" else "perdida"} ${r.serieV}–${r.serieD}"
                r.jogos.size > 1 || r.melhorDe == 3 -> "Ronda ${r.jogos.size} · ${r.serieV}–${r.serieD}"
                else -> r.modo ?: "Análise do jogo"
            }
            Text(sub, style = Txt.apoio, color = Cor.Txt2, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        if (eu != null) {
            Box(Modifier.width(1.dp).height(30.dp).background(Cor.Linha))
            ImagemBrawler(eu.brawler, 30, 10)
            Column {
                Text("${eu.k ?: "—"}/${eu.d ?: "—"}", style = Txt.numero, color = Cor.Txt)
                Text("elim./mortes", style = Txt.apoio, color = Cor.Txt2)
            }
        }
    }
}

@Composable
private fun CartaoResumo(r: Resumo, onToque: () -> Unit) {
    CaixaCartao(onToque) {
        if (r.jogos.size > 1 || r.melhorDe == 3) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Série", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
                for (i in 0 until maxOf(r.melhorDe, r.jogos.size)) {
                    val j = r.jogos.getOrNull(i)
                    val cor = when (j) { "vitoria" -> Cor.Ouro; "derrota" -> Cor.Mau; null -> Cor.Sup3; else -> Cor.Txt2 }
                    Text(when (j) { "vitoria" -> "V"; "derrota" -> "D"; null -> "·"; else -> "E" }, style = Txt.numeroPeq,
                        color = if (j == null) Cor.Txt2 else Cor.Tinta, modifier = Modifier.clip(RoundedCornerShape(6.dp))
                            .background(cor).padding(horizontal = 6.dp, vertical = 2.dp))
                }
                Spacer(Modifier.weight(1f))
                Text(r.mapa ?: "", style = Txt.apoio, color = Cor.Txt2, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            Spacer(Modifier.height(12.dp))
        }
        r.balancoDraft?.let {
            Text(it, style = Txt.apoio, color = Cor.Txt2)
            Spacer(Modifier.height(8.dp))
        }
        Colunas({
            ListaFrases("O que correu bem", Cor.Bom, r.bem)
            ListaFrases("O que correu mal", Cor.Mau, r.mal)
            if (r.bem.isEmpty() && r.mal.isEmpty()) {
                Text("Jogo sem nada fora do normal para o teu brawler.", style = Txt.chip, color = Cor.Txt2)
                Spacer(Modifier.height(12.dp))
            }
            r.proxima?.let {
                Text(it, style = Txt.corpoForte, color = Cor.Tinta, modifier = Modifier.laje(Cor.Ouro, Cor.OuroLabio, Forma.carta)
                    .padding(start = 11.dp, end = 14.dp, top = 8.dp, bottom = 8.dp))
            }
        }, {
            Row {
                Text("Vocês", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.weight(1f))
                Text("Eles", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.weight(1f))
            }
            Spacer(Modifier.height(6.dp))
            for (i in 0 until maxOf(r.nossos.size, r.deles.size)) {
                Row(Modifier.padding(vertical = 3.dp)) {
                    LinhaJogador(r.nossos.getOrNull(i), Modifier.weight(1f))
                    LinhaJogador(r.deles.getOrNull(i), Modifier.weight(1f))
                }
            }
            r.estrela?.let {
                Spacer(Modifier.height(8.dp))
                Text("Jogador estrela: $it", style = Txt.apoio, color = if (r.estrelaNossa) Cor.Ouro else Cor.Txt2, maxLines = 1,
                    overflow = TextOverflow.Ellipsis)
            }
        })
    }
}

@Composable
private fun ListaFrases(titulo: String, cor: Color, frases: List<FraseResumo>) {
    if (frases.isEmpty()) return
    Text(titulo, style = Txt.rotulo, color = cor)
    Spacer(Modifier.height(6.dp))
    frases.forEach { f ->
        Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
            if (f.brawler != null) ImagemBrawler(f.brawler, 22, 7)
            else Box(Modifier.size(22.dp), contentAlignment = Alignment.Center) {
                Box(Modifier.size(6.dp).clip(CircleShape).background(cor))
            }
            Spacer(Modifier.width(8.dp))
            Text(f.texto, style = Txt.chip, color = Cor.Txt)
        }
    }
    Spacer(Modifier.height(12.dp))
}

@Composable
private fun LinhaJogador(j: JogadorResumo?, modifier: Modifier) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        if (j != null) {
            if (j.eu) Box(Modifier.border(1.5.dp, Cor.Ouro, RoundedCornerShape(9.dp)).padding(1.5.dp)) { ImagemBrawler(j.brawler, 22, 7) }
            else ImagemBrawler(j.brawler, 25, 8)
            Spacer(Modifier.width(7.dp))
            Column {
                Text("${j.k ?: "—"}/${j.d ?: "—"}", style = Txt.numeroPeq, color = if (j.eu) Cor.Ouro else Cor.Txt)
                Text(milDano(j.dano), style = Txt.apoio, color = Cor.Txt2, maxLines = 1)
            }
        }
    }
}

@Composable
private fun BolhaLigar(e: EstadoUi, toque: Modifier) {
    val erro = e.aviso?.takeIf { it != "cancelado" }
    if (erro == null && e.captura != Captura.A_PEDIR) {
        // desligado e sem nada a dizer: só o símbolo, meio transparente. Um toque liga (antes era uma pílula grande
        // "Ligar o Trunfo" por cima do jogo)
        Box(toque.alpha(0.55f).padding(4.dp)) { Marca(30, Cor.Txt2) }
        return
    }
    val forma = RoundedCornerShape(22.dp)
    Row(
        toque.shadow(12.dp, forma).clip(forma).background(Cor.Tinta).border(1.dp, Cor.Linha, forma)
            .padding(start = 6.dp, top = 6.dp, bottom = 6.dp, end = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Marca()
        Spacer(Modifier.width(10.dp))
        Column {
            Text(if (e.captura == Captura.A_PEDIR) "A ligar…" else "Ligar o Trunfo", style = Txt.titulo, color = Cor.Txt)
            Text(erro ?: "Toca para ler o draft", style = Txt.apoio, color = if (erro != null) Cor.Mau else Cor.Txt2,
                maxLines = 2, modifier = Modifier.widthIn(max = 190.dp))
        }
    }
}

@Composable
private fun BolhaEspera(e: EstadoUi, toque: Modifier) {
    // discreta: só a marca, meio transparente; ainda mais discreta durante a partida (mas dá para tocar e ler o plano)
    if (e.aviso == "cancelado") {
        // alguém saiu do draft: o Trunfo diz que deu por isso e já está à espera do próximo
        val forma = Forma.cartao
        Row(
            toque.shadow(12.dp, forma).laje(Cor.Tinta, Cor.Sup3, forma)
                .padding(start = 8.dp, top = 6.dp, bottom = 6.dp, end = 18.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Marca(28, Cor.Txt2)
            Spacer(Modifier.width(10.dp))
            Column {
                Text("DRAFT CANCELADO", style = Txt.titulo, color = Cor.Txt, maxLines = 1)
                Text("À espera do próximo", style = Txt.apoio, color = Cor.Txt2, maxLines = 1)
            }
        }
        return
    }
    if (e.segurar) {
        Row(toque.alpha(0.9f).clip(Forma.botao).background(Cor.Tinta).padding(start = 5.dp, top = 4.dp, bottom = 4.dp, end = 16.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Marca(28)
            Spacer(Modifier.width(8.dp))
            Text("Segura para abrir", style = Txt.chip, color = Cor.Txt, maxLines = 1)
        }
        return
    }
    val alvo = if (e.emMovimento || e.emPausa) 0.38f else 0.8f
    Box(toque.alpha(alvo).padding(4.dp)) {
        Marca(28, if (e.semLigacao) Cor.Mau else Cor.Ouro)
        if (e.resumo != null && e.resumoVisto) {
            // análise guardada: toca na bolha para a ver outra vez
            Box(Modifier.align(Alignment.TopEnd).size(10.dp).clip(CircleShape).background(Cor.Tinta).padding(2.dp)
                .clip(CircleShape).background(resultadoCor(e.resumo)))
        }
    }
}

private fun corComentario(tipo: String): Color = when (tipo) {
    "bom" -> Cor.Bom
    "mau" -> Cor.Mau
    "prev" -> Cor.Ouro
    else -> Cor.Txt2
}

/** Comentários ao vivo do draft, do mais novo para o mais antigo. */
@Composable
private fun SecaoAoVivo(r: Resposta, max: Int, titulo: String = "Ao vivo") {
    if (r.comentarios.isEmpty()) return
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(titulo, style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.weight(1f))
        r.draftPct?.let { p ->
            Text("draft ", style = Txt.apoio, color = Cor.Txt2)
            Text(pct(p), style = Txt.numeroPeq, color = if (p >= 0.53) Cor.Bom else if (p <= 0.47) Cor.Mau else Cor.Txt)
            Text(" para vocês", style = Txt.apoio, color = Cor.Txt2)
        }
    }
    Spacer(Modifier.height(8.dp))
    r.comentarios.asReversed().take(max).forEachIndexed { i, c ->
        Row(Modifier.cascata().padding(vertical = 4.dp), verticalAlignment = Alignment.Top) {
            Box(Modifier.padding(top = 5.dp).size(6.dp).clip(CircleShape).background(corComentario(c.tipo)))
            Spacer(Modifier.width(8.dp))
            c.brawler?.let { ImagemBrawler(it, 22, 7); Spacer(Modifier.width(8.dp)) }
            Text(c.texto, style = Txt.chip, color = if (i == 0) Cor.Txt else Cor.Txt2)
        }
    }
}

/** O relógio do turno à volta do símbolo do Trunfo; nos últimos 5 segundos o número toma o lugar do símbolo. */
@Composable
private fun Relogio(tempo: Int?, cor: Color, animar: Boolean) {
    val urgente = tempo != null && tempo <= 5
    val parte by animateFloatAsState(((tempo ?: 0) / 20f).coerceIn(0f, 1f),
        if (animar) tween(900, easing = androidx.compose.animation.core.LinearEasing) else snap(), label = "relogio")
    val corArco by animateColorAsState(if (urgente) Cor.Mau else cor, anim(animar, Mov.medio), label = "arco")
    Box(Modifier.size(46.dp), contentAlignment = Alignment.Center) {
        androidx.compose.foundation.Canvas(Modifier.size(46.dp)) {
            val e = 3.5.dp.toPx()
            val t = androidx.compose.ui.geometry.Size(size.width - e, size.height - e)
            val o = androidx.compose.ui.geometry.Offset(e / 2, e / 2)
            val traco = androidx.compose.ui.graphics.drawscope.Stroke(e, cap = androidx.compose.ui.graphics.StrokeCap.Round)
            drawArc(Cor.Sup3, 0f, 360f, false, o, t, style = traco)
            if (tempo != null && parte > 0f) drawArc(corArco, -90f, 360f * parte, false, o, t, style = traco)
        }
        if (urgente) Text("$tempo", style = Txt.numero.copy(fontSize = 23.sp, lineHeight = 24.sp), color = Cor.Mau,
            modifier = Modifier.salto(animar, tempo, 0.3f))
        else Image(painterResource(R.drawable.marca_solta), contentDescription = "Trunfo", contentScale = ContentScale.Fit,
            modifier = Modifier.size(32.dp))
    }
}

/** Uma sugestão, em forma de carta: o retrato, a nota, o nome e o porquê em duas linhas. A 1.ª, o trunfo, é dourada e
 *  maior (é a que se tem de ver de relance); nos bans de amigos são as três iguais, porque cada uma é de uma pessoa. */
@Composable
private fun Carta(s: Sugestao, primeira: Boolean, ban: Boolean, largura: Int, animar: Boolean) {
    val destaque = if (ban) Cor.Mau else Cor.Ouro
    val fundo by animateColorAsState(if (primeira) destaque else Cor.Sup2, anim(animar, Mov.medio), label = "carta")
    val labio = if (!primeira) Cor.Labio else if (ban) Cor.MauLabio else Cor.OuroLabio
    val grande = largura > 90
    Column(Modifier.width(largura.dp).laje(fundo, labio, Forma.carta).padding(3.dp)) {
        // com amigos no draft: por cima de cada ban, o nome no jogo de quem o faz
        val dono = if (ban) s.dono ?: if (s.reserva) "Reserva" else null else null
        if (dono != null) Text(dono, style = if (dono.length > 11) Txt.rotulo.copy(fontSize = 12.sp, letterSpacing = (-0.1).sp) else Txt.rotulo, color = if (primeira) Cor.Tinta else if (s.reserva) Cor.Txt2 else Cor.Txt,
            maxLines = 1, softWrap = false, overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(start = 1.dp, end = 1.dp, top = 1.dp, bottom = 3.dp))
        Box(Modifier.fillMaxWidth().height(56.dp).clip(RoundedCornerShape(7.dp))) {
            RetratoLargo(s.brawler)
            // a nota num canto: a cara fica toda à vista, como na lista do jogo
            Box(Modifier.align(Alignment.TopStart).clip(FormaCarta(0.dp, 8.dp)).background(if (primeira) Cor.Tinta else Cor.Tinta.copy(alpha = 0.9f))
                .padding(start = 6.dp, end = 9.dp, top = 1.dp, bottom = 2.dp)) {
                // num ban, o que conta é quanto ele vale (a ordem é essa), e não quantas vezes o brawler ganha: a 25/12 a carta
                // dizia Colette 52% à frente de 8-Bit 53% e não se percebia porquê
                val v = if (ban) s.ban else s.notaDraft
                NumeroRolante(v?.toString() ?: pct(s.prob), v?.toDouble() ?: s.prob,
                    if (grande) Txt.numero.copy(fontSize = 23.sp, lineHeight = 24.sp) else Txt.numero, if (primeira) destaque else Cor.Txt, animar)
            }
            if (ban) Box(Modifier.align(Alignment.TopEnd).padding(3.dp).salto(animar, s.brawler, 0.5f).size(18.dp).clip(CircleShape)
                .background(Color.White).padding(1.5.dp).clip(CircleShape).background(Cor.Ban), contentAlignment = Alignment.Center) {
                Box(Modifier.width(9.dp).height(2.5.dp).background(Color.White))
            }
        }
        Column(Modifier.fillMaxWidth().padding(start = 3.dp, end = 0.dp, top = 3.dp, bottom = 2.dp)) {
            val nome = Brawlers.nome(s.brawler)
            Text(nome.uppercase(), style = if (grande) Txt.carta.copy(fontSize = 20.sp, lineHeight = 20.sp) else if (nome.length > 8) Txt.carta.copy(fontSize = 15.sp, lineHeight = 20.sp, letterSpacing = 0.sp)
                else Txt.carta.copy(lineHeight = 20.sp), color = if (primeira) Cor.Tinta else Cor.Txt, maxLines = 1,
                softWrap = false, overflow = TextOverflow.Ellipsis)
            val porque = if (!ban || s.ban == null) null else s.ganhaA?.let { "bate ${Brawlers.nome(it)}" } ?: s.pickRate?.let { "aparece ${pct(it)}" }
            Text(s.motivo?.curto ?: porque ?: (if (s.planoComum) "Plano da equipa" else null) ?: Brawlers.classe(s.brawler) ?: " ",
                style = Txt.classe, color = if (primeira) Cor.TintaOuro else Cor.Classe,
                // nos picks, sempre 2 linhas: cabe o porquê inteiro e a carta não muda de altura quando ele muda
                minLines = if (ban) 1 else 2, maxLines = if (ban) 1 else 2, softWrap = !ban, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
private fun RetratoLargo(id: Int) {
    val ctx = LocalContext.current
    val bm by produceState<Bitmap?>(initialValue = null, id) {
        value = withContext(Dispatchers.IO) { runCatching { Brawlers.imagem(ctx, id) }.getOrNull() }
    }
    Box(Modifier.fillMaxWidth().height(56.dp).background(Cor.Sup3)) {
        bm?.let {
            Image(it.asImageBitmap(), contentDescription = Brawlers.nome(id), contentScale = ContentScale.Crop,
                alignment = androidx.compose.ui.BiasAlignment(0f, -0.1f), modifier = Modifier.matchParentSize())
        }
    }
}

/** Os 6 picks pela ordem em que saem: azul nós, vermelho eles, dourado quem está a escolher. */
@Composable
private fun FaixaPicks(r: Resposta, animar: Boolean) {
    val l = r.leitura
    val primeiros = l.somosPrimeiros ?: return
    val nossos = if (primeiros) listOf(1, 4, 5) else listOf(2, 3, 6)
    val deles = (1..6).filter { it !in nossos }
    val feito = { n: Int -> if (n in nossos) l.trancadosNos.getOrElse(nossos.indexOf(n)) { false } else l.trancadosDeles.getOrElse(deles.indexOf(n)) { false } }
    val agora = (1..6).firstOrNull { !feito(it) }
    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        for (n in 1..6) {
            val nosso = n in nossos
            val b = if (nosso) l.nossos.getOrNull(nossos.indexOf(n)) else l.deles.getOrNull(deles.indexOf(n))
            val cor = if (n == agora) Cor.Ouro else if (nosso) Cor.Nos else Cor.Eles
            val forma = FormaCarta(8.dp, 9.dp)
            Box(Modifier.size(36.dp).clip(forma).background(if (nosso) Cor.NosFundo else Cor.ElesFundo).border(2.dp, cor, forma),
                contentAlignment = Alignment.Center) {
                if (feito(n) && b != null) Box(Modifier.salto(animar, b, 0.35f)) { ImagemBrawler(b, 32, 7) }
                else Text(if (n == r.meuSlot) "tu" else "$n", style = Txt.numeroPeq.copy(fontSize = 15.sp),
                    color = if (n == agora) Cor.Ouro else Cor.Txt)
            }
        }
    }
}

@Composable
private fun Pilula(e: EstadoUi, animar: Boolean, toque: Modifier) {
    val r = e.resposta ?: return
    val l = r.leitura
    val ban = l.fase == "ban"
    val outros = l.fase == "pick"
    val cor = if (ban) Cor.Mau else if (outros) Cor.Txt2 else Cor.Ouro
    val rotulo = when {
        e.semLigacao -> "SEM REDE"
        ban -> if (e.aPensar) "BANS" else "BANE"
        r.simultaneo && outros -> "FEITO"
        r.simultaneo -> "ESCOLHE"
        outros -> "ESPERA"
        else -> "A TUA\nVEZ"
    }
    val lista = if (ban) r.bansEquipa.ifEmpty { r.banir } else if (outros) emptyList() else r.paraTi
    val forma = Forma.cartao
    Row(
        // a aresta de baixo diz a fase: vermelho nos bans, dourado na tua vez, azul enquanto se espera
        toque.shadow(16.dp, forma).laje(Cor.Tinta, if (outros) Cor.Sup3 else cor, forma, 4.dp)
            .reflexo(animar, l.fase, if (ban) Cor.Mau else Cor.Ouro)
            .padding(8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Column(Modifier.width(56.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Relogio(l.tempo, cor, animar)
            Spacer(Modifier.height(5.dp))
            Text(rotulo, style = Txt.titulo.copy(fontSize = 15.sp, lineHeight = 16.sp, letterSpacing = 0.3.sp), color = if (outros) Cor.Txt else cor,
                textAlign = TextAlign.Center, maxLines = 2)
        }
        // já mostrado nesta vez, não volta ao "a escolher" por causa de uma leitura solta
        val minha = l.fase == "minha_vez"
        val mostrou = remember(l.fase, l.mapa) { booleanArrayOf(false) }
        if (e.aPensar && !((ban || minha) && mostrou[0] && lista.isNotEmpty())) {
            APensar(r, ban, animar)
        } else if (lista.isNotEmpty()) {
            mostrou[0] = true
            // as três ocupam sempre LARGURA_MEIO: 94 + 76 + 76, ou 82 cada uma quando cada ban é de um amigo
            val iguais = ban && lista.take(3).any { it.dono != null || it.reserva } || lista.size < 3
            lista.take(3).forEachIndexed { i, s ->
                Carta(s, primeira = i == 0, ban = ban, largura = if (iguais) 82 else if (i == 0) 94 else 76, animar = false)
            }
        } else Column(Modifier.width(LARGURA_MEIO).heightIn(min = ALTURA_MEIO), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            if (!r.simultaneo) FaixaPicks(r, animar)
            LinhaEspera(r, animar)
        }
    }
}

/** Ainda a ler o ecrã: diz-se que está a escolher, sem mostrar nenhum brawler (podia trocar a seguir). Ocupa o mesmo
 *  espaço que as três cartas, para nada saltar quando elas chegam. */
@Composable
private fun APensar(r: Resposta, ban: Boolean, animar: Boolean) {
    val cor = if (ban) Cor.Mau else Cor.Ouro
    Column(Modifier.width(LARGURA_MEIO).heightIn(min = ALTURA_MEIO).padding(start = 8.dp), verticalArrangement = Arrangement.Center) {
        Text(if (ban) "A preparar bans" else "A preparar escolhas", style = Txt.titulo.copy(fontSize = 23.sp, lineHeight = 25.sp), color = Cor.Txt)
        Spacer(Modifier.height(3.dp))
        // sempre a mesma frase: antes mudava a cada coisa que se lia (o mapa, a equipa, a ordem) e parecia que o texto se reescrevia
        Text(if (ban) "A verificar mapa e equipa." else if (r.simultaneo) "A comparar os teus brawlers." else "A confirmar bans e escolhas.", style = Txt.corpo, color = Cor.Txt2)
        Spacer(Modifier.height(10.dp))
        // uma barra curta que anda de um lado ao outro: está a trabalhar, não encravou
        val x = if (animar) rememberInfiniteTransition(label = "pensar").animateFloat(0f, 1f,
            androidx.compose.animation.core.infiniteRepeatable(tween(700), androidx.compose.animation.core.RepeatMode.Reverse), label = "x").value else 0.4f
        Box(Modifier.width(230.dp).height(4.dp).clip(CircleShape).background(Cor.Sup3)) {
            Box(Modifier.offset(x = 170.dp * x).width(60.dp).height(4.dp).clip(CircleShape).background(cor))
        }
    }
}

/** Na vez dos outros, uma coisa só: o que o Trunfo sugere ao amigo que está a escolher, ou o último acontecimento.
 *  O espaço é sempre o de 3 linhas e cada frase fica o tempo de se ler: a 27/12 o cartão crescia e encolhia a cada frase, e
 *  quando duas se alternavam o texto piscava. */
@Composable
private fun LinhaEspera(r: Resposta, animar: Boolean) {
    val amigo = r.amigoAgora
    val c = r.comentarios.lastOrNull { it.tipo != "prev" } ?: r.comentarios.lastOrNull()
    val chave = if (amigo != null) "amigo ${amigo.nome} ${amigo.recs.take(3)}" else c?.chave ?: "nada"
    val (_, a, t) = comCalma(chave, Triple(chave, amigo, c?.texto))
    Box(Modifier.fillMaxWidth().height(ALTURA_FRASE), contentAlignment = Alignment.TopStart) {
        // A frase anterior já ficou visível durante o tempo de leitura. Nunca cruzar dois textos.
        if (a != null) LinhaAmigo(a)
        else if (t != null) Text(t, style = Txt.chip, color = Cor.Txt, maxLines = 3, overflow = TextOverflow.Ellipsis)
        else Text(r.erro ?: if (r.simultaneo) "À espera dos outros. O plano aparece já a seguir."
            else r.meuSlot?.let { "Escolhes no $it.º pick." } ?: "Ainda não é a tua vez.", style = Txt.chip, color = Cor.Txt2)
    }
}

private val ALTURA_FRASE = 53.dp        // 3 linhas de texto
private val LARGURA_MEIO = 262.dp       // o mesmo que as três cartas: o cartão não muda de largura
private val ALTURA_MEIO = 96.dp

/** Só troca de frase quando a que está à vista já se leu, e só se a nova continuar a ser a nova (uma leitura solta não conta).
 *  A mesma frase com um pormenor corrigido muda no sítio, sem animação. */
@Composable
private fun <T> comCalma(chave: String, valor: T): T {
    var vista by remember { mutableStateOf(chave to valor) }
    val desde = remember { longArrayOf(android.os.SystemClock.elapsedRealtime()) }
    val atual by androidx.compose.runtime.rememberUpdatedState(chave to valor)
    LaunchedEffect(chave) {
        if (vista.first == chave) return@LaunchedEffect
        kotlinx.coroutines.delay(esperaFrase(android.os.SystemClock.elapsedRealtime() - desde[0]))
        vista = atual
        desde[0] = android.os.SystemClock.elapsedRealtime()
    }
    return if (vista.first == chave) valor else vista.second
}

/** Quanto falta para se poder trocar de frase, sabendo há quanto tempo está à vista (ms). */
internal fun esperaFrase(aVistaHa: Long): Long = (2_200L - aVistaHa).coerceIn(300L, 2_200L)

/** O que o Trunfo de um amigo lhe está a sugerir na vez dele (o mesmo que ele vê no cartão dele). */
@Composable
private fun LinhaAmigo(a: AmigoAgora) {
    Column {
        Text("Sugestões para ${a.nome}", style = Txt.rotulo, color = Cor.Ouro, maxLines = 1,
            overflow = TextOverflow.Ellipsis)
        Spacer(Modifier.height(6.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            a.recs.take(3).forEachIndexed { i, b ->
                if (i > 0) Text("ou", style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.padding(horizontal = 8.dp))
                ImagemBrawler(b, 22, 7)
                Spacer(Modifier.width(6.dp))
                Text(Brawlers.nome(b), style = Txt.chip, color = Cor.Txt, maxLines = 1, overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.widthIn(max = 84.dp))
            }
        }
    }
}

/** A jogar com desconhecidos: a classe a pedir no quick chat (o Ranked deixa pedir uma classe). */
@Composable
private fun LinhaPedir(classe: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text("Quick chat", style = Txt.rotulo, color = Cor.Txt2, maxLines = 1, modifier = Modifier.width(76.dp))
        Text("pede $classe aos colegas", style = Txt.chip, color = Cor.Txt)
    }
}

@Composable
private fun PilulaPlano(p: Plano?, lembrete: Boolean, toque: Modifier) {
    p ?: return
    val forma = Forma.cartao
    val ctxA = LocalContext.current
    val animar = remember { animacoesLigadas(ctxA) }
    Row(
        toque.shadow(14.dp, forma).laje(Cor.Tinta, Cor.Ouro, forma, 4.dp)
            .reflexo(animar, p.objetivo)
            .padding(start = 8.dp, top = 6.dp, bottom = 6.dp, end = 16.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Marca()
        Column {
            Text(if (lembrete) "PRÓXIMA RONDA" else "PLANO DE JOGO", style = Txt.titulo, color = Cor.Txt)
            Text(if (lembrete) "Lembra-te do plano" else "Toca para esconder", style = Txt.apoio, color = Cor.Txt2)
        }
        if (p.parcial || p.semMapa) Text(if (p.semMapa) "Mapa?" else "${p.lidos}/${p.esperados}", style = Txt.apoio, color = Cor.Txt2)
        else Text("${Math.round(p.previsao * 100)}%", style = Txt.numero, color = if (p.previsao >= 0.5) Cor.Ouro else Cor.Mau)
    }
}

/** Cartão do plano de jogo: aparece aos 6 picks (ou, com escolhas ao mesmo tempo, assim que o teu está confirmado), no
 *  ecrã de preparação e nas pausas da série. À esquerda o que escolhes agora (a build) e o teu papel; à direita eles. */
@Composable
private fun CartaoPlano(p: Plano, dica: String?, onToque: () -> Unit) {
    val eu = p.linhas.firstOrNull { it.eu }
    CaixaCartao(onToque) {
        Colunas({
            p.build?.let { SecaoBuild(it); Spacer(Modifier.height(10.dp)) }
            if (eu != null) SecaoTu(eu)
        }, { SecaoEles(p, eu) })
        val colegas = p.linhas.filter { !it.eu }
        if (colegas.isNotEmpty()) {
            Bloco("Os colegas", cima = 10)
            colegas.forEach { c ->
                Row(Modifier.padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                    ImagemBrawler(c.brawler, 22, 7)
                    Spacer(Modifier.width(8.dp))
                    Text("${c.nome?.let { "$it, " } ?: ""}${Brawlers.nome(c.brawler)}${if (c.posicao == "meio") " (meio)" else ""}: ${c.colega}.",
                        style = Txt.apoio, color = Cor.Txt)
                }
            }
        }
        (p.objetivo ?: dica)?.let {
            Spacer(Modifier.height(10.dp))
            Text(it, style = Txt.corpoForte, color = Cor.Tinta, modifier = Modifier.fillMaxWidth().laje(Cor.Ouro, Cor.OuroLabio, Forma.carta)
                .padding(start = 11.dp, end = 14.dp, top = 8.dp, bottom = 8.dp))
        }
        if (p.objetivo != null && dica != null) {
            Spacer(Modifier.height(8.dp))
            Text(dica, style = Txt.apoio, color = Cor.Txt)
        }
    }
}

@Composable
private fun ImagemItem(id: Int, tamanho: Int) {
    val ctx = LocalContext.current
    val bm by produceState<Bitmap?>(initialValue = null, id) {
        value = withContext(Dispatchers.IO) { runCatching { Imagens.carregar(ctx, "/api/item/$id?m=1") }.getOrNull() }
    }
    Box(Modifier.size(tamanho.dp), contentAlignment = Alignment.Center) {
        bm?.let { Image(it.asImageBitmap(), contentDescription = null, contentScale = ContentScale.Fit, modifier = Modifier.size(tamanho.dp)) }
    }
}

@Composable
private fun LinhaBuild(rotulo: String, itens: List<ItemBuild>, dif: Double?) {
    if (itens.isEmpty()) return
    Row(Modifier.cascata().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(rotulo, style = Txt.rotulo, color = Cor.Txt2, maxLines = 1, modifier = Modifier.width(76.dp))
        itens.forEachIndexed { i, x ->
            if (i > 0) Spacer(Modifier.width(8.dp))
            ImagemItem(x.id, 28)
            Spacer(Modifier.width(5.dp))
            Text(x.nome, style = Txt.chip, color = Cor.Txt, maxLines = 1, overflow = TextOverflow.Ellipsis,
                modifier = Modifier.widthIn(max = if (itens.size > 1) 52.dp else 110.dp))
        }
        Spacer(Modifier.weight(1f))
        // diferença para a alternativa (só quando é clara)
        if (dif != null && dif >= 1.0) Text("+${Math.round(dif)}", style = Txt.numeroPeq, color = Cor.Bom)
    }
}

@Composable
private fun SecaoBuild(b: Build) {
    Bloco("A tua build")
    LinhaBuild("Gadget", b.gadget, b.difGadget)
    LinhaBuild("Star power", b.star, b.difStar)
    LinhaBuild("Gears", b.gears, b.difGears)
    // a hypercharge não se escolhe (só há uma por brawler): só aparece se não houver mais nada para mostrar
    if (b.gadget.isEmpty() && b.star.isEmpty()) b.hyper?.let {
        Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Hypercharge", style = Txt.rotulo, color = Cor.Txt2, maxLines = 1, modifier = Modifier.width(76.dp))
            Text(it, style = Txt.chip, color = Cor.Txt)
        }
    }
}

@Composable
private fun LinhaAlvo(brawler: Int, titulo: String, corTitulo: Color, texto: String?, valor: String?, corValor: Color) {
    Row(Modifier.cascata().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
        ImagemBrawler(brawler, 26, 8)
        Spacer(Modifier.width(8.dp))
        Column(Modifier.weight(1f)) {
            Text(titulo, style = Txt.chip, color = corTitulo, maxLines = 1, overflow = TextOverflow.Ellipsis)
            texto?.let { Text(it, style = Txt.apoio, color = Cor.Txt2) }
        }
        valor?.let { Spacer(Modifier.width(6.dp)); Text(it, style = Txt.numeroPeq, color = corValor) }
    }
}

/** O teu papel: onde, como, o que fazer e o que não fazer. */
@Composable
private fun SecaoTu(eu: LinhaPlano) {
    Row(Modifier.cascata(), verticalAlignment = Alignment.CenterVertically) {
        ImagemBrawler(eu.brawler, 40, 10)
        Spacer(Modifier.width(10.dp))
        Column {
            Text(Brawlers.nome(eu.brawler), style = Txt.titulo, color = Cor.Txt, maxLines = 1)
            val int = when (eu.intensidade) { "agressivo" -> "joga para a frente"; "recuado" -> "joga recuado"; else -> "troca com cabeça" }
            Text("${if (eu.posicao == "meio") "No meio" else "Num dos lados"}, $int", style = Txt.apoio, color = Cor.Txt2)
        }
    }
    Spacer(Modifier.height(6.dp))
    if (eu.faz.isNotBlank()) FraseMarcada(Cor.Bom, eu.faz)
    if (eu.evitar.isNotBlank()) FraseMarcada(Cor.Mau, eu.evitar)
}

@Composable
private fun FraseMarcada(cor: Color, texto: String) {
    Row(Modifier.cascata().padding(vertical = 3.dp)) {
        Box(Modifier.padding(top = 5.dp).size(7.dp).clip(CircleShape).background(cor))
        Spacer(Modifier.width(8.dp))
        Text(texto, style = Txt.apoio, color = Cor.Txt)
    }
}

/** Eles: a hipótese de ganharem, quem procurar e quem evitar. Às cegas, quem é provável aparecer e o pior e o melhor
 *  que pode sair. */
@Composable
private fun SecaoEles(p: Plano, eu: LinhaPlano?) {
    if (p.parcial || p.semMapa) {
        Text(if (p.semMapa) "Mapa por confirmar" else "Leitura incompleta · ${p.lidos}/${p.esperados}",
            style = Txt.titulo, color = Cor.Txt)
        Text("Sem estimativa fiável. As dicas são provisórias.", style = Txt.apoio, color = Cor.Txt2)
        return
    }
    Row(Modifier.cascata(), verticalAlignment = Alignment.Bottom) {
        Text(pct(p.previsao), style = Txt.numeroGrande, color = if (p.previsao >= 0.5) Cor.Ouro else Cor.Mau)
        Spacer(Modifier.width(8.dp))
        Text(if (p.cego) "Média contra equipas possíveis" else "Estimativa do draft",
            style = Txt.apoio, color = Cor.Txt2)
    }
    val leitura = if (p.cego) "3/3 aliados · rivais ocultos" else "6/6 escolhas lidas"
    Text(leitura + if (p.personalizado) " · com experiência" else "", style = Txt.apoio, color = Cor.Txt2)
    p.previsaoBase?.let { Text("Só composição · ${pct(it)}", style = Txt.apoio, color = Cor.Txt2) }
    if (p.pior != null && p.melhor != null) Alcance(p.previsao, p.pior, p.melhor)
    if (p.cego) {
        if (p.provaveis.isNotEmpty()) {
            Bloco("Prováveis do lado deles", cima = 8)
            p.provaveis.take(if (LocalLarga.current) 3 else 5).forEach { x ->
                val bom = x.pontos >= 1.0; val mau = x.pontos <= -1.0
                LinhaAlvo(x.brawler, Brawlers.nome(x.brawler), Cor.Txt, "aparece em ${pct(x.prob)} dos jogos",
                    if (bom || mau) pontos(x.pontos) else "igual", if (bom) Cor.Bom else if (mau) Cor.Mau else Cor.Txt2)
            }
        }
        if (p.piorEquipa.size == 3) {
            Row(Modifier.cascata().padding(top = 5.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                Text("Exemplo de confronto difícil", style = Txt.rotulo, color = Cor.Mau, modifier = Modifier.padding(end = 3.dp))
                p.piorEquipa.forEach { ImagemBrawler(it, 24, 7) }
            }
        }
        return
    }
    Spacer(Modifier.height(6.dp))
    p.foco?.takeUnless { it.brawler == eu?.evita?.brawler || it.brawler == eu?.procura?.brawler }?.let { f ->
        LinhaAlvo(f.brawler, "Atenção a ${Brawlers.nome(f.brawler)}", Cor.Ouro, "ameaça principal",
            if (f.pontos >= 1.0) pontos(-f.pontos) else null, Cor.Mau)
    }
    eu?.procura?.let { c ->
        LinhaAlvo(c.brawler, "Procura ${Brawlers.nome(c.brawler)}", Cor.Bom, "duelo favorável", pontos(c.pontos), Cor.Bom)
    }
    eu?.evita?.let { c ->
        LinhaAlvo(c.brawler, "Evita ${Brawlers.nome(c.brawler)}", Cor.Mau, eu.ajuda?.let { "Pede ajuda a ${Brawlers.nome(it)}" } ?: "Só com apoio da equipa",
            pontos(c.pontos), Cor.Mau)
    }
}

@Composable
private fun SecaoEquipa(r: Resposta) {
    Text("A vossa equipa", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
    Spacer(Modifier.height(7.dp))
    r.equipa.forEach { m ->
        Row(Modifier.cascata().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
            val b = m.pick ?: m.ban
            if (b != null) ImagemBrawler(b, 22, 7) else Box(Modifier.size(22.dp).clip(RoundedCornerShape(7.dp)).background(Cor.Sup3))
            Spacer(Modifier.width(8.dp))
            val eu = m.linha == r.euLinha
            Text(if (eu) "Tu" else m.nome, style = Txt.chip, color = if (eu) Cor.Ouro else Cor.Txt, modifier = Modifier.widthIn(max = 96.dp).padding(end = 8.dp), maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(
                when {
                    m.ban != null -> "bane ${Brawlers.nome(m.ban)}"
                    m.feito && m.pick != null -> "escolheu ${Brawlers.nome(m.pick)}"
                    m.pick != null -> "joga ${Brawlers.nome(m.pick)}"
                    else -> "a escolher"
                }, style = Txt.chip, color = Cor.Txt2,
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Cartao(e: EstadoUi, animar: Boolean, onToque: () -> Unit) {
    val r = e.resposta ?: return
    val l = r.leitura
    CaixaCartao(onToque) {
        if (r.aviso == "mapa") {
            Text("Mapa por reconhecer", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
            Spacer(Modifier.height(6.dp))
            Text((l.modoNome?.let { "As sugestões usam as estatísticas de $it até lá. " } ?: "As sugestões usam as estatísticas gerais até lá. ") +
                    "A estimativa final fica pendente.",
                style = Txt.chip, color = Cor.Txt)
            Spacer(Modifier.height(12.dp))
        }
        if (l.fase == "ban") {
            r.colegaBaneOTeu?.let { b ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    ImagemBrawler(b, 22, 7)
                    Spacer(Modifier.width(8.dp))
                    Text("Um colega está a banir o ${Brawlers.nome(b)}, um dos teus melhores aqui. Pede outro no quick chat.",
                        style = Txt.chip, color = Cor.Mau)
                }
                Spacer(Modifier.height(10.dp))
            }
            if (r.colegasBanem.isNotEmpty() && r.bansEquipa.isEmpty()) {
                // dois bans no mesmo brawler é um ban deitado fora
                Row(verticalAlignment = Alignment.CenterVertically) {
                    r.colegasBanem.take(2).forEach { ImagemBrawler(it, 22, 7); Spacer(Modifier.width(6.dp)) }
                    Text("Os colegas já estão a banir ${r.colegasBanem.take(2).joinToString(" e ") { Brawlers.nome(it) }}: escolhe outro.",
                        style = Txt.chip, color = Cor.Txt)
                }
                Spacer(Modifier.height(12.dp))
            }
            Colunas({
                val comValor = r.bansEquipa.ifEmpty { r.banir }.any { it.ban != null }
                Bloco(if (comValor) "Ban · 100 = 1.º da lista" else "Bans sugeridos")
                r.bansEquipa.ifEmpty { r.banir }.take(3).forEach { x ->
                    val alvo = x.ganhaAoTeu?.brawler ?: x.ganhaA
                    val motivo = alvo?.let { "ameaça ${Brawlers.nome(it)}" }
                        ?: x.pickRate?.let { "aparece em ${pct(it)}" }
                    val porque = listOfNotNull(x.dono ?: if (x.reserva) "Reserva" else null, motivo).joinToString(" · ")
                    LinhaAlvo(x.brawler, Brawlers.nome(x.brawler), Cor.Txt, porque.ifBlank { null }, x.ban?.toString() ?: pct(x.prob), Cor.Txt)
                }
                if (r.comentarios.isNotEmpty()) {
                    Spacer(Modifier.height(6.dp))
                    Text(r.comentarios.last().texto, style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.cascata())
                }
            }, {
                if (r.trio.isNotEmpty()) {
                    Bloco(if (r.trio.size == 2) "O vosso duo (não banir)" else "O vosso trio (não banir)")
                    r.trio.forEach { t -> LinhaAlvo(t.brawler, Brawlers.nome(t.brawler), Cor.Txt, t.nome, null, Cor.Bom) }
                    Spacer(Modifier.height(8.dp))
                } else if (r.melhores.isNotEmpty()) {
                    Bloco("Os teus melhores aqui (não banir)")
                    r.melhores.take(3).forEach { x ->
                        LinhaAlvo(x.brawler, Brawlers.nome(x.brawler), Cor.Txt, null, pct(x.prob), Cor.Bom)
                    }
                    Spacer(Modifier.height(8.dp))
                }
                if (r.equipa.isNotEmpty() && r.bansEquipa.isEmpty()) SecaoEquipa(r)
            })
        } else if (l.fase == "pick") {
            // na vez dos outros: o que vai acontecendo (só picks confirmados); as sugestões vêm na tua vez
            r.amigoAgora?.let { a ->
                LinhaAmigo(a)
                Spacer(Modifier.height(12.dp))
            }
            if (r.delesPorLer > 0) {
                Text(if (r.delesPorLer == 1) "Falta identificar 1 adversário."
                    else "${r.delesPorLer} adversários por identificar.",
                    style = Txt.apoio, color = Cor.Txt2)
                Spacer(Modifier.height(10.dp))
            }
            if (r.simultaneo) {
                Bloco("Já escolheste")
                Text("O plano de jogo aparece assim que o Trunfo ler o teu brawler.", style = Txt.chip, color = Cor.Txt)
            } else if (r.comentarios.isNotEmpty()) {
                SecaoAoVivo(r, 6)
            } else {
                Text("Ainda não é a tua vez", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
                Spacer(Modifier.height(6.dp))
                Text(r.meuSlot?.let { "Escolhes no $it.º pick. As sugestões acompanham as escolhas confirmadas." }
                    ?: "Vais receber sugestões com base nas escolhas já confirmadas.",
                    style = Txt.chip, color = Cor.Txt)
            }
            if (r.equipa.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                SecaoEquipa(r)
            }
            r.pedirClasse?.let { c ->
                Spacer(Modifier.height(10.dp))
                LinhaPedir(c)
            }
        } else {
            val top = r.paraTi.firstOrNull()
            if (top != null) Colunas({ CartaTopo(top) }, {
                val outras = r.paraTi.drop(1).take(3)
                if (outras.isNotEmpty()) {
                    Bloco("Se não der")
                    outras.forEach { x ->
                        val bom = x.razoes.firstOrNull { it.tipo == 1 && it.texto.startsWith("contra ") }
                        // o porquê de cada uma (antes eram três linhas iguais com o "cenário difícil")
                        val texto = x.motivo?.frase ?: x.motivo?.curto ?: bom?.let { "${it.texto} ${it.valor}" } ?: x.pior?.let { "no pior caso ${pct(it)}" }
                        LinhaAlvo(x.brawler, Brawlers.nome(x.brawler), Cor.Txt, texto, x.notaDraft?.toString() ?: pct(x.prob), Cor.Txt)
                    }
                }
                if (r.equipa.isNotEmpty()) {
                    Spacer(Modifier.height(8.dp))
                    SecaoEquipa(r)
                } else r.pedirClasse?.let { c ->
                    Spacer(Modifier.height(8.dp))
                    LinhaPedir(c)
                }
                if (r.comentarios.isNotEmpty() && r.equipa.isEmpty()) {
                    Spacer(Modifier.height(8.dp))
                    Text(r.comentarios.last().texto, style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.cascata())
                }
            })
        }
        Spacer(Modifier.height(10.dp))
        Row {
            val feitas = r.paraTi.firstOrNull()?.cenarios ?: 0
            Text(listOfNotNull(if (l.fase == "minha_vez" && feitas > 1000) "${milhares(feitas)} equipas deles testadas" else null,
                r.batalhas?.let { "${jogosTexto(it)}, ${faixaTexto(r.faixa)}" }).joinToString(" · "), style = Txt.apoio, color = Cor.Txt2,
                maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
        }
    }
}

/** O trunfo: quem escolher, porquê (a frase logo por baixo do nome), contra quem, e só no fim as contas. */
@Composable
private fun CartaTopo(top: Sugestao) {
    Row(Modifier.cascata().fillMaxWidth().laje(Cor.Sup2, Cor.Ouro, Forma.botao, 4.dp).padding(9.dp), verticalAlignment = Alignment.CenterVertically) {
        ImagemBrawler(top.brawler, 62, 8)
        Spacer(Modifier.width(10.dp))
        Column(Modifier.weight(1f)) {
            Text(Brawlers.nome(top.brawler).uppercase(), style = Txt.seccao, color = Cor.Txt, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(top.motivo?.curto ?: Brawlers.classe(top.brawler) ?: "", style = Txt.chip, color = Cor.Classe, maxLines = 2,
                overflow = TextOverflow.Ellipsis)
        }
        Spacer(Modifier.width(8.dp))
        Text(top.notaDraft?.toString() ?: pct(top.prob), style = Txt.numeroGrande.copy(fontSize = 38.sp, lineHeight = 38.sp), color = Cor.Ouro)
    }
    Spacer(Modifier.height(7.dp))
    top.motivo?.frase?.let { Text(it, style = Txt.porque.copy(fontSize = 15.sp, lineHeight = 18.sp), color = Cor.Txt, modifier = Modifier.cascata()) }
    top.motivo?.aviso?.let { Text(it, style = Txt.chip, color = Cor.Ouro, modifier = Modifier.cascata().padding(top = 2.dp)) }
    Spacer(Modifier.height(3.dp))
    top.razoes.firstOrNull { it.texto.startsWith("contigo") }?.let { rz ->
        LinhaRazoes("Contigo") {
            Text(rz.texto.removePrefix("contigo: "), style = Txt.chip, color = Cor.Txt)
            Text(rz.valor, style = Txt.numeroPeq, color = if (rz.tipo > 0) Cor.Bom else Cor.Mau)
        }
    }
    val contra = top.razoes.filter { it.brawler != null && it.texto.startsWith("contra ") }.sortedByDescending { it.tipo }
    val com = top.razoes.filter { it.brawler != null && it.texto.startsWith("com ") }.sortedByDescending { it.tipo }
    if (contra.isNotEmpty()) LinhaRazoes("Contra") { contra.take(3).forEach { ValorBrawler(it.brawler!!, it.valor, it.tipo) } }
    if (com.isNotEmpty()) LinhaRazoes("Com") { com.take(2).forEach { ValorBrawler(it.brawler!!, it.valor, it.tipo) } }
    if (top.presas.isNotEmpty() || top.perigos.isNotEmpty()) LinhaRazoes("Pode vir") {
        top.presas.take(1).forEach { ValorBrawler(it.brawler, pontos(it.pontos), 1) }
        top.perigos.take(if (top.presas.isEmpty()) 3 else 2).forEach { ValorBrawler(it.brawler, pontos(it.pontos), -1) }
    }
    Spacer(Modifier.height(5.dp))
    Row(Modifier.cascata(), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        top.notaMapa?.let { Conta("$it", "mapa") }
        top.ajustePessoal?.let { Conta(pontos(it), "tu") }
        Conta(pct(top.prob), "equipa")
    }
    if (top.pior != null && top.melhor != null) { Spacer(Modifier.height(6.dp)); Alcance(top.prob, top.pior, top.melhor) }
}

@Composable
private fun Conta(valor: String, nome: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(valor, style = Txt.numero, color = Cor.Txt, maxLines = 1)
        Spacer(Modifier.width(5.dp))
        Text(nome, style = Txt.apoio, color = Cor.Txt2, maxLines = 1)
    }
}

/** "Contra", "Com" e "Pode vir": o retrato e quanto o confronto dá ou tira. */
@Composable
private fun LinhaRazoes(titulo: String, conteudo: @Composable androidx.compose.foundation.layout.RowScope.() -> Unit) {
    Row(Modifier.cascata().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(7.dp)) {
        Text(titulo, style = Txt.rotulo, color = Cor.Txt2, maxLines = 1, modifier = Modifier.width(48.dp))
        conteudo()
    }
}

@Composable
private fun ValorBrawler(b: Int, valor: String, tipo: Int) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        ImagemBrawler(b, 23, 6)
        Spacer(Modifier.width(3.dp))
        Text(valor, style = Txt.numero.copy(fontSize = 16.sp), color = if (tipo > 0) Cor.Bom else Cor.Mau, maxLines = 1, softWrap = false)
    }
}

/** Tocar no Trunfo fora do draft: o que ele disse por último e as novidades (o teu dia, amigos, brawlers, meta). */
@Composable
private fun CartaoInfo(e: EstadoUi, onToque: () -> Unit) {
    CaixaCartao(onToque) {
        val res = e.resumo
        val p = e.plano
        if (res != null) {
            Text("O último jogo", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
            Spacer(Modifier.height(6.dp))
            Row(Modifier.cascata(), verticalAlignment = Alignment.CenterVertically) {
                Text(when (res.resultado) { "vitoria" -> "Vitória"; "derrota" -> "Derrota"; else -> "Empate" },
                    style = Txt.titulo, color = resultadoCor(res))
                res.mapa?.let { Text("  ·  $it", style = Txt.apoio, color = Cor.Txt2) }
            }
            res.proxima?.let {
                Spacer(Modifier.height(6.dp))
                Text(it, style = Txt.chip, color = Cor.Txt, modifier = Modifier.cascata())
            }
            Spacer(Modifier.height(12.dp))
        } else if (p != null) {
            val eu = p.linhas.firstOrNull { it.eu }
            Text("O teu plano", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
            Spacer(Modifier.height(6.dp))
            eu?.faz?.takeIf { it.isNotBlank() }?.let { Text(it, style = Txt.chip, color = Cor.Txt, modifier = Modifier.cascata()) }
            p.objetivo?.takeIf { it.isNotBlank() }?.let { obj ->
                Spacer(Modifier.height(6.dp))
                Text(obj, style = Txt.chip, color = Cor.Txt2, modifier = Modifier.cascata())
            }
            Spacer(Modifier.height(12.dp))
        }
        Text("Novidades", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
        Spacer(Modifier.height(6.dp))
        val lista = e.novidades
        when {
            lista == null -> repeat(3) { EsqueletoLinha() }
            lista.isEmpty() -> Text("Nada de novo por agora. O Trunfo está pronto para o próximo draft.",
                style = Txt.chip, color = Cor.Txt2, modifier = Modifier.cascata())
            else -> lista.take(6).chunked((minOf(lista.size, 6) + 1) / 2).let { c ->
                Colunas({ c[0].forEach { n -> LinhaNovidade(n) } }, { c.getOrNull(1)?.forEach { n -> LinhaNovidade(n) } })
            }
        }
    }
}

@Composable
private fun LinhaNovidade(n: NovidadeInfo) {
    Row(Modifier.cascata().padding(vertical = 5.dp), verticalAlignment = Alignment.Top) {
        when {
            n.brawler != null -> ImagemBrawler(n.brawler, 30, 9)
            n.rank != null -> ImagemServidorPeq("/api/rank/${n.rank}", 30)
            else -> Marca(30)
        }
        Spacer(Modifier.width(10.dp))
        Column(Modifier.weight(1f)) {
            Text(n.titulo, style = Txt.corpoForte, color = if (n.tipo == "amigo") Cor.Ouro else Cor.Txt)
            if (n.texto.isNotBlank()) Text(n.texto, style = Txt.chip, color = Cor.Txt2)
        }
    }
}

/** Linha cinzenta a respirar enquanto as novidades chegam do servidor. */
@Composable
private fun EsqueletoLinha() {
    val ctx = LocalContext.current
    val animar = remember { animacoesLigadas(ctx) }
    val t = rememberInfiniteTransition(label = "esqueleto")
    val pulso by t.animateFloat(0.35f, 0.7f, infiniteRepeatable(tween(700, easing = Mov.entrar), RepeatMode.Reverse), label = "a")
    val a = if (animar) pulso else 0.5f
    Row(Modifier.padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(30.dp).clip(RoundedCornerShape(9.dp)).background(Cor.Sup3.copy(alpha = a)))
        Spacer(Modifier.width(10.dp))
        Column {
            Box(Modifier.width(150.dp).height(12.dp).clip(RoundedCornerShape(6.dp)).background(Cor.Sup3.copy(alpha = a)))
            Spacer(Modifier.height(6.dp))
            Box(Modifier.width(210.dp).height(10.dp).clip(RoundedCornerShape(5.dp)).background(Cor.Sup2.copy(alpha = a)))
        }
    }
}

@Composable
private fun ImagemServidorPeq(caminho: String, tamanho: Int) {
    val ctx = LocalContext.current
    val bm by produceState<Bitmap?>(initialValue = null, caminho) {
        value = withContext(Dispatchers.IO) { runCatching { Imagens.carregar(ctx, caminho) }.getOrNull() }
    }
    Box(Modifier.size(tamanho.dp), contentAlignment = Alignment.Center) {
        bm?.let { Image(it.asImageBitmap(), contentDescription = null, contentScale = ContentScale.Fit, modifier = Modifier.size(tamanho.dp)) }
    }
}
