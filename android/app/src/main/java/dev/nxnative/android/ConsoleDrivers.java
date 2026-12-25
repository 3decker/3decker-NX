package dev.nxnative.android;

import android.app.Application;
import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Map;

/**
 * 3DECKER-NX: one GPU driver store for every console (DriverStore, files/gpu_drivers/), one install (GpuDriver.install: DriverZip's checks) and one picker
 * (dev.peanuts.ui.DriverActivity, with a console). Each console keeps its own pick:
 * <ul>
 * <li>Switch 1: Prefs "gpu_driver" and each game's own (GpuDriver), as before.</li>
 * <li>Switch 2: its launcher's own "gpu_driver" (s2_launcher; absent = its default, the bundled Turnip on Adreno; "" = System) and each game's, read by its own
 *     GpuDriver, whose store is this one when the module says so (S2Dirs.SHARED_GPU_DRIVERS, android/s2lib/import_s2.py).</li>
 * <li>GameCube / Wii (Dolphin), Wii U (Cemu), 3DS (Azahar): a pick here (absent = what the emulator's own driver screen set, never touched) applied at the
 *     emulator process's start (NxApp.attachBaseContext, before the emulator reads its settings), once per pick: a driver picked in the emulator's own screen
 *     afterwards stays until the player picks again here. Dolphin and Azahar load from one folder of their own (Dolphin: files/dolphin/GPUDrivers/Extracted with
 *     GFX.ini's DriverLibName; Azahar: files/gpu_driver_3ds/ with the meta.json there), so the pick is hard-linked into it (DriverStore.mirror; a copy only where
 *     a link cannot be made); Cemu takes a folder path (settings.xml's custom_driver_path) and copies the library itself, so it is given the store's folder.</li>
 * </ul>
 * Drivers already installed in the old per-console folders are taken into the store once (import, deduplicated by content), and each console's current driver
 * becomes its pick here, so no player's choice changes.
 * One driver for the others too (share, unshare): on the player's tap, and only for consoles where they never chose one; undone from the same page.
 */
public final class ConsoleDrivers {
    private ConsoleDrivers() {}

    static final String S2 = "s2", GC = "gc", WIIU = "wiiu", N3DS = "n3ds";
    public static final String[] OTHERS = {S2, GC, WIIU, N3DS};
    static final String SYSTEM = GpuDriver.SYSTEM;
    private static final String TAG = dev.peanuts.LogTags.APP;
    private static final DriverZip.MetaReader META = GpuDriver::metaFields;
    private static final String IMPORTED = ".imported-v1", IMPORTED_S2 = ".imported-s2-v1", LOCK = ".import.lock";

    public static String label(String console) {
        switch (console) {
            case S2: return "Switch 2";
            case GC: return "GameCube / Wii";
            case WIIU: return "Wii U";
            case N3DS: return "3DS";
            default: return "Switch";
        }
    }

    /** The emulator whose own driver screen the "absent" pick leaves in charge */
    public static String emulator(String console) {
        switch (console) {
            case GC: return "Dolphin";
            case WIIU: return "Cemu";
            case N3DS: return "Azahar";
            default: return null;
        }
    }

    /** Whether this APK has the console (and, for Switch 2, a module that reads this store) */
    public static boolean present(String console) {
        switch (console) {
            case S2: return dev.nxnative.android.S2.present() && s2Shared();
            case GC: return Gc.present();
            case WIIU: return WiiU.present();
            case N3DS: return N3ds.present();
            default: return false;
        }
    }

    /** The Switch 2 module's word that its GpuDriver.root is this store (import_s2.py writes it); an older module keeps files/s2/gpu_drivers */
    static boolean s2Shared() {
        return dev.nxnative.android.S2.sharedGpuDrivers();
    }

    @SuppressWarnings("deprecation")
    private static SharedPreferences s2Prefs(Context c) { return c.getSharedPreferences("s2_launcher", Context.MODE_MULTI_PROCESS); }

