package dev.nxnative.android;

import android.content.Context;

import com.swordfish.radialgamepad.library.RadialGamePad;

/** 3DECKER-NX: an APK without the Sega consoles (no android/segalib AAR): no buttons of theirs, and GbaActivity is never asked for their games (Sega.present is false) */
final class SegaPads {
    private SegaPads() {}

    static RadialGamePad left(Context c, boolean genesis, String menu) { return null; }

    static RadialGamePad right(Context c, boolean genesis, String start) { return null; }
}
