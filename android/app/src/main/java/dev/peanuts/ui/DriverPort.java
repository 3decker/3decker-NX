package dev.peanuts.ui;

import android.content.Context;
import android.net.Uri;

import org.json.JSONObject;

import dev.nxnative.android.ConsoleDrivers;
import dev.nxnative.android.DriverFetch;
import dev.nxnative.android.DriverZip;
import dev.nxnative.android.GpuDriver;
import dev.nxnative.android.GpuGl;
import dev.nxnative.android.Prefs;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

/**
 * Upstream's GPU driver classes (dev.nxnative.android GpuDriver, DriverFetch, DriverZip, GpuGl), called directly: the installed drivers and the pick, an
 * install through GpuDriver.install (so DriverZip's checks stay the only way in), a removal, the download sources (DriverFetch.REPOS, the one list) and the
 * GPU's name. Nothing here touches the network; installs and file reads go off the main thread.
 */
final class DriverPort {
    private DriverPort() {}

    /** An installed driver: its folder and its meta.json's facts; info is upstream's GpuDriver.Info for it */
    static final class Driver {
        final File dir; final String name, version, vendor, author, description; final boolean recommended; final GpuDriver.Info info;
        /** 3DECKER-NX: a build the Switch 2 side carries and installed in the shared store (its ThorProfile's .bundled stamp) */
        final boolean bundledS2;
        Driver(GpuDriver.Info info) {
            this.info = info;
            dir = info.dir;
            name = str(info.name); version = str(info.version); vendor = str(info.vendor);
            recommended = GpuDriver.recommended(info);
            JSONObject m = meta(dir);
            author = m == null ? "" : m.optString("author", "").trim();
            description = m == null ? "" : m.optString("description", "").trim();
            bundledS2 = new File(dir, ".bundled").isFile();
        }
    }

    static List<Driver> installed(Context c) {
        List<Driver> out = new ArrayList<>();
        for (GpuDriver.Info i : GpuDriver.installed(c)) out.add(new Driver(i));
        return out;
    }

    /** The picked driver's folder; null for the phone's own */
    static File selected(Context c) {
        GpuDriver.Info i = GpuDriver.selected(c);
        return i == null ? null : i.dir;
    }

    /** Picks a driver for every game without its own; null picks the phone's own */
    static void select(Context c, Driver d) { GpuDriver.select(c, d == null ? null : d.info); }

    static String gameChoice(Context c, String titleId) { return GpuDriver.choice(c, titleId); }

    static void gameChoice(Context c, String titleId, String choice) { GpuDriver.choice(c, titleId, choice); }

    /** A known bad build's line (GpuDriver.problemText, KnownDrivers), null for none */
    static String problem(Context c, Driver d) { return GpuDriver.problemText(c, d.info); }

    /** 3DECKER-NX: the driver is for another maker's GPU (GpuDriver.otherGpu) */
    static boolean otherGpu(Context c, Driver d) { return d != null && GpuDriver.otherGpu(c, d.info) != null; }

    static String gameRecommendation(Context c, String titleId) { return Prefs.recommendedDriver(c, titleId); }

    static String systemChoice() { return GpuDriver.SYSTEM; }

    /** Unpacks a driver zip (GpuDriver.install: meta.json read, every entry checked, an earlier one of its name replaced only once this one is in) */
    static Driver install(Context c, InputStream zip, String fallbackName) throws IOException {
        return installed(() -> GpuDriver.install(c, zip, fallbackName));
    }

    static Driver install(Context c, Uri uri) throws IOException {
        return installed(() -> GpuDriver.install(c, uri));
    }

    static Driver install(Context c, File zip) throws IOException {
        return installed(() -> GpuDriver.install(c, zip));
    }

    /** Deletes the driver's copy in the app; the phone's own driver when it was the pick (as upstream's Remove does), for every console */
    static void remove(Context c, Driver d) {
        boolean picked = d.dir.equals(selected(c));
        DriverZip.deleteTree(d.dir);
        if (picked) select(c, null);
        ConsoleDrivers.forget(c, d.dir.getName());   // 3DECKER-NX: the other consoles that picked it go to System
    }

