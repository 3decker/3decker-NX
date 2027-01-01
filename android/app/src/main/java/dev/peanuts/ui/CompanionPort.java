package dev.peanuts.ui;

import android.content.Context;
import android.util.Log;

import dev.peanuts.Catalog;
import dev.peanuts.Installer;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * The companion catalog and installer (dev.peanuts.Catalog, dev.peanuts.Installer, called directly) and the catalog's names (catalog.json) kept in files/catalog-names.json for a day, so the library can name a title
 * the probe gave no name for without the network.
 */
final class CompanionPort {
    private static final long NAMES_TTL = 24L * 3600 * 1000;
    private CompanionPort() {}

    /** One catalog entry (Catalog.Item's fields; raw is the Item itself, handed back to Installer.install). date/notes/size are the release's; sha256/sha256Url: at
     * most one is set (a verifiable digest, or where to fetch one), both null means the release published no digest anywhere (dev.peanuts.ui.CompanionVersions shows
     * "unverified" for that version until it is installed once, the same word Installer.installedVerified() backs on disk) */
    static final class Item implements dev.peanuts.CompanionLines.Release {
        final String titleId, packageName, version, gameName, date, notes, sha256, sha256Url; final long size; final Object raw;
        Item(String titleId, String packageName, String version, String gameName, long size, String date, String notes, String sha256, String sha256Url, Object raw) {
            this.titleId = titleId; this.packageName = packageName; this.version = version; this.gameName = gameName; this.size = size;
            this.date = date; this.notes = notes; this.sha256 = sha256; this.sha256Url = sha256Url; this.raw = raw;
        }
        @Override public String title() { return titleId; }
        @Override public String line() { return packageName; }
        @Override public String number() { return version; }
        @Override public String day() { return date; }
    }

    /** Catalog.fetch(): every title with a companion, newest first per title (network: off the main thread); empty with an error logged */
    static List<Item> fetch() {
        List<Item> out = new ArrayList<>();
        try {
            for (Catalog.Item it : Catalog.fetch()) out.add(item(it));
        } catch (Throwable t) { Log.w("peanuts", "catalog: " + cause(t)); }
        return out;
    }

    /** Catalog.fetchVersions(): every release of every title with a companion, newest first per title (network: off the main thread); empty with an error
     * logged. errorOut[0] gets the failure's message (offline, GitHub down, a parse error, …) so a caller like CompanionVersions can show "Catalog
     * unavailable: …" instead of the misleading "No companion in the catalog" an empty-but-unexplained map gives. errorOut[0] stays null on success. */
    static Map<String, List<Item>> fetchVersions(String[] errorOut) {
        Map<String, List<Item>> out = new HashMap<>();
        try {
            for (Map.Entry<String, List<Catalog.Item>> e : Catalog.fetchVersions().entrySet()) {
                List<Item> versions = new ArrayList<>();
                for (Catalog.Item it : e.getValue()) versions.add(item(it));
                out.put(e.getKey().toString().toUpperCase(Locale.ROOT), versions);
            }
        } catch (Throwable t) {
            Throwable c = cause(t);
            Log.w("peanuts", "catalog versions: " + c);
            if (errorOut != null && errorOut.length > 0) errorOut[0] = c.getMessage() == null ? c.toString() : c.getMessage();
        }
        return out;
    }

    private static Item item(Catalog.Item it) {
        return new Item(str(it.titleId).toUpperCase(Locale.ROOT), str(it.packageName), str(it.version), str(it.gameName), it.size,
                str(it.date), str(it.notes), it.sha256, it.sha256Url, it);
    }

    /** 3DECKER-NX: the game's companion in use when it has two (or one), else its first; null without any */
    static Item forTitle(List<Item> items, LibraryScanner.Title t) { return t == null ? null : forTitle(items, t.titleId, t.companionRoot()); }

    static Item forTitle(List<Item> items, String titleId, File root) {
        List<Item> lines = dev.peanuts.CompanionLines.ofTitle(items, titleId);
        return lines.size() < 2 ? forTitle(items, titleId) : dev.peanuts.CompanionLines.pick(lines, Installer.inUse(root, dev.peanuts.CompanionLines.names(lines)), null);
    }

    /** The catalog's first entry for a title, or null */
    static Item forTitle(List<Item> items, String titleId) {
        for (Item i : items) if (i.titleId.equalsIgnoreCase(titleId)) return i;
        return null;
    }

    /** Every release of one title, newest first, else empty (network error, or no companion for this title) */
    static List<Item> forTitle(Map<String, List<Item>> versions, String titleId) {
        List<Item> l = versions.get(titleId.toUpperCase(Locale.ROOT));
        return l == null ? new ArrayList<>() : l;
    }

    /** Installer.installedVersion(root, package): the installed version, "?" for a package without installed.json, null when not installed */
    static String installedVersion(File root, String packageName) {
        if (root == null) return null;
        try {
            return Installer.installedVersion(root, packageName);
        } catch (Throwable t) { Log.w("peanuts", "installedVersion: " + cause(t)); return null; }
    }

    interface Progress { void on(String what, long done, long total); }

