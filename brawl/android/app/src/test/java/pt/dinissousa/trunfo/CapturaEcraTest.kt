package pt.dinissousa.trunfo

import androidx.activity.compose.setContent
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** O ecrã da app: sem conta nem permissões (1.ª vez) e com tudo, no telemóvel e no tablet. Dados inventados. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class CapturaEcraTest {
    @get:Rule val compose = createAndroidComposeRule<MainActivity>()

    private fun tira(nome: String, v: Vista? = null) {
        if (v != null) {
            if (Brawlers.nomes.isEmpty()) Brawlers.carregarNomes(compose.activity)
            (Exemplos.todos + listOf(16000087, 16000017, 16000034, 16000014, 16000008)).forEach { runCatching { Brawlers.imagem(compose.activity, it) } }
            compose.activity.setContent { EcraVista(v, Acoes()) }
        }
        repeat(6) { compose.waitForIdle(); Thread.sleep(500) }
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("build/capturas/ecra-$nome.png")
    }

    @Test @Config(sdk = [34], qualifiers = "w411dp-h1300dp-xhdpi") fun primeiraVez() = tira("0-app")
    @Test @Config(sdk = [34], qualifiers = "w411dp-h1900dp-xhdpi") fun comConta() = tira("1-conta", Exemplos.vista(ligado = false))
    @Test @Config(sdk = [34], qualifiers = "w320dp-h1900dp-xhdpi") fun pequeno() = tira("2-pequeno", Exemplos.vista(ligado = true))
    @Test @Config(sdk = [34], qualifiers = "w1219dp-h1100dp-xhdpi") fun tablet() = tira("3-tablet", Exemplos.vista(ligado = true))
}
