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
import java.util.function.Predicate;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

/**
 * Before an in-app update installs (UpdateSavesUi, from the update page's Install), every save folder the app keeps (Switch 1, Switch 2, GameCube and Wii,
 * Wii U) goes into one .zip, {@code <app storage>/backups/saves-<version>-<yyyyMMdd-HHmmss>.zip}. An update keeps app storage, so the .zip is there after it;
 * only the newest {@link #KEEP} stay, fewer when they are large ({@link #ALL}), and the last one with saves a later copy had to leave out ({@link #only}). A console whose saves are over {@link #CAP} is left out of it, or only its save states, and the others go in (the player is told). No Android classes: android/app/src/jvmtest's
 * UpdateSavesJvmTest runs it (dm/tools/tests/test_android_updatesaves.py). Only reads the saves; writes the .zip through a .part file
 */
final class UpdateSaves {
    private UpdateSaves() {}

    static final int KEEP = 3;
    static final long CAP = 2L << 30;   // 2 GiB
    static final long SMALL = 64L << 20;   // a copy up to this goes in however little room the update finds after it
    static final long ALL = 4L << 30;   // the most the kept copies take together; the newest stays whatever its size
    static final String PREFIX = "saves-", ZIP = ".zip";
    private static final String LOCK = ".lock";

    private static final Pattern STATES = Pattern.compile("[^/]+/(states|resume|StateSaves)/");

    /** A folder to back up, under prefix (ends with /) in the .zip; or a journal's file, under its name there */
    static final class Source {
        final String prefix;
        final File dir;
        final Pattern leave;   // folders in it that are no saves, by their path from dir ("a/b"); null: none
        Source(String prefix, File dir) { this(prefix, dir, null); }
        Source(String prefix, File dir, Pattern leave) { this.prefix = prefix; this.dir = dir; this.leave = leave; }

        /** The console it is of: the .zip's folder */
        String console() { return prefix.substring(0, prefix.indexOf('/')); }
        /** Save states, which can be made again by playing, and can be far larger than the saves */
        boolean states() { return STATES.matcher(prefix).lookingAt(); }
        private boolean left(String path) { return leave != null && leave.matcher(path).matches(); }
    }

    /**
     * Xbox 360's content folder (Xenia's content_manager.cc: user/title/type/package): title updates, add-ons and whole games are downloads, not saves, and can be many GB.
     * What another type holds goes in: saved games, profiles and the rest
     */
    static final Pattern X360_DOWNLOADS = Pattern.compile("[^/]+/[^/]+/(00000002|000B0000|000D0000|00004000|00005000|00007000|(?!000)[0-9A-F]{8})", Pattern.CASE_INSENSITIVE);

    /** Saves that are not in the .zip: one console's, or only its save states */
    static final class Left {
        final String console;
        final boolean states, room;   // room: they would have fitted in CAP, but the phone has no room
        final long bytes;
        Left(String console, boolean states, long bytes, boolean room) { this.console = console; this.states = states; this.bytes = bytes; this.room = room; }
    }

    enum Outcome { DONE, EMPTY, TOO_BIG, FAILED }

    static final class Result {
        final Outcome outcome;
        final File zip;      // DONE
        final long bytes;    // the saves' size
        final int files;
        final String detail; // FAILED: the reason
        final List<Left> left = new ArrayList<>();   // DONE: what did not go in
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
        List<File> l = real(dir);
        return l.size() <= keep ? new ArrayList<>() : new ArrayList<>(l.subList(keep, l.size()));
    }

    /**
     * The same, and those with which the kept ones pass all bytes together; never the newest. Choosing consoles makes a copy at every change: when the kept ones are all of one version,
     * the last of them gives its place to the newest from before that version
     */
    static List<File> extra(File dir, int keep, long all) {
        List<File> l = real(dir);
        int n = 0;
        long sum = 0;
        while (n < l.size() && n < keep && (sum + l.get(n).length() <= all || n == 0)) sum += l.get(n++).length();
        List<File> out = new ArrayList<>(l.subList(n, l.size()));
        if (n < 2) return out;
        for (File f : l.subList(0, n)) if (!version(f).equals(version(l.get(0)))) return out;
        for (File f : l.subList(n, l.size())) if (!version(f).equals(version(l.get(0)))) {
            if (sum - l.get(n - 1).length() + f.length() <= all) { out.remove(f); out.add(0, l.get(n - 1)); }
            break;
        }
        return out;
    }

