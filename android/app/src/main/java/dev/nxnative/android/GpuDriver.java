package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

/**
 * Custom GPU drivers (android/README.md "Custom GPU drivers"): a Vulkan driver zip in the layout Eden and other Android emulators use (the driver .so, anything it loads, and a
 * meta.json whose "libraryName" names the .so) is unpacked into the app's private files, gpu_drivers/<name>/, the only place a library can be loaded from (DriverZip). The one
 * picked here goes to the host as DM_VK_DRIVER=<that folder> (vka_driver.c loads it through libadrenotools); "System" passes nothing. A DM_VK_DRIVER line in env.txt wins.
 * The choice takes effect when the game starts. Driver binaries are never part of the APK or the repository. A zip comes from the system picker, Download… (DriverFetch),
 * the app's own Android/data/<app>/files/gpu_drivers/ or adb; the launcher never opens files in other folders (Download, …) by itself. Installs run off the UI thread
 * and a failed one is a message, never a crash.
 */
public final class GpuDriver {
    private GpuDriver() {}

    /** The driver the picker marks " (recommended)": an installed one whose meta.json name starts with this; empty = none marked. Empty on purpose: on the PNM-N49 System
     *  stays fastest (44 fps vs 20-22 on Turnip, android/README.md "Custom GPU drivers"); the best Turnip measured is T30 (Mr_Purple, PurpleVK 26.3) */
    static final String RECOMMENDED_NAME_PREFIX = "";
    public static boolean recommended(Info i) { return !RECOMMENDED_NAME_PREFIX.isEmpty() && i.name.startsWith(RECOMMENDED_NAME_PREFIX); }

    public static final class Info {
        public final File dir; public final String name, version, vendor, library;
        final String description;   // PEANUTS: meta.json's description, where some builds name their Mesa commit (KnownDrivers)
        Info(File dir, JSONObject m) {
            this.dir = dir;
            name = m.optString("name", dir.getName()); version = m.optString("driverVersion", ""); vendor = m.optString("vendor", ""); library = m.optString("libraryName", "");
            description = m.optString("description", "");   // PEANUTS
        }
        public String label() { return name + (version.isEmpty() ? "" : " (" + version + ")"); }
        /** 3DECKER-NX: a Turnip (Mesa freedreno) build, which reads TU_DEBUG (TurnipMode) */
        boolean turnip() { return TurnipMode.isTurnip(name, description, vendor, library); }
    }

    static File root(Context c) { return new File(c.getFilesDir(), "gpu_drivers"); }

    /** The installed drivers, by folder name */
    public static List<Info> installed(Context c) {
        List<Info> out = new ArrayList<>();
        File[] l = DriverZip.installed(root(c));   // never .installing or .replaced-<name> (DriverZip)
        if (l == null) return out;
        Arrays.sort(l);
        for (File d : l) {
            JSONObject m = meta(new File(d, "meta.json"));
            if (m != null && new File(d, m.optString("libraryName", "-")).isFile()) out.add(new Info(d, m));
        }
        return out;
    }

    /** The picked driver, null = the system's (also when the picked one was removed) */
    public static Info selected(Context c) {
        String s = Prefs.of(c).getString("gpu_driver", "");
        if (s.isEmpty()) return null;
        for (Info i : installed(c)) if (i.dir.getName().equals(s)) return i;
        return null;
    }

    /** 3DECKER-NX: whether the player has picked a driver for all games, the phone's own included (stored as ""); false: nothing was ever picked and the phone's own is used */
    public static boolean chosen(Context c) { return Prefs.of(c).contains("gpu_driver"); }
    public static void select(Context c, Info i) { Prefs.of(c).edit().putString("gpu_driver", i == null ? "" : i.dir.getName()).commit(); }   // commit: the game runs in its own process (:game), which reads the file at start