    private static String key(String console) { return "console_gpu_driver_" + console; }
    private static String appliedKey(String console) { return key(console) + "_applied"; }

    /** A console's pick: null = its default (Switch 2: the bundled Turnip; the others: the emulator's own setting), SYSTEM, or a store folder name */
    public static String pick(Context c, String console) {
        if (S2.equals(console)) {
            SharedPreferences p = s2Prefs(c);
            if (!p.contains("gpu_driver")) return null;
            String v = p.getString("gpu_driver", "");
            return v.isEmpty() ? SYSTEM : v;
        }
        return Prefs.of(c).getString(key(console), null);
    }

    /** Sets a console's pick (null: back to its default); Dolphin, Cemu and Azahar take it at their next start */
    public static void pick(Context c, String console, String value) {
        if (Prefs.of(c).contains(sharedKey(console)) || Prefs.of(c).contains(undoneKey(console)))   // the player's own choice from here on
            Prefs.of(c).edit().remove(sharedKey(console)).remove(undoneKey(console)).commit();
        set(c, console, value);
    }

    private static void set(Context c, String console, String value) {
        if (S2.equals(console)) {
            SharedPreferences.Editor e = s2Prefs(c).edit();
            if (value == null) e.remove("gpu_driver"); else e.putString("gpu_driver", SYSTEM.equals(value) ? "" : value);
            e.commit();   // the game runs in its own process, which reads the file at its start
            return;
        }
        SharedPreferences.Editor e = Prefs.of(c).edit().remove(appliedKey(console));
        if (value == null) e.remove(key(console)); else e.putString(key(console), value);
        e.commit();
    }

    /** A driver removed from the store: every console that picked it goes to System (Switch 2 falls back by itself) */
    public static void forget(Context c, String folder) {
        for (String k : new String[] {GC, WIIU, N3DS}) if (folder.equals(pick(c, k))) pick(c, k, SYSTEM);
    }

    // ---- one driver for the other consoles too (opt-in, from Settings › GPU driver) ----

    private static String sharedKey(String console) { return "driver_shared_" + console; }   // the folder share() picked for the console
    private static String undoneKey(String console) { return "driver_unshared_" + console; }   // its pick is the SYSTEM unshare() left, not the player's
    private static String putKey(String console) { return "driver_put_" + console; }   // the pick apply() last wrote into the emulator's settings

    /** Whether a share is offered for this driver: an Adreno phone (the emulators' loaders are not known to take a Mali driver) and a driver nothing speaks against */
    public static boolean canShare(Context c, GpuDriver.Info i) {
        String gpu = GpuDriver.gpu(c);
        return i != null && gpu != null && gpu.toLowerCase(java.util.Locale.ROOT).contains("adreno") && !GpuDriver.asks(c, i) && GpuDriver.problemText(c, i) == null;
    }

    /** Whether the console's own loader is safe for a driver the player did not pick for it: Azahar's and Cemu's hook libraries still export the symbols that crashed every
     *  custom driver on Android 11 (GitHub #1; the app's own were fixed in 1.5.3), so below Android 13 those two are left out */
    public static boolean loaderFits(String console) { return android.os.Build.VERSION.SDK_INT >= 33 || !N3DS.equals(console) && !WIIU.equals(console); }

    /** DriverStore.FREE, SAME or OWN for a console and a store driver. Reads the emulator's files: call off the UI thread */
    public static int shareState(Context c, String console, String folder) {
        boolean undone = Prefs.of(c).getBoolean(undoneKey(console), false);
        return DriverStore.shareState(pick(c, console), folder, inEmulator(c, console) != null, undone, Prefs.of(c).getString(appliedKey(console), null));
    }

