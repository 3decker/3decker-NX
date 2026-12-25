package dev.nxnative.android;
// 3DECKER-NX: new file. The save backup before an in-app update installs, the idea ported from BananaNative's UpdateBackup ("Back up saves automatically
// before in-app updates"; MIT, copyright seedds, Swap2-Native contributors, EddizEge). Here it is one .zip of every console's save folders, in app storage.

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * Before an in-app update installs (UpdateSavesUi, from the update page's Install), every save folder the app keeps (Switch 1, Switch 2, GameCube and Wii,
 * Wii U) goes into one .zip, {@code <app storage>/backups/saves-<version>-<yyyyMMdd-HHmmss>.zip}. An update keeps app storage, so the .zip is there after it;
 * only the newest {@link #KEEP} stay. Saves over {@link #CAP} are not zipped (the player is told). No Android classes: android/app/src/jvmtest's
 * UpdateSavesJvmTest runs it (dm/tools/tests/test_android_updatesaves.py). Only reads the saves; writes the .zip through a .part file
 */
final class UpdateSaves {
    private UpdateSaves() {}

    static final int KEEP = 3;
    static final long CAP = 2L << 30;   // 2 GiB
    static final String PREFIX = "saves-", ZIP = ".zip";

    /** A folder to back up, under prefix (ends with /) in the .zip */
    static final class Source {
        final String prefix;
        final File dir;
        Source(String prefix, File dir) { this.prefix = prefix; this.dir = dir; }
    }

    enum Outcome { DONE, EMPTY, TOO_BIG, FAILED }

    static final class Result {
        final Outcome outcome;
        final File zip;      // DONE
        final long bytes;    // the saves' size
        final int files;
        final String detail; // FAILED: the reason
        Result(Outcome o, File zip, long bytes, int files, String detail) { this.outcome = o; this.zip = zip; this.bytes = bytes; this.files = files; this.detail = detail; }
    }

    interface Progress { void at(long done, long total); }

    /** saves-&lt;version&gt;-&lt;stamp&gt;.zip; a version's odd characters become _ */
    static String name(String version, String stamp) {
        String v = version == null || version.isEmpty() ? "unknown" : version.replaceAll("[^A-Za-z0-9._-]", "_");
        return PREFIX + v + "-" + stamp + ZIP;
    }

    /** The stamp of one of these backups' names (yyyyMMdd-HHmmss), null when it is not one */
    static String stamp(String name) {
        if (name == null || !name.startsWith(PREFIX) || !name.endsWith(ZIP)) return null;
        String s = name.substring(0, name.length() - ZIP.length());
        if (s.length() < PREFIX.length() + 16) return null;
        String t = s.substring(s.length() - 15);
        return s.charAt(s.length() - 16) == '-' && t.matches("\\d{8}-\\d{6}") ? t : null;
    }

    /** The backups in dir, newest first */
    static List<File> list(File dir) {
        File[] fs = dir == null ? null : dir.listFiles((d, n) -> stamp(n) != null);
        List<File> l = new ArrayList<>(fs == null ? new ArrayList<>() : Arrays.asList(fs));
        l.sort((a, b) -> {
            int c = stamp(b.getName()).compareTo(stamp(a.getName()));
            return c != 0 ? c : b.getName().compareTo(a.getName());
        });
        return l;
    }

    /** The backups past the newest keep: the ones to delete */
    static List<File> extra(File dir, int keep) {
        List<File> l = list(dir);
        return l.size() <= keep ? new ArrayList<>() : new ArrayList<>(l.subList(keep, l.size()));
    }

    /** Bytes and files of the sources (symbolic links not followed); [0] bytes, [1] files */
    static long[] size(List<Source> sources) {
        long[] r = new long[2];
        for (Source s : sources) size(s.dir, r);
        return r;
    }

    private static void size(File d, long[] r) {
        File[] l = d == null ? null : d.listFiles();
        if (l == null) return;
        for (File f : l) {
            if (Files.isSymbolicLink(f.toPath())) continue;
            if (f.isDirectory()) size(f, r);
            else { r[0] += f.length(); r[1]++; }
        }
    }

    /** Zips the sources into dir/name(version, stamp), then keeps the newest KEEP; cap: the most bytes zipped */
    static Result run(List<Source> sources, File dir, String version, String stamp, long cap, Progress p) {
        long[] sz = size(sources);
        if (sz[1] == 0) return new Result(Outcome.EMPTY, null, 0, 0, null);
        if (sz[0] > cap) return new Result(Outcome.TOO_BIG, null, sz[0], (int) sz[1], null);
        File out = new File(dir, name(version, stamp)), part = new File(dir, out.getName() + ".part");
        try {
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot make " + dir);
            // a copy Android ended in the middle (up to CAP bytes): no list shows it, so nothing would ever delete it
            File[] cut = dir.listFiles((d, n) -> n.endsWith(".part") && stamp(n.substring(0, n.length() - 5)) != null);
            if (cut != null) for (File f : cut) f.delete();
            long[] done = new long[2];
            try (ZipOutputStream z = new ZipOutputStream(new FileOutputStream(part))) {
                byte[] buf = new byte[1 << 16];
                for (Source s : sources) if (s.dir.isDirectory()) put(z, s.prefix, s.dir, buf, done, sz[0], p);
                z.finish();
            }
            if (out.exists() && !out.delete() || !part.renameTo(out)) throw new IOException("cannot name " + out);
            for (File f : extra(dir, KEEP)) if (!f.delete()) f.deleteOnExit();
            return new Result(Outcome.DONE, out, sz[0], (int) done[0], null);
        } catch (IOException | RuntimeException e) {
            if (part.exists() && !part.delete()) part.deleteOnExit();
            return new Result(Outcome.FAILED, null, sz[0], (int) sz[1], e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName());
        }
    }

    private static void put(ZipOutputStream z, String prefix, File dir, byte[] buf, long[] done, long total, Progress p) throws IOException {
        z.putNextEntry(new ZipEntry(prefix));
        z.closeEntry();
        File[] l = dir.listFiles();
        if (l == null) throw new IOException("cannot list " + dir);   // never a backup that says it is whole and is not
        Arrays.sort(l);
        for (File f : l) {
            if (Files.isSymbolicLink(f.toPath())) continue;
            if (f.isDirectory()) { put(z, prefix + f.getName() + "/", f, buf, done, total, p); continue; }
            ZipEntry e = new ZipEntry(prefix + f.getName());
            e.setTime(f.lastModified());
            z.putNextEntry(e);
            try (InputStream in = new FileInputStream(f)) {
                for (int n; (n = in.read(buf)) > 0; ) { z.write(buf, 0, n); done[1] += n; }
            }
            z.closeEntry();
            done[0]++;
            if (p != null) p.at(done[1], total);
        }
    }

    /** "1.2 GB" etc., as SaveStore.size */
    static String size(long b) {
        if (b < 1 << 20) return String.format(Locale.ROOT, "%.1f KB", b / 1024.0);
        if (b < 1L << 30) return String.format(Locale.ROOT, "%.1f MB", b / 1048576.0);
        return String.format(Locale.ROOT, "%.2f GB", b / 1073741824.0);
    }
}
