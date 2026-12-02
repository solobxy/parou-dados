package pt.dinissousa.trunfo

import android.os.Bundle
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.LifecycleRegistry
import androidx.lifecycle.ViewModelStore
import androidx.lifecycle.ViewModelStoreOwner
import androidx.savedstate.SavedStateRegistry
import androidx.savedstate.SavedStateRegistryController
import androidx.savedstate.SavedStateRegistryOwner

/** Dono de ciclo de vida para uma ComposeView que vive numa janela por cima de outras apps. */
class OverlayDono : LifecycleOwner, SavedStateRegistryOwner, ViewModelStoreOwner {
    private val registo = LifecycleRegistry(this)
    private val controlador = SavedStateRegistryController.create(this)
    private val loja = ViewModelStore()

    override val lifecycle: Lifecycle get() = registo
    override val savedStateRegistry: SavedStateRegistry get() = controlador.savedStateRegistry
    override val viewModelStore: ViewModelStore get() = loja

    fun criar() {
        controlador.performRestore(Bundle())
        registo.handleLifecycleEvent(Lifecycle.Event.ON_CREATE)
        registo.handleLifecycleEvent(Lifecycle.Event.ON_START)
        registo.handleLifecycleEvent(Lifecycle.Event.ON_RESUME)
    }

    fun destruir() {
        registo.handleLifecycleEvent(Lifecycle.Event.ON_PAUSE)
        registo.handleLifecycleEvent(Lifecycle.Event.ON_STOP)
        registo.handleLifecycleEvent(Lifecycle.Event.ON_DESTROY)
        loja.clear()
    }
}