    /** What the emulator's own settings name now: a path (Cemu) or a content hash (Dolphin, Azahar); null for none, "?" when they cannot be read. Switch 2: null, its pick says all */
    private static String inEmulator(Context c, String console) {
        try {
            switch (console) {
                case GC: {
                    File gfx = dolphinGfx(c);
                    String lib = gfx == null || !gfx.isFile() ? null : DriverStore.iniGet(read(gfx), "Settings", "DriverLibName");
                    return lib == null || lib.isEmpty() ? null : orUnknown(DriverStore.hash(dolphinDriverDir(c)));
                }
                case N3DS: return DriverStore.isDriver(azaharDriverDir(c), META) ? orUnknown(DriverStore.hash(azaharDriverDir(c))) : null;
                case WIIU: {
                    File xml = cemuSettings(c);
                    String path = xml == null || !xml.isFile() ? null : DriverStore.xmlGet(read(xml), "custom_driver_path");
                    return path == null || path.isEmpty() ? null : path;
                }
                default: return null;
            }
        } catch (IOException | RuntimeException e) { Log.w(TAG, "GPU driver of " + label(console) + " not read: " + e); return "?"; }
    }

    private static String orUnknown(String s) { return s == null ? "?" : s; }

    /**
     * Picks a store driver for each of the consoles where the player never chose one (looked at again here); returns those that took it. The emulators' settings
     * files are not touched here: each takes the pick at its next start, one value in place (apply), as a pick on its own page. Off the UI thread
     */
    public static java.util.List<String> share(Context c, String folder, java.util.List<String> consoles) throws IOException {
        importOld(c);   // a driver from an emulator's own old folder is the player's choice there
        java.util.List<String> out = new java.util.ArrayList<>();
        if (!DriverStore.isDriver(new File(GpuDriver.root(c), folder), META)) throw new IOException(folder + " is not installed");
        for (String k : consoles) {
            if (!present(k) || !loaderFits(k) || shareState(c, k, folder) != DriverStore.FREE) continue;
            Prefs.of(c).edit().putString(sharedKey(k), folder).remove(undoneKey(k)).commit();   // first: a pick without its note could not be undone
            set(c, k, folder);
            out.add(k);
        }
        Log.i(TAG, "GPU driver " + folder + " shared with " + out);
        return out;
    }

    /** The consoles that still use a shared driver (none changed by the player since) */
    public static java.util.List<String> shared(Context c) {
        java.util.List<String> out = new java.util.ArrayList<>();
        for (String k : OTHERS) {
            String v = Prefs.of(c).getString(sharedKey(k), null);
            if (v != null && v.equals(pick(c, k))) out.add(k);
        }
        return out;
    }

    /** Takes the share back: each of those consoles is as it was before it. Off the UI thread */
    public static void unshare(Context c) {
        for (String k : shared(c)) {
            String v = Prefs.of(c).getString(sharedKey(k), null), put = Prefs.of(c).getString(putKey(k), null), now = inEmulator(c, k);
            File ours = put == null ? null : new File(GpuDriver.root(c), put);
            boolean own = now != null, mine = own && ours != null && now.equals(WIIU.equals(k) ? ours.getPath() : DriverStore.hash(ours));
            String back = DriverStore.unshared(v, v, own, mine, SYSTEM);
            SharedPreferences.Editor e = Prefs.of(c).edit().remove(sharedKey(k));
            if (back == null) e.remove(undoneKey(k)); else e.putBoolean(undoneKey(k), true);
            set(c, k, back);
            e.commit();
            Log.i(TAG, "GPU driver of " + label(k) + ": the shared one taken back" + (back == null ? "" : ", out of " + emulator(k) + " at its next start"));
        }
    }

    // ---- an emulator's start ----

    /** NxApp.attachBaseContext: in Dolphin's, Cemu's or Azahar's process, the old drivers taken in once and the console's pick applied, before the emulator
     *  reads its settings. Nothing in any other process */
    static void atStart(Application a) {
        String p = Application.getProcessName(), pkg = a.getPackageName();
        String console = p == null ? null : p.equals(pkg + ":gc") ? GC : p.equals(pkg + ":n3ds") ? N3DS
                : p.equals(pkg + ":wiiu") || p.equals(pkg + ":wiiu_emu") ? WIIU : null;
        if (console == null) return;
        try {
            importOld(a);
            apply(a, console);
        } catch (Throwable t) { Log.w(TAG, "GPU driver for " + label(console) + " not applied: " + t); }   // never keep the emulator from starting
    }

