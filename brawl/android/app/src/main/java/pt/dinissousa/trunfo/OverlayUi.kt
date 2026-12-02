package pt.dinissousa.trunfo

import android.content.Context
import android.graphics.Bitmap
import android.os.PowerManager
import android.provider.Settings
import androidx.compose.animation.AnimatedContent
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
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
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
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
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
    val emPartida: Boolean = false,
    val expandido: Boolean = false,
    val aviso: String? = null,
    val mostrarPlano: Boolean = false,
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
    Box(Modifier.size(tamanho.dp).clip(CircleShape).background(cor), contentAlignment = Alignment.Center) {
        Image(painterResource(R.drawable.ic_marca), contentDescription = "Trunfo",
            colorFilter = androidx.compose.ui.graphics.ColorFilter.tint(Cor.Tinta), modifier = Modifier.size((tamanho * 0.6f).dp))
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
private fun Chip(s: Sugestao, destaque: Boolean, ban: Boolean, animar: Boolean, onClick: () -> Unit) {
    val fundo by animateColorAsState(if (destaque) Cor.OuroSuave else Cor.Sup2, anim(animar, Mov.medio), label = "fundo")
    val forma = RoundedCornerShape(16.dp)
    Row(
        Modifier.clip(forma).background(fundo).then(if (destaque) Modifier.border(1.5.dp, Cor.Ouro, forma) else Modifier)
            .clickable(onClick = onClick).padding(start = 3.dp, top = 3.dp, bottom = 3.dp, end = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box {
            ImagemBrawler(s.brawler, 30, 10)
            if (ban) {
                Box(Modifier.offset(19.dp, 17.dp).size(14.dp).clip(CircleShape).background(Cor.Sup2).padding(2.dp)
                    .clip(CircleShape).background(Cor.Mau), contentAlignment = Alignment.Center) {
                    Box(Modifier.width(6.dp).height(1.5.dp).background(Color.White))
                }
            }
        }
        Spacer(Modifier.width(6.dp))
        Column {
            Text(pct(s.prob), style = Txt.numero, color = if (destaque) Cor.Ouro else Cor.Txt)
            Text(Brawlers.nome(s.brawler), style = Txt.apoio, color = Cor.Txt2, maxLines = 1, overflow = TextOverflow.Ellipsis,
                modifier = Modifier.widthIn(max = 70.dp))
        }
    }
}

private fun titulo(e: EstadoUi): Pair<String, String> {
    val r = e.resposta
    val l = r?.leitura
    val mapa = l?.mapa ?: "A ler o mapa…"
    return when {
        e.semLigacao -> "Sem ligação" to "A tentar outra vez…"
        l == null || !l.draft -> "À espera" to "Abre o Ranked"
        l.fase == "ban" -> "Bane já" to (if (r.amigos.isNotEmpty()) "Bans divididos com ${r.amigos.joinToString()}" else "$mapa · bans às cegas")
        l.fase == "minha_vez" -> "É a tua vez" to (if (r.amigos.isNotEmpty()) "Em equipa com ${r.amigos.joinToString()}" else mapa)
        else -> "A escolher" to (if (r.amigos.isNotEmpty()) "Em equipa com ${r.amigos.joinToString()}" else "$mapa · o teu próximo pick")
    }
}

/** Pílula + cartão. onArrastar recebe o deslocamento em px. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun Overlay(
    e: EstadoUi,
    onLigar: () -> Unit,
    onAlternar: () -> Unit,
    onArrastar: (Float, Float) -> Unit,
    onFimArrasto: () -> Unit,
) {
    val ctx = LocalContext.current
    val animar = remember { animacoesLigadas(ctx) }
    val arrastar = Modifier.pointerInput(Unit) {
        detectDragGestures(onDragEnd = onFimArrasto) { mudanca, d -> mudanca.consume(); onArrastar(d.x, d.y) }
    }
    val draft = e.resposta?.leitura?.draft == true && e.captura == Captura.ATIVA
    val plano = e.mostrarPlano && e.resposta?.plano != null

    Column(Modifier.padding(6.dp)) {
        AnimatedContent(
            targetState = when {
                e.captura != Captura.ATIVA -> 0
                plano -> 3
                draft -> 2
                else -> 1
            },
            transitionSpec = {
                (fadeIn(anim(animar, Mov.medio)) + scaleIn(anim(animar, Mov.medio), initialScale = 0.92f))
                    .togetherWith(fadeOut(anim(animar, Mov.rapido, false)))
            },
            label = "modo",
        ) { modo ->
            when (modo) {
                0 -> BolhaLigar(e, onLigar, arrastar)
                1 -> BolhaEspera(e, arrastar, onAlternar)
                3 -> PilulaPlano(e, arrastar, onAlternar)
                else -> Pilula(e, animar, arrastar, onAlternar)
            }
        }
        AnimatedVisibility(
            visible = (draft && e.expandido) || (plano && !e.expandido),
            enter = fadeIn(anim(animar, Mov.medio)) + expandVertically(anim(animar, Mov.medio), expandFrom = Alignment.Top),
            exit = fadeOut(anim(animar, Mov.rapido, false)) + shrinkVertically(anim(animar, Mov.rapido, false), shrinkTowards = Alignment.Top),
        ) {
            Cartao(e, animar)
        }
    }
}

@Composable
private fun BolhaLigar(e: EstadoUi, onLigar: () -> Unit, arrastar: Modifier) {
    val forma = RoundedCornerShape(22.dp)
    Row(
        arrastar.shadow(12.dp, forma).clip(forma).background(Cor.Tinta.copy(alpha = 0.95f)).border(1.dp, Cor.Linha, forma)
            .clickable(onClick = onLigar).padding(start = 6.dp, top = 6.dp, bottom = 6.dp, end = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Marca()
        Spacer(Modifier.width(10.dp))
        Column {
            Text(if (e.captura == Captura.A_PEDIR) "A ligar…" else "Ligar o Trunfo", style = Txt.titulo, color = Cor.Txt)
            Text("Toca para ler o draft", style = Txt.apoio, color = Cor.Txt2)
        }
    }
}

@Composable
private fun BolhaEspera(e: EstadoUi, arrastar: Modifier, onAlternar: () -> Unit) {
    // discreta: só a marca, meio transparente; some durante a partida
    val alvo = if (e.emPartida) 0f else 0.72f
    Box(arrastar.alpha(alvo).clickable(onClick = onAlternar)) {
        Marca(28, if (e.semLigacao) Cor.Mau else Cor.Ouro)
    }
}

@Composable
private fun Pilula(e: EstadoUi, animar: Boolean, arrastar: Modifier, onAlternar: () -> Unit) {
    val r = e.resposta ?: return
    val l = r.leitura
    val (t, sub) = titulo(e)
    val forma = RoundedCornerShape(22.dp)
    val lista = when (l.fase) {
        "ban" -> r.banir
        else -> r.paraTi
    }
    Row(
        arrastar.shadow(14.dp, forma).clip(forma).background(Cor.Tinta.copy(alpha = 0.94f)).border(1.dp, Cor.Linha, forma)
            .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = onAlternar)
            .padding(start = 6.dp, top = 6.dp, bottom = 6.dp, end = 8.dp),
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
            Column(Modifier.widthIn(min = 84.dp, max = 132.dp)) {
                Text(a.uppercase(), style = Txt.titulo, color = if (minhaVez) Cor.Ouro else Cor.Txt, maxLines = 1)
                Text(b, style = Txt.apoio, color = Cor.Txt2, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        l.tempo?.let { s ->
            val urgente = s <= 5
            val fundo by animateColorAsState(if (urgente) Cor.Mau else Cor.Txt, anim(animar, Mov.medio), label = "relogio")
            Text("$s", style = Txt.numeroPeq, color = Cor.Tinta,
                modifier = Modifier.clip(RoundedCornerShape(9.dp)).background(fundo).padding(horizontal = 6.dp, vertical = 2.dp))
        }
        if (lista.isNotEmpty()) {
            Box(Modifier.width(1.dp).height(30.dp).background(Cor.Linha))
            lista.take(2).forEachIndexed { i, s ->
                Chip(s, destaque = i == 0, ban = l.fase == "ban", animar = animar, onClick = onAlternar)
            }
        } else if (r.erro != null) {
            Text(r.erro, style = Txt.apoio, color = Cor.Txt2, maxLines = 1)
        }
    }
}

@Composable
private fun PilulaPlano(e: EstadoUi, arrastar: Modifier, onAlternar: () -> Unit) {
    val p = e.resposta?.plano ?: return
    val forma = RoundedCornerShape(22.dp)
    Row(
        arrastar.shadow(14.dp, forma).clip(forma).background(Cor.Tinta.copy(alpha = 0.94f)).border(1.dp, Cor.Linha, forma)
            .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = onAlternar)
            .padding(start = 6.dp, top = 6.dp, bottom = 6.dp, end = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Marca()
        Column {
            Text("PLANO DE JOGO", style = Txt.titulo, color = Cor.Txt)
            Text("Toca para esconder", style = Txt.apoio, color = Cor.Txt2)
        }
        Text("${Math.round(p.previsao * 100)}%", style = Txt.numero, color = if (p.previsao >= 0.5) Cor.Ouro else Cor.Mau)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SecaoPlano(p: Plano) {
    val eu = p.linhas.firstOrNull { it.eu }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text("PLANO DE JOGO", style = Txt.rotulo, color = Cor.Ouro, modifier = Modifier.weight(1f))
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
        val chips = eu.vs.filter { kotlin.math.abs(it.pontos) >= 1.0 }
        if (chips.isNotEmpty() || eu.adversario != null) {
            Spacer(Modifier.height(8.dp))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                eu.adversario?.let { a -> RazaoChip(Razao("o teu adversário:", Brawlers.nome(a), 0, a)) }
                chips.forEach { c -> RazaoChip(Razao("contra ${Brawlers.nome(c.brawler)}", pontos(c.pontos), if (c.pontos > 0) 1 else -1, c.brawler)) }
            }
        }
    }
    val colegas = p.linhas.filter { !it.eu }
    if (colegas.isNotEmpty()) {
        Spacer(Modifier.height(10.dp))
        colegas.forEach { c ->
            Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                ImagemBrawler(c.brawler, 22, 7)
                Spacer(Modifier.width(8.dp))
                Text("${Brawlers.nome(c.brawler)}${if (c.posicao == "meio") " (meio)" else ""}: ${c.colega}.",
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
    Text("A VOSSA EQUIPA", style = Txt.rotulo, color = Cor.Txt2)
    Spacer(Modifier.height(7.dp))
    r.equipa.forEach { m ->
        Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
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
private fun Cartao(e: EstadoUi, animar: Boolean) {
    val r = e.resposta ?: return
    val l = r.leitura
    val forma = RoundedCornerShape(20.dp)
    Column(
        Modifier.padding(top = 8.dp).width(312.dp).shadow(18.dp, forma).clip(forma).background(Cor.Tinta.copy(alpha = 0.96f))
            .border(1.dp, Cor.Linha, forma).padding(14.dp),
    ) {
        val soPlano = e.mostrarPlano && r.plano != null
        if (r.plano != null) {
            SecaoPlano(r.plano)
            if (!soPlano) Spacer(Modifier.height(14.dp))
        }
        if (soPlano) {
            // depois do draft: só o plano
        } else if (l.fase == "ban") {
            Text("PORQUÊ ESTES", style = Txt.rotulo, color = Cor.Ouro)
            Spacer(Modifier.height(8.dp))
            r.banir.take(3).forEach { s ->
                Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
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
                Text("NÃO BANIR · OS TEUS MELHORES AQUI", style = Txt.rotulo, color = Cor.Txt2)
                Spacer(Modifier.height(7.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    r.melhores.take(3).forEach { Chip(it, false, false, animar) {} }
                }
            }
            if (r.equipa.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                SecaoEquipa(r)
            } else {
                Spacer(Modifier.height(10.dp))
                Text("Sugere o 2.º ban aos colegas no quick chat.", style = Txt.apoio, color = Cor.Txt2)
            }
        } else {
            val top = r.paraTi.firstOrNull()
            if (top != null) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.border(2.dp, Cor.Ouro, RoundedCornerShape(16.dp)).padding(2.dp)) { ImagemBrawler(top.brawler, 60, 14) }
                    Spacer(Modifier.width(12.dp))
                    Column {
                        Text(if (l.fase == "minha_vez") "O TEU TRUNFO" else "O TEU PRÓXIMO PICK", style = Txt.rotulo, color = Cor.Ouro)
                        Text(Brawlers.nome(top.brawler), style = Txt.nomeGrande, color = Cor.Txt, maxLines = 1)
                        Row(verticalAlignment = Alignment.Bottom) {
                            Text(pct(top.prob), style = Txt.numeroPeq, color = Cor.Txt)
                            Text(" de vitória com esta equipa", style = Txt.apoio, color = Cor.Txt2)
                        }
                    }
                }
                if (top.razoes.isNotEmpty()) {
                    Spacer(Modifier.height(10.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        top.razoes.take(5).forEach { rz -> RazaoChip(rz) }
                    }
                }
                if (r.paraTi.size > 1) {
                    Spacer(Modifier.height(12.dp))
                    Text("ALTERNATIVAS", style = Txt.rotulo, color = Cor.Txt2)
                    Spacer(Modifier.height(7.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        r.paraTi.drop(1).take(3).forEach { Chip(it, false, false, animar) {} }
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
                Text("PARA OS COLEGAS", style = Txt.rotulo, color = Cor.Txt2)
                Spacer(Modifier.height(7.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    colegas.take(3).forEach { Chip(it, false, false, animar) {} }
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        Row(Modifier.alpha(0.9f)) {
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
