package pt.dinissousa.trunfo

import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.sp

// Tokens. Base azul-noite (puxa para o azul do Brawl Stars, o overlay parece parte do jogo) e o dourado do trunfo
// só no que se escolhe. Contrastes medidos no fundo mais claro (Sup3): Txt 11,6:1, Txt2 6,6:1, Ouro 8,4:1,
// Bom 7,6:1, Mau 4,9:1 (AA para texto pequeno em todos)
object Cor {
    val Tinta = Color(0xFF0B0F1A)
    val Sup = Color(0xFF141A28)
    val Sup2 = Color(0xFF1C2436)
    val Sup3 = Color(0xFF283149)
    val Linha = Color(0x1AFFFFFF)
    val Txt = Color(0xFFF5F3EE)
    val Txt2 = Color(0xFFB3B9C9)
    val Ouro = Color(0xFFFFC83D)
    val OuroSuave = Color(0x24FFC83D)
    // a carta: a 1.ª sugestão é uma carta de jogar clara, a única coisa clara no ecrã (vê-se de relance por cima do
    // jogo). CartaTxt 15:1 e CartaTxt2 6,3:1 em cima dela
    val Carta = Color(0xFFFFF3D2)
    val CartaTxt = Color(0xFF14130E)
    val CartaTxt2 = Color(0xFF625637)
    val TintaOuro = Color(0xFF4A3705)     // texto pequeno em cima do dourado (7,3:1) e do vermelho dos bans
    val Classe = Color(0xFF9CC4FF)        // o tipo de brawler: um azul claro só para isto, para se achar de relance
    val Nos = Color(0xFF4C8DFF)           // azul e vermelho das equipas, os do jogo
    val NosFundo = Color(0xFF16264F)
    val Eles = Color(0xFFFF5A5F)
    val ElesFundo = Color(0xFF4A1620)
    val Ban = Color(0xFFE5262F)
    val Bom = Color(0xFF45E0A0)
    val Mau = Color(0xFFFF7088)
}

// Barlow Semi Condensed no texto: desenhada para ler depressa (sinalética), estreita o suficiente para letra maior
// caber no cartão. Big Shoulders nos títulos e números.
val Letra = FontFamily(
    Font(R.font.barlow_regular, FontWeight.Normal),
    Font(R.font.barlow_medium, FontWeight.Medium),
    Font(R.font.barlow_semibold, FontWeight.SemiBold),
    Font(R.font.barlow_bold, FontWeight.Bold),
)
val Big = FontFamily(
    Font(R.font.big_extrabold, FontWeight.ExtraBold),
    Font(R.font.big_black, FontWeight.Black),
)

object Txt {
    val titulo = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 17.sp, letterSpacing = 0.6.sp, lineHeight = 18.sp)
    val numeroGrande = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 34.sp, lineHeight = 34.sp)
    val nomeGrande = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 30.sp, lineHeight = 30.sp)
    val numero = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 17.sp, lineHeight = 18.sp)
    val numeroPeq = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 13.sp, lineHeight = 14.sp)
    // tamanhos mínimos pensados para ler por cima do jogo num telemóvel (o overlay ainda escala com o ecrã)
    val rotulo = TextStyle(fontFamily = Letra, fontWeight = FontWeight.Bold, fontSize = 13.sp, lineHeight = 16.sp)
    val apoio = TextStyle(fontFamily = Letra, fontWeight = FontWeight.Medium, fontSize = 13.sp, lineHeight = 16.sp)
    val corpo = TextStyle(fontFamily = Letra, fontWeight = FontWeight.Medium, fontSize = 15.sp, lineHeight = 20.sp)
    val corpoForte = TextStyle(fontFamily = Letra, fontWeight = FontWeight.SemiBold, fontSize = 15.sp, lineHeight = 20.sp)
    val chip = TextStyle(fontFamily = Letra, fontWeight = FontWeight.SemiBold, fontSize = 14.sp, lineHeight = 17.sp)
    val carta = TextStyle(fontFamily = Letra, fontWeight = FontWeight.Bold, fontSize = 14.sp, lineHeight = 16.sp)
    val classe = TextStyle(fontFamily = Letra, fontWeight = FontWeight.SemiBold, fontSize = 13.sp, lineHeight = 15.sp)
    val hero = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 52.sp, lineHeight = 50.sp, letterSpacing = 0.5.sp)
    val centro = TextStyle(textAlign = TextAlign.Center)
}

// Movimento: entra com ease-out, sai com ease-in (curvas "emphasized" do Material)
object Mov {
    val entrar = CubicBezierEasing(0.05f, 0.7f, 0.1f, 1f)
    val sair = CubicBezierEasing(0.3f, 0f, 0.8f, 0.15f)
    const val rapido = 120
    const val medio = 240
    const val lento = 360
}
