package dev.nxnative.android;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 3DECKER-NX: the app's one GPU driver store, files/gpu_drivers/ (GpuDriver.root), shared by every console (ConsoleDrivers): Switch 1 and Switch 2 load a
 * driver from it by path, Wii U's Cemu is given the path, GameCube/Wii's Dolphin and 3DS's Azahar get the picked driver hard-linked (a copy where a link
 * cannot be made) into the one folder each of them loads from. No Android classes: DriverStoreJvmTest (dm/tools/tests/test_android_driver_store.py) runs it on
 * the JVM. What is here:
 * <ul>
 * <li>hash: a driver folder's content (its files' names and bytes; dot files such as a bundled stamp left out), so an import finds a copy already there.</li>
 * <li>adopt: a folder from an old per-console store taken in once, through DriverZip.importFolder's checks, or matched to an identical driver already in.</li>
 * <li>mirror and clear: the picked driver put into, or taken out of, an emulator's own driver folder.</li>
 * <li>iniSet/iniGet (Dolphin's GFX.ini) and xmlSet/xmlGet (Cemu's settings.xml): one value changed in place, the rest of the file as it was.</li>
 * </ul>
 */
final class DriverStore {
    private DriverStore() {}

    /** A driver folder's content: SHA-256 over its regular files, sorted by name (name, size, bytes); dot files left out. Null when it cannot be read */
    static String hash(File dir) {
        File[] l = dir.listFiles(f -> f.isFile() && !f.getName().startsWith("."));
        if (l == null) return null;
        Arrays.sort(l);
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] b = new byte[1 << 16];
            for (File f : l) {
                md.update(f.getName().getBytes(java.nio.charset.StandardCharsets.UTF_8));
                md.update((byte) 0);
                md.update(Long.toString(f.length()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
                md.update((byte) 0);
                try (InputStream in = new FileInputStream(f)) { for (int k; (k = in.read(b)) > 0; ) md.update(b, 0, k); }
            }
            StringBuilder s = new StringBuilder();
            for (byte x : md.digest()) s.append(String.format("%02x", x & 0xff));
            return s.toString();
        } catch (IOException | NoSuchAlgorithmException e) { return null; }
    }

    /** The store's drivers (folders not starting with "."), by content hash; the first folder of each content wins */
    static Map<String, String> byHash(File root) {
        Map<String, String> out = new LinkedHashMap<>();
        File[] l = root.listFiles(d -> d.isDirectory() && !d.getName().startsWith("."));
        if (l == null) return out;
        Arrays.sort(l);
        for (File d : l) {
            String h = hash(d);
            if (h != null) out.putIfAbsent(h, d.getName());
        }
        return out;
    }

    /**
     * Takes a driver folder into the store once: the name of the store's identical driver when it has one (nothing is copied), else of the copy made through
     * DriverZip.importFolder (preferredName, or -2, -3, … when taken by another driver). Leaves src as it is. Throws when src is not a driver (no meta.json,
     * no library) or cannot be copied.
     */
    static String adopt(File root, File src, String preferredName, DriverZip.MetaReader meta, Map<String, String> known) throws IOException {
        String h = hash(src);
        if (h == null) throw new IOException("cannot read " + src);
        String same = known.get(h);
        if (same != null && new File(root, same).isDirectory()) return same;
        File dir = DriverZip.importFolder(root, src, preferredName, meta);
        known.put(h, dir.getName());
        return dir.getName();
    }

    /** Whether a folder holds a driver: meta.json naming a library that is there */
    static boolean isDriver(File dir, DriverZip.MetaReader meta) {
        byte[] mj = DriverZip.readMeta(new File(dir, "meta.json"));
        String[] m = mj == null ? null : meta.read(mj);
        return m != null && m[1] != null && !m[1].isEmpty() && !m[1].contains("/") && new File(dir, m[1]).isFile();
    }

    /** meta.json's libraryName in a driver folder, "" when none */
    static String library(File dir, DriverZip.MetaReader meta) {
        byte[] mj = DriverZip.readMeta(new File(dir, "meta.json"));
        String[] m = mj == null ? null : meta.read(mj);
        return m == null || m[1] == null ? "" : m[1];
    }

