package dev.nxnative.android;

import android.app.Activity;
import android.content.Intent;

/**
 * 3DECKER: Nintendo 3DS, Azahar (release 2127.1.1, GPL-3.0, android/3dslib) inside this app, in its own process :n3ds (Azahar's manifest there).
 * An APK built without it (no android/3dslib/azahar-3ds.aar) has no such classes: present() is the build's word.
 */
final class N3ds {
    private static final String MAIN = "org.citra.citra_emu.ui.main.MainActivity";
    private N3ds() {}

    static boolean present() {
        return BuildConfig.NX_3DS;
    }

    /** Azahar's game list (its own screen, in the process :n3ds, started there by its ThreeDeckerInit) */
    static void open(Activity from) {
        from.startActivity(new Intent().setClassName(from, MAIN));
    }
}
