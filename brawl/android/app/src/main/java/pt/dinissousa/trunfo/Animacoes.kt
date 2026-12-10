package pt.dinissousa.trunfo

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay

/**
 * Movimento do overlay. Tudo curto (≤ 360 ms), com ease-out a entrar, e nada corre com animações desligadas no
 * sistema ou em poupança de bateria (aí tudo aparece já no sítio).
 */

/** Os blocos de um cartão entram em cascata, de cima para baixo (45 ms entre cada, no máximo 7 em espera). */
class Cascata(val animar: Boolean) {
    var proximo = 0
}

val LocalCascata = staticCompositionLocalOf<Cascata?> { null }

/** Entra a subir 14 dp e a aparecer, na sua vez da cascata. Fora de um cartão não faz nada. */
@Composable
fun Modifier.cascata(): Modifier {
    val c = LocalCascata.current ?: return this
    if (!c.animar) return this
    val indice = remember { c.proximo++ }
    val p = remember { Animatable(0f) }
    LaunchedEffect(Unit) {
        delay(minOf(indice, 7) * 45L)
        p.animateTo(1f, tween(320, easing = Mov.entrar))
    }
    return graphicsLayer {
        alpha = p.value
        translationY = (1f - p.value) * 14.dp.toPx()
    }
}

/** Entra da esquerda, para as sugestões da pílula: cada uma 60 ms depois da anterior. Repete quando a chave muda. */
@Composable
fun Modifier.entradaLateral(animar: Boolean, indice: Int, chave: Any?): Modifier {
    if (!animar) return this
    val p = remember(chave) { Animatable(0f) }
    LaunchedEffect(chave) {
        delay(indice * 60L)
        p.animateTo(1f, spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessMediumLow))
    }
    return graphicsLayer {
        alpha = p.value.coerceIn(0f, 1f)
        translationX = (1f - p.value) * -18.dp.toPx()
        val s = 0.9f + 0.1f * p.value
        scaleX = s; scaleY = s
    }
}

/** Salta (cresce e volta) quando a chave muda: o ban vermelho, o relógio nos últimos segundos. */
@Composable
fun Modifier.salto(animar: Boolean, chave: Any?, forca: Float = 0.25f): Modifier {
    if (!animar) return this
    val p = remember { Animatable(1f) }
    LaunchedEffect(chave) {
        p.snapTo(1f + forca)
        p.animateTo(1f, spring(dampingRatio = 0.4f, stiffness = Spring.StiffnessMedium))
    }
    return graphicsLayer { scaleX = p.value; scaleY = p.value }
}

/**
 * Um reflexo dourado que atravessa a pílula uma vez quando a fase muda (a tua vez, os bans): diz "olha para aqui"
 * sem piscar nem repetir.
 */
@Composable
fun Modifier.reflexo(animar: Boolean, chave: Any?, cor: Color = Cor.Ouro): Modifier {
    if (!animar) return this
    val t = remember { Animatable(2f) }
    LaunchedEffect(chave) {
        t.snapTo(-0.4f)
        t.animateTo(1.4f, tween(900, easing = Mov.entrar))
    }
    return drawWithContent {
        drawContent()
        val v = t.value
        if (v in -0.4f..1.39f) {
            val x = size.width * v
            val l = size.height * 1.6f
            drawRect(Brush.linearGradient(
                listOf(Color.Transparent, cor.copy(alpha = 0.22f), Color.Transparent),
                start = Offset(x - l, 0f), end = Offset(x + l, size.height)))
        }
    }
}

/** Número que rola para cima quando sobe e para baixo quando desce (percentagens, troféus). */
@Composable
fun NumeroRolante(texto: String, valor: Double, style: TextStyle, color: Color, animar: Boolean, modifier: Modifier = Modifier) {
    AnimatedContent(
        targetState = texto to valor,
        contentKey = { it.first },
        transitionSpec = {
            val sobe = targetState.second >= initialState.second
            if (!animar) fadeIn(tween(0)).togetherWith(fadeOut(tween(0)))
            else (slideInVertically(tween(260, easing = Mov.entrar)) { if (sobe) it else -it } + fadeIn(tween(200)))
                .togetherWith(slideOutVertically(tween(200, easing = Mov.sair)) { if (sobe) -it else it } + fadeOut(tween(160)))
        },
        modifier = modifier,
        label = "numero",
    ) { (t, _) -> Text(t, style = style, color = color) }
}
