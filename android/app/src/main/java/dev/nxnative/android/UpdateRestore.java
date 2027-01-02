package dev.nxnative.android;
// 3DECKER-NX: new file. Restores saves from a copy made before an update (UpdateSaves): one game's or every game's. UpdateRestoreJvmTest stops it at every step.

import java.io.BufferedInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

/**
 * The way back of UpdateSaves. No Android classes. What a copy holds is split into games ({@link Saves}), and a game into units: a folder that is replaced whole (a
 * Switch save, a Wii U title's) or a single file (a Game Boy save, a memory card). What the copy does not hold stays as it is, so a game played only since then keeps its save.
 * <ol>
 * <li><b>Checked</b>: every file of the copy is read and compared with its checksum; a damaged copy is refused and nothing changes.</li>
 * <li><b>Put ready</b>: the chosen units are written beside the saves, on the same storage (never in their place), and synced.</li>
 * <li><b>The saves of now are copied aside</b>, those this restore replaces, into a .zip of the same form in a folder of its own, read back and checked. Nothing
 *     here ever deletes a copy, so that one can be restored too.</li>
 * <li><b>The journal</b> is written. Until it is there, a stop leaves the saves untouched. From then on {@link #recover}, which runs first in every process of the
 *     app, goes on where it stopped: for each unit, what is there moves out, a mark, and what is ready moves in. Moves only: no space is needed, nothing is overwritten.</li>
 * <li><b>Cleaned</b>: what moved out is deleted only where the copy of step 3 holds the very same file; anything else stays and is told.</li>
 * </ol>
 */
final class UpdateRestore {
    private UpdateRestore() {}

    private static final String HEAD = "# 3decker-NX restore 1", END = "end";
    static final String WORK = ".3decker-restore";
    private static final long ROOM = 64L << 20;   // left free on each storage

    /** A sentence for the player; the message is the technical detail */
    static final class Refused extends IOException {
        private static final long serialVersionUID = 1;
        enum Why { DAMAGED, IN_USE, NO_ROOM, OUT_OF_REACH, CHANGED }
        final Why why;
        Refused(Why why, String detail) { super(detail); this.why = why; }
    }

    interface Progress { void at(long done, long total); }

    /** Where saves are now */
    interface Places {
        /** The folder of a console's saves by its name in the copy ("gba/saves/"), null when this app has none */
        File folder(String prefix);
        /** The save folder a Switch (two: Switch 2) game plays from now; null when it is out of reach */
        File save(boolean two, String id);
    }

    /** The files a restore works with, and what it asks */
    static final class Env {
        final File app, state, aside;   // app storage; the journal's folder, in private storage; where the saves of now are copied to
        final String version, stamp;
        Free free = () -> {};
        Progress progress = (d, t) -> {};
        Env(File app, File state, File aside, String version, String stamp) { this.app = app; this.state = state; this.aside = aside; this.version = version; this.stamp = stamp; }
    }

    interface Free { void check() throws IOException; }

    /** Tests: called before every change on the storage */
    static volatile Runnable step = () -> {};

    // ---- What a copy holds ----

    /** One game's saves in a copy, or a console's shared ones */
    static final class Saves implements Comparable<Saves> {
        final String console, game;   // game: a title ID, a file's name; "" for what the console's games share
        long bytes, newest;
        int files;
        private final Map<String, Unit> units = new LinkedHashMap<>();   // by entry
        Saves(String console, String game) { this.console = console; this.game = game; }
        @Override public int compareTo(Saves o) { int c = console.compareTo(o.console); return c != 0 ? c : game.compareToIgnoreCase(o.game); }
    }

    /** What is replaced as one: the copy's entry (a folder's without its last /) and its files there */
    private static final class Unit {
        final String prefix, rel;   // the copy's folder ("gba/saves/") and the path in it
        final boolean dir;
        final List<ZipEntry> files = new ArrayList<>();
        Unit(String prefix, String rel, boolean dir) { this.prefix = prefix; this.rel = rel; this.dir = dir; }
        String entry() { return prefix + rel; }
    }

    private static final Pattern ID = Pattern.compile("([0-9A-Fa-f]{16})(.*)");
    /** A save's own folders by the rest of their name; anything else beside a save is a working file (a lock, a journal) */
    private static final Pattern PART = Pattern.compile("(?:_user_[0-9a-f]{32})?(?:_device)?");
    private static final Pattern PART_END = Pattern.compile("^(.*?)((?:_user_[0-9a-f]{32})?(?:_device)?)((?:\\.(?:new|re|restore|pend1|pend2|restore-set|old|work|lock|stale-\\d+).*)?)$");
    private static final Pattern JOURNAL = Pattern.compile("\\.(new|re|restore|pend1|pend2|restore-set)");
    /** Where a Switch game's save may be in a copy, the one it played from first */
    private static final String[][] SWITCH = {{"switch/folders/", "switch/saves/", "switch/private-save/"},
            {"switch2/folders/", "switch2/saves/", "switch2/save/", "switch2/private-saves/", "switch2/beside/saves/", "switch2/beside/saves-test/"}};
    private static final String[] FOLDERS = {"dolphin/GC/", "dolphin/Triforce/", "dolphin/Wii/title/", "dolphin/Wii/shared2/", "dolphin/GBA/Saves/", "dolphin/StateSaves/",
            "cemu/mlc01/usr/save/", "psp/saves/PSP/SAVEDATA/"};
    private static final Pattern CONSOLE = Pattern.compile("([a-z0-9]+/(?:saves|states|resume|system/pcsx2/memcards|system/Xenia-Edge/content)/).+");
    private static final Pattern NAME_END = Pattern.compile("\\.(?:png|jpg|webp|srm|sav|rtc|bak|state\\d*)$", Pattern.CASE_INSENSITIVE);

