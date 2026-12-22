package pt.dinissousa.trunfo

import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** O ecrã da app (sem conta e sem permissões, como na primeira vez). */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h1500dp-xhdpi")
class CapturaEcraTest {
    @get:Rule val compose = createAndroidComposeRule<MainActivity>()

    @Test
    fun ecra() {
        compose.waitForIdle()
        Thread.sleep(4_000)
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("build/capturas/ecra-0-app.png")
    }
}