    // ---- 3DECKER-NX: the other consoles' picks from the same store (ConsoleDrivers) ----

    /** The consoles besides Switch 1 that this APK has, in the picker's order: ConsoleDrivers' ids ("s2", "gc", "wiiu", "n3ds") */
    static List<String> consoles() {
        List<String> out = new ArrayList<>();
        try {
            for (String k : ConsoleDrivers.OTHERS) if (ConsoleDrivers.present(k)) out.add(k);
        } catch (RuntimeException e) { android.util.Log.w("peanuts", "consoles' drivers: " + e); }
        return out;
    }

    static String consoleLabel(String console) { return ConsoleDrivers.label(console); }

    /** The emulator whose own driver screen decides when nothing is picked here; null for Switch 2 (its own default) */
    static String consoleEmulator(String console) { return ConsoleDrivers.emulator(console); }

    /** A console's pick: null = its default, systemChoice() or a driver's folder name */
    static String consolePick(Context c, String console) { return ConsoleDrivers.pick(c, console); }

    static void consolePick(Context c, String console, String value) { ConsoleDrivers.pick(c, console, value); }

    /** Whether "Use it in the other consoles too" is offered for the picked driver, and what a share finds and does (ConsoleDrivers); all but the first off the main thread */
    static boolean canShare(Context c, Driver d) { return d != null && ConsoleDrivers.canShare(c, d.info); }
    static boolean shareFits(String console) { return ConsoleDrivers.loaderFits(console); }
    /** 0 the console may take it, 1 it has it already, 2 it has the player's own choice */
    static int shareState(Context c, String console, Driver d) { return ConsoleDrivers.shareState(c, console, d.dir.getName()); }
    static List<String> share(Context c, Driver d, List<String> consoles) throws IOException { return ConsoleDrivers.share(c, d.dir.getName(), consoles); }
    static List<String> shared(Context c) { return ConsoleDrivers.shared(c); }
    static void unshare(Context c) { ConsoleDrivers.unshare(c); }

    /** The download sources: { GitHub owner/name, label } */
    static String[][] sources() { return DriverFetch.sources(gpu()); }   // 3DECKER-NX: the project's own driver first on Adreno

    /** 3DECKER-NX: the own driver's date to offer as new (OwnDriver.newer), null for none: nothing is asked of the network */
    static String ownNewer(Context c) {
        List<String> names = new ArrayList<>();
        for (Driver d : installed(c)) names.add(d.name);
        return OwnDriver.newer(DriverFetch.ownNewest(c), names);
    }
    static void ownSeen(Context c, String date) { DriverFetch.ownSeen(c, java.util.Collections.singletonList("turnip-" + date)); }

    /** Driver zips in the app's own folder (Android/data/<app>/files/gpu_drivers/), by name only */
    static List<File> zips(Context c) { return GpuDriver.found(c); }

    static File zipFolder(Context c) { return GpuDriver.zipFolder(c); }

    /** The GPU's short name ("Adreno 740"), null until the launcher has asked GLES (it does at its start) */
    static String gpu() {
        try { return GpuGl.name(); } catch (RuntimeException e) { return null; }
    }

    private interface Call { GpuDriver.Info run() throws IOException; }

    /** An install's driver, or its reason as an IOException (a zip without meta.json, a path that leaves its folder, …) */
    private static Driver installed(Call call) throws IOException {
        GpuDriver.Info i;
        try { i = call.run(); }
        catch (RuntimeException t) { throw new IOException(t.getMessage() != null ? t.getMessage() : t.getClass().getSimpleName(), t); }   // a damaged zip throws unchecked exceptions too
        return new Driver(i);
    }

    private static String str(Object o) { return o == null ? "" : o.toString().trim(); }

    private static JSONObject meta(File dir) {
        try { return new JSONObject(new String(Files.readAllBytes(new File(dir, "meta.json").toPath()), StandardCharsets.UTF_8)); }
        catch (Exception e) { return null; }
    }
}
