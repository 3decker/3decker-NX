package dev.nxnative.android;

import android.content.Context;
import android.view.KeyEvent;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.gba.GbaBridge;
import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: the Saturn's buttons with their own names, drawn by the small consoles' bridge (SmallPads): the cross and L; X Y Z above A B C, R and Start. YabaSanshiro's
 * core reads A from the RetroPad's B, B from A, C from L, X from Y, Y from X, Z from R, and L and R from L2 and R2 (libretro.c, the "Saturn Pad")
 */
final class SaturnPads {
    private SaturnPads() {}

    private static final int A = KeyEvent.KEYCODE_BUTTON_B, B = KeyEvent.KEYCODE_BUTTON_A, C = KeyEvent.KEYCODE_BUTTON_L1,
            X = KeyEvent.KEYCODE_BUTTON_Y, Y = KeyEvent.KEYCODE_BUTTON_X, Z = KeyEvent.KEYCODE_BUTTON_R1, L = KeyEvent.KEYCODE_BUTTON_L2, R = KeyEvent.KEYCODE_BUTTON_R2;

    static RadialGamePad left(Context c) {
        return SmallPads.left(c, false, new int[] {4, 8}, new int[] {L, GbaBridge.MENU}, new String[] {"L", "≡"}, new String[] {"L", Lang.any(c, "Menu")});
    }

    /** Counterclockwise from the right, turned by 30 degrees: Z, Y and X above, A, B and C below */
    static RadialGamePad right(Context c) {
        return SmallPads.right(c, new int[] {Z, Y, X, A, B, C}, new String[] {"Z", "Y", "X", "A", "B", "C"}, 30,
                new int[] {2, 8}, new int[] {R, KeyEvent.KEYCODE_BUTTON_START}, new String[] {"R", "+"}, new String[] {"R", Lang.any(c, "Start")});
    }

    /** A controller's key for the core: A, B and C are the left, lower and right face buttons, X, Y and Z are L1, the upper one and R1, as in a Genesis game (pure) */
    static int key(int k) {
        switch (k) {
            case KeyEvent.KEYCODE_BUTTON_X: return A;
            case KeyEvent.KEYCODE_BUTTON_A: return B;
            case KeyEvent.KEYCODE_BUTTON_B: return C;
            case KeyEvent.KEYCODE_BUTTON_L1: return X;
            case KeyEvent.KEYCODE_BUTTON_Y: return Y;
            case KeyEvent.KEYCODE_BUTTON_R1: return Z;
            default: return k;
        }
    }
}
