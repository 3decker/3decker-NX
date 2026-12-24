package dev.nxnative.android;

import android.content.Context;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.sega.SegaBridge;

/** 3DECKER-NX: the Sega consoles' two halves of the on-screen gamepad (android/segalib's SegaBridge), for GbaActivity; this APK has them (BuildConfig.NX_SEGA) */
final class SegaPads {
    private SegaPads() {}

    static RadialGamePad left(Context c, boolean genesis, String menu) { return SegaBridge.left(c, genesis, menu); }

    static RadialGamePad right(Context c, boolean genesis, String start) { return SegaBridge.right(c, genesis, start); }
}