    /** Empties a folder (its files and folders), keeping the folder itself */
    static void clear(File target) {
        File[] l = target.listFiles();
        if (l != null) for (File f : l) DriverZip.deleteTree(f);
    }

    /**
     * Puts a store driver into an emulator's own folder: target emptied, then each of the driver's files hard-linked there (the same bytes on disk, no copy;
     * deleting the link leaves the store's file), copied when a link cannot be made (another file system). Returns the number of files copied rather than
     * linked. Throws when a file can be neither, leaving target empty.
     */
    static int mirror(File driver, File target) throws IOException {
        if (!target.isDirectory() && !target.mkdirs()) throw new IOException("cannot create " + target);
        clear(target);
        File[] l = driver.listFiles(f -> f.isFile() && !f.getName().startsWith("."));
        if (l == null) throw new IOException("cannot read " + driver);
        int copied = 0;
        try {
            for (File f : l) {
                File to = new File(target, f.getName());
                try { Files.createLink(to.toPath(), f.toPath()); }
                catch (IOException | UnsupportedOperationException | SecurityException e) { Files.copy(f.toPath(), to.toPath()); copied++; }
            }
        } catch (IOException e) { clear(target); throw e; }
        return copied;
    }

    /** Moves each driver folder of old into root (ConsoleDrivers.importS2: a free name moved, the same name and content dropped, the same name and other content as <name>-s2); returns old name → new name for the renamed ones */
    static Map<String, String> moveInto(File old, File root, DriverZip.MetaReader meta) throws IOException {
        Map<String, String> renames = new java.util.HashMap<>();
        File[] l = old.listFiles(d -> d.isDirectory() && !d.getName().startsWith("."));
        if (l == null) return renames;
        for (File d : l) {
            if (!isDriver(d, meta)) continue;
            File to = new File(root, d.getName());
            if (to.exists()) {
                String a = hash(d), b = hash(to);
                if (a != null && a.equals(b)) {
                    File stamp = new File(d, ".bundled"), stampTo = new File(to, ".bundled");
                    if (stamp.isFile() && !stampTo.exists()) Files.copy(stamp.toPath(), stampTo.toPath());
                    DriverZip.deleteTree(d);
                    continue;
                }
                String base = d.getName() + "-s2", name = base;
                for (int k = 2; new File(root, name).exists(); k++) name = base + "-" + k;
                to = new File(root, name);
                renames.put(d.getName(), name);
            }
            if (!d.renameTo(to)) {   // another file system: copied through the checks, then the old copy goes
                File got = DriverZip.importFolder(root, d, to.getName(), meta);
                if (!got.getName().equals(d.getName())) renames.put(d.getName(), got.getName());
                File stamp = new File(d, ".bundled");
                if (stamp.isFile()) Files.copy(stamp.toPath(), new File(got, ".bundled").toPath());
                DriverZip.deleteTree(d);
            }
        }
        return renames;
    }

    // ---- Dolphin's GFX.ini ----

    /** key's value in [section] of an INI text, null when absent */
    static String iniGet(String text, String section, String key) {
        boolean in = false;
        for (String line : text.split("\r?\n", -1)) {
            String t = line.trim();
            if (t.startsWith("[") && t.endsWith("]")) { in = t.substring(1, t.length() - 1).trim().equals(section); continue; }
            if (!in) continue;
            int eq = t.indexOf('=');
            if (eq > 0 && t.substring(0, eq).trim().equals(key)) return t.substring(eq + 1).trim();
        }
        return null;
    }

    /** The INI text with key = value in [section]: the line replaced where it is, else added at the end of the section, else a new section at the end */
    static String iniSet(String text, String section, String key, String value) {
        String nl = text.contains("\r\n") ? "\r\n" : "\n";
        String[] lines = text.isEmpty() ? new String[0] : text.split("\r?\n", -1);
        StringBuilder out = new StringBuilder();
        boolean in = false, done = false, seen = false;
        int n = lines.length;
        if (n > 0 && lines[n - 1].isEmpty()) n--;   // the final line break
        for (int i = 0; i < n; i++) {
            String line = lines[i], t = line.trim();
            if (t.startsWith("[") && t.endsWith("]")) {
                if (in && !done) { out.append(key).append(" = ").append(value).append(nl); done = true; }
                in = t.substring(1, t.length() - 1).trim().equals(section);
                seen |= in;
            } else if (in && !done) {
                int eq = t.indexOf('=');
                if (eq > 0 && t.substring(0, eq).trim().equals(key)) { out.append(key).append(" = ").append(value).append(nl); done = true; continue; }
            }
            out.append(line).append(nl);
        }
        if (!done) {
            if (!seen) out.append('[').append(section).append(']').append(nl);
            out.append(key).append(" = ").append(value).append(nl);
        }
        return out.toString();
    }

