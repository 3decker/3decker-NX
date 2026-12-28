package dev.nxnative.android;

import android.content.Context;

import androidx.lifecycle.LifecycleOwner;

import com.swordfish.radialgamepad.library.RadialGamePad;

/** 3DECKER-NX: an APK without the PSP (no android/psplib AAR): no buttons of it, and GbaActivity is never asked for its games (Psp.present is false) */
final class PspPads {
    private PspPads() {}

    interface Listener {
        void onButton(int key, boolean pressed);
        void onMove(int which, float x, float y);
    }

    static RadialGamePad left(Context c, String select, String menu) { return null; }

    static RadialGamePad right(Context c, String start) { return null; }

    static void listen(LifecycleOwner o, RadialGamePad pad, Listener l) { }
}