    /** A game's own pick (its Game settings), stored per title ID: absent = the default above, SYSTEM = the phone's own driver, else a driver's folder name
     *  (":" is never in one, DriverZip.safe()) */
    public static final String SYSTEM = Recommend.SYSTEM;
    public static String choice(Context c, String titleId) { return Prefs.of(c).getString(Prefs.gameKey("gpu_driver", titleId), null); }
    /** null: back to the default */
    public static void choice(Context c, String titleId, String v) {
        String k = Prefs.gameKey("gpu_driver", titleId);
        if (v == null) Prefs.of(c).edit().remove(k).commit();
        else Prefs.of(c).edit().putString(k, v).commit();
    }

    /** The driver a game starts with: its own pick, else the recommended one for this phone (Prefs.recommendedDriver: only one installed here), else the default; null = the
     *  system's (also when the picked one was removed) */
    public static Info selected(Context c, String titleId) {
        String s = choice(c, titleId);
        if (s == null) s = Prefs.recommendedDriver(c, titleId);
        if (s == null) return selected(c);
        if (s.equals(SYSTEM)) return null;
        for (Info i : installed(c)) if (i.dir.getName().equals(s)) return i;
        return null;
    }

    /** The host's switch for a run of a game (before env.txt, whose lines win) and a line for the log */
    static String env(Context c, String titleId, List<String> env) {
        Info i = selected(c, titleId);
        if (i == null) return "GPU driver: system";
        env.add("DM_VK_DRIVER=" + i.dir.getPath());
        String hooks = hookDir(c);
        if (hooks != null) env.add("DM_VK_HOOKDIR=" + hooks);
        return "GPU driver: " + i.label() + " (" + i.dir + ")" + (hooks != null ? ", hooks in " + hooks : "");
    }

    /** The libadrenotools hook libraries the host loads a custom driver with (vka_driver.c), copied out of the APK */
    static final String[] HOOKS = {"libhook_impl.so", "libmain_hook.so", "libfile_redirect_hook.so", "libgsl_alloc_hook.so"};

    /**
     * Where the custom driver's hook libraries are read from (DM_VK_HOOKDIR), null for the host's default (inside the APK, beside libnxhost.so).
     * libadrenotools needs them in a real folder (its driver.h: "MUST be packaged w/ useLegacyPackaging = true"); the app keeps its libraries in the APK,
     * which the linker of Android 13 and later reads, but on Android 11 a Turnip start crashed in every run: libvulkan jumped into libhook_impl.so's data
     * (SEGV_ACCERR, GitHub #1: Adreno 620, Legacy). Below Android 13 they are copied once per app version into files/adrenotools-hooks/ and read there.
     */
    static String hookDir(Context c) {
        if (android.os.Build.VERSION.SDK_INT >= 33) return null;
        File dir = new File(c.getFilesDir(), "adrenotools-hooks");
        String stamp = BuildConfig.VERSION_CODE + " " + new File(c.getApplicationInfo().sourceDir).lastModified();
        File mark = new File(dir, "copied");
        try {
            if (mark.isFile() && stamp.equals(new String(java.nio.file.Files.readAllBytes(mark.toPath()), StandardCharsets.UTF_8))) return dir.getPath();
            if (!dir.isDirectory() && !dir.mkdirs()) return null;
            try (java.util.zip.ZipFile apk = new java.util.zip.ZipFile(c.getApplicationInfo().sourceDir)) {
                for (String n : HOOKS) {
                    java.util.zip.ZipEntry e = apk.getEntry("lib/arm64-v8a/" + n);
                    if (e == null) return null;
                    File tmp = new File(dir, n + ".tmp"), out = new File(dir, n);
                    try (InputStream in = apk.getInputStream(e); java.io.OutputStream o = new java.io.FileOutputStream(tmp)) {
                        byte[] b = new byte[65536];
                        for (int r; (r = in.read(b)) > 0; ) o.write(b, 0, r);
                    }
                    if (!tmp.renameTo(out)) return null;
                }
            }
            java.nio.file.Files.write(mark.toPath(), stamp.getBytes(StandardCharsets.UTF_8));
            android.util.Log.i("nxlaunch", "adrenotools hooks copied out of the APK into " + dir);
            return dir.getPath();
        } catch (IOException | RuntimeException e) {
            android.util.Log.w("nxlaunch", "adrenotools hooks not copied (" + e + "): the host reads them from the APK");
            return null;
        }
    }