    /** Installer.install(item, root, cacheDir, progress, knownBuildId, ctx): downloads, verifies (sha256 - refuses outright without one, never "installs as
     * unverified"), checks the package's min_runtime against this app's runtime (refuses above it) and activates it (off the main thread); throws with the
     * reason. knownBuildId (the running game's build id, PN_BUILD_ID, when known): returns a build-id compatibility warning (null: none, or unknown) rather
     * than throwing for it - only min_runtime and the sha256 check are hard refusals. ctx (nullable): refuses with "close the game first" when this app's
     * own game process is running (Installer.gameRunning). CompanionVersions passes its Activity here; it's the one screen that can switch/remove a
     * companion while a game might actually be playing. */
    static String install(Item item, File root, File cacheDir, Progress progress, String knownBuildId, boolean anyway, Context ctx) throws IOException {
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("cannot create " + root);
        Installer.Progress p = progress == null ? null : (what, done, total) -> progress.on(String.valueOf(what), done, total);
        try {
            return Installer.install((Catalog.Item) item.raw, root, cacheDir, p, knownBuildId, anyway, ctx);
        } catch (RuntimeException e) { throw io(e); }
    }

    /** Installer.remove(root, package, ctx): ctx (nullable) refuses ("close the game first") while the game is running - see install() */
    static void remove(File root, String packageName, Context ctx) throws IOException {
        try { Installer.remove(root, packageName, ctx); } catch (RuntimeException e) { throw io(e); }
    }

    /** Installer.installedVerified(root, package): true when the installed version was checked against a publisher-provided digest, not just fingerprinted on first install */
    static boolean installedVerified(File root, String packageName) {
        if (root == null) return false;
        try {
            return Installer.installedVerified(root, packageName);
        } catch (Throwable t) { return false; }
    }

    /** Installer.localVersions(root, package): every version already on this device for a package (the active one plus archived ones), newest first */
    static List<String> localVersions(File root, String packageName) {
        List<String> out = new ArrayList<>();
        if (root == null) return out;
        try {
            for (String v : Installer.localVersions(root, packageName)) out.add(v.toString());
        } catch (Throwable t) { Log.w("peanuts", "localVersions: " + cause(t)); }
        return out;
    }

    /** Installer.activateLocalVersion(root, package, version, knownBuildId, ctx): switches to/rolls back to a version already downloaded (localVersions()),
     * no network; refuses (throws) above this app's min_runtime the same way install() does. knownBuildId - see install(); returns the same kind of advisory
     * warning, null for none/unknown. ctx (nullable): refuses ("close the game first") while the game is running. */
    static String activateLocalVersion(File root, String packageName, String version, String knownBuildId, boolean anyway, Context ctx) throws IOException {
        try { return Installer.activateLocalVersion(root, packageName, version, knownBuildId, anyway, ctx); } catch (RuntimeException e) { throw io(e); }
    }

    /** Installer.repair(root, package, ctx): completes or rolls back a swap a killed process left half-done. Called before any install/switch already, and
     * also from CompanionVersions.load()/CompanionSection so a half-done swap self-heals as soon as either screen is opened. ctx (nullable): skips entirely
     * while this app's own game process is running - the lock alone does not stop repair() from touching a package the host currently has open from a
     * parked ".old" (peanuts.c's fallback). A null ctx never skips. */
    static void repair(File root, String packageName, Context ctx) {
        if (root == null) return;
        try {
            Installer.repair(root, packageName, ctx);
        } catch (Throwable t) { Log.w("peanuts", "repair: " + cause(t)); }
    }

    /** Installer.forgetLocalVersion(root, package, version): deletes one archived (non-active) version's files, freeing storage */
    static void forgetLocalVersion(File root, String packageName, String version) throws IOException {
        try { Installer.forgetLocalVersion(root, packageName, version); } catch (RuntimeException e) { throw io(e); }
    }

    /** Catalog.compareVersions: &gt;0 when a is newer */
    static int compareVersions(String a, String b) {
        try {
            return Catalog.compareVersions(a, b);
        } catch (Throwable t) { return a.compareTo(b); }
    }

    // ---- The catalog's names (catalog.json), cached ----

    private static Map<String, String> names;

    /** Title ID → game name from the catalog's catalog.json: the cache file when fresh, else fetched (network: off the main thread); empty when neither is at hand */
    static synchronized Map<String, String> names(Context c) {
        if (names != null) return names;
        File f = new File(c.getFilesDir(), "catalog-names.json");
        Map<String, String> out = new HashMap<>();
        boolean fresh = f.isFile() && System.currentTimeMillis() - f.lastModified() < NAMES_TTL;
        String text = null;
        if (fresh) text = read(f);
        if (text == null) {
            try {
                text = Catalog.get(Catalog.NAMES);
                new JSONArray(text);   // well-formed before it is kept
                f.getParentFile().mkdirs();
                Files.write(f.toPath(), text.getBytes(StandardCharsets.UTF_8));
            } catch (Throwable t) { Log.w("peanuts", "catalog names: " + cause(t)); text = f.isFile() ? read(f) : null; }   // stale beats nothing
        }
        if (text != null) {
            try {
                JSONArray a = new JSONArray(text);
                for (int i = 0; i < a.length(); i++) { JSONObject o = a.getJSONObject(i); out.put(o.optString("titleId").toUpperCase(Locale.ROOT), o.optString("name")); }
            } catch (org.json.JSONException e) { Log.w("peanuts", "catalog names: " + e); }
        }
        names = out;
        return out;
    }

    /** Forgets the in-memory names (Refresh): the file is re-read, or re-fetched when a day old */
    static synchronized void resetNames() { names = null; }

    private static String read(File f) { try { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); } catch (IOException e) { return null; } }
    private static String str(String v) { return v == null ? "" : v; }
    /** A failure of the installer other than an IOException, as the IOException its callers show (its message, else its name) */
    private static IOException io(RuntimeException c) { return new IOException(c.getMessage() == null ? c.toString() : c.getMessage(), c); }
    private static Throwable cause(Throwable t) { return t.getCause() != null ? t.getCause() : t; }
}
