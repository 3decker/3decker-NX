package dev.nxnative.android;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

/**
 * Save backups without All files access (SaveUi): where a backup goes, a backup as one .zip written through the system picker, and a picked .zip or folder
 * unpacked for Import save…. No Android classes: SaveZipJvmTest checks it.
 * <ul>
 * <li><b>Where</b> ({@link #export}): backups go to &lt;Switch2 root&gt;/save-backups/&lt;id&gt; on shared storage (they outlive an uninstall) when the app may
 *     write there (All files access); otherwise, or when that folder is inside app storage (a game copied into the app or a .nup used where it is), Back up saves
 *     makes the verified backup in the app's own save-backups/&lt;id&gt; and exports it as a .zip to a place the user picks.</li>
 * <li><b>The zip</b>: {@code <name>.manifest.tsv} and {@code <name>/main/…}, {@code <name>/device/…}, as the backup folder and its manifest lie side by side.
 *     It is read back after it is written and every file checked against the manifest (SHA-256, size).</li>
 * <li><b>Import</b> unpacks a zip (or a folder copied from the provider) into a staging folder in app storage: an entry whose name would land outside it (an
 *     absolute path, "..", a backslash, a drive letter: zip slip) refuses the whole zip, as do more than {@link #MAX_FILES} files or {@link #MAX_BYTES} bytes.
 *     {@link #importRoot} then names what to restore from: the backup folder beside its manifest (checked against it by SaveStore.source), else the save folder
 *     (its top folder when the zip has only that one, and &lt;folder&gt;_device beside it), and a backup folder copied without its manifest (main/, device/) is laid
 *     out as a save and its device save. The restore itself is SaveStore.restore: the lock, the current save backed up first, the swap.</li>
 * </ul>
 */
final class SaveZip {
    private SaveZip() {}

    static final int MAX_FILES = 100_000;
    static final long MAX_BYTES = 4L << 30;

    // ---- Where backups go ----

    /** The app's own backups folder of a game (app storage: removed with the app) */
    static File appBackups(File appRoot, String titleId) { return new File(appRoot, "save-backups/" + titleId); }

    /** Whether Back up saves exports a zip through the picker instead of writing to the shared backups folder (see the class comment) */
    static boolean export(File shared, File appRoot, boolean writable) { return !writable || CopyPlan.inApp(appRoot, shared.getPath()); }

    /** Whether the app may write dir (or make it): dir, else its nearest existing folder above, is writable */
    static boolean writable(File dir) {
        for (File f = dir.getAbsoluteFile(); f != null; f = f.getParentFile()) if (f.exists()) return f.isDirectory() && f.canWrite();
        return false;
    }

    /** The zip's file name: save-&lt;title ID&gt;-&lt;backup name&gt;.zip */
    static String zipName(String titleId, String backupName) { return "save-" + titleId + "-" + backupName.replaceAll("[^0-9A-Za-z._-]", "_") + ".zip"; }

    // ---- Out ----

    /** The backup folder dir (with its manifest beside it, dir.getName() + MANIFEST) as one zip into out; out is not closed */
    static void write(File dir, OutputStream out) throws IOException {
        File mf = new File(dir.getParentFile(), dir.getName() + SaveStore.MANIFEST);
        if (!mf.isFile()) throw new IOException("the backup " + dir + " has no manifest");
        ZipOutputStream z = new ZipOutputStream(out);
        byte[] buf = new byte[1 << 16];
        put(z, mf.getName(), mf, buf);
        z.putNextEntry(new ZipEntry(dir.getName() + "/"));
        z.closeEntry();
        for (Map.Entry<String, File> e : PackZip.files(dir).entrySet()) put(z, dir.getName() + "/" + e.getKey(), e.getValue(), buf);
        // the folders too, so an empty folder of the save comes back
        List<String> dirs = new ArrayList<>();
        dirs(dir, "", dirs);
        for (String d : dirs) { z.putNextEntry(new ZipEntry(dir.getName() + "/" + d + "/")); z.closeEntry(); }
        z.finish();
        z.flush();
    }