    // PEANUTS begin: match the launch driver's overrides before creating a Vulkan device.
    static boolean launchesSystem(Context c, String titleId) { return DriverLaunch.usesSystem(startLines(c, titleId)); }

    /** The driver's lines and the player's own (advanced settings, env.txt, the game's), in the order a start takes them */
    static List<String> startLines(Context c, String titleId) {
        List<String> lines = new ArrayList<>();
        env(c, titleId, lines);
        lines.addAll(AdvancedSettings.lines(c, titleId, GameActivity.PROTECTED));
        File files = c.getExternalFilesDir(null);
        lines.addAll(driverFileLines(new File(files, "env.txt")));
        lines.addAll(GameActivity.envLines(Prefs.gameEnv(c, titleId)));
        lines.addAll(driverFileLines(new File(files, "env-" + titleId + ".txt")));
        return lines;
    }

    /** 3DECKER-NX: the player's own DM_VK_DRIVER (Advanced, env.txt, the game's lines), which wins over the picked driver at a start: "system", a path, or null without one. titleId: null for no game in particular */
    static String lineDriver(Context c, String titleId) {
        List<String> lines = new ArrayList<>(AdvancedSettings.lines(c, titleId, GameActivity.PROTECTED));
        File files = c.getExternalFilesDir(null);
        lines.addAll(driverFileLines(new File(files, "env.txt")));
        if (titleId != null) {
            lines.addAll(GameActivity.envLines(Prefs.gameEnv(c, titleId)));
            lines.addAll(driverFileLines(new File(files, "env-" + titleId + ".txt")));
        }
        return DriverLaunch.line(lines);
    }

    private static List<String> driverFileLines(File file) {
        try {
            return file.isFile() ? GameActivity.envLines(new String(java.nio.file.Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8)) : new ArrayList<>();
        } catch (IOException | SecurityException e) { return new ArrayList<>(); }
    }
    // PEANUTS end

    // PEANUTS begin: known bad driver builds (KnownDrivers), marked in the pickers and asked about at a start
    /** A known bad build on this phone's GPU, null for none: the driver's own driverInfo from a readiness check on it, else its meta.json */
    static KnownDrivers.Bad problem(Context c, Info i) {
        if (i == null) return null;
        return KnownDrivers.find(Prefs.driverFacts(c, i.dir.getName()), Prefs.facts(c, SYSTEM), i.name, i.description, i.version);
    }

    /** The driver pickers' line for a known bad build, null for none (DriverPort reads it for Settings › GPU driver and a game's GPU driver page) */
    public static String problemText(Context c, Info i) {
        String other = otherGpu(c, i);
        if (other != null) return DriverGpu.line(other, gpu(c));   // 3DECKER-NX: a Turnip on a Mali phone, a PanVK on an Adreno one
        if (needsAndroid11(i)) return DriverAbi.TEXT;   // 3DECKER-NX: Android 10 cannot load it
        KnownDrivers.Bad b = problem(c, i);
        if (b == null) return i == null ? null : DriverGpu.familyLine(i.name, i.version, gpu(c));   // 3DECKER-NX: a driver for another Adreno family (#539)
        return KnownDrivers.pickerText(b);
    }
    // PEANUTS end

    /** 3DECKER-NX: on Android 10, whether the driver's library asks for C functions Android has from 11 on (DriverAbi): it cannot load, and the phone's own driver runs instead */
    static boolean needsAndroid11(Info i) { return i != null && android.os.Build.VERSION.SDK_INT < 30 && DriverAbi.needsAndroid11(new File(i.dir, i.library)); }

