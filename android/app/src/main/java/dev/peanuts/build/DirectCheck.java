package dev.peanuts.build;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

/**
 * 3DECKER-NX: the data of a direct NSP/XCI game against the checksums its files carry (nximport_romfs_check). An import into a .nup checks every block as it copies;
 * a direct build copies nothing and reads only the code, so an altered file plays until the game reads the bad part. Only when the player asks: it reads the whole
 * game once, and writes nothing. No Android classes: peanuts/tests/test_direct_check.py runs it.
 */
public final class DirectCheck {
    /** nximport_romfs_check's answers; NOT_YET: never checked, or the files are others since */
    public static final int NOT_YET = -2, UNREAD = -1, GOOD = 0, CHANGED = 1, NO_SUMS = 2, STOPPED = 3;

    private DirectCheck() {}

    public interface Progress { void on(int percent); }

    /** The importer, on the calling thread */
    interface Reader {
        int check(String spec, Progress p);   // its progress 0 to 100
        String error();
        boolean keys();   // loads the player's keys: whether it did
    }

    /** The answer; file: the one that does not match (""), why: the importer's own words, for Details */
    public static final class Result {
        public final int state;
        public final String file, why;

        Result(int state, String file, String why) { this.state = state; this.file = file; this.why = why; }
    }

    /** Every part the game reads: its RomFS as the host opens it, then each add-on. Stops at the first that is not good; a part without checksums lets the rest go on */
    static Result run(NspDirect.Manifest m, Reader r, Progress p) {
        List<String> specs = new ArrayList<>();
        List<Long> sizes = new ArrayList<>();
        long all = 0, before = 0;
        try {
            specs.add(m.romfsSpec());
            sizes.add(m.base.length() + (m.update == null || m.update.equals(m.base) ? 0 : m.update.length()));
            for (Map.Entry<Integer, NspDirect.Aoc> a : m.aoc.entrySet()) {
                if (!a.getValue().file.isFile()) continue;   // the game starts without it too
                specs.add(m.aocSpec(a.getKey()));
                sizes.add(a.getValue().file.length());
            }
        } catch (IOException e) {
            return new Result(UNREAD, "", String.valueOf(e.getMessage()));
        }
        for (long s : sizes) all += s;
        boolean keys = r.keys(), noSums = false;
        if (!keys) return new Result(UNREAD, "", r.error());
        for (int i = 0; i < specs.size(); i++) {
            long from = before, size = sizes.get(i), total = Math.max(1, all);
            int rc = r.check(specs.get(i), k -> p.on((int) ((from * 100 + size * k) / total)));
            if (rc == CHANGED) return new Result(CHANGED, fileIn(r.error()), r.error());
            if (rc == STOPPED) return new Result(STOPPED, "", "");
            if (rc == NO_SUMS) noSums = true;
            else if (rc != GOOD) return new Result(UNREAD, "", r.error());
            before += size;
        }
        return new Result(noSums ? NO_SUMS : GOOD, "", "");
    }

    /** nx_verify.c: "&lt;file&gt; is damaged: &lt;why&gt;" */
    static String fileIn(String why) {
        int k = why == null ? -1 : why.indexOf(" is damaged: ");
        return k < 0 ? "" : why.substring(0, k);
    }

    /** With the importer itself. Blocking: never on the main thread */
    public static Result run(NspDirect.Manifest m, File keys, Progress p) {
        return run(m, new Reader() {
            @Override public int check(String spec, Progress q) {
                return dev.peanuts.importer.Native.checkRomfs(spec, (step, done, total) -> q.on(total <= 0 ? 0 : (int) (done * 100 / total)));
            }
            @Override public String error() { String s = dev.peanuts.importer.Native.lastError(); return s == null ? "" : s; }
            @Override public boolean keys() { return keys.isFile() && dev.peanuts.importer.Native.keys(keys.getPath()) == 0; }
        }, p);
    }

    /** Stop (any thread), or clear an earlier one (false, before a check starts) */
    public static void stop(boolean on) { dev.peanuts.importer.Native.checkRomfsStop(on); }

    /** The files a check was made of: another path, size or date is another set, and its answer no longer counts */
    static String mark(NspDirect.Manifest m) {
        StringBuilder b = new StringBuilder();
        for (File f : files(m)) b.append(f.getPath()).append('\t').append(mark(f)).append('\n');
        return b.toString();
    }

    /** The files a direct game reads */
    public static List<File> files(NspDirect.Manifest m) {
        List<File> files = new ArrayList<>();
        if (m.base != null) files.add(m.base);
        if (m.update != null) files.add(m.update);
        for (NspDirect.Aoc a : m.aoc.values()) if (a.file != null) files.add(a.file);
        return files;
    }

    /** One file as it is now: what is kept of an import that found it altered (PeanutsPrefs.importFailed) */
    public static String mark(File f) { return f.length() + "\t" + f.lastModified(); }

    /**
     * The file an import (its message: why) stopped at because its data does not match its checksums, null for any other end. A direct build of the same file reads none
     * of that data, so without this the game went from "is damaged" to "ready to play" with nothing said (reports #6309, #5288)
     */
    static File altered(String why, List<File> inputs) {
        if (why == null || !why.contains(" not match ") || !why.contains(" checksum")) return null;
        for (File f : inputs) if (why.startsWith(f.getName() + ": ") || why.startsWith(f.getName() + " is ")) return f;
        return null;
    }

    /** What is known of a direct game's data: an import that failed on one of these very files counts until Check data finds them good. failed: PeanutsPrefs.importFailed */
    public static int known(NspDirect.Manifest m, String kept, Function<File, String> failed) {
        for (File f : files(m)) if (mark(f).equals(failed.apply(f))) return CHANGED;
        return kept(m, kept);
    }

    /** The build log's fixed word for it, on a line of its own: never the file's name. Short on purpose: a text of 16 letters or more in this source keeps every line that has it out
     *  of the reports (dm/tools/report_lines.py), the importer's own about the same file too, which they carry since 2.1.4 */
    static String words(int known) { return known == GOOD ? "good" : known == CHANGED ? "altered" : known == NO_SUMS ? "no checksums" : "not checked"; }

    /** What is kept of an answer, null for one that says nothing about the files (STOPPED, UNREAD) */
    public static String keep(NspDirect.Manifest m, Result r) {
        return r.state == GOOD || r.state == CHANGED || r.state == NO_SUMS ? r.state + "\n" + mark(m) : null;
    }

    /** The kept answer when it is of these very files, else NOT_YET */
    public static int kept(NspDirect.Manifest m, String s) {
        if (s == null || s.length() < 2 || s.charAt(1) != '\n' || !s.substring(2).equals(mark(m))) return NOT_YET;
        int v = s.charAt(0) - '0';
        return v == GOOD || v == CHANGED || v == NO_SUMS ? v : NOT_YET;
    }
}
