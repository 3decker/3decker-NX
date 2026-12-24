package dev.nxnative.android;

import android.content.Context;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.snes.SnesBridge;

/** 3DECKER-NX: the Super Nintendo's two halves of the on-screen gamepad (android/neslib's SnesBridge), for GbaActivity; this APK has the console (BuildConfig.NX_SNES) */
final class SnesPads {
    private SnesPads() {}

    static RadialGamePad left(Context c, String select, String menu) { return SnesBridge.left(c, select, menu); }

    static RadialGamePad right(Context c, String start) { return SnesBridge.right(c, start); }
}
