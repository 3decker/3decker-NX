package dev.nxnative.android;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;

/**
 * 3DECKER: Wii U, Cemu (SSimco's Android port, release 0.5, MPL-2.0, android/wiiulib) inside this app, in its own process :wiiu (Cemu's manifest there).
 * An APK built without it (no android/wiiulib/cemu-wiiu.aar) has no such classes: present() is the build's word. Cemu needs Android 11 (API 30); Legacy
 * and Mali also run on Android 10, where Wii U is not offered.
 */
final class WiiU {
    private static final String MAIN = "info.cemu.cemu.MainActivity";
    private WiiU() {}

    static boolean present() {
        return BuildConfig.NX_WIIU && Build.VERSION.SDK_INT >= Build.VERSION_CODES.R;
    }

    /** Cemu's game list (its own screen, in the process :wiiu, started there by its ThreeDeckerInit) */
    static void open(Activity from) {
        from.startActivity(new Intent().setClassName(from, MAIN));
    }
}
