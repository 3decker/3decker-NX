package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.os.Build;
import android.util.Log;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.IOException;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Xbox 360, an experiment: played by the Xenia Edge libretro core (android/x360lib, built from source) on the Game Boy's screen, GbaActivity, in its
 * process :retro, over LibretroDroid's Vulkan (android/n64lib). An APK has it when android/app/new_consoles.tsv says so, and then only a phone that can hope to run it
 * shows it (X360Phone says which and why). No file of the console is needed. Saves, title updates and add-ons are in x360/system/Xenia-Edge/content; the core has no
 * save states.
 */
final class X360 {
    private X360() {}

    static final String CONSOLE = SmallFiles.X360;
    static final String LIBRARY = "libxenia_edge_libretro_android.so";
    static final Small.Console ROW = new Small.Console(CONSOLE, "Xbox 360", new String[] {".iso", ".zar", ".xex"}, R.drawable.ic_x360, 0xFF9BC84A, LIBRARY, "Xenia Edge 20261208.0 5c464e0430");

    /** This APK has it; whether this phone can run it is present() */
    static boolean built() { return BuildConfig.NX_X360; }

    private static final String TOLD = "x360_told";   // in the game process's own preferences

    /** Whether the player has read what to expect of it (GbaActivity, before the first game) */
    static boolean told(Context c) { return c.getSharedPreferences(CONSOLE, Context.MODE_PRIVATE).getBoolean(TOLD, false); }
    static void tell(Context c) { c.getSharedPreferences(CONSOLE, Context.MODE_PRIVATE).edit().putBoolean(TOLD, true).apply(); }

    /** On a phone that cannot run it: why it is not among the consoles */
    static void notHere(Activity a) {
        new dev.peanuts.ui.Sheet(a).setTitle("Xbox 360")
                .setMessage(Lang.any(a, "Xbox 360 is not for this phone. It needs a Snapdragon 8 Gen 2 or a newer chip of that series, 8 GB of memory and Android 10. The other consoles work as always."))
                .setPositiveButton(Lang.any(a, "OK"), null).show();
    }

    private static Boolean fits;   // this phone never changes

    static boolean present() {
        return BuildConfig.NX_X360 && Pieces.has("libxenia_edge_libretro_android.so") && fits();
    }

    /** Whether this phone can run it, also while the app does not have it (ConsolesPage) */
    static boolean fits() {
        if (fits == null) {
            String gpu = line("/sys/class/kgsl/kgsl-3d0/gpu_model", ""), chip = Build.VERSION.SDK_INT >= 31 ? Build.SOC_MODEL : "";
            long ram = X360Phone.memory(line("/proc/meminfo", "MemTotal"));
            fits = X360Phone.fits(Build.VERSION.SDK_INT, ram, gpu, chip);
            Log.i("nxgba", "Xbox 360 on this phone: " + fits + " (" + gpu + ", " + chip + ", " + (ram >> 20) + " MB)");
        }
        return fits;
    }

    /** The first line of a system file that starts so; empty when it cannot be read */
    private static String line(String file, String start) {
        try (BufferedReader r = new BufferedReader(new FileReader(file))) {
            for (String l; (l = r.readLine()) != null; ) if (l.startsWith(start)) return l.trim();
        } catch (IOException e) { /* not this phone's, or not for an app */ }
        return "";
    }

    static File content(Context c) { return new File(ROW.dir(c), "system/Xenia-Edge/content"); }

    /** The Vulkan driver, for LibretroDroid (the environment names android/n64lib's bridge reads): the player's pick when it is one for this phone's GPU, else an installed Turnip, else the phone's own */
    static GpuDriver.Info driver(Context c) {
        GpuDriver.Info pick = GpuDriver.selected(c);
        if (pick != null && GpuDriver.otherGpu(c, pick) == null) return pick;
        for (GpuDriver.Info i : GpuDriver.installed(c)) {
            String n = (i.name + " " + i.vendor + " " + i.library).toLowerCase(java.util.Locale.ROOT);
            if (i.library.startsWith("vulkan.ad") || n.contains("turnip")) return i;
        }
        return null;
    }
}
