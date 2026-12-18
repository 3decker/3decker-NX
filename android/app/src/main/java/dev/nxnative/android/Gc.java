package dev.nxnative.android;

import android.app.Activity;
import android.content.Intent;

/**
 * 3DECKER: GameCube and Wii, Dolphin 2609b (GPL-2.0-or-later, android/gclib) inside this app, in its own process :gc (Dolphin's manifest there). An APK built
 * without it (no android/gclib/dolphin-gc.aar, or the Legacy and Mali flavors) has no such classes: present() asks by name, so this side compiles either way.
 */
final class Gc {
    private static final String MAIN = "org.dolphinemu.dolphinemu.ui.main.MainActivity";
    private Gc() {}

    static boolean present() {
        return BuildConfig.NX_GC;
    }

    /** Dolphin's game list (its own screen, in the process :gc, started there by its ThreeDeckerInit) */
    static void open(Activity from) {
        from.startActivity(new Intent().setClassName(from, MAIN));
    }
}
