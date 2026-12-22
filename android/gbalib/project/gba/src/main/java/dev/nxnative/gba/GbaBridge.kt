package dev.nxnative.gba

import android.content.Context
import android.view.KeyEvent
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.lifecycleScope
import com.swordfish.libretrodroid.GLRetroView
import com.swordfish.radialgamepad.library.RadialGamePad
import com.swordfish.radialgamepad.library.config.ButtonConfig
import com.swordfish.radialgamepad.library.config.CrossConfig
import com.swordfish.radialgamepad.library.config.PrimaryDialConfig
import com.swordfish.radialgamepad.library.config.RadialGamePadConfig
import com.swordfish.radialgamepad.library.config.RadialGamePadTheme
import com.swordfish.radialgamepad.library.config.SecondaryDialConfig
import com.swordfish.radialgamepad.library.event.Event
import com.swordfish.radialgamepad.library.haptics.HapticConfig
import kotlinx.coroutines.launch

/**
 * 3DECKER-NX: what the app's Java game screen (dev.nxnative.android.GbaActivity) needs of LibretroDroid's and RadialGamePad's Kotlin flows, as plain
 * callbacks: the frames and errors of a GLRetroView, and the two halves of the on-screen gamepad with their presses. The layouts follow the consoles: a
 * cross, Select and (GBA) L on the left; A, B, Start and (GBA) R on the right, and a menu button.
 */
object GbaBridge {
    /** The gamepad's menu button (opens the app's pause menu) */
    const val MENU = -1

    interface ViewListener {
        fun onFirstFrame()
        fun onError(code: Int)
    }

    interface PadListener {
        /** A button: an Android key code (KeyEvent.KEYCODE_BUTTON_*), as LibretroDroid's sendKeyEvent takes it, or MENU */
        fun onButton(keyCode: Int, pressed: Boolean)
        /** The cross: -1..1 on each axis */
        fun onCross(x: Float, y: Float)
    }

    /** The view's first rendered frame (once) and its errors, on the main thread while the screen lives */
    @JvmStatic
    fun watch(owner: LifecycleOwner, view: GLRetroView, listener: ViewListener) {
        owner.lifecycleScope.launch {
            var first = true
            view.getGLRetroEvents().collect {
                if (first && it is GLRetroView.GLRetroEvents.FrameRendered) {
                    first = false
                    listener.onFirstFrame()
                }
            }
        }
        owner.lifecycleScope.launch { view.getGLRetroErrors().collect { listener.onError(it) } }
    }

    private const val CROSS = 0

    private fun theme(): RadialGamePadTheme = RadialGamePadTheme(
        normalColor = 0x60FFFFFF,
        pressedColor = 0xA0FFFFFF.toInt(),
        simulatedColor = 0x60FFFFFF,
        textColor = 0xC0000000.toInt(),
        backgroundColor = 0x20FFFFFF,
        lightColor = 0x30FFFFFF,
        strokeWidthDp = 1f,
        normalStrokeColor = 0x40000000,
        lightStrokeColor = 0x40000000,
        backgroundStrokeColor = 0x40000000,
    )

    /** The left half: the cross, Select, L on a Game Boy Advance; labels are the app's words (Select, Menu) */
    @JvmStatic
    fun left(context: Context, advance: Boolean, select: String, menu: String): RadialGamePad {
        val dials = mutableListOf<SecondaryDialConfig>(
            SecondaryDialConfig.SingleButton(4, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_SELECT, "−", contentDescription = select)),
            SecondaryDialConfig.SingleButton(8, 1f, 0f, ButtonConfig(MENU, "≡", contentDescription = menu)),
        )
        if (advance) dials += SecondaryDialConfig.SingleButton(2, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_L1, "L", contentDescription = "L"))
        return RadialGamePad(
            RadialGamePadConfig(12, PrimaryDialConfig.Cross(CrossConfig(CROSS)), dials, HapticConfig.PRESS, theme()), 8f, context,
        )
    }

    /** The right half: A and B, Start, R on a Game Boy Advance */
    @JvmStatic
    fun right(context: Context, advance: Boolean, start: String): RadialGamePad {
        val dials = mutableListOf<SecondaryDialConfig>(
            SecondaryDialConfig.SingleButton(8, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_START, "+", contentDescription = start)),
        )
        if (advance) dials += SecondaryDialConfig.SingleButton(4, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_R1, "R", contentDescription = "R"))
        // RetroPad's A is the right button and B the lower left one, as on the consoles; LibretroDroid's key codes are the RetroPad's
        val buttons = PrimaryDialConfig.PrimaryButtons(
            listOf(ButtonConfig(KeyEvent.KEYCODE_BUTTON_A, "A", contentDescription = "A"), ButtonConfig(KeyEvent.KEYCODE_BUTTON_B, "B", contentDescription = "B")),
            rotationInDegrees = 30f,
        )
        return RadialGamePad(RadialGamePadConfig(12, buttons, dials, HapticConfig.PRESS, theme()), 8f, context)
    }

    /** A half's presses, on the main thread while the screen lives */
    @JvmStatic
    fun listen(owner: LifecycleOwner, pad: RadialGamePad, listener: PadListener) {
        owner.lifecycleScope.launch {
            pad.events().collect {
                when (it) {
                    is Event.Button -> listener.onButton(it.id, it.action == KeyEvent.ACTION_DOWN)
                    is Event.Direction -> if (it.id == CROSS) listener.onCross(it.xAxis, it.yAxis)
                    else -> {}
                }
            }
        }
    }
}