    /** The games in a copy, by console and name. Only its list is read; refused when that is damaged or names a place outside the saves */
    static List<Saves> read(File zip) throws IOException {
        Map<String, Saves> out = new TreeMap<>();
        Map<String, Map<String, List<ZipEntry>>> sw = new TreeMap<>();   // "1 <ID>" → the folder it is in → its files
        try (ZipFile z = open(zip)) {
            for (ZipEntry e : entries(z)) {
                if (e.isDirectory()) continue;
                String n = e.getName();
                if (!nintendo(sw, e)) {
                    Unit u = unit(n);
                    if (u == null) continue;
                    String console = n.substring(0, n.indexOf('/')), game = game(u);
                    Saves s = out.computeIfAbsent(console + "\t" + game, k -> new Saves(console, game));
                    s.units.computeIfAbsent(u.entry(), k -> u).files.add(e);
                    count(s, e);
                }
            }
        }
        for (Map.Entry<String, Map<String, List<ZipEntry>>> e : sw.entrySet()) {
            boolean two = e.getKey().charAt(0) == '2';
            String id = e.getKey().substring(2);
            for (String from : SWITCH[two ? 1 : 0]) {
                List<ZipEntry> l = e.getValue().get(from);
                if (l == null || l.stream().noneMatch(x -> part(from, id, x.getName())[2].length() > 1)) continue;   // markers alone are no save
                Saves s = new Saves(two ? "switch2" : "switch", id);
                Unit u = new Unit(from, id, true);
                u.files.addAll(l);
                for (ZipEntry x : l) count(s, x);
                s.units.put(u.entry(), u);
                out.put(s.console + "\t" + id, s);
                break;   // an older one of the same game is not what it played
            }
        }
        List<Saves> l = new ArrayList<>(out.values());
        Collections.sort(l);
        return l;
    }

    private static void count(Saves s, ZipEntry e) { s.bytes += e.getSize(); s.files++; s.newest = Math.max(s.newest, e.getTime()); }

    private static ZipFile open(File zip) throws IOException {
        try { return new ZipFile(zip); } catch (IOException | RuntimeException e) { throw new Refused(Refused.Why.DAMAGED, zip.getName() + ": " + e.getMessage()); }
    }

    /** A copy's entries, every name checked: none may lead out of its folder, and none is there twice */
    private static List<ZipEntry> entries(ZipFile z) throws IOException {
        List<ZipEntry> l = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (java.util.Enumeration<? extends ZipEntry> en = z.entries(); en.hasMoreElements(); ) {
            ZipEntry e = en.nextElement();
            String n = e.getName();
            boolean bad = n.isEmpty() || n.startsWith("/") || n.indexOf('\\') >= 0 || n.indexOf('\0') >= 0 || n.indexOf('\n') >= 0 || n.indexOf('\t') >= 0 || n.contains("//") || !seen.add(n);
            for (String p : n.split("/")) bad |= p.equals("..") || p.equals(".");
            if (bad || !e.isDirectory() && (e.getSize() < 0 || e.getCrc() < 0)) throw new Refused(Refused.Why.DAMAGED, "entry " + n);
            l.add(e);
        }
        return l;
    }

    /** Takes an entry of a Switch or Switch 2 save */
    private static boolean nintendo(Map<String, Map<String, List<ZipEntry>>> sw, ZipEntry e) {
        String n = e.getName();
        if (!n.startsWith("switch/") && !n.startsWith("switch2/")) return false;
        boolean two = n.startsWith("switch2/");
        for (String from : SWITCH[two ? 1 : 0]) {
            if (!n.startsWith(from)) continue;
            Matcher m = ID.matcher(n.substring(from.length()).split("/", 2)[0]);
            if (m.matches() && part(from, m.group(1), n) != null) sw.computeIfAbsent((two ? "2 " : "1 ") + m.group(1).toUpperCase(Locale.ROOT), k -> new HashMap<>()).computeIfAbsent(from, k -> new ArrayList<>()).add(e);
            break;
        }
        return true;   // a file there that is no game's is not restored
    }

    /**
     * Which part of a Switch game's save an entry is of: {the save folder's own name, what the part adds to it with its journal's ending, the path in it ("" for a marker)}; null
     * for what is no save: a lock, a working folder, another name
     */
    private static String[] part(String from, String id, String entry) {
        String rel = entry.substring(from.length());
        boolean picked = from.endsWith("/folders/");   // <ID>/<the folder's name>…
        if (picked) { int i = rel.indexOf('/'); if (i < 0) return null; rel = rel.substring(i + 1); }
        int cut = rel.indexOf('/');
        Matcher m = PART_END.matcher(cut < 0 ? rel : rel.substring(0, cut));
        if (!m.matches() || !picked && !m.group(1).equalsIgnoreCase(id)) return null;
        String end = m.group(3);
        if (end.isEmpty() ? cut < 0 : !JOURNAL.matcher(end).matches()) return null;
        return new String[] {m.group(1), m.group(2) + end, cut < 0 ? "" : rel.substring(cut), end};
    }