    /**
     * For what is left out of a copy, the newest earlier copy that has it: it stays besides the kept ones, whatever its size, until a copy has those saves again, for it may be the only one.
     * The same for a console with no save in newest at all: they may have been lost. So at most one copy more for each console or folder that newest lacks, and mostly one for all of them.
     * Known limit: Dolphin writes files of its own among GameCube's and Wii's saves once it has been opened (Wii/shared2/sys/SYSCONF, GC/SRAM.raw), so "dolphin" then never counts as having none.
     * newest: the copy just made; away: how the names in the .zip begin of each picked save folder that is out of reach
     */
    static List<File> only(File dir, File newest, List<Left> left, List<String> away) {
        List<Predicate<String>> saves = new ArrayList<>();
        for (Left l : left) saves.add(n -> n.startsWith(l.console + "/") && STATES.matcher(n).lookingAt() == l.states);
        for (String a : away) saves.add(n -> n.startsWith(a));
        List<File> out = new ArrayList<>();
        java.util.Map<File, List<String>> in = new java.util.LinkedHashMap<>();   // newest first
        for (File f : list(dir)) if (!f.equals(newest)) { List<String> l = files(f); if (l != null) in.put(f, l); }
        List<String> now = files(newest);
        java.util.Set<String> has = consoles(now == null ? new ArrayList<>() : now), lost = new java.util.TreeSet<>();
        for (List<String> l : in.values()) lost.addAll(consoles(l));
        lost.removeAll(has);
        for (String c : lost) saves.add(n -> of(n, c));
        for (Predicate<String> s : saves) for (File f : in.keySet()) if (in.get(f).stream().anyMatch(s)) { if (!out.contains(f)) out.add(f); break; }
        return out;
    }

    /** Whether a file in a .zip is of this console's saves, its save states apart: those can be made again */
    private static boolean of(String name, String console) { return name.startsWith(console + "/") && !STATES.matcher(name).lookingAt(); }
    /** The consoles with a save among these files */
    private static java.util.Set<String> consoles(List<String> names) {
        java.util.Set<String> s = new java.util.TreeSet<>();
        for (String n : names) { int i = n.indexOf('/'); if (i > 0 && of(n, n.substring(0, i))) s.add(n.substring(0, i)); }
        return s;
    }

    /** The names of a copy's files, without the locks earlier versions put in it; null when it cannot be read */
    private static List<String> files(File zip) {
        try (ZipFile z = new ZipFile(zip)) {
            List<String> l = new ArrayList<>();
            z.stream().filter(e -> !e.isDirectory() && !(e.getName().endsWith(LOCK) && e.getSize() == 0)).forEach(e -> l.add(e.getName()));
            return l;
        } catch (IOException | RuntimeException e) { return null; }
    }

    /** The backups in dir that may have a save in them, newest first: a .zip of an earlier version with nothing but locks is not counted, so it takes no other's place, and is not deleted */
    private static List<File> real(File dir) {
        List<File> l = list(dir);
        l.removeIf(f -> { List<String> in = files(f); return in != null && in.isEmpty(); });
        return l;
    }

    static String version(File f) { String n = f.getName(); return n.substring(PREFIX.length(), n.length() - ZIP.length() - 16); }

    // A save's working folders, beside it: what a game or a restore works in, or a whole version of the save that is no longer the save (.new stays there while a Switch 2 game runs)
    private static final Pattern WORKING = Pattern.compile("([0-9A-Fa-f]{16}[^.]*)\\.(?:(work|new|re|restore)(?:\\..*)?|stale-\\d+)");