    // 3DECKER-NX begin: a driver for another maker's GPU (DriverGpu) is never picked by an install, and asked about when picked by hand or at a game's start
    /** This phone's GPU name, null while unknown (GLES's in the launcher, the last one it read in another process) */
    public static String gpu(Context c) {
        String g = GpuGl.name();
        if (g == null) g = Prefs.of(c).getString(LightMode.GPU_KEY, null);
        return g == null || g.isEmpty() ? null : g;
    }

    /** The GPU maker an installed driver is for when it is not this phone's; null = it fits, or unknown */
    public static String otherGpu(Context c, Info i) {
        return i == null ? null : DriverGpu.wrong(DriverGpu.madeFor(i.name, i.description, i.vendor, i.library), gpu(c));
    }

    /** What the driver is made for when that is not this phone's GPU: another maker ("Mali") or another Adreno family ("Adreno 7xx"); null = it fits, or unknown */
    public static String madeForOther(Context c, Info i) {
        String maker = otherGpu(c, i);
        return maker != null || i == null ? maker : DriverGpu.family(i.name, i.version, gpu(c));
    }

    /** Whether to ask before this driver is used: another Adreno family's, and the player has not ignored the warning for it on this phone */
    public static boolean asksFamily(Context c, Info i) { return otherGpu(c, i) == null && madeForOther(c, i) != null && !ignored(c, i); }
    public static String familyNotice(Context c, Info i) { return DriverGpu.familyNotice(i.label(), madeForOther(c, i), gpu(c)); }

    private static final String IGNORED = "driver_warning_ignored";
    static boolean ignored(Context c, Info i) { return i != null && Prefs.of(c).getStringSet(IGNORED, java.util.Collections.emptySet()).contains(DriverGpu.ignoreKey(i.dir.getName(), gpu(c))); }
    /** The player chose to use it in spite of the warning */
    public static void ignore(Context c, Info i) {
        java.util.Set<String> s = new java.util.HashSet<>(Prefs.of(c).getStringSet(IGNORED, java.util.Collections.emptySet()));
        if (s.add(DriverGpu.ignoreKey(i.dir.getName(), gpu(c)))) Prefs.of(c).edit().putStringSet(IGNORED, s).apply();
    }
    /** The reports' line, null when the driver fits or nothing was ignored */
    static String ignoredLine(Context c, Info i) { return ignored(c, i) && madeForOther(c, i) != null ? DriverGpu.ignoredLine(madeForOther(c, i), gpu(c)) : null; }

    public static String otherGpuTitle() { return DriverGpu.NOTICE_TITLE; }
    public static String otherGpuNotice(Context c, Info i) { return DriverGpu.notice(i.label(), otherGpu(c, i), gpu(c)); }

    /** Picks a driver just installed, unless it is for another GPU; the message for the player */
    static String pickInstalled(Context c, Info i) {
        if (asks(c, i)) return notPicked(c, i);
        select(c, i);
        return "GPU driver installed and picked: " + i.label();
    }
    /** Whether an install leaves the driver unpicked: it is for another GPU, and the player has not said to use it */
    public static boolean asks(Context c, Info i) { return otherGpu(c, i) != null || asksFamily(c, i); }
    public static String notPicked(Context c, Info i) {
        String maker = otherGpu(c, i);
        return maker != null ? DriverGpu.notPicked(i.label(), maker) : DriverGpu.familyNotPicked(i.label(), madeForOther(c, i));
    }
    // 3DECKER-NX end

    private static JSONObject meta(File f) {
        byte[] b = DriverZip.readMeta(f);
        if (b == null) return null;
        try { return new JSONObject(new String(b, StandardCharsets.UTF_8)); } catch (JSONException e) { return null; }
    }

    /** meta.json's { name, libraryName } for DriverZip (and ConsoleDrivers), null when it is not a JSON object */
    static String[] metaFields(byte[] json) {
        try { JSONObject m = new JSONObject(new String(json, StandardCharsets.UTF_8)); return new String[] {m.optString("name", ""), m.optString("libraryName", "")}; }
        catch (JSONException e) { return null; }
    }

