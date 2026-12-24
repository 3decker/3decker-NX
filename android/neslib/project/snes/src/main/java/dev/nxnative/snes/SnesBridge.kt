package dev.nxnative.snes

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
 * 3DECKER-NX: the Super Nintendo's two halves of the on-screen gamepad for the app's Java game screen (dev.nxnative.android.GbaActivity), laid out as the
 * console's: the cross, Select and L on the left; A, B, X, Y, Start and R on the right, and a menu button. Their presses are read with the Game Boy's bridge
 * (dev.nxnative.gba.GbaBridge.listen), which takes any RadialGamePad; the ids are Android key codes as LibretroDroid's sendKeyEvent takes them, or MENU.
 */
object SnesBridge {
    /** The gamepad's menu button (opens the app's pause menu): the Game Boy bridge's MENU */
    const val MENU = -1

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

    /** The left half: the cross, Select, L and the menu button; labels are the app's words (Select, Menu) */
    @JvmStatic
    fun left(context: Context, select: String, menu: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            SecondaryDialConfig.SingleButton(2, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_L1, "L", contentDescription = "L")),
            SecondaryDialConfig.SingleButton(4, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_SELECT, "−", contentDescription = select)),
            SecondaryDialConfig.SingleButton(8, 1f, 0f, ButtonConfig(MENU, "≡", contentDescription = menu)),
        )
        return RadialGamePad(
            RadialGamePadConfig(12, PrimaryDialConfig.Cross(CrossConfig(CROSS)), dials, HapticConfig.PRESS, theme()), 8f, context,
        )
    }

    /** The right half: A, B, X and Y in the Super Nintendo's diamond (A right, X top, Y left, B bottom), Start and R */
    @JvmStatic
    fun right(context: Context, start: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            SecondaryDialConfig.SingleButton(4, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_R1, "R", contentDescription = "R")),
            SecondaryDialConfig.SingleButton(8, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_START, "+", contentDescription = start)),
        )
        // LibretroDroid's key codes are the RetroPad's, whose A, B, X and Y sit where the Super Nintendo's do
        val buttons = PrimaryDialConfig.PrimaryButtons(
            listOf(
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_A, "A", contentDescription = "A"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_X, "X", contentDescription = "X"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_Y, "Y", contentDescription = "Y"),
                ButtonConfig(KeyEvent.KEYCODE_BUTTON_B, "B", contentDescription = "B"),
            ),
        )
        return RadialGamePad(RadialGamePadConfig(12, buttons, dials, HapticConfig.PRESS, theme()), 8f, context)
    }
}
