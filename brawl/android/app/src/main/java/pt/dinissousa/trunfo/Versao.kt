package pt.dinissousa.trunfo

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

data class Novidade(val codigo: Long, val versao: String, val url: String)

/** O que o ecrã da app diz sobre a versão. Só diz que é a mais recente depois de o confirmar. */
sealed interface EstadoVersao {
    data object AVer : EstadoVersao
    data object Recente : EstadoVersao
    data class Nova(val n: Novidade) : EstadoVersao
    data object SemSaber : EstadoVersao
}

object Versao {
    private const val REPO = "solobxy/parou-dados"
    private const val APK = "https://github.com/$REPO/releases/download/trunfo-android/trunfo.apk"

    /** Só leitura da internet: chamar fora da thread principal. */
    fun verificar(instalado: Long): EstadoVersao = decidir(publicada(), instalado)

    fun decidir(p: Novidade?, instalado: Long): EstadoVersao = when {
        p == null || instalado <= 0L -> EstadoVersao.SemSaber
        p.codigo > instalado -> EstadoVersao.Nova(p)
        else -> EstadoVersao.Recente
    }

    /** A API do GitHub aceita 60 pedidos por hora de cada endereço, e na rede móvel muita gente partilha o mesmo: se recusar,
     *  lê-se a página da versão, que diz o mesmo. */
    private fun publicada(): Novidade? =
        runCatching { daApi(ler("https://api.github.com/repos/$REPO/releases/tags/trunfo-android", "application/vnd.github+json")) }.getOrNull()
            ?: runCatching { doTexto(ler("https://github.com/$REPO/releases/tag/trunfo-android", "text/html"), APK) }.getOrNull()

    fun daApi(texto: String): Novidade? {
        val j = JSONObject(texto)
        val a = j.optJSONArray("assets") ?: return null
        val url = (0 until a.length()).map { a.getJSONObject(it) }.firstOrNull { it.optString("name").endsWith(".apk") }
            ?.optString("browser_download_url").orEmpty()
        return if (url.isEmpty()) null else doTexto(j.optString("body"), url)
    }

    fun doTexto(texto: String, url: String): Novidade? {
        val codigo = Regex("codigo=(\\d+)").find(texto)?.groupValues?.get(1)?.toLongOrNull() ?: return null
        return Novidade(codigo, Regex("versao=(\\d+(?:\\.\\d+)*)").find(texto)?.groupValues?.get(1).orEmpty(), url)
    }

    private fun ler(url: String, tipo: String): String {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = 6000; c.readTimeout = 10000
        c.setRequestProperty("Accept", tipo)
        return try { c.inputStream.bufferedReader().use { it.readText() } } finally { c.disconnect() }
    }
}

/** A linha da versão no ecrã da app (nunca no cartão por cima do jogo). Ocupa sempre o mesmo espaço. */
@Composable
fun AvisoVersao(estado: EstadoVersao, instalada: String, onAtualizar: (String) -> Unit, onRepetir: () -> Unit) {
    val forma = RoundedCornerShape(16.dp)
    val nova = (estado as? EstadoVersao.Nova)?.n
    val recente = estado == EstadoVersao.Recente
    val cor = if (nova != null) Cor.Ouro else if (recente) Cor.Bom else Cor.Txt2
    val toque = when (estado) {
        is EstadoVersao.Nova -> Modifier.clickable { onAtualizar(estado.n.url) }
        EstadoVersao.SemSaber -> Modifier.clickable(onClick = onRepetir)
        else -> Modifier
    }
    Row(
        Modifier.fillMaxWidth().clip(forma).background(if (nova != null) Cor.OuroSuave else Cor.Sup)
            .border(1.dp, if (nova != null || recente) cor.copy(alpha = 0.4f) else Cor.Linha, forma)
            .then(toque).heightIn(min = 68.dp).padding(horizontal = 14.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (recente) {
            Canvas(Modifier.size(28.dp)) {
                drawCircle(Cor.Bom)
                val e = 3.dp.toPx()
                val meio = Offset(size.width * 0.44f, size.height * 0.68f)
                drawLine(Cor.Tinta, Offset(size.width * 0.28f, size.height * 0.52f), meio, e, StrokeCap.Round)
                drawLine(Cor.Tinta, meio, Offset(size.width * 0.73f, size.height * 0.35f), e, StrokeCap.Round)
            }
            Spacer(Modifier.width(12.dp))
        }
        Column(Modifier.weight(1f)) {
            Text(when (estado) {
                is EstadoVersao.Nova -> "Há uma versão nova" + if (estado.n.versao.isNotEmpty()) " (${estado.n.versao})" else ""
                EstadoVersao.Recente -> "Tens a versão mais recente"
                EstadoVersao.AVer -> "A ver se há uma versão nova…"
                EstadoVersao.SemSaber -> "Não deu para ver se há versão nova"
            }, style = Txt.corpoForte, color = if (recente) Cor.Bom else Cor.Txt)
            Text(when (estado) {
                is EstadoVersao.Nova -> "Tens a $instalada. Toca para descarregar e instalar."
                EstadoVersao.SemSaber -> "Tens a $instalada. Vê se tens internet e toca para tentar outra vez."
                else -> "Trunfo $instalada"
            }, style = Txt.apoio, color = Cor.Txt2)
        }
        if (nova != null) { Spacer(Modifier.width(10.dp)); Text("Atualizar", style = Txt.corpoForte, color = Cor.Ouro) }
    }
}