    /** The unit an entry of another console is in; null for what is no save */
    private static Unit unit(String n) {
        String at = null;
        for (String f : FOLDERS) if (n.startsWith(f) && n.length() > f.length()) at = f;
        if (at == null) { Matcher m = CONSOLE.matcher(n); if (!m.matches()) return null; at = m.group(1); }
        String rel = n.substring(at.length());
        String[] p = rel.split("/");
        if (at.equals("dolphin/Wii/title/")) return p.length > 3 && p[2].equals("data") ? new Unit(at, p[0] + "/" + p[1] + "/data", true) : null;   // beside it, the console's own programs
        int deep = at.startsWith("cemu/") && !p[0].equals("system") ? 2 : at.startsWith("psp/saves/PSP") ? 1 : at.endsWith("/content/") ? 3 : 0;
        return deep > 0 && p.length > deep ? new Unit(at, String.join("/", Arrays.copyOf(p, deep)), true) : new Unit(at, rel, false);
    }

    /** Which game a unit is of */
    private static String game(Unit u) {
        String[] p = u.rel.split("/");
        if (u.prefix.equals("dolphin/Wii/title/")) return p[0] + "/" + p[1];
        if (u.prefix.startsWith("dolphin/")) return "";   // memory cards, by game or for all of them: together
        if (u.prefix.startsWith("cemu/")) return u.dir ? u.rel : "";
        if (u.prefix.endsWith("/content/")) return u.dir ? p[1] : "";
        if (u.dir) return p[0];
        String n = p[p.length - 1];
        for (Matcher m = NAME_END.matcher(n); m.find(); m = NAME_END.matcher(n)) n = n.substring(0, m.start());
        if (u.prefix.endsWith("/resume/") && n.lastIndexOf('.') > 0) n = n.substring(0, n.lastIndexOf('.'));   // RetroState.auto: <name>.<game>.state
        return p.length > 1 && p[0].equals("backup") ? n.replaceFirst("-\\d{8}-\\d{6}$", "") : n;
    }

    /**
     * Reads every file of a copy and compares it with its checksum; the games are not looked at. It is read twice: by the list at its end, as a
     * restore does, and from its start, by the name each file carries beside it. The list has no checksum of its own, and a name damaged there would bring a save back under another
     * name: both must say the same
     */
    static void verify(File zip, Progress p) throws IOException {
        Map<String, ZipEntry> list = new HashMap<>();
        long total = 0, done = 0;
        byte[] buf = new byte[1 << 16];
        try (ZipFile z = open(zip)) {
            for (ZipEntry e : entries(z)) { list.put(e.getName(), e); total += 2 * Math.max(0, e.getSize()); }
            for (ZipEntry e : list.values()) if (!e.isDirectory()) { copy(z, e, null, buf); p.at(done += e.getSize(), total); }
        }
        String at = zip.getName();
        try (java.util.zip.ZipInputStream in = new java.util.zip.ZipInputStream(new java.io.BufferedInputStream(new java.io.FileInputStream(zip), 1 << 16))) {
            for (ZipEntry e; (e = in.getNextEntry()) != null; ) {
                at = e.getName();
                ZipEntry l = list.remove(at);
                if (l == null) throw new Refused(Refused.Why.DAMAGED, "not in its list: " + at);
                CRC32 crc = new CRC32();
                long n = 0;
                for (int k; (k = in.read(buf)) > 0; ) { crc.update(buf, 0, k); n += k; }
                if (!l.isDirectory() && (n != l.getSize() || crc.getValue() != l.getCrc())) throw new Refused(Refused.Why.DAMAGED, at);
                p.at(done += n, total);
            }
        } catch (java.util.zip.ZipException | java.io.EOFException | RuntimeException x) { throw new Refused(Refused.Why.DAMAGED, at + ": " + x); }
        if (!list.isEmpty()) throw new Refused(Refused.Why.DAMAGED, "not there: " + list.keySet().iterator().next());
    }

    /** An entry's bytes to out (null: only read), checked against its size and checksum */
    private static void copy(ZipFile z, ZipEntry e, java.io.OutputStream out, byte[] buf) throws IOException {
        CRC32 crc = new CRC32();
        long n = 0;
        try (InputStream in = z.getInputStream(e)) {
            if (in == null) throw new Refused(Refused.Why.DAMAGED, e.getName());
            while (true) {
                int k;
                try { k = in.read(buf); } catch (IOException x) { throw new Refused(Refused.Why.DAMAGED, e.getName() + ": " + x.getMessage()); }
                if (k <= 0) break;
                if ((n += k) > e.getSize()) break;
                crc.update(buf, 0, k);
                if (out != null) out.write(buf, 0, k);
            }
        }
        if (n != e.getSize() || crc.getValue() != e.getCrc()) throw new Refused(Refused.Why.DAMAGED, e.getName());
    }

    // ---- The restore ----

    /** One unit on its way: ready (what comes in; absent: nothing does), out (what was there), in (the mark between the two), all in the work folder on target's storage */
    private static final class Op {
        final String entry;   // its name in the copy of the saves of now
        final File target, base;
        final boolean dir;
        Op(String entry, File target, File base, boolean dir) { this.entry = entry; this.target = target; this.base = base; this.dir = dir; }
        File ready() { return new File(base.getPath() + ".ready"); }
        File out() { return new File(base.getPath() + ".out"); }
        File in() { return new File(base.getPath() + ".in"); }
    }