    /**
     * Whether f, right in a folder of saves, is a working folder of the save beside it: left out, or each save would be there several times, past the cap even. Not where there is no
     * save beside it (it may be all there is), nor while a journal of the save stands (.pend1, .pend2, .restore-set): part of the save is then in .new, .re or .restore only
     */
    static boolean working(File f) {
        java.util.regex.Matcher m = WORKING.matcher(f.getName());
        if (!m.matches() || !f.isDirectory()) return false;
        String save = new File(f.getParentFile(), m.group(1)).getPath();
        if (!new File(save).isDirectory()) return false;
        return "work".equals(m.group(2)) || !journal(save);
    }

    /** Whether a commit or a restore of the save was left half way, as hle_fs.c's swap_journal_left and restore_left: a device save's restore is told by the main one's set file */
    private static boolean journal(String save) {
        for (String s : new String[] {".pend1", ".pend2", ".restore-set"}) if (new File(save + s).exists()) return true;
        return save.endsWith("_device") && new File(save.substring(0, save.length() - 7) + ".restore-set").exists();
    }

    /**
     * Adds a save folder that stands on its own (picked by the player, whatever its name), with the ones beside it that are of the same game (each user's, the device save) and, under a
     * journal, what that says. False when the folder they are in is there and cannot be listed: some of them may be missing (one that is not there: SaveStore.unreachable)
     */
    static boolean add(List<Source> l, String prefix, File save) { return add(l, prefix, save, false); }

    /** expected: the player picked this folder or the game's save was in it, so it is also false when nothing of it is there (renamed or deleted, the folder it was in still there) */
    static boolean add(List<Source> l, String prefix, File save, boolean expected) {
        int before = l.size();
        File up = save.getAbsoluteFile().getParentFile();
        File[] around = up == null ? null : up.listFiles();
        if (around == null) { l.add(new Source(prefix + save.getName() + "/", save)); return up == null || !up.isDirectory(); }
        Arrays.sort(around);
        java.util.regex.Pattern own = java.util.regex.Pattern.compile("(" + java.util.regex.Pattern.quote(save.getName()) + "(?:_user_[0-9a-f]{32})?(?:_device)?)(\\.(?:new|re|restore|pend1|pend2|restore-set))?");
        for (File f : around) {
            java.util.regex.Matcher m = own.matcher(f.getName());
            if (!m.matches() || (m.group(2) == null ? !f.isDirectory() : !journal(new File(f.getParentFile(), m.group(1)).getPath()))) continue;
            l.add(new Source(prefix + f.getName() + (f.isDirectory() ? "/" : ""), f));
        }
        return !expected || l.size() > before;
    }

    /**
     * Dolphin's folder of the arcade (Triforce) games (its D_TRIUSER_IDX): each game's card (tricard_), its board's memory with records and settings (backup_, tridimm_) and the network
     * settings, file by file. Not segaboot.gcm: a system disc the player puts there, no save, and large enough to keep every save of the console out of the .zip ({@link #CAP})
     */
    static void triforce(List<Source> l, File dir) {
        File[] fs = dir.listFiles();
        if (fs == null) { if (dir.isDirectory()) l.add(new Source("dolphin/Triforce/", dir)); return; }   // cannot be listed: the copy then says so
        Arrays.sort(fs);
        for (File f : fs) if (f.isFile() && !Files.isSymbolicLink(f.toPath()) && !f.getName().equalsIgnoreCase("segaboot.gcm")) l.add(new Source("dolphin/Triforce/" + f.getName(), f));
    }

    /** Bytes and files of the sources (symbolic links not followed); [0] bytes, [1] files, [2] folders that cannot be listed */
    static long[] size(List<Source> sources) {
        long[] r = new long[3];
        for (Source s : sources) if (s.dir.isFile()) { r[0] += s.dir.length(); r[1]++; } else size(s, s.dir, "", r);
        return r;
    }

