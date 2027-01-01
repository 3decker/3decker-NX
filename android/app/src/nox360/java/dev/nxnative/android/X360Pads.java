package dev.nxnative.android;

import android.content.Context;

import com.swordfish.radialgamepad.library.RadialGamePad;

/** 3DECKER-NX: an APK without Xbox 360: no buttons of it, and GbaActivity is never asked for its games (X360.present is false) */
final class X360Pads {
    private X360Pads() {}

    static RadialGamePad left(Context c, String back, String menu) { return null; }

    static RadialGamePad right(Context c, String start) { return null; }
}