    static final class Result {
        File aside;   // the copy of the saves that were there, null when there were none
        int games;
        final List<String> kept = new ArrayList<>();   // what moved out and is not in aside, left where it is
    }

    /** Whether a restore was stopped and not finished yet, or not cleaned */
    static boolean pending(File state) { return new File(state, "journal").exists(); }

    static synchronized Result restore(File zip, Collection<Saves> games, Places places, Env e) throws IOException {
        recover(e.state);
        clean(e.state);
        sweep(e.state, e.aside);
        if (pending(e.state)) throw new IOException("an earlier restore is not finished: " + e.state);
        e.free.check();
        long all = 0;
        for (Saves s : games) all += s.bytes;
        final long bytes = all, whole = zip.length();
        verify(zip, (d, t) -> e.progress.at(t == 0 ? 0 : d * whole / t, whole + bytes * 2));
        List<SaveStore.Lock> locks = new ArrayList<>();
        Set<File> works = new java.util.LinkedHashSet<>();
        try {
            Result r = new Result();
            List<Op> ops = new ArrayList<>();
            Map<File, Long> need = new HashMap<>();
            try (ZipFile z = open(zip)) {
                // where each goes, before anything is written
                Map<Unit, File> to = new LinkedHashMap<>();
                Set<String> targets = new HashSet<>();
                for (Saves s : games) for (Unit u : s.units.values()) {
                    boolean two = s.console.equals("switch2"), sw = two || s.console.equals("switch");
                    File f = sw ? places.save(two, s.game) : places.folder(u.prefix) == null ? null : new File(places.folder(u.prefix), u.rel);
                    if (f == null || f.getPath().indexOf('\t') >= 0 || f.getPath().indexOf('\n') >= 0) throw new Refused(Refused.Why.OUT_OF_REACH, s.console + " " + s.game + ": " + u.entry());
                    f = f.getAbsoluteFile();
                    if (!targets.add(SaveStore.canon(f).toLowerCase(Locale.ROOT))) throw new IOException("two saves for " + f);
                    plain(f, u.dir);
                    File work = new File(SaveStore.inside(f, e.app) ? e.app : f.getParentFile(), WORK + "-" + e.stamp);
                    works.add(work);
                    to.put(u, f);
                    long b = 0;
                    for (ZipEntry x : u.files) b += x.getSize() + 4096;
                    need.merge(work, b, Long::sum);
                    if (sw) lock(f, locks);
                }
                for (Map.Entry<File, Long> n : need.entrySet()) if (n.getKey().getParentFile().getUsableSpace() < n.getValue() + ROOM) throw new Refused(Refused.Why.NO_ROOM, n.getValue() + " bytes in " + n.getKey().getParent());
                StringBuilder begun = new StringBuilder();
                for (File w : works) begun.append(w.getAbsolutePath()).append('\n');
                if (!e.state.isDirectory() && !e.state.mkdirs()) throw new IOException("cannot create " + e.state);
                put(new File(e.state, "works"), begun.toString());
                long[] done = {0};
                byte[] buf = new byte[1 << 16];
                int i = 0;
                for (Saves s : games) for (Unit u : s.units.values()) {
                    File f = to.get(u), work = new File(SaveStore.inside(f, e.app) ? e.app : f.getParentFile(), WORK + "-" + e.stamp);
                    step.run();
                    if (!work.isDirectory() && !work.mkdirs()) throw new IOException("cannot create " + work);
                    if (s.console.startsWith("switch")) { i = nintendo(z, s, u, f, work, i, ops, buf); }
                    else {
                        Op o = new Op(u.entry(), f, new File(work, String.valueOf(i++)), u.dir);
                        for (ZipEntry x : u.files) write(z, x, u.dir ? new File(o.ready(), x.getName().substring(u.entry().length() + 1)) : o.ready(), buf);
                        ops.add(o);
                    }
                    done[0] += s.bytes;
                    e.progress.at(whole + Math.min(done[0], bytes), whole + bytes * 2);
                }
                r.games = games.size();
            }
            if (ops.isEmpty()) throw new Refused(Refused.Why.DAMAGED, "no saves in it");
            String before = signature(ops);
            r.aside = aside(ops, e);
            e.progress.at(whole + bytes * 2, whole + bytes * 2);
            try (Turn t = turn(e.state)) {   // from here a process of the app that starts waits
                if (!signature(ops).equals(before)) throw new Refused(Refused.Why.CHANGED, "a save changed while it was copied");
                e.free.check();   // a game may have been opened meanwhile
                journal(ops, works, Collections.emptySet(), r.aside, e.state);
                try { e.free.check(); }   // again: a process that started before the journal was there did not wait for it
                catch (IOException x) { if (!new File(e.state, "journal").delete()) throw new IOException("cannot take the journal back", x); SaveStore.dirSync(new File(e.state, "journal")); throw x; }
                works = Collections.emptySet();   // the journal's now
                move(e.state);
            }
            r.kept.addAll(clean(e.state));
            return r;
        } finally {
            if (!pending(e.state)) {   // nothing was changed
                boolean left = false;
                for (File w : works) { SaveStore.deleteTree(w); left |= w.exists(); }
                if (!left) new File(e.state, "works").delete();   // else the next sweep tries again
            }
            for (SaveStore.Lock l : locks) l.close();
        }
    }

