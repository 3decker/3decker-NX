package dev.nxnative.small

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
 * 3DECKER-NX: the small consoles' two halves of the on-screen gamepad for the app's Java game screen (dev.nxnative.android.GbaActivity). Which buttons a console has
 * and where they go is the app's (dev.nxnative.android.SmallGame): here they are only drawn, and their presses and moves handed on.
 */
object SmallBridge {
    /** Which cross a move is for */
    const val CROSS = 0
    const val SECOND = 1

    interface PadListener {
        /** A button: the id it was given */
        fun onButton(id: Int, pressed: Boolean)
        /** CROSS or SECOND: -1..1 on each axis */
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

    /** at: a button's place around the half, 0..11 from the right and counterclockwise; says: what a screen reader reads */
    private fun around(at: IntArray, ids: IntArray, labels: Array<String>, says: Array<String>): List<SecondaryDialConfig> =
        at.indices.map { SecondaryDialConfig.SingleButton(at[it], 1f, 0f, ButtonConfig(ids[it], labels[it], contentDescription = says[it])) }

    /** The left half: the cross, with a second one over it (second), and the buttons around */
    @JvmStatic
    fun left(context: Context, second: Boolean, at: IntArray, ids: IntArray, labels: Array<String>, says: Array<String>): RadialGamePad {
        val dials = around(at, ids, labels, says).toMutableList()
        if (second) dials += SecondaryDialConfig.Cross(3, 2, 2.2f, 0.1f, CrossConfig(SECOND))
        return RadialGamePad(RadialGamePadConfig(12, PrimaryDialConfig.Cross(CrossConfig(CROSS)), dials, HapticConfig.PRESS, theme()), 8f, context)
    }

    /** The right half: main buttons (the first at the right, then counterclockwise, turned by degrees), and the buttons around */
    @JvmStatic
    fun right(context: Context, ids: IntArray, labels: Array<String>, turned: Float, at: IntArray, moreIds: IntArray, moreLabels: Array<String>, says: Array<String>): RadialGamePad {
        val buttons = PrimaryDialConfig.PrimaryButtons(ids.indices.map { ButtonConfig(ids[it], labels[it], contentDescription = labels[it]) }, rotationInDegrees = turned)
        return RadialGamePad(RadialGamePadConfig(12, buttons, around(at, moreIds, moreLabels, says), HapticConfig.PRESS, theme()), 8f, context)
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
