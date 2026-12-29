package dev.nxnative.android;

import android.content.Context;

import androidx.lifecycle.LifecycleOwner;

import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.small.SmallBridge;

/** 3DECKER-NX: the small consoles' two halves of the on-screen gamepad (android/smalllib's SmallBridge), for SmallGame; this APK has them (BuildConfig.NX_SMALL) */
final class SmallPads {
    private SmallPads() {}

    interface Listener {
        void onButton(int key, boolean pressed);
        /** 0 the cross, 1 the second one */
        void onMove(int which, float x, float y);
    }

    static RadialGamePad left(Context c, boolean second, int[] at, int[] keys, String[] labels, String[] says) { return SmallBridge.left(c, second, at, keys, labels, says); }

    static RadialGamePad right(Context c, int[] main, String[] words, float turned, int[] at, int[] keys, String[] labels, String[] says) {
        return SmallBridge.right(c, main, words, turned, at, keys, labels, says);
    }

    static void listen(LifecycleOwner o, RadialGamePad pad, Listener l) {
        SmallBridge.listen(o, pad, new SmallBridge.PadListener() {
            @Override public void onButton(int key, boolean pressed) { l.onButton(key, pressed); }
            @Override public void onMove(int which, float x, float y) { l.onMove(which, x, y); }
        });
    }
}
