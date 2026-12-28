package dev.nxnative.android;

import android.content.Context;

import androidx.lifecycle.LifecycleOwner;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.psp.PspBridge;

/** 3DECKER-NX: the PSP's two halves of the on-screen gamepad (android/psplib's PspBridge), for GbaActivity; this APK has the console (BuildConfig.NX_PSP) */
final class PspPads {
    private PspPads() {}

    interface Listener {
        void onButton(int key, boolean pressed);
        /** 0 the cross, 1 the analog stick */
        void onMove(int which, float x, float y);
    }

    static RadialGamePad left(Context c, String select, String menu) { return PspBridge.left(c, select, menu); }

    static RadialGamePad right(Context c, String start) { return PspBridge.right(c, start); }

    static void listen(LifecycleOwner o, RadialGamePad pad, Listener l) {
        PspBridge.listen(o, pad, new PspBridge.PadListener() {
            @Override public void onButton(int key, boolean pressed) { l.onButton(key, pressed); }
            @Override public void onMove(int which, float x, float y) { l.onMove(which, x, y); }
        });
    }
}
