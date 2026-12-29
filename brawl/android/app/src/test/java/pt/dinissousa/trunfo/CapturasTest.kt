package pt.dinissousa.trunfo

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import androidx.test.core.app.ApplicationProvider
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Capturas do overlay por cima de um fundo parecido com o draft (cores vivas, nada de real), em vários
 * aparelhos, para rever o desenho: gradle testDebugUnitTest grava em build/capturas/.
 */
abstract class CapturasBase(private val nome: String, private val estado: EstadoUi) {
    @get:Rule val compose = createComposeRule()
    abstract val aparelho: String

    @Before
    fun preparar() {
        val ctx = ApplicationProvider.getApplicationContext<android.content.Context>()
        if (Brawlers.nomes.isEmpty()) Brawlers.carregarNomes(ctx)
        Exemplos.todos.forEach { runCatching { Brawlers.imagem(ctx, it) } }
    }

    @Test
    fun captura() {
        compose.setContent {
            Box(Modifier.fillMaxSize().background(Brush.linearGradient(
                listOf(Color(0xFF1B4FD8), Color(0xFF3A8BFF), Color(0xFFFFB020), Color(0xFFE5482F)),
                start = Offset(0f, 0f), end = Offset(2400f, 1400f)))) {
                Overlay(estado, {}, {}, {}, { _, _ -> }, {})
            }
        }
        compose.waitForIdle()
        Thread.sleep(400)                       // imagens dos brawlers (já em memória) entram na composição
        compose.mainClock.advanceTimeBy(1_000)
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("build/capturas/$aparelho-$nome.png")
    }

    companion object {
        fun estados(): List<Array<Any>> = listOf(
            arrayOf("1-ligar", Exemplos.ligar),
            arrayOf("2-espera", Exemplos.espera),
            arrayOf("3-bans", Exemplos.bans),
            arrayOf("3b-bans-fechado", Exemplos.bansFechado),
            arrayOf("3c-bans-trio", Exemplos.bansTrio),
            arrayOf("3d-bans-trio-fechado", Exemplos.bansTrioFechado),
            arrayOf("3e-bans-duo-fechado", Exemplos.bansDuoFechado),
            arrayOf("3f-a-pensar-bans", Exemplos.aPensarBans),
            arrayOf("5c-a-pensar-pick", Exemplos.aPensarPick),
            arrayOf("4-vez-dos-outros", Exemplos.vezDosOutros),
            arrayOf("4b-amigo", Exemplos.amigoEscolhe),
            arrayOf("5-minha-vez", Exemplos.minhaVez),
            arrayOf("5a-ultimos-segundos", Exemplos.ultimosSegundos),
            arrayOf("5b-minha-vez-cega", Exemplos.minhaVezCega),
            arrayOf("5d-minha-vez-motivo", Exemplos.minhaVezMotivo),
            arrayOf("6-plano", Exemplos.planoFim),
            arrayOf("6b-plano-cego", Exemplos.planoCego),
            arrayOf("7-resumo", Exemplos.resumo),
            arrayOf("8-info", Exemplos.info),
            arrayOf("9-info-a-carregar", Exemplos.infoACarregar),
        )
    }
}

@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w780dp-h360dp-land-xxhdpi")
class CapturasTelemovelTest(nome: String, e: EstadoUi) : CapturasBase(nome, e) {
    override val aparelho = "telemovel"
    companion object {
        @JvmStatic @ParameterizedRobolectricTestRunner.Parameters(name = "{0}")
        fun p() = estados()
    }
}

@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w640dp-h320dp-land-hdpi")
class CapturasPequenoTest(nome: String, e: EstadoUi) : CapturasBase(nome, e) {
    override val aparelho = "pequeno"
    companion object {
        @JvmStatic @ParameterizedRobolectricTestRunner.Parameters(name = "{0}")
        fun p() = estados()
    }
}

@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w1280dp-h800dp-land-xhdpi")
class CapturasTabletTest(nome: String, e: EstadoUi) : CapturasBase(nome, e) {
    override val aparelho = "tablet"
    companion object {
        @JvmStatic @ParameterizedRobolectricTestRunner.Parameters(name = "{0}")
        fun p() = estados()
    }
}