    static void apply(Context c, String console) throws IOException {
        String pick = pick(c, console), applied = Prefs.of(c).getString(appliedKey(console), null);
        String todo = DriverStore.pending(pick, applied);
        if (todo == null && WIIU.equals(console) && pick != null && restoreCemu(c, pick)) return;
        if (todo == null) {
            Log.i(TAG, "GPU driver for " + label(console) + ": " + (pick == null ? "set in " + emulator(console) : describe(c, pick) + " (applied earlier)"));
            return;
        }
        File driver = SYSTEM.equals(todo) ? null : new File(GpuDriver.root(c), todo);
        String how = "";
        if (driver != null && !DriverStore.isDriver(driver, META)) {
            Log.w(TAG, "GPU driver for " + label(console) + ": " + todo + " is no longer installed, the system driver is used");
            driver = null;
        }
        switch (console) {
            case GC: {
                File ext = dolphinDriverDir(c);
                if (driver == null) DriverStore.clear(ext); else how = linked(DriverStore.mirror(driver, ext), ext);
                File gfx = dolphinGfx(c);
                if (gfx == null) throw new IOException("no external storage for Dolphin's GFX.ini");
                String text = gfx.isFile() ? read(gfx) : "";
                write(gfx, DriverStore.iniSet(text, "Settings", "DriverLibName", driver == null ? "" : DriverStore.library(driver, META)));
                break;
            }
            case N3DS: {
                File dir = azaharDriverDir(c);
                if (driver == null) DriverStore.clear(dir); else how = linked(DriverStore.mirror(driver, dir), dir);
                break;
            }
            case WIIU: {
                File xml = cemuSettings(c);
                if (xml == null || !xml.isFile()) { Log.i(TAG, "GPU driver for Wii U: Cemu has no settings.xml yet, the pick is applied at its next start"); return; }
                String t = DriverStore.xmlSet(read(xml), "content", "custom_driver_path", driver == null ? "" : driver.getPath());
                if (t == null) throw new IOException("Cemu's settings.xml has no <content>");
                String prev = DriverStore.xmlGet(read(xml), "custom_driver_path");
                write(xml, t);
                Prefs.of(c).edit().putString(prevKey(), prev == null ? "" : prev).commit();
                if (driver != null) how = ", Cemu reads it from the store";
                break;
            }
            default: return;
        }
        Prefs.of(c).edit().putString(appliedKey(console), todo).putString(putKey(console), driver == null ? SYSTEM : todo).commit();
        Log.i(TAG, "GPU driver for " + label(console) + ": " + describe(c, driver == null ? SYSTEM : todo) + ", from the app's driver store" + how);
    }

    private static String prevKey() { return key(WIIU) + "_prev"; }

    /**
     * Cemu's menu process (:wiiu) keeps its settings in memory and writes the whole settings.xml when the player changes any of them there: one that was running
     * when the pick was applied writes the value from before it back. At each Cemu start (the game's process :wiiu_emu included, before Cemu reads the file),
     * a custom_driver_path equal to that earlier value (what the pick replaced) is taken as such a write and the pick is put back; any other value is a driver
     * picked in Cemu's own screen and stays. True when it put the pick back
     */
    private static boolean restoreCemu(Context c, String pick) throws IOException {
        String prev = Prefs.of(c).getString(prevKey(), null);
        File xml = cemuSettings(c);
        if (prev == null || xml == null || !xml.isFile()) return false;
        String want = SYSTEM.equals(pick) || !DriverStore.isDriver(new File(GpuDriver.root(c), pick), META) ? "" : new File(GpuDriver.root(c), pick).getPath();
        String text = read(xml), now = DriverStore.xmlGet(text, "custom_driver_path");
        if (now == null) now = "";
        if (now.equals(want) || !now.equals(prev)) return false;
        String t = DriverStore.xmlSet(text, "content", "custom_driver_path", want);
        if (t == null) return false;
        write(xml, t);
        Log.i(TAG, "GPU driver for Wii U: " + describe(c, pick) + " put back (Cemu's menu had written its earlier driver over it)");
        return true;
    }

