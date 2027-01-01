package dev.peanuts.update;
// 3DECKER-NX: new file

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.function.BooleanSupplier;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The consoles as APKs of their own (android/app/pieces.tsv, tools/release/cut_pieces.py), without Android: a release's pieces by their names, what a change puts in and takes out,
 * and the download of several pieces as one. Each piece is a whole file or the small update (SmallUpdate) that makes it from an APK that is installed: the full app makes every
 * piece of its own version that way, with next to no download. PieceListJvmTest
 */
public final class PieceList {
    private PieceList() {}

    public static final String BASE = "base";
    /** No .apk, and no name the small updates of the whole app have: an app from before the pieces takes neither (UpdateCheck.apk, SmallUpdate.NAME) */
    private static final Pattern WHOLE = Pattern.compile("3decker-nx-[0-9.]{5,40}-(?:piece-([a-z0-9]{2,16})|base)\\.split"),
            SMALL = Pattern.compile("update-piece-([a-z0-9]{2,16})-[0-9.]{5,40}-to-[0-9.]{5,40}-([0-9a-f]{16})\\.patch");

    static ApkDownload.Want whole(List<ApkDownload.Want> release, String key) {
        for (ApkDownload.Want w : release) {
            Matcher m = WHOLE.matcher(w.name);
            if (m.matches() && key.equals(m.group(1) == null ? BASE : m.group(1)) && good(w)) return w;
        }
        return null;
    }

    private static boolean good(ApkDownload.Want w) { return w.sha256 != null && w.sha256.matches("[0-9a-f]{64}") && w.size > 0; }

    /** What one step does: the pieces that go in and the splits that leave. whole: everything wanted goes in, over the base too (from the full app, or to another version) */
    static final class Plan {
        final boolean whole;
        final TreeSet<String> add = new TreeSet<>(), remove = new TreeSet<>();
        Plan(boolean whole, Collection<String> have, Collection<String> want) {
            this.whole = whole;
            add.addAll(want);
            if (whole) add.add(BASE); else { add.removeAll(have); remove.addAll(have); remove.removeAll(want); }
        }
        boolean nothing() { return add.isEmpty() && remove.isEmpty(); }
    }

    /** One piece to get: small, made from the installed file from, or null: the whole file */
    static final class Item {
        final String key;
        final ApkDownload.Want whole, small;
        final File from, dir, smallDir;
        Item(String key, ApkDownload.Want whole, ApkDownload.Want small, File from, File root) {
            this.key = key; this.whole = whole; this.small = small; this.from = from;
            dir = new File(root, key); smallDir = new File(root, key + "-small");
        }
        long size() { return small != null ? small.size : whole.size; }
        boolean here() { return ApkDownload.apk(dir).isFile() && ApkDownload.have(dir, whole) == whole.size; }
        long have() { return here() ? size() : small != null ? ApkDownload.have(smallDir, small) : ApkDownload.have(dir, whole); }
        /** Free space it still needs: the rest of the download, the piece made of it, and the installer's copy */
        long need() { return here() ? whole.size : size() - have() + (small != null ? whole.size : 0) + whole.size; }
        /** Its name in the installer's session */
        String apk() { return BASE.equals(key) ? "base.apk" : "split_" + key + ".apk"; }
    }

    /** installed: the installed APKs by their SHA-256. small: small updates may be used. Throws GONE when the release lacks a piece */
    static List<Item> items(Collection<String> keys, List<ApkDownload.Want> release, Map<String, File> installed, File root, boolean small) throws Problem {
        List<Item> out = new ArrayList<>();
        for (String k : keys) {
            ApkDownload.Want w = whole(release, k), best = null;
            if (w == null) throw new Problem(Problem.Why.GONE, "the release has no piece " + k);
            File from = null;
            if (small) for (ApkDownload.Want s : release) {
                Matcher m = SMALL.matcher(s.name);
                if (!m.matches() || !m.group(1).equals(k) || !good(s) || s.size <= Patch.HEAD || s.size >= (best != null ? best.size : w.size)) continue;
                for (Map.Entry<String, File> e : installed.entrySet()) if (e.getKey().startsWith(m.group(2))) { best = s; from = e.getValue(); }
            }
            out.add(new Item(k, w, best, from, root));
        }
        return out;
    }

    /** All are here, nothing is left to download */
    static boolean here(List<Item> l) { for (Item i : l) if (!i.here()) return false; return true; }
    static long size(List<Item> l) { long n = 0; for (Item i : l) n += i.size(); return n; }
    static long have(List<Item> l) { long n = 0; for (Item i : l) n += i.have(); return n; }
    static long need(List<Item> l) { long n = ApkDownload.MARGIN; for (Item i : l) n += i.need(); return n; }

    /** Every piece in its folder, each checked. p counts the download of them all */
    static Map<Item, File> run(List<Item> l, Predicate<String> host, ApkDownload.Web web, ApkDownload.Device d, ApkDownload.Progress p, BooleanSupplier stop) throws Problem {
        long need = need(l), free = d.free(), all = size(l), before = 0;
        if (free < need) throw Problem.space(need, free);
        Map<Item, File> out = new LinkedHashMap<>();
        for (Item i : l) {
            long at = before;
            ApkDownload.Progress one = (n, total) -> p.at(at + Math.min(n, i.size()), all);
            if (i.here() || i.small == null) out.put(i, ApkDownload.run(i.dir, i.whole, host, web, d, (n, total) -> p.at(at + (i.size() == i.whole.size ? n : i.size()), all), stop));
            else try { out.put(i, SmallUpdate.run(i.dir, i.smallDir, i.small, i.whole, i.from, host, web, d, one, (n, total) -> { }, stop)); }
            catch (Problem e) { throw e.why == Problem.Why.PATCH ? Problem.patch(i.whole.size, i.key + ": " + e.getMessage()) : e; }
            before += i.size();
            p.at(before, all);
        }
        return out;
    }

    // ---- The table and the base's own list

    /** What each console weighs in the full APK, by pieces.tsv: files are the APK's names and sizes. Only the consoles whose library is there */
    static Map<String, Long> weigh(String table, Map<String, Long> files) {
        Map<String, Long> out = new LinkedHashMap<>();
        for (String l : table.split("\r?\n")) {
            String[] c = l.split("\t");
            if (l.startsWith("#") || c.length != 3 || !files.containsKey("lib/arm64-v8a/" + c[1])) continue;
            List<Pattern> in = new ArrayList<>();
            for (String g : c[2].split(",")) {
                StringBuilder b = new StringBuilder();
                for (String x : g.trim().replaceFirst("^\\+", "").split("\\*", -1)) b.append(Pattern.quote(x)).append(".*");
                in.add(Pattern.compile(b.substring(0, b.length() - 2)));
            }
            long n = 0;
            for (Map.Entry<String, Long> f : files.entrySet()) for (Pattern p : in) if (p.matcher(f.getKey()).matches()) { n += f.getValue(); break; }
            out.put(c[0], n);
        }
        return out;
    }

    /** The base's list of its release's consoles and their sizes (cut_pieces.py writes it); throws when it cannot be read */
    static Map<String, Long> listed(String text) throws IOException {
        Map<String, Long> out = new LinkedHashMap<>();
        for (String l : text.split("\r?\n")) {
            if (l.isEmpty()) continue;
            String[] c = l.split("\t");
            if (c.length != 2 || !c[0].matches("[a-z0-9]{2,16}") || !c[1].matches("[1-9][0-9]{0,9}")) throw new IOException("the list of consoles cannot be read");
            out.put(c[0], Long.parseLong(c[1]));
        }
        return out;
    }
}
