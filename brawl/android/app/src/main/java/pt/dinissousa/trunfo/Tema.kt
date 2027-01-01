package pt.dinissousa.trunfo

import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.sp

// Tokens. Índigo carregado (o azul dos menus do Brawl Stars, e não o cinzento-azulado de antes), dourado só no que se
// escolhe, vermelho só no que se bane e violeta só para a hypercharge. Contrastes medidos no fundo mais claro em que
// cada texto aparece: Txt 10,9:1 e Txt2 6,1:1 em Sup3, Ouro 8,9:1 e Mau 5,2:1 em Sup2 (AA para texto pequeno)
object Cor {
    val Tinta = Color(0xFF0C0F24)
    val Sup = Color(0xFF181D40)
    val Sup2 = Color(0xFF232A5A)
    val Sup3 = Color(0xFF323B7A)
    val Labio = Color(0xFF060818)         // a aresta de baixo das lajes escuras
    val Linha = Color(0x24FFFFFF)
    val Txt = Color(0xFFFFFFFF)
    val Txt2 = Color(0xFFBCC3EE)
    val Ouro = Color(0xFFFFCB1F)
    val OuroLabio = Color(0xFFC07A00)
    val OuroSuave = Color(0xFF3A3018)
    val TintaOuro = Color(0xFF3D2A00)     // texto pequeno em cima do dourado (9:1) e do vermelho dos bans
    val Classe = Color(0xFF8FD0FF)        // o porquê de cada sugestão: um azul claro só para isto, para se achar de relance
    val Hiper = Color(0xFFD08BFF)         // hypercharge: texto
    val HiperFundo = Color(0xFF7420DE)    // hypercharge: placa (texto branco 6,6:1)
    val HiperLabio = Color(0xFF45108F)
    val Nos = Color(0xFF3E8BFF)           // azul e vermelho das equipas, os do jogo
    val NosFundo = Color(0xFF16306E)
    val Eles = Color(0xFFFF4F5E)
    val ElesFundo = Color(0xFF5A1626)
    val Ban = Color(0xFFE5262F)
    val Bom = Color(0xFF3DF0A0)
    val Mau = Color(0xFFFF7A8C)
    val MauLabio = Color(0xFFB02A44)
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
    val carta = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 17.sp, lineHeight = 18.sp, letterSpacing = 0.2.sp)
    val seccao = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 24.sp, lineHeight = 26.sp, letterSpacing = 0.4.sp)
    val placa = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 13.sp, lineHeight = 14.sp, letterSpacing = 0.5.sp)
    val porque = TextStyle(fontFamily = Letra, fontWeight = FontWeight.Bold, fontSize = 16.sp, lineHeight = 20.sp)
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
