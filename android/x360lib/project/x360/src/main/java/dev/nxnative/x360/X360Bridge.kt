package dev.nxnative.x360

import android.content.Context
import android.view.KeyEvent
import com.swordfish.radialgamepad.library.RadialGamePad
import com.swordfish.radialgamepad.library.config.ButtonConfig
import com.swordfish.radialgamepad.library.config.CrossConfig
import com.swordfish.radialgamepad.library.config.PrimaryDialConfig
import com.swordfish.radialgamepad.library.config.RadialGamePadConfig
import com.swordfish.radialgamepad.library.config.RadialGamePadTheme
import com.swordfish.radialgamepad.library.config.SecondaryDialConfig
import com.swordfish.radialgamepad.library.haptics.HapticConfig

/**
 * 3DECKER-NX: Xbox 360's two halves of the on-screen gamepad, with its own names: the PlayStation's layout (android/ps1lib's Ps1Bridge, whose listener and ids they use: the
 * cross is 0, the left stick 1, the right one 2), A below, B right, X left and Y above, LB, LT, RB and RT. Xenia's core reads A from the RetroPad's B, B from A, X from Y and
 * Y from X, which are the same places.
 */
object X360Bridge {
    private const val MENU = -1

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

    /** The left half; the words are the app's (Back, Menu) */
    @JvmStatic
    fun left(context: Context, back: String, menu: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            button(2, KeyEvent.KEYCODE_BUTTON_SELECT, "−", back),
            button(3, KeyEvent.KEYCODE_BUTTON_L1, "LB", "LB"),
            button(4, KeyEvent.KEYCODE_BUTTON_L2, "LT", "LT"),
            button(8, MENU, "≡", menu),
            SecondaryDialConfig.Stick(9, 2, 2.2f, 0.1f, 1, KeyEvent.KEYCODE_BUTTON_THUMBL, contentDescription = "LS"),
        )
        return RadialGamePad(RadialGamePadConfig(12, PrimaryDialConfig.Cross(CrossConfig(0)), dials, HapticConfig.PRESS, theme()), 8f, context)
    }

    /** The right half: B right, Y top, X left, A bottom */
    @JvmStatic
    fun right(context: Context, start: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            button(2, KeyEvent.KEYCODE_BUTTON_R2, "RT", "RT"),
            button(3, KeyEvent.KEYCODE_BUTTON_R1, "RB", "RB"),
            button(4, KeyEvent.KEYCODE_BUTTON_START, "+", start),
            SecondaryDialConfig.Stick(8, 2, 2.2f, 0.1f, 2, KeyEvent.KEYCODE_BUTTON_THUMBR, contentDescription = "RS"),
        )
        val buttons = PrimaryDialConfig.PrimaryButtons(
            listOf(
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_A, "B", contentDescription = "B"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_X, "Y", contentDescription = "Y"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_Y, "X", contentDescription = "X"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_B, "A", contentDescription = "A"),
            ),
        )
        return RadialGamePad(RadialGamePadConfig(12, buttons, dials, HapticConfig.PRESS, theme()), 8f, context)
    }
}
