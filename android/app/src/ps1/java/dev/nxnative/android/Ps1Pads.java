package dev.nxnative.android;

import android.content.Context;

import androidx.lifecycle.LifecycleOwner;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.ps1.Ps1Bridge;

/** 3DECKER-NX: the PlayStation's two halves of the on-screen gamepad (android/ps1lib's Ps1Bridge), for GbaActivity; this APK has the console (BuildConfig.NX_PS1) */
final class Ps1Pads {
    private Ps1Pads() {}

    interface Listener {
        void onButton(int key, boolean pressed);
        /** 0 the cross, 1 the left stick, 2 the right one */
        void onMove(int which, float x, float y);
    }

    static RadialGamePad left(Context c, String select, String menu) { return Ps1Bridge.left(c, select, menu); }

    static RadialGamePad right(Context c, String start) { return Ps1Bridge.right(c, start); }

    static void listen(LifecycleOwner o, RadialGamePad pad, Listener l) {
        Ps1Bridge.listen(o, pad, new Ps1Bridge.PadListener() {
            @Override public void onButton(int key, boolean pressed) { l.onButton(key, pressed); }
            @Override public void onMove(int which, float x, float y) { l.onMove(which, x, y); }
        });
    }
}