    /** Unpacks a driver zip into gpu_drivers/<name from its meta.json>/ (replacing an earlier one of that name only once the new one is checked; DriverZip). Returns the
     *  driver, or throws with the reason, leaving the installed drivers and the pick as they were. Reads files: call off the UI thread. */
    public static Info install(Context c, InputStream zin, String fallbackName) throws IOException {
        File dir = DriverZip.install(root(c), zin, fallbackName, GpuDriver::metaFields);
        JSONObject m = meta(new File(dir, "meta.json"));
        if (m == null) throw new IOException("cannot read the installed " + dir + "/meta.json");
        return new Info(dir, m);
    }

    public static Info install(Context c, Uri uri) throws IOException {
        try (InputStream in = c.getContentResolver().openInputStream(uri)) {
            if (in == null) throw new IOException("cannot open " + uri);
            String last = uri.getLastPathSegment();
            return install(c, in, last == null ? "driver" : last.replaceAll(".*[/:]", "").replaceAll("\\.zip$", ""));
        }
    }

    public static Info install(Context c, File zip) throws IOException {
        try (InputStream in = new FileInputStream(zip)) { return install(c, in, zip.getName().replaceAll("\\.zip$", "")); }
    }

    /** This app's own folder for driver zips, Android/data/<app>/files/gpu_drivers/ (null without external storage). The launcher never looks into other folders
     *  (Download, …): a zip from elsewhere comes through the system picker, which the user points at it. */
    public static File zipFolder(Context c) {
        File ext = c.getExternalFilesDir(null);
        return ext == null ? null : new File(ext, "gpu_drivers");
    }

    /** The .zip files in zipFolder, by name only: none is opened here (install checks the one tapped) */
    public static List<File> found(Context c) {
        List<File> out = new ArrayList<>();
        File d = zipFolder(c);
        File[] l = d == null ? null : d.listFiles((x, n) -> n.toLowerCase(Locale.ROOT).endsWith(".zip"));
        if (l == null) return out;
        Arrays.sort(l);
        for (File f : l) if (f.isFile()) out.add(f);
        return out;
    }

    interface Job { Info run() throws Exception; }

    private static final Handler UI = new Handler(Looper.getMainLooper());

    /** A reason for the user, without a stack trace */
    static String why(Throwable e) {
        String m = e.getMessage();
        return m != null && !m.isEmpty() ? m : e.getClass().getSimpleName();
    }

    /** Runs an install off the UI thread behind a wait dialog; picks the driver only when it is installed, then says so (or why not) and runs after (on the UI
     *  thread, also after a failure; may be null). Nothing it throws reaches the app: a failed install is a message and changes no pick. */
    static void installInBackground(Activity a, String what, Job job, Runnable after) {
        Context app = a.getApplicationContext();
        AlertDialog wait = new dev.peanuts.ui.Sheet(a).setMessage("Installing " + what + "…").setCancelable(false).create();
        wait.show();
        new Thread(() -> {
            String done = null, fail = null;
            try { done = pickInstalled(app, job.run()); }
            catch (Throwable e) { fail = why(e); }   // never let an install end the app (malformed zips throw unchecked exceptions; a huge one may run out of memory)
            final String ok = done, f = fail;
            UI.post(() -> {
                if (!a.isFinishing() && !a.isDestroyed()) { try { wait.dismiss(); } catch (RuntimeException ignored) { /* its window is gone */ } }
                dev.peanuts.ui.Toasts.makeText(app, f != null ? "GPU driver not installed: " + f : ok, Toast.LENGTH_LONG).show();
                if (after != null) after.run();
            });
        }, "driver-install").start();
    }

