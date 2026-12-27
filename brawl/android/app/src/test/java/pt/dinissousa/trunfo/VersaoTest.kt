package pt.dinissousa.trunfo

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.dp
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h891dp-port-xhdpi")
class VersaoTest {
    @get:Rule val compose = createComposeRule()
    private val corpo = "App Android do Trunfo. codigo=58 versao=1.0.58"
    private val api = """{"body":"$corpo","assets":[{"name":"notas.txt","browser_download_url":"x"},{"name":"trunfo.apk","browser_download_url":"https://a/trunfo.apk"}]}"""

    @Test fun soDizQueERecenteDepoisDeConfirmar() {
        val p = Versao.daApi(api)
        assertEquals(Novidade(58, "1.0.58", "https://a/trunfo.apk"), p)
        assertEquals(EstadoVersao.Recente, Versao.decidir(p, 58))
        assertEquals(EstadoVersao.Recente, Versao.decidir(p, 59))
        assertEquals(EstadoVersao.Nova(p!!), Versao.decidir(p, 57))
        assertEquals(EstadoVersao.SemSaber, Versao.decidir(null, 58))
        assertNull(Versao.daApi("""{"message":"API rate limit exceeded"}"""))
    }

    @Test fun aPaginaDizOMesmoQueAApi() {
        assertEquals(Novidade(58, "1.0.58", "u"), Versao.doTexto("<p>App Android do Trunfo. codigo=58 versao=1.0.58.</p>", "u"))
        assertNull(Versao.doTexto("<html>nada</html>", "u"))
    }

    @Test fun osQuatroEstados() {
        var url = ""
        var repetiu = 0
        compose.setContent {
            Column(Modifier.background(Cor.Tinta).padding(20.dp).width(371.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                for (e in listOf(EstadoVersao.Recente, EstadoVersao.Nova(Novidade(59, "1.0.59", "https://a/trunfo.apk")), EstadoVersao.AVer, EstadoVersao.SemSaber))
                    AvisoVersao(e, "1.0.58", { url = it }, { repetiu++ })
            }
        }
        compose.onNodeWithText("Tens a versão mais recente").assertExists()
        compose.onNodeWithText("Atualizar").performClick()
        compose.onNodeWithText("Não deu para ver se há versão nova").performClick()
        assertEquals("https://a/trunfo.apk" to 1, url to repetiu)
        compose.onRoot().captureRoboImage("build/capturas/versao.png")
    }
}