    /** at: d's path from the source's folder, "" for itself, else ending with / */
    private static void size(Source s, File d, String at, long[] r) {
        File[] l = d == null ? null : d.listFiles();
        if (l == null) { if (d != null && d.isDirectory()) r[2]++; return; }
        for (File f : l) {
            if (skip(s, f, at)) continue;
            if (f.isDirectory()) size(s, f, at + f.getName() + "/", r);
            else { r[0] += f.length(); r[1]++; }
        }
    }

    /** A save's lock (SaveStore.lockFile), which every game start leaves beside it: an empty file, no save. Counted as one, a .zip with nothing else pushed out the last copies with saves */
    private static boolean lock(File f) { return f.getName().endsWith(LOCK) && f.length() == 0 && f.isFile(); }

    private static boolean skip(Source s, File f, String at) {
        return Files.isSymbolicLink(f.toPath()) || at.isEmpty() && (working(f) || lock(f)) || f.isDirectory() && s.left(at + f.getName());
    }

    /**
     * The sources that go in: each console's saves, and apart from them each console's save states, when they are not over cap, as long as the phone has room; the saves before the
     * states and the small before the large, so that what does not fit costs the least. The others are told in left
     */
    static List<Source> fit(List<Source> sources, long cap, long room, List<Left> left) {
        java.util.Map<String, List<Source>> units = new java.util.LinkedHashMap<>();
        for (Source s : sources) units.computeIfAbsent(s.console() + (s.states() ? "/states" : ""), k -> new ArrayList<>()).add(s);
        java.util.Map<String, Long> bytes = new java.util.HashMap<>();
        for (java.util.Map.Entry<String, List<Source>> e : units.entrySet()) bytes.put(e.getKey(), size(e.getValue())[0]);
        List<String> order = new ArrayList<>(units.keySet());
        order.sort(java.util.Comparator.comparing((String k) -> k.endsWith("/states")).thenComparing(bytes::get));
        java.util.Set<Source> in = new java.util.HashSet<>();
        for (String k : order) {
            long b = bytes.get(k);
            Source first = units.get(k).get(0);
            if (b > cap || b > room) { left.add(new Left(first.console(), first.states(), b, b <= cap)); continue; }
            room -= b;
            in.addAll(units.get(k));
        }
        List<Source> out = new ArrayList<>(sources);
        out.retainAll(in);
        return out;
    }

    /** Zips the sources into dir/name(version, stamp), then keeps the newest KEEP; cap: the most bytes zipped of one console's saves, and of its save states */
    static Result run(List<Source> sources, File dir, String version, String stamp, long cap, Progress p) { return update(sources, dir, version, stamp, cap, 0, new ArrayList<>(), p); }

    /** The same before an update that needs so many bytes more once the copy is made (the installer's own copy of it); away: {@link #only} */
    static Result update(List<Source> sources, File dir, String version, String stamp, long cap, long update, List<String> away, Progress p) {
        cut(dir);   // before the room is measured: they take some of it
        File there = dir;
        while (there != null && !there.exists()) there = there.getParentFile();
        return run(sources, dir, version, stamp, cap, room(there == null ? 0 : there.getUsableSpace(), update), away, p);
    }

    /**
     * What the .zip may take of the free bytes: what the update does not need. On a phone too full for both, a small copy still goes in when it fits: an update that then finds no room
     * says so and changes nothing, and saves without a copy would be the worse loss
     */
    static long room(long free, long update) { return Math.max(0, Math.max(free - update - SMALL, Math.min(free - SMALL, SMALL))); }

    /** Deletes the copies Android ended in the middle (many MB): no list shows them, so nothing else would */
    private static void cut(File dir) {
        File[] l = dir.listFiles((d, n) -> n.endsWith(".part") && stamp(n.substring(0, n.length() - 5)) != null);
        if (l != null) for (File f : l) f.delete();
    }

    /** room: the most bytes the whole .zip may take */
    static Result run(List<Source> all, File dir, String version, String stamp, long cap, long room, Progress p) { return run(all, dir, version, stamp, cap, room, new ArrayList<>(), p); }

