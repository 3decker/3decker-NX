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
        return BuildConfig.NX_WIIU && Pieces.has("libCemuAndroid.so") && Build.VERSION.SDK_INT >= Build.VERSION_CODES.R;
    }

    /** Cemu's game list (its own screen, in the process :wiiu, started there by its ThreeDeckerInit) */
    static void open(Activity from) {
        from.startActivity(new Intent().setClassName(from, MAIN));
    }

    /** At the start of a Cemu process (NxApp): what may go of the last game's log stays for a report (WiiULog.keepLast), before Cemu empties it. Never keeps Cemu from starting */
    static void keepLog(android.app.Application a) {
        String p = android.app.Application.getProcessName(), pkg = a.getPackageName();
        if (p == null || !p.equals(pkg + ":wiiu") && !p.equals(pkg + ":wiiu_emu")) return;
        try {
            java.io.File ext = a.getExternalFilesDir(null);
            if (ext != null) WiiULog.keepLast(new java.io.File(ext, "cemu"), Feedback.LOG_MAX);
        } catch (Throwable t) { android.util.Log.w("3decker-nx", "Wii U: the last log was not kept: " + t.getClass().getSimpleName()); }
    }
}