    /** adb (peanuts-docs/development/android/TESTING.md): am start … --es gpu_driver_zip <zip on the phone> installs and picks it (in the background); --es gpu_driver <folder name | system>
     *  picks an installed one (after the install when both are given) */
    static void fromIntent(Activity a, Intent i) {
        String zip = i.getStringExtra("gpu_driver_zip"), pick = i.getStringExtra("gpu_driver");
        Runnable doPick = pick == null ? null : () -> {
            Info sel = null;
            for (Info d : installed(a)) if (d.dir.getName().equals(pick)) sel = d;
            select(a, sel);
            dev.peanuts.ui.Toasts.makeText(a, "GPU driver: " + (sel == null ? "system" : sel.label()), Toast.LENGTH_SHORT).show();
        };
        if (zip != null) installInBackground(a, new File(zip).getName(), () -> install(a, new File(zip)), doPick);
        else if (doPick != null) doPick.run();
    }

    /** The main screen's "GPU driver…" dialog: System or an installed driver; install from a zip in the app's own folder, picked or downloaded (request = the picker's request code) */
    static void dialog(Activity a, int request) {
        List<Info> inst = installed(a);
        Info sel = selected(a);
        List<String> labels = new ArrayList<>();
        labels.add("System (the phone's own driver)");
        int checked = 0;
        for (int k = 0; k < inst.size(); k++) {
            String bad = problemText(a, inst.get(k));   // PEANUTS: a known bad build says so (KnownDrivers)
            labels.add(inst.get(k).label() + (recommended(inst.get(k)) ? " (recommended)" : "") + (bad != null ? "\n" + bad : ""));   // PEANUTS: bad
            if (sel != null && inst.get(k).dir.equals(sel.dir)) checked = k + 1;
        }
        new dev.peanuts.ui.Sheet(a).setTitle("GPU driver (takes effect at the next game start)")
                .setSingleChoiceItems(labels.toArray(new String[0]), checked, (d, w) -> { select(a, w == 0 ? null : inst.get(w - 1)); d.dismiss(); })
                .setPositiveButton("Install…", (d, w) -> installDialog(a, request))
                .setNeutralButton(sel != null ? "Remove picked…" : "Close", (d, w) -> {
                    if (sel == null) return;
                    Ui.confirmDanger(a, "Remove " + sel.label() + "?", "Will be deleted: this driver's copy inside the app (" + sel.dir + ").\n\nKept: the zip you installed it from, "
                            + "your games, packs and saves. The game uses the phone's own driver until you pick another.", "Remove driver", () -> {
                        DriverZip.remove(sel.dir); select(a, null);
                        dev.peanuts.ui.Toasts.makeText(a, "Removed " + sel.label() + "; the system driver is used", Toast.LENGTH_LONG).show();
                    });
                })
                .setNegativeButton("Cancel", null).show();
    }

    private static void installDialog(Activity a, int request) {
        List<File> zips = found(a);   // names only, in the app's own folder
        List<String> labels = new ArrayList<>();
        for (File f : zips) labels.add(f.getName() + "  (the app's gpu_drivers folder)");
        labels.add("Pick a zip…");
        labels.add("Download…");   // DriverFetch: GitHub releases, only on a tap
        new dev.peanuts.ui.Sheet(a).setTitle("Install a driver zip (with meta.json)")
                .setItems(labels.toArray(new String[0]), (d, w) -> {
                    if (w == zips.size() + 1) { DriverFetch.dialog(a, request); return; }
                    if (w == zips.size()) {
                        a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")   // some providers label zips otherwise
                                .putExtra(Intent.EXTRA_MIME_TYPES, new String[] {"application/zip", "application/x-zip-compressed", "application/octet-stream"}), request);
                        return;
                    }
                    File z = zips.get(w);
                    installInBackground(a, z.getName(), () -> install(a, z), null);
                }).setNegativeButton("Cancel", null).show();
    }

    /** The picker's result (MainActivity.onActivityResult) */
    static void picked(Activity a, Uri uri) {
        String last = uri.getLastPathSegment();
        installInBackground(a, last == null ? "the driver" : last.replaceAll(".*[/:]", ""), () -> install(a, uri), null);
    }
}
