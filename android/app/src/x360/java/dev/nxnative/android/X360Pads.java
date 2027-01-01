package dev.nxnative.android;

import android.content.Context;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.x360.X360Bridge;

/** 3DECKER-NX: Xbox 360's two halves of the on-screen gamepad (android/x360lib's X360Bridge), heard as the PlayStation's (Ps1Pads.listen); this APK has the console (BuildConfig.NX_X360) */
final class X360Pads {
    private X360Pads() {}

    static RadialGamePad left(Context c, String back, String menu) { return X360Bridge.left(c, back, menu); }

    static RadialGamePad right(Context c, String start) { return X360Bridge.right(c, start); }
}