    private static String linked(int copied, File into) { return copied == 0 ? ", hard-linked into " + into : ", " + copied + " files copied into " + into + " (no hard link)"; }

    /** "system" or a driver's name, version and folder, for the log */
    static String describe(Context c, String pick) {
        if (pick == null || SYSTEM.equals(pick)) return "system";
        for (GpuDriver.Info i : GpuDriver.installed(c)) if (i.dir.getName().equals(pick)) return i.label() + " (" + i.dir + ")";
        return pick + " (not installed)";
    }

    static File dolphinDriverDir(Context c) { return new File(c.getFilesDir(), "dolphin/GPUDrivers/Extracted"); }   // android/gclib: internalDolphinDir/GPUDrivers
    static File dolphinGfx(Context c) { File e = c.getExternalFilesDir(null); return e == null ? null : new File(e, "dolphin/Config/GFX.ini"); }
    static File azaharDriverDir(Context c) { return new File(c.getFilesDir(), "gpu_driver_3ds"); }   // android/3dslib: GpuDriverHelper.driverInstallationPath
    static File cemuDir(Context c) { File e = c.getExternalFilesDir(null); return e == null ? null : new File(e, "cemu"); }   // android/wiiulib: Context.internalFolder
    static File cemuSettings(Context c) { File d = cemuDir(c); return d == null ? null : new File(d, "settings.xml"); }

    // ---- the one-time import ----

    /** Off the UI thread at the launcher's start (NxApp): the old stores taken in, so the picker lists them before any emulator ran */
    static void importInBackground(Context c) {
        Context app = c.getApplicationContext();
        new Thread(() -> {
            try { importOld(app); } catch (Throwable t) { Log.w(TAG, "GPU driver import: " + t); }
        }, "driver-import").start();
    }

    /**
     * Takes the drivers of Dolphin's, Azahar's and Cemu's own folders into the store once (a copy, or none when an identical driver is there), and makes each
     * console's current driver its pick here (applied at its next start: the same bytes, now linked from the store). Under a file lock: the launcher and an
     * emulator's process may start together. A driver that fails the checks is left where it was.
     */
    static void importOld(Context c) throws IOException {
        File root = GpuDriver.root(c);
        File mark = new File(root, IMPORTED);
        if (mark.isFile()) return;
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("cannot create " + root);
        try (RandomAccessFile lf = new RandomAccessFile(new File(root, LOCK), "rw"); FileLock held = lf.getChannel().lock()) {
            if (mark.isFile()) return;
            Map<String, String> known = null;
            // Dolphin: its one driver, picked when GFX.ini names its library
            File dol = dolphinDriverDir(c);
            if (Gc.present() && DriverStore.isDriver(dol, META)) {
                known = DriverStore.byHash(root);
                String name = take(root, dol, known);
                File gfx = dolphinGfx(c);
                String lib = gfx != null && gfx.isFile() ? DriverStore.iniGet(read(gfx), "Settings", "DriverLibName") : null;
                if (name != null && lib != null && !lib.isEmpty() && Prefs.of(c).getString(key(GC), null) == null) pick(c, GC, name);
            }
            // Azahar: its one installed driver is the one it loads
            File aza = azaharDriverDir(c);
            if (N3ds.present() && DriverStore.isDriver(aza, META)) {
                if (known == null) known = DriverStore.byHash(root);
                String name = take(root, aza, known);
                if (name != null && Prefs.of(c).getString(key(N3DS), null) == null) pick(c, N3DS, name);
            }
            // Cemu: each of its drivers; the one settings.xml names is picked
            File cd = cemuDir(c);
            File[] cl = cd == null ? null : new File(cd, "customDrivers").listFiles(File::isDirectory);
            if (WiiU.present() && cl != null && cl.length > 0) {
                if (known == null) known = DriverStore.byHash(root);
                File xml = cemuSettings(c);
                String path = xml != null && xml.isFile() ? DriverStore.xmlGet(read(xml), "custom_driver_path") : null;
                for (File d : cl) {
                    if (!DriverStore.isDriver(d, META)) continue;
                    String name = take(root, d, known);
                    if (name != null && path != null && samePath(path, d) && Prefs.of(c).getString(key(WIIU), null) == null) pick(c, WIIU, name);
                }
            }
            if (!mark.createNewFile() && !mark.isFile()) Log.w(TAG, "GPU driver import: mark not written, it runs again at the next start");
        }
    }

