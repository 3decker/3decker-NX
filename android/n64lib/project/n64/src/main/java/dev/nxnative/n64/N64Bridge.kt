package dev.nxnative.n64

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
 * 3DECKER-NX: what the app's Java Nintendo 64 screen (dev.nxnative.android.N64Activity) needs of LibretroDroid's and RadialGamePad's Kotlin flows, as plain
 * callbacks. The on-screen pad follows the N64 controller and mupen64plus-next's default RetroPad mapping (its emulate_game_controller_via_libretro.c):
 * the stick is the left analog stick, A is RetroPad B, B is RetroPad Y, Z is L2, L and R are L and R, and the four C buttons are the right analog stick.
 */
object N64Bridge {
    /** The pad's menu button (opens the app's pause menu) */
    const val MENU = -1

    /** Which analog stick a move is for (LibretroDroid's motion sources) */
    const val STICK = 0
    const val C_BUTTONS = 1

    interface ViewListener {
        fun onFirstFrame()
        fun onError(code: Int)
    }

    interface PadListener {
        /** A button: an Android key code as LibretroDroid's sendKeyEvent takes it (the RetroPad's), or MENU */
        fun onButton(keyCode: Int, pressed: Boolean)
        /** STICK or C_BUTTONS (the C cross, sent as the right stick at full travel): -1..1 on each axis */
        fun onStick(which: Int, x: Float, y: Float)
    }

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

    /** The left half: the stick, Z, L and the menu button; labels are the app's words */
    @JvmStatic
    fun left(context: Context, menu: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            SecondaryDialConfig.SingleButton(2, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_L1, "L", contentDescription = "L")),
            SecondaryDialConfig.SingleButton(4, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_L2, "Z", contentDescription = "Z")),
            SecondaryDialConfig.SingleButton(8, 1f, 0f, ButtonConfig(MENU, "≡", contentDescription = menu)),
        )
        return RadialGamePad(RadialGamePadConfig(12, PrimaryDialConfig.Stick(STICK), dials, HapticConfig.PRESS, theme()), 8f, context)
    }

    /** The right half: A and B, the C buttons as a cross, R and Start */
    @JvmStatic
    fun right(context: Context, start: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            SecondaryDialConfig.SingleButton(4, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_R1, "R", contentDescription = "R")),
            SecondaryDialConfig.Cross(1, 2, 1.6f, 0f, CrossConfig(C_BUTTONS, CrossConfig.Shape.CIRCLE, useDiagonals = false)),
            SecondaryDialConfig.SingleButton(8, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_START, "S", contentDescription = start)),
        )
        val buttons = PrimaryDialConfig.PrimaryButtons(
            listOf(ButtonConfig(KeyEvent.KEYCODE_BUTTON_B, "A", contentDescription = "A"), ButtonConfig(KeyEvent.KEYCODE_BUTTON_Y, "B", contentDescription = "B")),
            rotationInDegrees = 30f,
        )
        return RadialGamePad(RadialGamePadConfig(12, buttons, dials, HapticConfig.PRESS, theme()), 8f, context)
    }

    @JvmStatic
    fun listen(owner: LifecycleOwner, pad: RadialGamePad, listener: PadListener) {
        owner.lifecycleScope.launch {
            pad.events().collect {
                when (it) {
                    is Event.Button -> listener.onButton(it.id, it.action == KeyEvent.ACTION_DOWN)
                    is Event.Direction -> listener.onStick(it.id, it.xAxis, it.yAxis)
                    else -> {}
                }
            }
        }
    }
}
