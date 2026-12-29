package dev.nxnative.android;

import android.content.Context;

import androidx.lifecycle.LifecycleOwner;

import com.swordfish.radialgamepad.library.RadialGamePad;

/** 3DECKER-NX: an APK without the small consoles (no android/smalllib AAR): no buttons of theirs, and GbaActivity is never asked for their games (Small.present is false) */
final class SmallPads {
    private SmallPads() {}

    interface Listener {
        void onButton(int key, boolean pressed);
        void onMove(int which, float x, float y);
    }

    static RadialGamePad left(Context c, boolean second, int[] at, int[] keys, String[] labels, String[] says) { return null; }

    static RadialGamePad right(Context c, int[] main, String[] words, float turned, int[] at, int[] keys, String[] labels, String[] says) { return null; }

    static void listen(LifecycleOwner o, RadialGamePad pad, Listener l) { }
}