    private static Result run(List<Source> all, File dir, String version, String stamp, long cap, long room, List<String> away, Progress p) {
        long[] sz = size(all);
        if (sz[1] == 0 && sz[2] == 0) return new Result(Outcome.EMPTY, null, 0, 0, null);
        List<Left> left = new ArrayList<>();
        List<Source> sources = fit(all, cap, room, left);
        if (!left.isEmpty()) {
            long[] rest = size(sources);
            boolean full = false;
            for (Left l : left) full |= l.room;
            if (rest[1] == 0 && rest[2] == 0) {   // nothing of it fits
                Result none = full ? new Result(Outcome.FAILED, null, sz[0], (int) sz[1], "no room on the phone: " + size(sz[0])) : new Result(Outcome.TOO_BIG, null, sz[0], (int) sz[1], null);
                none.left.addAll(left);
                return none;
            }
            sz = rest;
        }
        File out = new File(dir, name(version, stamp)), part = new File(dir, out.getName() + ".part");
        try {
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot make " + dir);
            cut(dir);
            long[] done = new long[2];
            try (ZipOutputStream z = new ZipOutputStream(new FileOutputStream(part))) {
                byte[] buf = new byte[1 << 16];
                for (Source s : sources) if (s.dir.isDirectory()) put(z, s, s.prefix, s.dir, "", buf, done, sz[0], p); else if (s.dir.isFile()) file(z, s.prefix, s.dir, buf, done, sz[0], p);
                z.finish();
            }
            if (out.exists() && !out.delete() || !part.renameTo(out)) throw new IOException("cannot name " + out);
            List<File> past = extra(dir, KEEP, ALL);
            List<String> without = new ArrayList<>(away);   // and each folder left out on its own: an earlier copy may have others of its console and not this one
            for (Source s : all) if (!sources.contains(s)) without.add(s.prefix);
            past.removeAll(only(dir, out, left, without));
            for (File f : past) if (!f.delete()) f.deleteOnExit();
            Result r = new Result(Outcome.DONE, out, sz[0], (int) done[0], null);
            r.left.addAll(left);
            return r;
        } catch (IOException | RuntimeException e) {
            if (part.exists() && !part.delete()) part.deleteOnExit();
            return new Result(Outcome.FAILED, null, sz[0], (int) sz[1], e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName());
        }
    }

    private static void put(ZipOutputStream z, Source s, String prefix, File dir, String at, byte[] buf, long[] done, long total, Progress p) throws IOException {
        z.putNextEntry(new ZipEntry(prefix));
        z.closeEntry();
        File[] l = dir.listFiles();
        if (l == null) throw new IOException("cannot list " + dir);   // never a backup that says it is whole and is not
        Arrays.sort(l);
        for (File f : l) {
            if (skip(s, f, at)) continue;
            if (f.isDirectory()) { put(z, s, prefix + f.getName() + "/", f, at + f.getName() + "/", buf, done, total, p); continue; }
            file(z, prefix + f.getName(), f, buf, done, total, p);
        }
    }

    private static void file(ZipOutputStream z, String name, File f, byte[] buf, long[] done, long total, Progress p) throws IOException {
        ZipEntry e = new ZipEntry(name);
        e.setTime(f.lastModified());
        z.putNextEntry(e);
        try (InputStream in = new FileInputStream(f)) {
            for (int n; (n = in.read(buf)) > 0; ) { z.write(buf, 0, n); done[1] += n; }
        }
        z.closeEntry();
        done[0]++;
        if (p != null) p.at(done[1], total);
    }

    /** "1.2 GB" etc., as SaveStore.size */
    static String size(long b) {
        if (b < 1 << 20) return String.format(Locale.ROOT, "%.1f KB", b / 1024.0);
        if (b < 1L << 30) return String.format(Locale.ROOT, "%.1f MB", b / 1048576.0);
        return String.format(Locale.ROOT, "%.2f GB", b / 1073741824.0);
    }
}