    // ---- Cemu's settings.xml ----

    /** The text of &lt;tag&gt; in an XML text (unescaped), "" for an empty element, null when absent */
    static String xmlGet(String text, String tag) {
        if (text.contains("<" + tag + "/>") || text.contains("<" + tag + " />")) return "";
        int a = text.indexOf("<" + tag + ">");
        if (a < 0) return null;
        int b = text.indexOf("</" + tag + ">", a);
        if (b < 0) return null;
        return unescape(text.substring(a + tag.length() + 2, b));
    }

    /** The XML text with &lt;tag&gt;value&lt;/tag&gt;: the element replaced where it is, else added before &lt;/root&gt;; null when there is no &lt;/root&gt; */
    static String xmlSet(String text, String root, String tag, String value) {
        String el = "<" + tag + ">" + escape(value) + "</" + tag + ">";
        for (String empty : new String[] {"<" + tag + "/>", "<" + tag + " />"}) {
            int e = text.indexOf(empty);
            if (e >= 0) return text.substring(0, e) + el + text.substring(e + empty.length());
        }
        int a = text.indexOf("<" + tag + ">");
        if (a >= 0) {
            int b = text.indexOf("</" + tag + ">", a);
            if (b >= 0) return text.substring(0, a) + el + text.substring(b + tag.length() + 3);
        }
        int end = text.lastIndexOf("</" + root + ">");
        if (end < 0) return null;
        int lineStart = text.lastIndexOf('\n', end - 1) + 1;
        String nl = text.contains("\r\n") ? "\r\n" : "\n";
        if (text.substring(lineStart, end).trim().isEmpty()) return text.substring(0, lineStart) + "    " + el + nl + text.substring(lineStart);   // </root> on its own line
        return text.substring(0, end) + el + text.substring(end);
    }

    static String escape(String s) { return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;"); }
    static String unescape(String s) { return s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"").replace("&apos;", "'").replace("&amp;", "&"); }

    // ---- a console's pick ----

    /** What to apply at an emulator's start: the console's pick when it differs from what was last applied (a pick made in the emulator's own screens since
     *  stays until the player picks again here), else null. Null pick: the emulator's own setting, never touched */
    static String pending(String pick, String applied) { return pick != null && !pick.equals(applied) ? pick : null; }

    // ---- one driver for the other consoles too (ConsoleDrivers.share, unshare) ----

    static final int FREE = 0, SAME = 1, OWN = 2;

    /**
     * Whether a console may take a driver shared from another one: FREE only when the player never chose one for it, here or in the emulator's own screen.
     * pick: the console's pick; own: the emulator's settings name a driver (or could not be read); undone: pick is the SYSTEM an undo left; applied: the pick the
     * emulator last took (an undo it has not taken yet: what its settings name is the shared driver, not the player's)
     */
    static int shareState(String pick, String folder, boolean own, boolean undone, String applied) {
        if (folder.equals(pick)) return SAME;
        if (pick == null) return own ? OWN : FREE;
        return undone && (!own || !pick.equals(applied)) ? FREE : OWN;
    }

    /**
     * A console's pick after an undo. shared: the driver the share picked; own, put: the emulator's settings name a driver, and it is the one the app put there. The pick
     * as it is when the player has changed it since; system to take the app's driver out of the emulator; else null (as before: the emulator's own setting)
     */
    static String unshared(String pick, String shared, boolean own, boolean put, String system) {
        if (!shared.equals(pick)) return pick;
        return own && put ? system : null;
    }

    /** A per-game or app-wide pick value after an import renamed folders: the new name, or the value as it was */
    static String renamed(String value, Map<String, String> renames) {
        String r = value == null ? null : renames.get(value);
        return r != null ? r : value;
    }
}
