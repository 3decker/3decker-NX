package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

/**
 * One card per game on Home. Two list entries are the same game when their dump paths name the same file (canon: the shared storage's aliases, "//", a trailing
 * '/', symbolic links), or when they are of the same title and the same game build (BuildCheck.gameKey: a folder and the .nup made from it). Entries are added
 * through {@link #matches} (an add replaces the entries it matches) and a list that already has duplicates is collapsed by {@link #collapse}, which keeps the
 * entry that is ready to play, else the one played last, else the one added last; no file is touched. No Android classes: the JVM test (GameListJvmTest) runs it.
 */
public final class GameList {
    private GameList() {}

    /** What the list logic reads of an entry (Game) */
    interface View {
        String titleId();
        String gameDir();
        long used();   // when it was last started (ms), 0: never
    }

    /** One name per file: Frontend.normal (aliases of the shared storage, "//", "/./", a trailing '/'), then the file system's canonical path when it resolves */
    static String canon(String path) {
        if (path == null || path.isEmpty()) return path;
        String n = Frontend.normal(path);
        try {
            File f = new File(n);
            if (f.exists()) n = Frontend.normal(f.getCanonicalPath());
        } catch (IOException | SecurityException e) {
            // the plain normal form
        }
        return n;
    }

    public static boolean samePath(String a, String b) { return a != null && b != null && canon(a).equals(canon(b)); }

    /**
     * Whether two title IDs on one file are two programs of a collection's .nup (Pack.nupMembers: Kingdom Hearts HD 1.5+2.5 ReMIX's games, programs 1 and 3 of
     * one application), each a game with a card of its own: another title ID of the same application in the same .nup
     */
    static boolean otherProgram(String idA, String idB, String gameDir) {
        if (idA == null || idB == null || idA.equalsIgnoreCase(idB) || gameDir == null || !gameDir.toLowerCase(java.util.Locale.ROOT).endsWith(".nup")) return false;
        try { return (Long.parseUnsignedLong(idA, 16) & ~0xFL) == (Long.parseUnsignedLong(idB, 16) & ~0xFL); } catch (NumberFormatException e) { return false; }
    }

    /** Whether two entries are the same game: the same file (not another program of a collection's .nup), or the same title with the same known build key */
    static boolean same(View a, String keyA, View b, String keyB) {
        if (samePath(a.gameDir(), b.gameDir()) && !otherProgram(a.titleId(), b.titleId(), a.gameDir())) return true;
        return a.titleId().equalsIgnoreCase(b.titleId()) && keyA != null && keyA.equals(keyB);
    }

    /** The indexes of the list's entries that an entry for (titleId, gameDir, key) replaces: the same file, or the same title and build */
    static <T extends View> List<Integer> matches(List<T> list, String titleId, String gameDir, String key, Function<T, String> keyOf) {
        List<Integer> out = new ArrayList<>();
        String c = canon(gameDir);
        for (int i = 0; i < list.size(); i++) {
            T g = list.get(i);
            if (canon(g.gameDir()).equals(c) && !otherProgram(g.titleId(), titleId, gameDir)) { out.add(i); continue; }
            if (key != null && g.titleId().equalsIgnoreCase(titleId) && key.equals(keyOf.apply(g))) out.add(i);
        }
        return out;
    }

    /** Entries of the same title that are another dump (another path, and another build when both are known, or a build that cannot be told): the user decides */
    static <T extends View> List<Integer> others(List<T> list, String titleId, String gameDir, String key, Function<T, String> keyOf) {
        List<Integer> same = matches(list, titleId, gameDir, key, keyOf), out = new ArrayList<>();
        for (int i = 0; i < list.size(); i++) if (!same.contains(i) && list.get(i).titleId().equalsIgnoreCase(titleId)) out.add(i);
        return out;
    }

