package dev.nxnative.android;

import android.content.Context;

import androidx.lifecycle.LifecycleOwner;

import com.swordfish.radialgamepad.library.RadialGamePad;

/** 3DECKER-NX: an APK without the Dreamcast (no android/dclib AAR): no buttons of it, and GbaActivity is never asked for its games (Dc.present is false) */
final class DcPads {
    private DcPads() {}

    interface Listener {
        void onButton(int key, boolean pressed);
        void onMove(int which, float x, float y);
    }

    static RadialGamePad left(Context c, String menu) { return null; }

    static RadialGamePad right(Context c, String start) { return null; }

    static void listen(LifecycleOwner o, RadialGamePad pad, Listener l) { }
}
