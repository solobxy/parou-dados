package pt.dinissousa.trunfo

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp

/**
 * A forma do Trunfo: uma carta de cantos redondos com o canto de baixo à direita cortado a direito. É a mesma em tudo
 * (botões, cartas, cartões), só muda o tamanho: é o que faz isto parecer do Trunfo e não um cartão qualquer.
 */
class FormaCarta(private val raio: Dp, private val corte: Dp) : Shape {
    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline {
        val r = with(density) { raio.toPx() }.coerceAtMost(minOf(size.width, size.height) / 2)
        val c = with(density) { corte.toPx() }.coerceAtMost(minOf(size.width, size.height) / 2)
        val (w, h) = size.width to size.height
        return Outline.Generic(Path().apply {
            moveTo(r, 0f)
            lineTo(w - r, 0f); quadraticTo(w, 0f, w, r)
            lineTo(w, h - c); lineTo(w - c, h)
            lineTo(r, h); quadraticTo(0f, h, 0f, h - r)
            lineTo(0f, r); quadraticTo(0f, 0f, r, 0f)
            close()
        })
    }
}

object Forma {
    val placa = FormaCarta(4.dp, 5.dp)
    val carta = FormaCarta(9.dp, 11.dp)
    val botao = FormaCarta(13.dp, 15.dp)
    val cartao = FormaCarta(17.dp, 20.dp)
}

/** Uma laje: cor lisa com a aresta de baixo mais escura, como os botões do jogo. Sem contornos nem brilhos. */
fun Modifier.laje(cor: Color, labio: Color = Cor.Labio, forma: Shape = Forma.cartao, altura: Dp = 3.dp): Modifier =
    this.clip(forma).background(labio).padding(bottom = altura).clip(forma).background(cor)

/** Etiqueta curta em maiúsculas (nível, hypercharge…). */
@Composable
fun Placa(texto: String, fundo: Color, cor: Color, modifier: Modifier = Modifier) {
    Text(texto, style = Txt.placa, color = cor, maxLines = 1,
        modifier = modifier.clip(Forma.placa).background(fundo).padding(start = 7.dp, end = 9.dp, top = 3.dp, bottom = 3.dp))
}

@Composable
fun Botao(texto: String, modifier: Modifier = Modifier, cor: Color = Cor.Ouro, labio: Color = Cor.OuroLabio, corTexto: Color = Cor.Tinta,
          estilo: androidx.compose.ui.text.TextStyle = Txt.titulo, extra: @Composable BoxScope.() -> Unit = {}) {
    Box(modifier.laje(cor, labio, Forma.botao, 4.dp), contentAlignment = Alignment.Center) {
        Text(texto, style = estilo, color = corTexto, maxLines = 1, modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp))
        extra()
    }
}