    /** The save's lock for the whole restore, and what a stopped commit or restore left in it finished, as a game's start does */
    private static void lock(File save, List<SaveStore.Lock> locks) throws IOException {
        File up = save.getParentFile();
        if (up == null || !up.isDirectory() && !up.mkdirs()) throw new Refused(Refused.Why.OUT_OF_REACH, save.getPath());
        SaveStore.Lock l = SaveStore.tryLock(save);
        if (l == null) throw new Refused(Refused.Why.IN_USE, save.getPath());
        locks.add(l);
        SaveStore.recoverLocked(save);
        UserSaveDirs.recoverUsers(save);
        for (File f : UserSaveDirs.others(save).values()) if (SaveStore.pending(f)) throw new IOException("a stopped restore in " + f + " cannot be finished");
    }

    /** f is what a unit may replace: absent, or of its kind, and no link */
    private static void plain(File f, boolean dir) throws IOException {
        if (Files.isSymbolicLink(f.toPath())) throw new IOException(f + " is a link");
        if (f.exists() && f.isDirectory() != dir) throw new IOException(f + " is not what the copy holds");
    }

    /**
     * A Switch game's save put ready: its main folder, its device save and each user's, each a unit of its own. A copy made while a commit was half way holds the journal
     * too: it is finished in the work folder, by the save's own rules. A device save of now that the copy has not is moved out with the rest: beside an older save it would
     * be another game's; another user's save that the copy has not stays
     */
    private static int nintendo(ZipFile z, Saves s, Unit u, File save, File work, int i, List<Op> ops, byte[] buf) throws IOException {
        File box = new File(work, "s" + i);
        Set<String> bases = new HashSet<>();
        boolean journal = false;
        for (ZipEntry x : u.files) {
            String[] c = part(u.prefix, s.game, x.getName());
            bases.add(c[0]);
            journal |= !c[3].isEmpty();
            write(z, x, new File(box, "save" + c[1] + c[2]), buf);
        }
        if (bases.size() > 1) throw new Refused(Refused.Why.DAMAGED, "two saves of " + s.game);
        File main = new File(box, "save");
        if (journal) {
            File[] l = box.listFiles();
            if (l != null) for (File f : l) if (f.isFile()) moved(f, box);
            SaveStore.recover(main);
            for (File o : UserSaveDirs.others(main).values()) SaveStore.recover(o);
        }
        String name = u.prefix + (u.prefix.endsWith("/folders/") ? s.game + "/" : "") + bases.iterator().next();
        int found = 0;
        File[] l = box.listFiles();
        if (l != null) Arrays.sort(l);
        if (l != null) for (File f : l) {
            String part = f.getName().substring(4);
            if (!f.isDirectory() || !PART.matcher(part).matches() || !SaveStore.hasFiles(f)) continue;   // an empty one never takes a save's place
            Op o = new Op(name + part, new File(save.getPath() + part), new File(work, String.valueOf(++i)), true);
            plain(o.target, true);
            step.run();
            if (!f.renameTo(o.ready())) throw new IOException("cannot move " + f);
            ops.add(o);
            found++;
        }
        if (found == 0) throw new Refused(Refused.Why.DAMAGED, "no save of " + s.game);
        File device = SaveStore.device(save);
        boolean mine = false;
        for (Op o : ops) mine |= o.target.equals(device);
        if (!mine && SaveStore.hasFiles(device)) ops.add(new Op(name + "_device", device, new File(work, String.valueOf(++i)), true));
        return i + 1;
    }

