package dev.nxnative.android;

import android.content.Context;

import androidx.lifecycle.LifecycleOwner;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.dc.DcBridge;

/** 3DECKER-NX: the Dreamcast's two halves of the on-screen gamepad (android/dclib's DcBridge), for GbaActivity; this APK has the console (BuildConfig.NX_DC) */
final class DcPads {
    private DcPads() {}

    interface Listener {
        void onButton(int key, boolean pressed);
        /** 0 the cross, 1 the analog stick */
        void onMove(int which, float x, float y);
    }

    static RadialGamePad left(Context c, String menu) { return DcBridge.left(c, menu); }

    static RadialGamePad right(Context c, String start) { return DcBridge.right(c, start); }

    static void listen(LifecycleOwner o, RadialGamePad pad, Listener l) {
        DcBridge.listen(o, pad, new DcBridge.PadListener() {
            @Override public void onButton(int key, boolean pressed) { l.onButton(key, pressed); }
            @Override public void onMove(int which, float x, float y) { l.onMove(which, x, y); }
        });
    }
}
