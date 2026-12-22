package dev.nxnative.android;

import android.content.Context;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.nds.NdsBridge;

/** 3DECKER-NX: the Nintendo DS's two halves of the on-screen gamepad (android/ndslib's NdsBridge), for GbaActivity; this APK has the DS (BuildConfig.NX_NDS) */
final class NdsPads {
    private NdsPads() {}

    static RadialGamePad left(Context c, String select, String menu) { return NdsBridge.left(c, select, menu); }

    static RadialGamePad right(Context c, String start) { return NdsBridge.right(c, start); }
}
