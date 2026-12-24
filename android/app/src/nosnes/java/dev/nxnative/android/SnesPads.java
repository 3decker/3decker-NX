package dev.nxnative.android;

import android.content.Context;

import com.swordfish.radialgamepad.library.RadialGamePad;

/** 3DECKER-NX: an APK without the Super Nintendo (no android/neslib AAR): no buttons of it, and GbaActivity is never asked for its games (Snes.present is false) */
final class SnesPads {
    private SnesPads() {}

    static RadialGamePad left(Context c, String select, String menu) { return null; }

    static RadialGamePad right(Context c, String start) { return null; }
}
