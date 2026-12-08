package pt.dinissousa.trunfo

import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.sp

// Tokens (contrastes verificados sobre Sup/Sup2: Txt 15:1, Txt2 7,4:1, Ouro 11:1, Bom 10:1, Mau 5,6:1)
object Cor {
    val Tinta = Color(0xFF0D0E12)
    val Sup = Color(0xFF16181F)
    val Sup2 = Color(0xFF1F2230)
    val Sup3 = Color(0xFF2A2E3E)
    val Linha = Color(0x14FFFFFF)
    val Txt = Color(0xFFF4F2EC)
    val Txt2 = Color(0xFFA6AAB8)
    val Ouro = Color(0xFFFFC83D)
    val OuroSuave = Color(0x24FFC83D)
    val Bom = Color(0xFF45E0A0)
    val Mau = Color(0xFFFF6178)
}

val Sora = FontFamily(
    Font(R.font.sora_regular, FontWeight.Normal),
    Font(R.font.sora_semibold, FontWeight.SemiBold),
    Font(R.font.sora_bold, FontWeight.Bold),
)
val Big = FontFamily(
    Font(R.font.big_extrabold, FontWeight.ExtraBold),
    Font(R.font.big_black, FontWeight.Black),
)

object Txt {
    val titulo = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 17.sp, letterSpacing = 0.6.sp, lineHeight = 18.sp)
    val nomeGrande = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 30.sp, lineHeight = 30.sp)
    val numero = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 17.sp, lineHeight = 18.sp)
    val numeroPeq = TextStyle(fontFamily = Big, fontWeight = FontWeight.Black, fontSize = 13.sp, lineHeight = 14.sp)
    // tamanhos mínimos pensados para ler por cima do jogo num telemóvel (o overlay ainda escala com o ecrã)
    val rotulo = TextStyle(fontFamily = Sora, fontWeight = FontWeight.Bold, fontSize = 10.sp, letterSpacing = 1.0.sp)
    val apoio = TextStyle(fontFamily = Sora, fontWeight = FontWeight.SemiBold, fontSize = 11.sp, lineHeight = 14.sp)
    val corpo = TextStyle(fontFamily = Sora, fontWeight = FontWeight.Normal, fontSize = 14.sp, lineHeight = 20.sp)
    val corpoForte = TextStyle(fontFamily = Sora, fontWeight = FontWeight.SemiBold, fontSize = 14.sp, lineHeight = 20.sp)
    val chip = TextStyle(fontFamily = Sora, fontWeight = FontWeight.SemiBold, fontSize = 12.sp, lineHeight = 16.sp)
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
