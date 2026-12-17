package dev.nxnative.android;

import android.app.Activity;
import android.app.Application;
import android.content.Intent;
import android.util.Log;

/**
 * 3DECKER-NX: the Switch 2 side, Asterwake's launcher (GPL-3.0, android/s2lib), in the package dev.nxnative.android.s2. An APK built without it
 * (no android/s2lib/src/main) has no such classes: everything here asks first, by reflection, so this side compiles either way.
 */
final class S2 {
    private static final String APP = "dev.nxnative.android.s2.NxApp", MAIN = "dev.nxnative.android.s2.MainActivity";
    private S2() {}

    static boolean present() {
        try { Class.forName(MAIN); return true; } catch (ClassNotFoundException e) { return false; }
    }

    /** Asterwake's Application setup, in every process (its components run in this app's processes and in its own :*_s2 ones) */
    static void init(Application a) {
        try { Class.forName(APP).getMethod("init", Application.class).invoke(null, a); }
        catch (ClassNotFoundException e) { /* no Switch 2 side in this APK */ }
        catch (ReflectiveOperationException e) { Log.e("3decker-NX", "[RED] Switch 2 side's setup failed", e); }
    }

    static void open(Activity from) {
        from.startActivity(new Intent().setClassName(from, MAIN));
    }
}