    private static void dirs(File d, String rel, List<String> out) {
        File[] l = d.listFiles(File::isDirectory);
        if (l == null) return;
        for (File f : l) { String r = rel.isEmpty() ? f.getName() : rel + "/" + f.getName(); out.add(r); dirs(f, r, out); }
    }

    private static void put(ZipOutputStream z, String name, File f, byte[] buf) throws IOException {
        z.putNextEntry(new ZipEntry(name));
        try (InputStream in = new FileInputStream(f)) {
            for (int n; (n = in.read(buf)) > 0; ) z.write(buf, 0, n);
        }
        z.closeEntry();
    }

    /** A written zip read back: null when it holds the backup dir's manifest and every file it lists (SHA-256, size), else the first difference */
    static String check(InputStream zip, File dir) throws IOException {
        SaveStore.Manifest want = SaveStore.readManifest(new File(dir.getParentFile(), dir.getName() + SaveStore.MANIFEST));
        TreeMap<String, String> got = new TreeMap<>();
        String prefix = dir.getName() + "/";
        boolean manifest = false;
        End end = new End(zip);
        int entries = 0;
        ZipInputStream z = new ZipInputStream(end);
        byte[] buf = new byte[1 << 16];
        for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
            entries++;
            String n = e.getName();
            if (n.equals(dir.getName() + SaveStore.MANIFEST)) { manifest = true; continue; }
            if (!n.startsWith(prefix) || n.length() == prefix.length()) continue;
            String rel = n.substring(prefix.length());
            if (e.isDirectory()) { got.put(rel.substring(0, rel.length() - 1), "d"); continue; }
            MessageDigest h = Nup.sha256();
            long size = 0;
            for (int k; (k = z.read(buf)) > 0; ) { h.update(buf, 0, k); size += k; }
            got.put(rel, "f " + hex(h.digest()) + " " + size);
        }
        if (!end.whole(entries)) return "the end of the zip is missing";
        if (!manifest) return "the manifest is missing";
        for (Map.Entry<String, String> e : want.entries.entrySet()) {
            String v = got.get(e.getKey());
            if (v == null) return e.getKey() + " is missing";
            if (!v.equals(e.getValue())) return e.getKey() + " differs";
        }
        for (String k : got.keySet()) if (!want.entries.containsKey(k)) return k + " is extra";
        return null;
    }

    static String hex(byte[] b) {
        StringBuilder s = new StringBuilder();
        for (byte x : b) s.append(String.format(Locale.ROOT, "%02x", x & 0xff));
        return s.toString();
    }

    // ---- In ----

    /** A zip entry's name as a relative path inside the staging folder (no trailing '/'); IOException for one that would land outside it (zip slip) */
    static String safeName(String name) throws IOException {
        String bad = "the zip has an entry outside its folder (" + name + "), so nothing of it is imported";
        if (name.isEmpty() || name.indexOf('\\') >= 0 || name.startsWith("/") || name.indexOf('\0') >= 0 || name.matches("^[A-Za-z]:.*")) throw new IOException(bad);
        String n = name.endsWith("/") ? name.substring(0, name.length() - 1) : name;
        for (String s : n.split("/", -1)) if (s.isEmpty() || s.equals("..") || s.equals(".")) throw new IOException(bad);
        return n;
    }

    /** Unpacks a zip into stage (made, empty); refuses zip slip and more than MAX_FILES files or MAX_BYTES bytes. Returns the number of files */
    static int unpack(InputStream zip, File stage) throws IOException {
        if (!stage.isDirectory() && !stage.mkdirs()) throw new IOException("cannot make " + stage);
        String root = stage.getCanonicalPath() + File.separator;
        End end = new End(zip);
        ZipInputStream z = new ZipInputStream(end);
        byte[] buf = new byte[1 << 16];
        int files = 0, entries = 0;
        long bytes = 0;
        for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
            entries++;
            String rel = safeName(e.getName());
            File f = new File(stage, rel);
            if (!f.getCanonicalPath().startsWith(root)) throw new IOException("the zip has an entry outside its folder (" + e.getName() + "), so nothing of it is imported");
            if (e.isDirectory()) {
                if (!f.isDirectory() && !f.mkdirs()) throw new IOException("cannot make " + f);
                continue;
            }
            if (++files > MAX_FILES) throw new IOException("the zip has more than " + MAX_FILES + " files: it is not a save");
            File p = f.getParentFile();
            if (!p.isDirectory() && !p.mkdirs()) throw new IOException("cannot make " + p);
            if (f.exists()) throw new IOException("the zip has " + rel + " twice");
            try (OutputStream o = new FileOutputStream(f)) {
                for (int n; (n = z.read(buf)) > 0; ) {
                    bytes += n;
                    if (bytes > MAX_BYTES) throw new IOException("the zip unpacks to more than " + (MAX_BYTES >> 30) + " GiB: it is not a save");
                    o.write(buf, 0, n);
                }
            }
        }
        if (files == 0 && list(stage).isEmpty()) throw new IOException("the zip is empty");
        if (!end.whole(entries)) throw new IOException("the zip is incomplete (its end is missing), so nothing of it is imported: copy or download it again");
        return files;
    }

    /**
     * 3DECKER-NX: the zip as it is read, its last bytes kept. ZipInputStream takes the end of the file for the end of the zip, so one cut between two entries (a
     * download or a copy that stopped) was imported as a save with files missing. A whole zip ends in its end record, which counts the entries. After Asterwake
     * 6d982ff95 (Link-248)
     */
    static final class End extends FilterInputStream {
        private static final int RECORD = 22, KEEP = RECORD + 0xffff;   // the end record and its longest comment
        private final byte[] ring = new byte[KEEP];
        private long total;

        End(InputStream in) { super(in); }

        @Override public int read() throws IOException {
            byte[] b = new byte[1];
            int n;
            do n = read(b, 0, 1); while (n == 0);
            return n < 0 ? -1 : b[0] & 0xff;
        }
        @Override public int read(byte[] b, int off, int len) throws IOException {
            int n = in.read(b, off, len);
            for (int from = off + Math.max(0, n - KEEP), left = off + n - from; left > 0; ) {   // only the last KEEP bytes can matter
                int at = (int) ((total + (from - off)) % KEEP), k = Math.min(left, KEEP - at);
                System.arraycopy(b, from, ring, at, k);
                from += k;
                left -= k;
            }
            if (n > 0) total += n;
            return n;
        }
        @Override public long skip(long n) throws IOException {   // through read, so nothing passes unseen
            byte[] b = new byte[(int) Math.min(1 << 13, Math.max(1, n))];
            long done = 0;
            for (int k; done < n && (k = read(b, 0, (int) Math.min(b.length, n - done))) > 0; ) done += k;
            return done;
        }
        @Override public boolean markSupported() { return false; }

        /** Reads to the end: whether an end record is there with its whole comment and counts these entries (0xffff: a zip64 record has the count). Bytes after it are let be */
        boolean whole(int entries) throws IOException {
            byte[] b = new byte[1 << 16];
            while (read(b, 0, b.length) >= 0) { }
            int n = (int) Math.min(total, KEEP);
            byte[] t = new byte[n];
            for (int i = 0; i < n; i++) t[i] = ring[(int) ((total - n + i) % KEEP)];
            for (int i = n - RECORD; i >= 0; i--) {
                if (t[i] != 'P' || t[i + 1] != 'K' || t[i + 2] != 5 || t[i + 3] != 6 || i + RECORD + u16(t, i + 20) > n) continue;
                int count = u16(t, i + 10);
                if (count == 0xffff || count == (entries & 0xffff)) return true;
            }
            return false;
        }
        private static int u16(byte[] t, int i) { return t[i] & 0xff | (t[i + 1] & 0xff) << 8; }
    }

    private static List<File> list(File d) {
        List<File> out = new ArrayList<>();
        File[] l = d.listFiles();
        if (l != null) for (File f : l) out.add(f);
        out.sort((a, b) -> a.getName().compareTo(b.getName()));
        return out;
    }

    /**
     * What Import restores from in an unpacked staging folder (see the class comment): a backup folder beside its manifest; else the one save folder at its top
     * (with &lt;folder&gt;_device beside it); else the staging folder itself. A folder holding only main/ (and device/) is a backup copied without its manifest: it
     * is laid out as &lt;save&gt; and &lt;save&gt;_device (renames inside stage)
     */
    // 3DECKER begin: a picked folder of several backups, and a game pack picked as a save
    /**
     * The backups of a folder that holds several, newest first: Back up saves of Peanuts Native (or of this app) writes &lt;games folder&gt;/save-backups/&lt;id&gt;
     * as one &lt;stamp&gt; folder beside its &lt;stamp&gt;.manifest.tsv per backup, and that folder (or save-backups above it) is what a player picks. Looked for in
     * the staging folder and up to three folders down (a picked folder is copied in under its own name; of save-backups, the other games' folders come empty):
     * the folder named titleId when several hold backups. Empty when none holds two or more: importRoot takes one backup as before. Restored as it was, the
     * whole folder became the save, every backup a folder inside it, and the game found no save
     */
    static List<File> backups(File stage, String titleId) {
        List<File> found = new ArrayList<>();
        if (updateCopy(stage)) return found;   // importRoot refuses it
        backupsIn(stage, 0, found);
        List<File> pick = found;
        if (found.size() > 1) {
            pick = new ArrayList<>();
            for (File d : found) if (d.getName().equalsIgnoreCase(titleId)) pick.add(d);
        }
        if (pick.size() != 1) return new ArrayList<>();
        return stamps(pick.get(0));
    }
    private static void backupsIn(File d, int depth, List<File> found) {
        if (stamps(d).size() >= 2) { found.add(d); return; }
        if (depth < 3) for (File f : list(d)) if (f.isDirectory()) backupsIn(f, depth + 1, found);
    }
    /** A folder's backups (a &lt;stamp&gt; folder beside its manifest, or one named as a backup that holds main/), newest first */
    private static List<File> stamps(File in) {
        List<File> out = new ArrayList<>();
        for (File d : list(in)) {
            String n = d.getName();
            if (d.isDirectory() && (new File(in, n + SaveStore.MANIFEST).isFile() || n.matches("\\d{8}-\\d{6}.*") && new File(d, SaveStore.MAIN).isDirectory())) out.add(d);
        }
        out.sort((a, b) -> b.getName().compareTo(a.getName()));
        return out;
    }
    /**
     * from, unless it is a folder of backups: that never becomes the save (the game would find none, and Mario Kart World closed itself). One backup in it, up to
     * three folders down, is what the player means; with several, none is guessed ({@link #backups} asked first, when it knew which game's they are). After Alpine 2.0.868, GPL-3.0
     */
    private static File notBackups(File from) throws IOException {
        List<File> in = new ArrayList<>();
        allIn(from, 0, in);
        if (in.isEmpty()) return backupLayout(from);
        if (in.size() == 1) return one(in.get(0));
        throw new IOException(SEVERAL);
    }
    /** What restores a backup: its folder beside its manifest, or, copied without it, its parts laid out as a save */
    private static File one(File backup) throws IOException { return new File(backup.getParentFile(), backup.getName() + SaveStore.MANIFEST).isFile() ? backup : backupLayout(backup); }
    /** {@link #backups}' list ready to be restored from, each under its place in the list (renames inside stage) */
    static List<File> ready(List<File> backups) throws IOException { List<File> out = new ArrayList<>(); for (File b : backups) out.add(one(b)); return out; }
    static final String SEVERAL = "This folder holds several backups, not one save. Pick one backup, or the folder with this game's backups.";
    private static void allIn(File d, int depth, List<File> out) {
        List<File> here = stamps(d);
        out.addAll(here);
        if (depth < 3 && here.isEmpty()) for (File f : list(d)) if (f.isDirectory()) allIn(f, depth + 1, out);
    }

    /** "yyyyMMdd-HHmmss[-before-restore]" as "2026-12-16 16:32" (with "before a restore"), else the folder's name */
    static String backupLabel(File backup) {
        String n = backup.getName().replaceFirst("\\.save$", "");   // (laid out by one)
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("(\\d{4})(\\d{2})(\\d{2})-(\\d{2})(\\d{2})(\\d{2})(" + java.util.regex.Pattern.quote(SaveStore.BEFORE_RESTORE) + ")?").matcher(n);
        if (!m.matches()) return n;
        return m.group(1) + "-" + m.group(2) + "-" + m.group(3) + " " + m.group(4) + ":" + m.group(5) + (m.group(7) != null ? " (before a restore)" : "");
    }

    /**
     * Whether what was picked is a game pack (Export pack… of this app or of Peanuts Native: peanuts-pack-&lt;id&gt;-&lt;version&gt;.zip), not a save: its pack.tsv,
     * a rewritten module (main.patched.bin) or its kit (kit/profile.bin), at the top or two folders down. A pack restored as a save hid the save from the game
     */
    static boolean pack(File stage) { return pack(stage, 0); }
    private static boolean pack(File d, int depth) {
        for (File f : list(d)) {
            String n = f.getName();
            if (f.isFile() && (n.equals("pack.tsv") || n.equals("main.patched.bin"))) return true;
            if (f.isDirectory() && n.equals("kit") && new File(f, "profile.bin").isFile()) return true;
            if (f.isDirectory() && depth < 2 && pack(f, depth + 1)) return true;
        }
        return false;
    }
    // 3DECKER end

    // 3DECKER-NX begin: what holds the saves of many games is never one game's save. Restored whole, it took the save's place and the game found none
    /** What to say of {@link #updateCopy}, the game's folder and the console's in its {} (dev.peanuts.ui.Lang's table, on both sides) */
    static final String UPDATE_COPY = "This is the copy the app makes before an update. It holds the saves of many games, so it cannot be imported whole. Nothing was changed. "
            + "Unpack the .zip with a file manager. Then choose Import save › A save folder, and pick the folder {} inside the folder {}.";
    /** What to say of a .zip or folder with the saves of several games ({@link #games}), the game's folder in its {} */
    static final String GAMES = "This holds the saves of more than one game, so it cannot be imported whole. Nothing was changed. If it is a .zip, unpack it with a file manager. "
            + "Then choose Import save › A save folder, and pick only this game's folder ({}).";

    /** The folders at the top of the copy made before an update, each with the ones right under it (UpdateSavesUi.sources; test_android_updatesaves.py compares them) */
    private static final String[][] COPY = {{"switch", "saves", "private-save", "folders"}, {"switch2", "saves", "save", "private-saves", "folders", "beside"},
            {"dolphin", "GC", "Triforce", "Wii", "GBA", "StateSaves"}, {"cemu", "mlc01"}};
    private static final String[] COPY_CONSOLES = {"gba", "nds", "n64", "nes", "snes", "sega", "ps1", "dc", "psp", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"};
    private static final String[] COPY_CONSOLE = {"saves", "states", "resume", "system"};

    /** Whether what was picked is the copy of every save the app makes before an update, known by its folders, not its name; also one inside folders of its own (unpacked, or zipped again) */
    static boolean updateCopy(File stage) {
        File d = stage;
        for (int i = 0; i < 4; i++) {
            for (String[] top : COPY) for (int k = 1; k < top.length; k++) if (new File(d, top[0] + "/" + top[k]).isDirectory()) return true;
            for (String c : COPY_CONSOLES) for (String k : COPY_CONSOLE) if (new File(d, c + "/" + k).isDirectory()) return true;
            List<File> l = list(d);
            if (l.size() != 1 || !l.get(0).isDirectory()) return false;
            d = l.get(0);
        }
        return false;
    }

    /**
     * How many games have a folder named by their title ID in what was picked (a game's device save and its other users' saves are that game's); inside such a folder nothing is
     * looked at. This game's own save folder picked itself (app, card: the title IDs its save goes by; also another user's) is one game: folders named like other games in it are
     * its data. Another game's, and a device save, are counted by what they hold
     */
    static int games(File from, String app, String card) {
        if (own(from.getName(), app, card)) return 1;
        java.util.Set<String> ids = new java.util.HashSet<>();
        games(from, 0, ids);
        return ids.size();
    }
    /** Whether a save folder's name is this game's: one of its title IDs, with _user_ and the user's ID for another user's save */
    private static boolean own(String name, String app, String card) {
        for (String id : new String[] {app, card}) if (name.matches("(?i)" + java.util.regex.Pattern.quote(id) + USER)) return true;
        return false;
    }
    private static final String USER = "(_user_[0-9a-f]{32})?";
    /**
     * Whether from ({@link #importRoot}'s or {@link #ready}'s answer) is a backup this app made of this game's save: one save, whatever folders are in it, where {@link #games}
     * counts them. Told by what the app wrote, never by the .zip's name: the save folder in its manifest is named by the game's title ID, or is the one the game plays from
     * (save; a folder the player picked has any name); when it says neither this game nor another, or the backup was copied without its manifest (laid out by backupLayout), by
     * the folder it is in, save-backups/&lt;title ID&gt;. The restore then checks every file against the manifest (SaveStore.source)
     */
    static boolean backupOf(File from, File save, String app, String card) {
        File in = from.getAbsoluteFile().getParentFile(), mf = new File(in, from.getName() + SaveStore.MANIFEST);
        if (mf.isFile()) {
            String source;
            try { source = SaveStore.readManifest(mf).source; } catch (IOException | RuntimeException e) { return false; }
            String n = new File(source).getName();
            if (own(n, app, card) || save != null && source.matches(java.util.regex.Pattern.quote(save.getAbsolutePath()) + USER)) return true;
            return !n.toUpperCase(Locale.ROOT).matches(GAME) && own(in.getName(), app, card);
        }
        String n = from.getName().replaceFirst("\\.save$", "");
        return !n.equals(from.getName()) && new File(in, n).isDirectory() && (own(n, app, card) || own(in.getName(), app, card));   // both there: laid out by the app
    }
    private static final String GAME = "0[14]00[0-9A-F]{12}(_DEVICE|_USER_.*)?";
    private static void games(File d, int depth, java.util.Set<String> ids) {
        for (File f : list(d)) {
            if (!f.isDirectory()) continue;
            String n = f.getName().toUpperCase(Locale.ROOT);
            if (n.matches(GAME)) ids.add(n.substring(0, 16));
            else if (depth < 7) games(f, depth + 1, ids);
        }
    }
    // 3DECKER-NX end

    static File importRoot(File stage) throws IOException {
        if (updateCopy(stage)) throw new IOException(UPDATE_COPY);
        List<File> top = list(stage);
        List<File> manifests = new ArrayList<>(), dirs = new ArrayList<>();
        for (File f : top) {
            if (f.isFile() && f.getName().endsWith(SaveStore.MANIFEST)) manifests.add(f);
            if (f.isDirectory()) dirs.add(f);
        }
        if (manifests.size() == 1) {
            String n = manifests.get(0).getName();
            File d = new File(stage, n.substring(0, n.length() - SaveStore.MANIFEST.length()));
            if (d.isDirectory()) return d;
        }
        File from = stage;
        if (top.size() == 1 && dirs.size() == 1) from = dirs.get(0);
        else if (top.size() == 2 && dirs.size() == 2 && dirs.get(1).getName().equals(dirs.get(0).getName() + SaveStore.DEVICE_SUFFIX)) from = dirs.get(0);
        return notBackups(from);
    }

    /** A folder with only main/ (and device/): its parts moved out beside it as a save and its device save; anything else as it is */
    private static File backupLayout(File from) throws IOException {
        List<File> l = list(from);
        boolean main = false, other = false;
        for (File f : l) {
            if (f.isDirectory() && f.getName().equals(SaveStore.MAIN)) main = true;
            else if (!(f.isDirectory() && f.getName().equals(SaveStore.DEVICE))) other = true;
        }
        if (!main || other) return from;
        File save = new File(from.getParentFile(), from.getName() + ".save"), dev = SaveStore.device(save);
        if (save.exists() || dev.exists()) throw new IOException("cannot lay out " + from);
        if (!new File(from, SaveStore.MAIN).renameTo(save)) throw new IOException("cannot move " + new File(from, SaveStore.MAIN));
        File d = new File(from, SaveStore.DEVICE);
        if (d.isDirectory() && !d.renameTo(dev)) throw new IOException("cannot move " + d);
        return save;
    }
}