    /**
     * The list with one entry per game, in the order of the entries kept. Of the entries that are one game (same, transitively), the one kept is: ready (ready),
     * else the one with the latest used, else the latest in the list. The list itself is not changed.
     */
    static <T extends View> List<T> collapse(List<T> list, Function<T, String> keyOf, Predicate<T> ready) {
        int n = list.size();
        String[] keys = new String[n];
        for (int i = 0; i < n; i++) keys[i] = keyOf.apply(list.get(i));
        int[] group = new int[n];
        for (int i = 0; i < n; i++) group[i] = i;
        for (int i = 0; i < n; i++)
            for (int j = i + 1; j < n; j++)
                if (same(list.get(i), keys[i], list.get(j), keys[j])) union(group, i, j);
        Boolean[] isReady = new Boolean[n];
        int[] best = new int[n];
        java.util.Arrays.fill(best, -1);
        for (int i = 0; i < n; i++) {
            int r = find(group, i);
            if (best[r] < 0) { best[r] = i; continue; }
            if (better(list, ready, isReady, i, best[r])) best[r] = i;
        }
        List<T> out = new ArrayList<>();
        for (int i = 0; i < n; i++) if (best[find(group, i)] == i) out.add(list.get(i));
        return out;
    }

    // ---- 3DECKER-NX: the entry an added copy took the place of ----

    private static final int REPLACED_MAX = 64;

    /** An entry that left the list because another copy of the same title and build was added (Game.put); by: that copy's path */
    static final class Replaced<T> {
        final String by;
        final T was;

        Replaced(String by, T was) { this.by = by; this.was = was; }
    }

    private static boolean is(View g, View x) { return g.titleId().equalsIgnoreCase(x.titleId()) && samePath(g.gameDir(), x.gameDir()); }

    /** The replaced entries once now is on the list in place of gone: gone's copies are kept by now's path; now itself is on the list again, so no longer replaced */
    static <T extends View> List<Replaced<T>> replaced(List<Replaced<T>> kept, T now, List<T> gone) {
        List<Replaced<T>> out = new ArrayList<>(kept);
        out.removeIf(r -> is(r.was, now));
        for (T g : gone) {
            if (samePath(g.gameDir(), now.gameDir())) continue;   // the same file by another spelling: the same entry
            out.removeIf(r -> is(r.was, g) && samePath(r.by, now.gameDir()));
            out.add(new Replaced<>(now.gameDir(), g));
        }
        while (out.size() > REPLACED_MAX) out.remove(0);
        return out;
    }

    /**
     * The list without the entries that go; where one of them had taken another copy's place, that copy's entry is back in it as it was, when its file is still
     * there and it is not on the list. kept loses what was used. No file is touched
     */
    static <T extends View> List<T> without(List<T> list, Predicate<T> goes, List<Replaced<T>> kept, Predicate<T> there) {
        List<T> out = new ArrayList<>();
        for (T g : list) if (!goes.test(g)) out.add(g);
        int at = 0;
        for (T g : list) {
            if (!goes.test(g)) { at++; continue; }
            for (Replaced<T> r : new ArrayList<>(kept)) {
                if (!r.was.titleId().equalsIgnoreCase(g.titleId()) || !samePath(r.by, g.gameDir())) continue;
                kept.remove(r);
                if (goes.test(r.was) || !there.test(r.was) || out.stream().anyMatch(x -> is(x, r.was))) continue;
                out.add(at++, r.was);
            }
        }
        return out;
    }

    /**
     * 3DECKER-NX: of the copies of one game the folders hold, the one a scan works from: base, unless the list has another copy of the same build in its place (all: the
     * list's files, ready: those that play). An update or DLC beside a game is beside that copy, and preparing again starts from it
     */
    public static String copyInUse(String base, List<String> copies, List<String> all, List<String> ready, java.util.function.BiPredicate<String, String> sameBuild) {
        for (String x : all) if (samePath(x, base)) return base;
        for (String c : copies)
            for (String x : ready) if (samePath(x, c) && sameBuild.test(c, base)) return c;
        return base;
    }

    private static <T extends View> boolean better(List<T> list, Predicate<T> ready, Boolean[] isReady, int a, int b) {
        boolean ra = readyAt(list, ready, isReady, a), rb = readyAt(list, ready, isReady, b);
        if (ra != rb) return ra;
        long ua = list.get(a).used(), ub = list.get(b).used();
        if (ua != ub) return ua > ub;
        return a > b;
    }

    private static <T extends View> boolean readyAt(List<T> list, Predicate<T> ready, Boolean[] isReady, int i) {
        if (isReady[i] == null) isReady[i] = ready.test(list.get(i));
        return isReady[i];
    }

    private static int find(int[] g, int i) {
        while (g[i] != i) i = g[i] = g[g[i]];
        return i;
    }

    private static void union(int[] g, int a, int b) {
        int ra = find(g, a), rb = find(g, b);
        if (ra != rb) g[Math.max(ra, rb)] = Math.min(ra, rb);
    }
}