    /** A journal's file of the copy names folders by where the save was: by where it is being put ready now */
    private static void moved(File f, File box) throws IOException {
        StringBuilder out = new StringBuilder();
        for (String line : new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).split("\n")) {
            StringBuilder l = new StringBuilder();
            for (String p : line.trim().isEmpty() ? new String[0] : line.split("\t")) {
                Matcher m = PART_END.matcher(new File(p.trim()).getName());
                if (!m.matches()) throw new Refused(Refused.Why.DAMAGED, f.getName());
                l.append(l.length() > 0 ? "\t" : "").append(new File(box, "save" + m.group(2) + m.group(3)).getAbsolutePath());
            }
            if (l.length() > 0) out.append(l).append(f.getName().endsWith(SaveStore.SET_SUFFIX) ? "\n" : "");
        }
        put(f, out.toString());
    }

    private static void write(ZipFile z, ZipEntry e, File to, byte[] buf) throws IOException {
        step.run();
        File up = to.getParentFile();
        if (!up.isDirectory() && !up.mkdirs()) throw new IOException("cannot create " + up);
        if (to.exists()) throw new IOException(to + " is there already");   // two names that differ by case only, on a storage that takes them for one
        try (FileOutputStream o = new FileOutputStream(to)) { copy(z, e, o, buf); o.getFD().sync(); }
        if (e.getTime() > 0) to.setLastModified(e.getTime());
    }

    // ---- The saves of now, aside ----

    /** What the units hold now: each file's path, size and time */
    private static String signature(List<Op> ops) throws IOException {
        StringBuilder s = new StringBuilder();
        for (Op o : ops) { plain(o.target, o.dir); for (Map.Entry<String, File> f : files(o.target).entrySet()) s.append(o.entry).append(f.getKey()).append(' ').append(f.getValue().length()).append(' ').append(f.getValue().lastModified()).append('\n'); }
        return s.toString();
    }

    /** The files of a unit: their path after it ("" for a unit that is a file) */
    private static Map<String, File> files(File f) throws IOException {
        Map<String, File> m = new TreeMap<>();
        files(f, "", m);
        return m;
    }

    private static void files(File f, String at, Map<String, File> m) throws IOException {
        if (Files.isSymbolicLink(f.toPath())) throw new IOException(f + " is a link");
        if (f.isFile()) { m.put(at, f); return; }
        if (!Files.exists(f.toPath(), LinkOption.NOFOLLOW_LINKS)) return;
        String[] l = f.list();
        if (l == null) throw new IOException("cannot list " + f);   // never a copy that says it is whole and is not
        for (String n : l) files(new File(f, n), at + "/" + n, m);
    }

    private static File aside(List<Op> ops, Env e) throws IOException {
        long need = 0;
        int n = 0;
        for (Op o : ops) for (File f : files(o.target).values()) { need += f.length() + 512; n++; }
        if (n == 0) return null;
        step.run();
        if (!e.aside.isDirectory() && !e.aside.mkdirs()) throw new IOException("cannot create " + e.aside);
        if (e.aside.getUsableSpace() < need + ROOM) throw new Refused(Refused.Why.NO_ROOM, need + " bytes in " + e.aside);
        File out = new File(e.aside, UpdateSaves.name(e.version, e.stamp)), part = new File(out.getPath() + ".part");
        if (out.exists()) throw new IOException(out + " is there already");
        try {
            byte[] buf = new byte[1 << 16];
            try (FileOutputStream fo = new FileOutputStream(part)) {
                ZipOutputStream z = new ZipOutputStream(fo);
                for (Op o : ops) for (Map.Entry<String, File> f : files(o.target).entrySet()) {
                    ZipEntry x = new ZipEntry(o.entry + f.getKey());
                    x.setTime(f.getValue().lastModified());
                    z.putNextEntry(x);
                    try (InputStream in = new FileInputStream(f.getValue())) { for (int k; (k = in.read(buf)) > 0; ) z.write(buf, 0, k); }
                    z.closeEntry();
                }
                z.finish();
                fo.getFD().sync();
            }
            verify(part, (d, t) -> {});
            try (ZipFile z = open(part)) { for (Op o : ops) if (!differs(o.target, o.entry, z).isEmpty()) throw new Refused(Refused.Why.CHANGED, "a save changed while it was copied"); }
            step.run();
            if (!part.renameTo(out)) throw new IOException("cannot name " + out);
            SaveStore.dirSync(out);
            return out;
        } finally {
            if (part.exists() && !part.delete()) part.deleteOnExit();
        }
    }

    /** The files of f that the .zip does not hold, byte for byte, under entry */
    private static List<String> differs(File f, String entry, ZipFile z) throws IOException {
        List<String> out = new ArrayList<>();
        for (Map.Entry<String, File> x : files(f).entrySet()) {
            ZipEntry e = z == null ? null : z.getEntry(entry + x.getKey());
            if (e == null || e.getSize() != x.getValue().length() || e.getCrc() != crc(x.getValue())) out.add(x.getValue().getPath());
        }
        return out;
    }

    private static long crc(File f) throws IOException {
        CRC32 c = new CRC32();
        byte[] buf = new byte[1 << 16];
        try (InputStream in = new BufferedInputStream(new FileInputStream(f))) { for (int k; (k = in.read(buf)) > 0; ) c.update(buf, 0, k); }
        return c.getValue();
    }

    // ---- The journal ----

    /** One process at a time in the moves */
    private static final class Turn implements AutoCloseable {
        private final RandomAccessFile file;
        private final FileLock lock;
        Turn(File f) throws IOException {
            file = new RandomAccessFile(f, "rw");
            FileLock l;
            try { l = file.getChannel().lock(); } catch (IOException | RuntimeException e) { file.close(); throw e instanceof IOException ? (IOException) e : new IOException(e); }
            lock = l;
        }
        @Override public void close() throws IOException { lock.release(); file.close(); }
    }

    private static Turn turn(File state) throws IOException { return new Turn(new File(state, "turn")); }

    private static void put(File f, String s) throws IOException {
        step.run();
        try (FileOutputStream o = new FileOutputStream(f)) { o.write(s.getBytes(StandardCharsets.UTF_8)); o.getFD().sync(); }
    }

    private static void journal(List<Op> ops, Set<File> works, Set<File> kept, File aside, File state) throws IOException {
        StringBuilder s = new StringBuilder(HEAD).append('\n').append("aside\t").append(aside == null ? "" : aside.getAbsolutePath()).append('\n');
        for (File w : works) s.append("work\t").append(w.getAbsolutePath()).append('\n');
        for (File w : kept) s.append("keep\t").append(w.getAbsolutePath()).append('\n');
        for (Op o : ops) {
            s.append(o.dir ? "dir" : "file").append('\t').append(o.base.getAbsolutePath()).append('\t').append(o.target.getAbsolutePath()).append('\t').append(o.entry).append('\n');
            SaveStore.dirSync(o.ready());
        }
        File j = new File(state, "journal"), t = new File(state, "journal.new");
        put(t, s.append(END).append('\n').toString());
        step.run();
        Files.move(t.toPath(), j.toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE);   // takes an older one's place too (without)
        SaveStore.dirSync(j);
    }

    private static final class Journal {
        File aside;
        final List<File> works = new ArrayList<>();
        final Set<File> kept = new java.util.LinkedHashSet<>();   // of these, the ones that hold a unit left out (without): never deleted
        final List<Op> ops = new ArrayList<>();
    }

    private static Journal journal(File state) throws IOException {
        List<String> l = Files.readAllLines(new File(state, "journal").toPath(), StandardCharsets.UTF_8);
        if (l.size() < 2 || !l.get(0).equals(HEAD) || !l.get(l.size() - 1).equals(END)) throw new IOException("the restore's journal cannot be read");
        Journal j = new Journal();
        for (String s : l.subList(1, l.size() - 1)) {
            String[] c = s.split("\t", -1);
            if (c[0].equals("aside") && c.length == 2) j.aside = c[1].isEmpty() ? null : new File(c[1]);
            else if (c[0].equals("work") && c.length == 2 && new File(c[1]).getName().startsWith(WORK + "-")) j.works.add(new File(c[1]));
            else if (c[0].equals("keep") && c.length == 2 && j.works.contains(new File(c[1]))) j.kept.add(new File(c[1]));
            else if ((c[0].equals("dir") || c[0].equals("file")) && c.length == 4 && j.works.contains(new File(c[1]).getParentFile())) j.ops.add(new Op(c[3], new File(c[2]), new File(c[1]), c[0].equals("dir")));
            else throw new IOException("the restore's journal cannot be read: " + s);
        }
        return j;
    }

    /**
     * Goes on with a restore that was stopped once its journal was there; nothing without one. First in every process of the app, before any save is opened: moves only. Waits
     * while another process does it. True when there was something to finish
     */
    static boolean recover(File state) throws IOException {
        if (!pending(state) || new File(state, "moved").exists()) return false;
        try (Turn t = turn(state)) {
            if (!pending(state) || new File(state, "moved").exists()) return false;
            move(state);
            return true;
        }
    }

    private static void move(File state) throws IOException {
        IOException first = null;
        for (Op o : journal(state).ops) try { move(o); } catch (IOException e) { if (first == null) first = e; }   // a card that is out keeps no other save waiting
        if (first != null) throw first;
        put(new File(state, "moved"), "");
        SaveStore.dirSync(new File(state, "moved"));
    }

    /** The units of a stopped restore that are not in yet, by their name in the copy; none without one, or once all are in */
    static List<String> waiting(File state) throws IOException {
        List<String> l = new ArrayList<>();
        if (!pending(state) || new File(state, "moved").exists()) return l;
        for (Op o : journal(state).ops) if (!o.in().exists() || o.ready().exists()) l.add(o.entry);
        return l;
    }

    private static final Pattern TITLE = Pattern.compile("switch2?/(?:.*?/)?([0-9A-Fa-f]{16})(?![0-9A-Fa-f]).*");
    /** The Switch or Switch 2 title ID in a unit's name, null for another console's */
    static String title(String entry) { Matcher m = TITLE.matcher(entry); return m.matches() ? m.group(1).toUpperCase(Locale.ROOT) : null; }

    /** Why a stopped restore does not go on: nothing stops it; what it had ready is not there (its memory card is out, or its folder was deleted); a save cannot be moved; its journal cannot be read */
    enum Stop { NONE, GONE, BLOCKED, UNREAD }

    static Stop stop(File state) {
        if (!pending(state)) return Stop.NONE;
        try {
            Journal j = journal(state);
            if (new File(state, "moved").exists()) return Stop.NONE;
            for (Op o : j.ops) if (!o.base.getParentFile().isDirectory()) return Stop.GONE;
            return waiting(state).isEmpty() ? Stop.NONE : Stop.BLOCKED;
        } catch (IOException | RuntimeException e) { return pending(state) ? Stop.UNREAD : Stop.NONE; }
    }

    /**
     * The player ends a restore that cannot go on: each unit is tried once more, and those that still fail are left out. Nothing is deleted: what such a unit was is in the copy made
     * aside, and its files in the work folder stay there. A journal that cannot be read is set aside with its list of folders, which nothing then clears. What was left out
     */
    static synchronized List<String> without(File state) throws IOException {
        List<String> out = new ArrayList<>();
        if (!pending(state)) return out;
        try (Turn t = turn(state)) {
            if (!pending(state)) return out;
            File moved = new File(state, "moved");
            Journal j;
            try { j = journal(state); }
            catch (IOException | RuntimeException e) {
                int n = 1;
                while (new File(state, "works.bad" + n).exists() || new File(state, "journal.bad" + n).exists()) n++;
                File works = new File(state, "works"), journal = new File(state, "journal");
                step.run();   // the list first: a sweep without the journal would delete the folders it names, with the saves that moved out
                if (works.exists()) Files.move(works.toPath(), new File(state, "works.bad" + n).toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE);
                SaveStore.dirSync(works);
                step.run();
                Files.move(journal.toPath(), new File(state, "journal.bad" + n).toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE);
                SaveStore.dirSync(journal);
                step.run();
                if (moved.exists() && !moved.delete()) throw new IOException("cannot remove " + moved);
                out.add(new File(state, "journal.bad" + n).getPath());
                return out;
            }
            if (moved.exists()) return out;
            List<Op> in = new ArrayList<>();
            Set<File> works = new java.util.LinkedHashSet<>();
            for (Op o : j.ops) {
                boolean there = o.base.getParentFile().isDirectory();
                try {
                    move(o);
                    in.add(o);
                    works.add(o.base.getParentFile());
                } catch (IOException e) {
                    out.add(o.target.getPath());
                    if (!there) continue;
                    j.kept.add(o.base.getParentFile());
                    if (!o.in().exists() && o.out().exists()) try { if (o.dir) children(o.out(), o.target); else rename(o.out(), o.target); } catch (IOException x) { /* it stays in the work folder, and in the copy made aside */ }
                }
            }
            j.kept.retainAll(works);
            journal(in, works, j.kept, j.aside, state);   // in the other's place, in one move
            move(state);
        }
        return out;
    }

    private static void move(Op o) throws IOException {
        if (!o.base.getParentFile().isDirectory()) throw new IOException(o.base.getParent() + " is out of reach");
        if (!o.in().exists()) {   // nothing has moved in yet: what is there is the save of before
            if (!o.dir) { if (o.target.exists()) rename(o.target, o.out()); }
            else if (o.target.isDirectory()) children(o.target, o.out());
            SaveStore.dirSync(o.target);
            put(o.in(), "");
            SaveStore.dirSync(o.in());
        }
        if (!o.ready().exists()) return;   // all in, or nothing comes in
        File up = o.dir ? o.target : o.target.getParentFile();
        step.run();
        if (!up.isDirectory() && !up.mkdirs()) throw new IOException("cannot create " + up);
        if (!o.dir) rename(o.ready(), o.target);
        else { children(o.ready(), o.target); step.run(); if (!o.ready().delete()) throw new IOException("cannot remove " + o.ready()); }
        SaveStore.dirSync(new File(up, "x"));
        SaveStore.dirSync(o.target);
    }

    /** What is in from into to, one by one: the folder from stays, which the player, or a program that syncs it, may know */
    private static void children(File from, File to) throws IOException {
        String[] l = from.list();
        if (l == null) throw new IOException("cannot list " + from);
        step.run();
        if (!to.isDirectory() && !to.mkdirs()) throw new IOException("cannot create " + to);
        for (String n : l) rename(new File(from, n), new File(to, n));
        SaveStore.dirSync(new File(from, "x"));
        SaveStore.dirSync(new File(to, "x"));
    }

    private static void rename(File from, File to) throws IOException {
        step.run();
        if (Files.exists(to.toPath(), LinkOption.NOFOLLOW_LINKS)) {   // made meanwhile: never overwritten
            File late = null;
            for (int i = 1; late == null || late.exists(); i++) late = new File(to.getPath() + ".late" + i);
            if (!to.renameTo(late)) throw new IOException("cannot move " + to);
        }
        if (!from.renameTo(to)) throw new IOException("cannot move " + from + " to " + to);
    }

    /** After the moves: the work folders go, but for what moved out and is not in the copy made aside; that is left where it is, and told. Nothing while the moves are not done */
    static synchronized List<String> clean(File state) throws IOException {
        List<String> kept = new ArrayList<>();
        File moved = new File(state, "moved");
        if (!pending(state)) { if (moved.exists() && !moved.delete()) throw new IOException("cannot remove " + moved); return kept; }
        if (!moved.exists()) return kept;
        try (Turn t = turn(state)) { if (pending(state) && moved.exists()) clean(state, moved, kept); }   // a process that starts now looks at the journal too
        return kept;
    }

    private static void clean(File state, File moved, List<String> kept) throws IOException {
        Journal j = journal(state);
        ZipFile z = null;
        try {
            if (j.aside != null) try { z = new ZipFile(j.aside); } catch (IOException | RuntimeException e) { z = null; }   // cannot be read: nothing is deleted
            for (Op o : j.ops) {
                if (!o.base.getParentFile().isDirectory()) { kept.add(o.out().getPath()); continue; }   // its card went out meanwhile: what moved out may still be there
                List<String> left;
                try { left = differs(o.out(), o.entry, z); } catch (IOException e) { left = Collections.singletonList(o.out().getPath()); }   // cannot be read: it stays, and keeps no other restore waiting
                if (left.isEmpty()) { step.run(); SaveStore.deleteTree(o.out()); } else kept.addAll(left);
            }
        } finally { if (z != null) z.close(); }
        new File(state, "works").delete();
        for (File w : j.works) {
            boolean keep = j.kept.contains(w);
            for (Op o : j.ops) if (w.equals(o.base.getParentFile())) { keep |= o.out().exists(); o.in().delete(); }
            if (!keep) { step.run(); SaveStore.deleteTree(w); } else if (j.kept.contains(w)) kept.add(w.getPath());
        }
        step.run();
        if (!new File(state, "journal").delete()) throw new IOException("cannot remove the restore's journal");
        SaveStore.dirSync(moved);
        step.run();
        if (!moved.delete()) throw new IOException("cannot remove " + moved);
    }

    /** What a restore that was stopped before its journal left: the work folders and a copy half written. The saves were never touched */
    static synchronized void sweep(File state, File aside) throws IOException {
        File works = new File(state, "works");
        if (pending(state)) return;
        new File(state, "journal.new").delete();
        if (works.isFile()) {
            for (String s : Files.readAllLines(works.toPath(), StandardCharsets.UTF_8)) if (new File(s).getName().startsWith(WORK + "-")) SaveStore.deleteTree(new File(s));
            if (!works.delete()) throw new IOException("cannot remove " + works);
        }
        File[] l = aside.listFiles((d, n) -> n.endsWith(".part") && UpdateSaves.stamp(n.substring(0, n.length() - 5)) != null);
        if (l != null) for (File f : l) f.delete();
    }
}
