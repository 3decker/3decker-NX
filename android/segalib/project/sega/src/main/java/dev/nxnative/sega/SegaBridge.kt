package dev.nxnative.sega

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
 * 3DECKER-NX: the Sega consoles' two halves of the on-screen gamepad for the app's Java game screen (dev.nxnative.android.GbaActivity): a Genesis's cross, Mode,
 * X Y Z above A B C, and Start; a Master System's or Game Gear's cross, 1, 2 and Start (Pause on a Master System). Their presses are read with the Game Boy's
 * bridge (dev.nxnative.gba.GbaBridge.listen); the ids are the RetroPad's Android key codes BlastEm's core reads each button from, or MENU.
 */
object SegaBridge {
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

    /** The left half: the cross, Mode (a Genesis's only) and the menu button; menu is the app's word */
    @JvmStatic
    fun left(context: Context, genesis: Boolean, menu: String): RadialGamePad {
        val dials = mutableListOf<SecondaryDialConfig>()
        if (genesis) dials += SecondaryDialConfig.SingleButton(4, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_SELECT, "M", contentDescription = "Mode"))
        dials += SecondaryDialConfig.SingleButton(8, 1f, 0f, ButtonConfig(MENU, "≡", contentDescription = menu))
        return RadialGamePad(
            RadialGamePadConfig(12, PrimaryDialConfig.Cross(CrossConfig(CROSS)), dials, HapticConfig.PRESS, theme()), 8f, context,
        )
    }

    /** The right half: X Y Z over A B C, or 2 and 1; and Start (start: the app's word, Pause on a Master System) */
    @JvmStatic
    fun right(context: Context, genesis: Boolean, start: String): RadialGamePad {
        val dials = listOf<SecondaryDialConfig>(
            SecondaryDialConfig.SingleButton(8, 1f, 0f, ButtonConfig(KeyEvent.KEYCODE_BUTTON_START, "+", contentDescription = start)),
        )
        fun button(key: Int, name: String) = ButtonConfig(key, name, contentDescription = name)
        // counter-clockwise from the right, the ring turned by 30 degrees: Z, Y and X above, A, B and C below
        val buttons = if (genesis) PrimaryDialConfig.PrimaryButtons(
            listOf(
                button(KeyEvent.KEYCODE_BUTTON_L1, "Z"), button(KeyEvent.KEYCODE_BUTTON_X, "Y"), button(KeyEvent.KEYCODE_BUTTON_Y, "X"),
                button(KeyEvent.KEYCODE_BUTTON_B, "A"), button(KeyEvent.KEYCODE_BUTTON_A, "B"), button(KeyEvent.KEYCODE_BUTTON_R1, "C"),
            ),
            rotationInDegrees = 30f,
        ) else PrimaryDialConfig.PrimaryButtons(
            listOf(button(KeyEvent.KEYCODE_BUTTON_R1, "2"), button(KeyEvent.KEYCODE_BUTTON_A, "1")),
            rotationInDegrees = 30f,
        )
        return RadialGamePad(RadialGamePadConfig(12, buttons, dials, HapticConfig.PRESS, theme()), 8f, context)
    }
}