    private static String take(File root, File src, Map<String, String> known) {
        try {
            String name = DriverStore.adopt(root, src, null, META, known);
            Log.i(TAG, "GPU driver import: " + src + " is " + name + " in the app's driver store");
            return name;
        } catch (IOException e) { Log.w(TAG, "GPU driver import: " + src + " left where it is: " + e.getMessage()); return null; }
    }

    private static boolean samePath(String path, File dir) {
        String p = path.endsWith("/") ? path.substring(0, path.length() - 1) : path;
        return p.equals(dir.getPath()) || p.equals(dir.getAbsolutePath());
    }

    /**
     * Switch 2 (S2.init, every process, before its module starts): its old store files/s2/gpu_drivers/ moved into this one once, when its module reads this one.
     * A folder whose name is free is moved (a rename, no copy), one of the same name and content is dropped (the store's copy serves), one of the same name and
     * other content takes -s2 (and its launcher's picks follow). The bundled builds keep their names, so its ThorProfile finds them.
     */
    static void importS2(Context c) {
        if (!s2Shared()) return;
        File root = GpuDriver.root(c), old = new File(new File(c.getFilesDir(), "s2"), "gpu_drivers");
        File mark = new File(root, IMPORTED_S2);
        if (mark.isFile()) return;
        try {
            if (!root.isDirectory() && !root.mkdirs()) throw new IOException("cannot create " + root);
            try (RandomAccessFile lf = new RandomAccessFile(new File(root, LOCK), "rw"); FileLock held = lf.getChannel().lock()) {
                if (mark.isFile()) return;
                Map<String, String> renames = DriverStore.moveInto(old, root, META);
                if (!renames.isEmpty()) {
                    SharedPreferences p = s2Prefs(c);
                    SharedPreferences.Editor e = p.edit();
                    for (Map.Entry<String, ?> en : p.getAll().entrySet()) {
                        String k = en.getKey();
                        if (!(en.getValue() instanceof String) || !(k.equals("gpu_driver") || k.startsWith("gpu_driver@"))) continue;
                        String v = DriverStore.renamed((String) en.getValue(), renames);
                        if (!v.equals(en.getValue())) e.putString(k, v);
                    }
                    e.commit();
                }
                if (!mark.createNewFile() && !mark.isFile()) Log.w(TAG, "Switch 2 GPU driver import: mark not written");
            }
        } catch (IOException | RuntimeException e) { Log.w(TAG, "Switch 2 GPU driver import: " + e); }
    }

    private static String read(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }

    /** Written beside, then renamed over: a start cut short never leaves half a settings file */
    private static void write(File f, String text) throws IOException {
        File dir = f.getParentFile();
        if (dir != null && !dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot create " + dir);
        File tmp = new File(dir, f.getName() + ".tdx-tmp");
        Files.write(tmp.toPath(), text.getBytes(StandardCharsets.UTF_8));
        if (!tmp.renameTo(f)) { tmp.delete(); throw new IOException("cannot replace " + f); }
    }
}
