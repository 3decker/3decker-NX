package dev.nxnative.ps1

import android.content.Context
import android.view.KeyEvent
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.lifecycleScope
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
 * 3DECKER-NX: the PlayStation's two halves of the on-screen gamepad for the app's Java game screen (dev.nxnative.android.GbaActivity), laid out as a DualShock's:
 * the cross, L1, L2, Select and the left stick; the four shapes, R1, R2, Start and the right stick (a double tap on a stick is L3 or R3). The ids are the
 * RetroPad's Android key codes SwanStation reads each button from (cross is B, circle A, square Y, triangle X), or MENU.
 */
object Ps1Bridge {
    /** The gamepad's menu button (opens the app's pause menu): the Game Boy bridge's MENU */
    const val MENU = -1

    /** Which part a move is for */
    const val CROSS = 0
    const val LEFT_STICK = 1
    const val RIGHT_STICK = 2

    interface PadListener {
        /** A button: an Android key code as LibretroDroid's sendKeyEvent takes it (the RetroPad's), or MENU */
        fun onButton(keyCode: Int, pressed: Boolean)
        /** CROSS, LEFT_STICK or RIGHT_STICK: -1..1 on each axis */
        fun onMove(which: Int, x: Float, y: Float)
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

    private fun button(index: Int, key: Int, label: String, description: String) =
        SecondaryDialConfig.SingleButton(index, 1f, 0f, ButtonConfig(key, label, contentDescription = description))

    /** The left half; labels are the app's words (Select, Menu) */
    @JvmStatic
    fun left(context: Context, select: String, menu: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            button(2, KeyEvent.KEYCODE_BUTTON_SELECT, "−", select),
            button(3, KeyEvent.KEYCODE_BUTTON_L1, "L1", "L1"),
            button(4, KeyEvent.KEYCODE_BUTTON_L2, "L2", "L2"),
            button(8, MENU, "≡", menu),
            SecondaryDialConfig.Stick(9, 2, 2.2f, 0.1f, LEFT_STICK, KeyEvent.KEYCODE_BUTTON_THUMBL, contentDescription = "L3"),
        )
        return RadialGamePad(RadialGamePadConfig(12, PrimaryDialConfig.Cross(CrossConfig(CROSS)), dials, HapticConfig.PRESS, theme()), 8f, context)
    }

    /** The right half: circle right, triangle top, square left, cross bottom */
    @JvmStatic
    fun right(context: Context, start: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            button(2, KeyEvent.KEYCODE_BUTTON_R2, "R2", "R2"),
            button(3, KeyEvent.KEYCODE_BUTTON_R1, "R1", "R1"),
            button(4, KeyEvent.KEYCODE_BUTTON_START, "+", start),
            SecondaryDialConfig.Stick(8, 2, 2.2f, 0.1f, RIGHT_STICK, KeyEvent.KEYCODE_BUTTON_THUMBR, contentDescription = "R3"),
        )
        val buttons = PrimaryDialConfig.PrimaryButtons(
            listOf(
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_A, "○", contentDescription = "Circle"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_X, "△", contentDescription = "Triangle"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_Y, "□", contentDescription = "Square"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_B, "✕", contentDescription = "Cross"),
            ),
        )
        return RadialGamePad(RadialGamePadConfig(12, buttons, dials, HapticConfig.PRESS, theme()), 8f, context)
    }

    /** A half's presses and moves, on the main thread while the screen lives */
    @JvmStatic
    fun listen(owner: LifecycleOwner, pad: RadialGamePad, listener: PadListener) {
        owner.lifecycleScope.launch {
            pad.events().collect {
                when (it) {
                    is Event.Button -> listener.onButton(it.id, it.action == KeyEvent.ACTION_DOWN)
                    is Event.Direction -> listener.onMove(it.id, it.xAxis, it.yAxis)
                    else -> {}
                }
            }
        }
    }
}
