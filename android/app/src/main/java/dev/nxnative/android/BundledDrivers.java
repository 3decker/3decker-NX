package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;

import java.io.InputStream;

/**
 * 3DECKER-NX: the GPU drivers the APK carries (assets/gpu_drivers/*.zip, put there at build time from android/app/bundled_drivers/<flavor>/ or
 * -PnxBundledDrivers=<folder>; build.gradle). Only the Legacy flavor carries one: Turnip 27.0.0-R2 (Mesa, MIT; StevenMXZ's build), because the stock drivers of
 * older Adreno phones lack placed memory maps and draw nothing. Each zip is installed once through GpuDriver.install (the same checks as an import: meta.json,
 * an arm64 library), off the UI thread, at the launcher process's start. A player who deletes it keeps it deleted until the APK carries a zip of another name
 * or size. Nothing is picked for any game: "System" stays the default. After Cherry Native's BundledDrivers (skoghostz, GPL-3.0).
 */
final class BundledDrivers {
    private BundledDrivers() {}
    private static final String DIR = "gpu_drivers";

    static void installInBackground(Context c) {
        final Context app = c.getApplicationContext();
        new Thread(() -> {
            try {
                String[] names = app.getAssets().list(DIR);
                if (names == null || names.length == 0) return;
                SharedPreferences p = app.getSharedPreferences("bundled_drivers", Context.MODE_PRIVATE);
                for (String n : names) {
                    if (!n.endsWith(".zip")) continue;
                    long size;
                    try (android.content.res.AssetFileDescriptor fd = app.getAssets().openFd(DIR + "/" + n)) { size = fd.getLength(); } catch (Exception e) { size = -1; }
                    String key = n + ":" + size;
                    if (p.getBoolean(key, false)) continue;
                    try (InputStream in = app.getAssets().open(DIR + "/" + n)) {
                        GpuDriver.Info d = GpuDriver.install(app, in, n.replaceAll("\\.zip$", ""));
                        Log.i("nxnative", "[nxlaunch] bundled GPU driver " + n + " installed: " + d.label());
                    } catch (Exception e) {
                        Log.w("nxnative", "[nxlaunch] bundled GPU driver " + n + " not installed: " + e.getMessage());
                    }
                    p.edit().putBoolean(key, true).apply();   // tried once: a broken zip is not retried at every start
                }
            } catch (Exception e) {
                Log.w("nxnative", "[nxlaunch] bundled GPU drivers: " + e.getMessage());
            }
        }, "bundled-drivers").start();
    }
}
