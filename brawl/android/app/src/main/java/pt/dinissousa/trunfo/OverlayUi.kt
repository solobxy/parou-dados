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
import androidx.compose.ui.graphics.Brush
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
import androidx.compose.animation.slideInVertically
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
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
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
private fun Marca(tamanho: Int = 30, cor: Color = Cor.Ouro) {
    // o logótipo do Trunfo; o estado vê-se no aro (vitória, derrota, sem ligação) ou a cinzento (desligado)
    val forma = RoundedCornerShape((tamanho * 0.28f).dp)
    val desligado = cor == Cor.Txt2
    Box(Modifier.size(tamanho.dp)) {
        Image(painterResource(R.drawable.marca), contentDescription = "Trunfo", contentScale = ContentScale.Crop,
            colorFilter = if (desligado) androidx.compose.ui.graphics.ColorFilter.colorMatrix(
                androidx.compose.ui.graphics.ColorMatrix().apply { setToSaturation(0f) }) else null,
            modifier = Modifier.matchParentSize().clip(forma))
        if (!desligado && cor != Cor.Ouro) Box(Modifier.matchParentSize().border(2.dp, cor, forma))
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

    @OptIn(ExperimentalComposeUiApi::class)
    fun modificador(onTap: () -> Unit): Modifier = Modifier
        .semantics { role = Role.Button; onClick { onTap(); true } }
        .pointerInteropFilter { ev ->
            when (ev.actionMasked) {
                MotionEvent.ACTION_DOWN -> { x0 = ev.rawX; y0 = ev.rawY; arrastou = false; onInicio(); true }
                MotionEvent.ACTION_MOVE -> {
                    val dx = ev.rawX - x0
                    val dy = ev.rawY - y0
                    if (!arrastou && dx * dx + dy * dy > slop * slop) arrastou = true
                    if (arrastou) onMover(dx, dy)
                    true
                }
                MotionEvent.ACTION_UP -> { if (arrastou) onFim() else { onFim(); onTap() }; true }
                MotionEvent.ACTION_CANCEL -> { onFim(); true }
                else -> false
            }
        }
}

private fun pct(p: Double) = "${Math.round(p * 100)}%"

private fun faixaTexto(f: String?) = when (f) {
    "alto" -> "Lendário+"
    "mitico" -> "Mítico+"
    else -> "Diamante+"
}

private fun milhares(n: Int): String {
    val s = n.toString()
    val sb = StringBuilder()
    for (i in s.indices) {
        if (i > 0 && (s.length - i) % 3 == 0) sb.append(' ')
        sb.append(s[i])
    }
    return sb.toString()
}

@Composable
private fun Chip(s: Sugestao, destaque: Boolean, ban: Boolean, animar: Boolean) {
    val fundo by animateColorAsState(if (destaque) Cor.OuroSuave else Cor.Sup2, anim(animar, Mov.medio), label = "fundo")
    val forma = RoundedCornerShape(16.dp)
    Row(
        Modifier.clip(forma).background(fundo).then(if (destaque) Modifier.border(1.5.dp, Cor.Ouro, forma) else Modifier)
            .padding(start = 3.dp, top = 3.dp, bottom = 3.dp, end = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box {
            ImagemBrawler(s.brawler, 30, 10)
            if (ban) {
                Box(Modifier.offset(19.dp, 17.dp).salto(animar, s.brawler, 0.6f).size(14.dp).clip(CircleShape).background(Cor.Sup2).padding(2.dp)
                    .clip(CircleShape).background(Cor.Mau), contentAlignment = Alignment.Center) {
                    Box(Modifier.width(6.dp).height(1.5.dp).background(Color.White))
                }
            }
        }
        Spacer(Modifier.width(6.dp))
        Column {
            NumeroRolante(pct(s.prob), s.prob, Txt.numero, if (destaque) Cor.Ouro else Cor.Txt, animar)
            Text(Brawlers.nome(s.brawler), style = Txt.apoio, color = Cor.Txt2, maxLines = 1, overflow = TextOverflow.Ellipsis,
                modifier = Modifier.widthIn(max = 70.dp))
        }
    }
}

/** Porque é que a 1.ª sugestão vem em 1.º, em poucas palavras: o melhor par com quem a equipa já escolheu, senão o
 *  melhor counter a quem eles já mostraram. Antes o subtítulo dizia só "Todos escolhem ao mesmo tempo" e não se via
 *  que as sugestões já contam com os picks da equipa */
private fun motivoTopo(r: Resposta): String? {
    val s = r.paraTi.firstOrNull() ?: return null
    val bons = s.razoes.filter { it.tipo == 1 && it.brawler != null && it.brawler != s.brawler }
    val par = bons.firstOrNull { it.texto.startsWith("com ") }
    if (par != null) return "Par com ${Brawlers.nome(par.brawler!!)} ${par.valor}"
    val cnt = bons.firstOrNull { it.texto.startsWith("contra ") }
    if (cnt != null) return "Ganha ao ${Brawlers.nome(cnt.brawler!!)} ${cnt.valor}"
    return null
}

private fun titulo(e: EstadoUi): Pair<String, String> {
    val r = e.resposta
    val l = r?.leitura
    val mapa = l?.mapa ?: l?.modoNome ?: "A ler o mapa…"
    return when {
        e.semLigacao -> "Sem ligação" to "A tentar outra vez…"
        l == null || !l.draft -> "À espera" to "Abre o Ranked"
        l.fase == "ban" -> "Bane já" to (if (r.amigos.isNotEmpty()) "Com ${r.amigos.joinToString()}" else "$mapa · bans às cegas")
        // Diamante: depois dos bans todos escolhem ao mesmo tempo (não há vez de ninguém)
        r.simultaneo && l.fase == "minha_vez" -> "Escolhe já" to (motivoTopo(r) ?: "Todos escolhem ao mesmo tempo")
        r.simultaneo && l.fase == "pick" -> "Escolhido" to "À espera dos outros"
        l.fase == "minha_vez" -> "É a tua vez" to (if (r.amigos.isNotEmpty()) "Em equipa com ${r.amigos.joinToString()}" else motivoTopo(r) ?: mapa)
        else -> "Espera" to (r.amigoAgora?.let { "Agora: ${it.nome}" } ?: r.meuSlot?.let { "Escolhes no $it.º pick" } ?: "Ainda não é a tua vez")
    }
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
    onAlternar: () -> Unit,
    onInicioArrasto: () -> Unit,
    onArrastar: (Float, Float) -> Unit,
    onFimArrasto: () -> Unit,
) {
    val d = LocalDensity.current
    val escala = escalaOverlay(LocalConfiguration.current.smallestScreenWidthDp)
    CompositionLocalProvider(LocalDensity provides Density(d.density * escala, minOf(d.fontScale, 1.3f))) {
        OverlayConteudo(e, onLigar, onAlternar, onInicioArrasto, onArrastar, onFimArrasto)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun OverlayConteudo(
    e: EstadoUi,
    onLigar: () -> Unit,
    onAlternar: () -> Unit,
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
        resumo -> 2; plano != null -> 1; draft && e.expandido -> 0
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
                0 -> BolhaLigar(est, gesto.modificador(onLigar))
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
                2 -> eCartao.resumo?.let { CartaoResumo(it, onAlternar) }
                3 -> CartaoInfo(eCartao, onAlternar)
                1 -> planoMemo?.let { CartaoPlano(it, if (eCartao.resposta?.leitura?.draft == true) null else eCartao.resumo?.proxima, onAlternar) }
                else -> Cartao(eCartao, animar, onAlternar)
            }
        }
    }
}

private class MemoCartao {
    var e: EstadoUi? = null
    var tipo = 0
    var plano: Plano? = null
}

/** Fundo comum dos cartões: cabe sempre no ecrã (rola se for preciso, em telemóveis baixos ao alto ou deitados). */
@Composable
private fun CaixaCartao(onToque: () -> Unit, conteudo: @Composable androidx.compose.foundation.layout.ColumnScope.() -> Unit) {
    // altura do ecrã nas unidades do overlay (que pode estar escalado): o cartão nunca passa do ecrã, rola
    val alturaMax = (LocalContext.current.resources.displayMetrics.heightPixels / LocalDensity.current.density - 84)
        .toInt().coerceAtLeast(160)
    val forma = RoundedCornerShape(20.dp)
    val ctx = LocalContext.current
    val cascata = remember { Cascata(animacoesLigadas(ctx)) }
    CompositionLocalProvider(LocalCascata provides cascata) {
        Column(
            Modifier.padding(top = 8.dp).width(324.dp).heightIn(max = alturaMax.dp).shadow(18.dp, forma).clip(forma)
                .background(Cor.Tinta).background(Brush.verticalGradient(listOf(Cor.Sup, Cor.Tinta), endY = 220f))
                .border(1.dp, Cor.Linha, forma)
                .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = onToque)
                .verticalScroll(rememberScrollState()).padding(14.dp),
            content = conteudo,
        )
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
    val forma = RoundedCornerShape(22.dp)
    val eu = r.nossos.firstOrNull { it.eu }
    val ctxA = LocalContext.current
    val animar = remember { animacoesLigadas(ctxA) }
    Row(
        toque.shadow(14.dp, forma).clip(forma).background(Cor.Tinta).border(1.dp, Cor.Linha, forma)
            .reflexo(animar, r.jogos.size to r.resultado, resultadoCor(r))
            .padding(start = 6.dp, top = 6.dp, bottom = 6.dp, end = 12.dp),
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
                Text("SÉRIE", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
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
        ListaFrases("O QUE CORREU BEM", Cor.Bom, r.bem)
        ListaFrases("O QUE CORREU MAL", Cor.Mau, r.mal)
        if (r.bem.isEmpty() && r.mal.isEmpty()) {
            Text("Jogo sem nada fora do normal para o teu brawler.", style = Txt.chip, color = Cor.Txt2)
            Spacer(Modifier.height(12.dp))
        }
        r.proxima?.let {
            Text(it, style = Txt.chip, color = Cor.Txt, modifier = Modifier.clip(RoundedCornerShape(12.dp))
                .background(Cor.OuroSuave).padding(horizontal = 10.dp, vertical = 8.dp))
            Spacer(Modifier.height(12.dp))
        }
        Row {
            Text("VOCÊS", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.weight(1f))
            Text("ELES", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.weight(1f))
        }
        Spacer(Modifier.height(6.dp))
        for (i in 0 until maxOf(r.nossos.size, r.deles.size)) {
            Row(Modifier.padding(vertical = 3.dp)) {
                LinhaJogador(r.nossos.getOrNull(i), Modifier.weight(1f))
                LinhaJogador(r.deles.getOrNull(i), Modifier.weight(1f))
            }
        }
        Spacer(Modifier.height(10.dp))
        Row {
            Text(r.estrela?.let { "Jogador estrela: $it" } ?: (r.mapa ?: ""), style = Txt.apoio,
                color = if (r.estrelaNossa) Cor.Ouro else Cor.Txt2, maxLines = 1, overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f))
            Text("toca para fechar", style = Txt.apoio, color = Cor.Txt2)
        }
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
        val forma = RoundedCornerShape(22.dp)
        Row(
            toque.shadow(12.dp, forma).clip(forma).background(Cor.Tinta).border(1.dp, Cor.Linha, forma)
                .padding(start = 6.dp, top = 6.dp, bottom = 6.dp, end = 14.dp),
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
    val alvo = if (e.emMovimento || e.emPausa) 0.38f else 0.72f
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
private fun SecaoAoVivo(r: Resposta, max: Int, titulo: String = "AO VIVO") {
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

@Composable
private fun Pilula(e: EstadoUi, animar: Boolean, toque: Modifier) {
    val r = e.resposta ?: return
    val l = r.leitura
    val (t, sub) = titulo(e)
    val forma = RoundedCornerShape(22.dp)
    val lista = when (l.fase) {
        "ban" -> r.banir
        "pick" -> emptyList()    // na vez dos outros não se mostra nada que mude a cada hover
        else -> r.paraTi         // a minha vez (ou fase desconhecida, ex.: jogo noutra língua)
    }
    // na vez dos outros: o que acabou de acontecer (último pick ou bans) e, por baixo, o que vem a seguir: o que o
    // Trunfo de um amigo lhe está a sugerir, ou o que se espera do pick que está a decorrer
    val amigo = if (l.fase == "pick") r.amigoAgora else null
    val ultimo = if (l.fase == "pick") r.comentarios.lastOrNull { it.tipo != "prev" } else null
    val dica = if (l.fase == "pick" && amigo == null) r.comentarios.lastOrNull()?.takeIf { it.tipo == "prev" } else null
    val formaC = if (ultimo != null || amigo != null || dica != null) RoundedCornerShape(20.dp) else forma
    Column(
        toque.shadow(14.dp, formaC).clip(formaC).background(Cor.Tinta).border(1.dp, Cor.Linha, formaC)
            .reflexo(animar, l.fase, if (l.fase == "ban") Cor.Mau else Cor.Ouro)
            // sem animateContentSize: a cada leitura (4 por segundo) o texto e o relógio mudavam de largura e a
            // pílula ficava sempre a encolher e a esticar (10/12). As larguras abaixo são fixas
    ) {
    Row(
        Modifier.padding(start = 6.dp, top = 6.dp, bottom = 6.dp, end = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        val minhaVez = l.fase == "minha_vez"
        val pulso by animateFloatAsState(if (minhaVez && animar) 1.08f else 1f,
            if (animar) spring(dampingRatio = 0.45f, stiffness = 380f) else snap(), label = "pulso")
        Box(Modifier.scale(pulso)) { Marca() }
        AnimatedContent(
            targetState = t to sub,
            transitionSpec = {
                (fadeIn(anim(animar, Mov.medio)) + slideInVertically(anim(animar, Mov.medio)) { it / 3 })
                    .togetherWith(fadeOut(anim(animar, Mov.rapido, false)) + slideOutVertically(anim(animar, Mov.rapido, false)) { -it / 3 })
            },
            label = "titulo",
        ) { (a, b) ->
            Column(Modifier.width(124.dp)) {
                Text(a.uppercase(), style = Txt.titulo, color = if (minhaVez) Cor.Ouro else Cor.Txt, maxLines = 1)
                Text(b, style = Txt.apoio, color = Cor.Txt2, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        l.tempo?.let { s ->
            val urgente = s <= 5
            val fundo by animateColorAsState(if (urgente) Cor.Mau else Cor.Txt, anim(animar, Mov.medio), label = "relogio")
            Text("$s", style = Txt.numeroPeq, color = Cor.Tinta, textAlign = TextAlign.Center, maxLines = 1,
                modifier = Modifier.salto(animar, if (urgente) s else 0, 0.18f).clip(RoundedCornerShape(9.dp)).background(fundo)
                    .width(30.dp).padding(vertical = 2.dp))
        }
        if (lista.isNotEmpty()) {
            Box(Modifier.width(1.dp).height(30.dp).background(Cor.Linha))
            // 3 sugestões: a 1.ª (em destaque) é a do Trunfo; as outras 2, as escolhas seguintes
            lista.take(3).forEachIndexed { i, s ->
                Box(Modifier.entradaLateral(animar, i, s.brawler)) {
                    Chip(s, destaque = i == 0, ban = l.fase == "ban", animar = animar)
                }
            }
        } else if (r.erro != null) {
            Text(r.erro, style = Txt.apoio, color = Cor.Txt2, maxLines = 1)
        }
    }
    if (ultimo != null) {
        AnimatedContent(
            targetState = ultimo,
            contentKey = { it.chave },
            transitionSpec = {
                (fadeIn(anim(animar, Mov.medio)) + slideInVertically(anim(animar, Mov.medio)) { it / 4 })
                    .togetherWith(fadeOut(anim(animar, Mov.rapido, false)))
            },
            label = "comentario",
        ) { c ->
            Row(Modifier.widthIn(max = 252.dp).padding(start = 12.dp, end = 12.dp, bottom = 10.dp), verticalAlignment = Alignment.Top) {
                Box(Modifier.padding(top = 5.dp).size(6.dp).clip(CircleShape).background(corComentario(c.tipo)))
                Spacer(Modifier.width(8.dp))
                Text(c.texto, style = Txt.chip, color = Cor.Txt, maxLines = 4, overflow = TextOverflow.Ellipsis)
            }
        }
    }
    if (amigo != null) {
        Box(Modifier.widthIn(max = 252.dp).padding(start = 12.dp, end = 12.dp, bottom = 10.dp)) { LinhaAmigo(amigo) }
    } else if (dica != null) {
        Row(Modifier.widthIn(max = 252.dp).padding(start = 12.dp, end = 12.dp, bottom = 10.dp),
            verticalAlignment = Alignment.Top) {
            Box(Modifier.padding(top = 5.dp).size(6.dp).clip(CircleShape).background(corComentario(dica.tipo)))
            Spacer(Modifier.width(8.dp))
            Text(dica.texto, style = Txt.chip, color = Cor.Txt2, maxLines = 3, overflow = TextOverflow.Ellipsis)
        }
    }
    }
}

/** O que o Trunfo de um amigo lhe está a sugerir na vez dele (o mesmo que ele vê no cartão dele). */
@Composable
private fun LinhaAmigo(a: AmigoAgora) {
    Column {
        Text("O TRUNFO SUGERE A ${a.nome.uppercase()}", style = Txt.rotulo, color = Cor.Ouro, maxLines = 1,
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
        Text("QUICK CHAT", style = Txt.rotulo, color = Cor.Txt2, maxLines = 1, modifier = Modifier.width(104.dp))
        Text("pede $classe aos colegas", style = Txt.chip, color = Cor.Txt)
    }
}

@Composable
private fun PilulaPlano(p: Plano?, lembrete: Boolean, toque: Modifier) {
    p ?: return
    val forma = RoundedCornerShape(22.dp)
    val ctxA = LocalContext.current
    val animar = remember { animacoesLigadas(ctxA) }
    Row(
        toque.shadow(14.dp, forma).clip(forma).background(Cor.Tinta).border(1.dp, Cor.Linha, forma)
            .reflexo(animar, p.objetivo)
            .padding(start = 6.dp, top = 6.dp, bottom = 6.dp, end = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Marca()
        Column {
            Text(if (lembrete) "PRÓXIMA RONDA" else "PLANO DE JOGO", style = Txt.titulo, color = Cor.Txt)
            Text(if (lembrete) "Lembra-te do plano" else "Toca para esconder", style = Txt.apoio, color = Cor.Txt2)
        }
        Text("${Math.round(p.previsao * 100)}%", style = Txt.numero, color = if (p.previsao >= 0.5) Cor.Ouro else Cor.Mau)
    }
}

/** Cartão do plano de jogo: aparece aos 6 picks, no ecrã de preparação e nas pausas da série. */
@Composable
private fun CartaoPlano(p: Plano, dica: String?, onToque: () -> Unit) {
    CaixaCartao(onToque) {
        // a build primeiro: no ecrã FINAL PREPARATION é isso que se escolhe
        p.build?.let { SecaoBuild(it); Spacer(Modifier.height(12.dp)) }
        SecaoPlano(p)
        dica?.let {
            Spacer(Modifier.height(10.dp))
            Text(it, style = Txt.chip, color = Cor.Txt, modifier = Modifier.clip(RoundedCornerShape(12.dp))
                .background(Cor.Sup2).padding(horizontal = 10.dp, vertical = 8.dp))
        }
        Spacer(Modifier.height(10.dp))
        Text("toca para fechar", style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.align(Alignment.End))
    }
}

@Composable
private fun ImagemItem(id: Int, tamanho: Int) {
    val ctx = LocalContext.current
    val bm by produceState<Bitmap?>(initialValue = null, id) {
        value = withContext(Dispatchers.IO) { runCatching { Imagens.carregar(ctx, "/api/item/$id") }.getOrNull() }
    }
    Box(Modifier.size(tamanho.dp), contentAlignment = Alignment.Center) {
        bm?.let { Image(it.asImageBitmap(), contentDescription = null, contentScale = ContentScale.Fit, modifier = Modifier.size(tamanho.dp)) }
    }
}

@Composable
private fun LinhaBuild(rotulo: String, itens: List<ItemBuild>, dif: Double?) {
    if (itens.isEmpty()) return
    Row(Modifier.cascata().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(rotulo, style = Txt.rotulo, color = Cor.Txt2, maxLines = 1, modifier = Modifier.width(104.dp))
        itens.forEachIndexed { i, x ->
            if (i > 0) Spacer(Modifier.width(8.dp))
            ImagemItem(x.id, 22)
            Spacer(Modifier.width(5.dp))
            Text(x.nome, style = Txt.chip, color = Cor.Txt, maxLines = 1, overflow = TextOverflow.Ellipsis,
                modifier = Modifier.widthIn(max = if (itens.size > 1) 78.dp else 150.dp))
        }
        Spacer(Modifier.weight(1f))
        // diferença para a alternativa (só quando é clara)
        if (dif != null && dif >= 1.0) Text("+${Math.round(dif)}%", style = Txt.numeroPeq, color = Cor.Bom)
    }
}

@Composable
private fun SecaoBuild(b: Build) {
    Text("A TUA BUILD", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
    Spacer(Modifier.height(6.dp))
    LinhaBuild("GADGET", b.gadget, b.difGadget)
    LinhaBuild("STAR POWER", b.star, b.difStar)
    LinhaBuild("GEARS", b.gears, b.difGears)
    b.hyper?.let {
        Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("HYPERCHARGE", style = Txt.rotulo, color = Cor.Txt2, maxLines = 1, modifier = Modifier.width(104.dp))
            Text(it, style = Txt.chip, color = Cor.Txt)
        }
    }
}

@Composable
private fun LinhaAlvo(rotulo: String, corRotulo: Color, brawler: Int, texto: String, valor: String?, corValor: Color) {
    Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(rotulo, style = Txt.rotulo, color = corRotulo, maxLines = 1, modifier = Modifier.width(80.dp))
        ImagemBrawler(brawler, 22, 7)
        Spacer(Modifier.width(8.dp))
        Text(texto, style = Txt.chip, color = Cor.Txt, modifier = Modifier.weight(1f))
        valor?.let { Text(it, style = Txt.numeroPeq, color = corValor) }
    }
}

@Composable
private fun SecaoPlano(p: Plano) {
    val eu = p.linhas.firstOrNull { it.eu }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text("PLANO DE JOGO", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.weight(1f))
        Text("${Math.round(p.previsao * 100)}%", style = Txt.numero, color = if (p.previsao >= 0.5) Cor.Ouro else Cor.Mau)
        Text(" para vocês", style = Txt.apoio, color = Cor.Txt2)
    }
    if (eu != null) {
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            ImagemBrawler(eu.brawler, 40, 12)
            Spacer(Modifier.width(10.dp))
            Column {
                val pos = if (eu.posicao == "meio") "Meio" else "Lado"
                val int = when (eu.intensidade) { "agressivo" -> "Agressivo"; "recuado" -> "Recuado"; else -> "Equilibrado" }
                Text("Tu · $pos · $int", style = Txt.corpoForte, color = Cor.Txt)
                Text(eu.estilo, style = Txt.apoio, color = Cor.Txt2)
            }
        }
    }
    // alvos: quem a equipa foca, quem procuras, quem evitas
    if (p.foco != null || eu?.procura != null || eu?.evita != null) {
        Spacer(Modifier.height(10.dp))
        p.foco?.let { f ->
            LinhaAlvo("FOQUEM", Cor.Ouro, f.brawler, "${Brawlers.nome(f.brawler)}: é quem mais vos ganha",
                if (f.pontos >= 1.0) pontos(f.pontos) else null, Cor.Mau)
        }
        eu?.procura?.let { c ->
            LinhaAlvo("PROCURA", Cor.Bom, c.brawler, "${Brawlers.nome(c.brawler)}: ganhas-lhe", pontos(c.pontos), Cor.Bom)
        }
        eu?.evita?.let { c ->
            val quem = eu.ajuda?.let { " · deixa-o para o ${Brawlers.nome(it)}" } ?: ""
            LinhaAlvo("EVITA", Cor.Mau, c.brawler, "${Brawlers.nome(c.brawler)} sozinho$quem", pontos(c.pontos), Cor.Mau)
        }
    }
    if (eu != null && (eu.faz.isNotBlank() || eu.evitar.isNotBlank())) {
        Spacer(Modifier.height(8.dp))
        if (eu.faz.isNotBlank()) Row(Modifier.padding(vertical = 2.dp)) {
            Text("FAZ", style = Txt.rotulo, color = Cor.Bom, maxLines = 1, modifier = Modifier.width(80.dp).padding(top = 2.dp))
            Text(eu.faz, style = Txt.chip, color = Cor.Txt)
        }
        if (eu.evitar.isNotBlank()) Row(Modifier.padding(vertical = 2.dp)) {
            Text("NÃO FAÇAS", style = Txt.rotulo, color = Cor.Mau, maxLines = 1, modifier = Modifier.width(80.dp).padding(top = 2.dp))
            Text(eu.evitar, style = Txt.chip, color = Cor.Txt)
        }
    }
    val colegas = p.linhas.filter { !it.eu }
    if (colegas.isNotEmpty()) {
        Spacer(Modifier.height(10.dp))
        Text("OS COLEGAS", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
        Spacer(Modifier.height(4.dp))
        colegas.forEach { c ->
            Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                ImagemBrawler(c.brawler, 22, 7)
                Spacer(Modifier.width(8.dp))
                Text("${c.nome?.let { "$it · " } ?: ""}${Brawlers.nome(c.brawler)}${if (c.posicao == "meio") " (meio)" else ""}: ${c.colega}.",
                    style = Txt.apoio, color = Cor.Txt)
            }
        }
    }
    p.objetivo?.let {
        Spacer(Modifier.height(10.dp))
        Text(it, style = Txt.apoio, color = Cor.Txt, modifier = Modifier.clip(RoundedCornerShape(12.dp))
            .background(Cor.OuroSuave).padding(horizontal = 10.dp, vertical = 8.dp))
    }
}

@Composable
private fun SecaoEquipa(r: Resposta) {
    Text("A VOSSA EQUIPA", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
    Spacer(Modifier.height(7.dp))
    r.equipa.forEach { m ->
        Row(Modifier.cascata().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
            val b = m.pick ?: m.ban
            if (b != null) ImagemBrawler(b, 22, 7) else Box(Modifier.size(22.dp).clip(RoundedCornerShape(7.dp)).background(Cor.Sup3))
            Spacer(Modifier.width(8.dp))
            val eu = m.linha == r.euLinha
            Text(if (eu) "Tu" else m.nome, style = Txt.chip, color = if (eu) Cor.Ouro else Cor.Txt, modifier = Modifier.width(96.dp), maxLines = 1)
            Text(
                when {
                    m.ban != null -> "bane ${Brawlers.nome(m.ban)}"
                    m.feito && m.pick != null -> "escolheu ${Brawlers.nome(m.pick)}"
                    m.pick != null -> "joga ${Brawlers.nome(m.pick)}"
                    else -> "—"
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
            Text("MAPA POR RECONHECER", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
            Spacer(Modifier.height(6.dp))
            Text((l.modoNome?.let { "As sugestões usam as estatísticas de $it até lá. " } ?: "As sugestões usam as estatísticas gerais até lá. ") +
                    "O Trunfo aprende o nome deste mapa sozinho no fim do jogo, em qualquer língua.",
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
            if (r.colegasBanem.isNotEmpty()) {
                // dois bans no mesmo brawler é um ban deitado fora
                Row(verticalAlignment = Alignment.CenterVertically) {
                    r.colegasBanem.take(2).forEach { ImagemBrawler(it, 22, 7); Spacer(Modifier.width(6.dp)) }
                    Text("Os colegas já estão a banir ${r.colegasBanem.take(2).joinToString(" e ") { Brawlers.nome(it) }}: escolhe outro.",
                        style = Txt.chip, color = Cor.Txt)
                }
                Spacer(Modifier.height(12.dp))
            }
            Text("PORQUÊ ESTES", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
            Spacer(Modifier.height(8.dp))
            r.banir.take(3).forEach { s ->
                Row(Modifier.cascata().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                    ImagemBrawler(s.brawler, 22, 7)
                    Spacer(Modifier.width(8.dp))
                    Text(Brawlers.nome(s.brawler), style = Txt.chip, color = Cor.Txt, modifier = Modifier.width(78.dp), maxLines = 1)
                    Text("ganha ", style = Txt.chip, color = Cor.Txt2)
                    Text(pct(s.prob), style = Txt.numeroPeq, color = Cor.Txt)
                    s.pickRate?.let { pr ->
                        Text("  ·  escolhido ", style = Txt.chip, color = Cor.Txt2)
                        Text(pct(pr), style = Txt.numeroPeq, color = Cor.Txt)
                    }
                }
            }
            if (r.melhores.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                Text("NÃO BANIR · OS TEUS MELHORES AQUI", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
                Spacer(Modifier.height(7.dp))
                Row(Modifier.cascata(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    r.melhores.take(3).forEach { Chip(it, false, false, animar) }
                }
            }
            if (r.equipa.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                SecaoEquipa(r)
            } else {
                Spacer(Modifier.height(10.dp))
                Text("Sugere o 2.º ban aos colegas no quick chat.", style = Txt.apoio, color = Cor.Txt2)
            }
            if (r.comentarios.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                SecaoAoVivo(r, 2, "ANTES DE COMEÇAR")
            }
        } else if (l.fase == "pick") {
            // na vez dos outros: o que vai acontecendo (só picks confirmados); as sugestões vêm na tua vez
            r.amigoAgora?.let { a ->
                LinhaAmigo(a)
                Spacer(Modifier.height(12.dp))
            }
            if (r.delesPorLer > 0) {
                Text(if (r.delesPorLer == 1) "1 pick deles por reconhecer (skin). O Trunfo aprende-o no fim do jogo."
                    else "${r.delesPorLer} picks deles por reconhecer (skins). O Trunfo aprende-os no fim do jogo.",
                    style = Txt.apoio, color = Cor.Txt2)
                Spacer(Modifier.height(10.dp))
            }
            if (r.simultaneo) {
                // Diamante: já escolheste; os picks deles aparecem no fim e o plano vem logo a seguir
                Text("JÁ ESCOLHESTE", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
                Spacer(Modifier.height(6.dp))
                Text("No Diamante todos escolhem ao mesmo tempo. Quando os picks deles aparecerem, chega o plano de jogo.",
                    style = Txt.chip, color = Cor.Txt)
            } else if (r.comentarios.isNotEmpty()) {
                SecaoAoVivo(r, 6)
            } else {
                Text("AINDA NÃO É A TUA VEZ", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
                Spacer(Modifier.height(6.dp))
                Text(r.meuSlot?.let { "Escolhes no $it.º pick. O Trunfo diz-te o melhor quando chegar a tua vez, com os picks deles já fechados." }
                    ?: "O Trunfo diz-te o melhor pick quando chegar a tua vez, com os picks deles já fechados.",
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
            if (top != null) {
                Row(Modifier.cascata(), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.border(2.dp, Cor.Ouro, RoundedCornerShape(16.dp)).padding(2.dp)) { ImagemBrawler(top.brawler, 60, 14) }
                    Spacer(Modifier.width(12.dp))
                    Column {
                        Text("O TEU TRUNFO", style = Txt.rotulo, color = Cor.Ouro, modifier = Modifier.cascata())
                        Text(Brawlers.nome(top.brawler), style = Txt.nomeGrande, color = Cor.Txt, maxLines = 1)
                        Row(verticalAlignment = Alignment.Bottom) {
                            Text(pct(top.prob), style = Txt.numeroPeq, color = Cor.Txt)
                            Text(" de vitória com esta equipa", style = Txt.apoio, color = Cor.Txt2)
                        }
                    }
                }
                if (top.razoes.isNotEmpty()) {
                    Spacer(Modifier.height(10.dp))
                    FlowRow(Modifier.cascata(), horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        top.razoes.take(5).forEach { rz -> RazaoChip(rz) }
                    }
                }
                if (r.paraTi.size > 1) {
                    Spacer(Modifier.height(12.dp))
                    Text("ALTERNATIVAS", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
                    Spacer(Modifier.height(7.dp))
                    Row(Modifier.cascata(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        r.paraTi.drop(1).take(3).forEach { Chip(it, false, false, animar) }
                    }
                }
            }
            if (r.equipa.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                SecaoEquipa(r)
            }
            val colegas = r.colegas.filter { c -> r.paraTi.firstOrNull()?.brawler != c.brawler }
            if (colegas.isNotEmpty() && r.equipa.size < 3) {
                Spacer(Modifier.height(12.dp))
                Text("PARA OS COLEGAS", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
                Spacer(Modifier.height(7.dp))
                Row(Modifier.cascata(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    colegas.take(3).forEach { Chip(it, false, false, animar) }
                }
                r.pedirClasse?.let { c ->
                    Spacer(Modifier.height(8.dp))
                    LinhaPedir(c)
                }
            }
            if (r.comentarios.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                SecaoAoVivo(r, 3, "O QUE JÁ SE PASSOU")
            }
        }
        Spacer(Modifier.height(12.dp))
        Row {
            Text(r.batalhas?.let { "${milhares(it)} jogos de Ranked · ${faixaTexto(r.faixa)}" } ?: "", style = Txt.apoio, color = Cor.Txt2,
                modifier = Modifier.weight(1f))
            Text("toca para fechar", style = Txt.apoio, color = Cor.Txt2)
        }
    }
}

@Composable
private fun RazaoChip(rz: Razao) {
    val cor = when (rz.tipo) {
        1 -> Cor.Bom
        -1 -> Cor.Mau
        else -> Cor.Txt
    }
    Row(Modifier.clip(RoundedCornerShape(10.dp)).background(Cor.Sup2).padding(horizontal = 8.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically) {
        rz.brawler?.let { ImagemBrawler(it, 16, 5); Spacer(Modifier.width(5.dp)) }
        Text(rz.texto, style = Txt.chip, color = Cor.Txt)
        Spacer(Modifier.width(5.dp))
        Text(rz.valor, style = Txt.numeroPeq, color = cor)
    }
}


/** Tocar no Trunfo fora do draft: o que ele disse por último e as novidades (o teu dia, amigos, brawlers, meta). */
@Composable
private fun CartaoInfo(e: EstadoUi, onToque: () -> Unit) {
    CaixaCartao(onToque) {
        val res = e.resumo
        val p = e.plano
        if (res != null) {
            Text("O ÚLTIMO JOGO", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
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
            Text("O TEU PLANO", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
            Spacer(Modifier.height(6.dp))
            eu?.faz?.takeIf { it.isNotBlank() }?.let { Text(it, style = Txt.chip, color = Cor.Txt, modifier = Modifier.cascata()) }
            p.objetivo?.takeIf { it.isNotBlank() }?.let { obj ->
                Spacer(Modifier.height(6.dp))
                Text(obj, style = Txt.chip, color = Cor.Txt2, modifier = Modifier.cascata())
            }
            Spacer(Modifier.height(12.dp))
        }
        Text("NOVIDADES", style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.cascata())
        Spacer(Modifier.height(6.dp))
        val lista = e.novidades
        when {
            lista == null -> repeat(3) { EsqueletoLinha() }
            lista.isEmpty() -> Text("Nada de novo por agora. O Trunfo está pronto para o próximo draft.",
                style = Txt.chip, color = Cor.Txt2, modifier = Modifier.cascata())
            else -> lista.take(8).forEach { n -> LinhaNovidade(n) }
        }
        Spacer(Modifier.height(10.dp))
        Text("toca para fechar", style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.align(Alignment.End))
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
