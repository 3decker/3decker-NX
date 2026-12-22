package dev.nxnative.android;

import android.content.Context;

import com.swordfish.radialgamepad.library.RadialGamePad;

/** 3DECKER-NX: an APK without the Nintendo DS (no android/ndslib AAR): no DS buttons, and GbaActivity is never asked for a DS game (Nds.present is false) */
final class NdsPads {
    private NdsPads() {}

    static RadialGamePad left(Context c, String select, String menu) { return null; }

    static RadialGamePad right(Context c, String start) { return null; }
}
