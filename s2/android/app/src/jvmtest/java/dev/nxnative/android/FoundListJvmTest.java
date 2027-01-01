package dev.nxnative.android;

import java.io.File;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** FoundList on a folder of made-up files: dm/tools/tests/test_android_switch2_folder.py (repository root) runs it */
public final class FoundListJvmTest {
    static int n;
    static void check(boolean ok, String what) { n++; if (!ok) throw new AssertionError(what); }

    static final String A = "0400000000010000", B = "0400000000020000", C = "0400000000030000", D = "0400000000040000", E = "0400000000050000", ED = "0400000000050001", X = "0400000000060000";

    static final class Fake implements FoundList.Home {
        final List<String> looks = new ArrayList<>(), cards = new ArrayList<>();
        final Set<String> listed = new HashSet<>(), removed = new HashSet<>();
        boolean refuse;
        @Override public boolean listed(String id) { return listed.contains(id); }
        @Override public boolean removed(String id) { return removed.contains(id); }
        @Override public boolean known(String id) { return !id.equals(X); }
        @Override public FoundList.Look look(File f) {
            String name = f.getName();
            looks.add(name);
            if (name.startsWith("locked")) return new FoundList.Look(null, true);
            if (name.startsWith("broken")) return new FoundList.Look(null, false);
            return new FoundList.Look(name.startsWith("edition") ? ED : name.startsWith("x") ? X : name.startsWith("a") ? A : B, false);
        }
        @Override public boolean add(File f, String id) { if (refuse) return false; listed.add(id); cards.add(id + " " + f.getName()); return true; }
    }

    static List<String[]> found(File dir, String... nameAndId) {
        List<String[]> l = new ArrayList<>();
        for (int i = 0; i < nameAndId.length; i += 2) l.add(new String[] {new File(dir, nameAndId[i]).getPath(), nameAndId[i + 1]});
        return l;
    }

    static List<String> names(List<String> paths) {
        List<String> l = new ArrayList<>();
        for (String p : paths) l.add(new File(p).getName());
        return l;
    }

    static List<String> files(List<String[]> imports) {
        List<String> l = new ArrayList<>();
        for (String[] x : imports) l.add(x[0]);
        return names(l);
    }

    public static void main(String[] args) throws Exception {
        File d = new File(args[0]);
        for (String s : new String[] {"a.xci", "a.nup", "b.nsp", "locked.nsp", "locked.xci", "d.nsz", "broken.nup", "edition.nup", "x.nup", "x.xci"}) Files.write(new File(d, s).toPath(), new byte[3]);

        Fake h = new Fake();
        List<String[]> all = found(d, "a.xci", A, "a.nup", A, "b.nsp", B.toLowerCase(java.util.Locale.ROOT), "locked.xci", C, "locked.nsp", C, "d.nsz", D, "edition.nup", E, "x.nup", X, "x.xci", X);
        FoundList.Result r = FoundList.take(all, h);
        check(h.cards.equals(List.of(A + " a.nup", ED + " edition.nup", B + " b.nsp")), "one card a game, from the file that needs no import: " + h.cards);
        check(r.added == 3, "how many: " + r.added);
        check(names(r.left).equals(List.of("locked.xci", "locked.nsp", "d.nsz", "x.nup", "x.xci")), "the rest, in the order given: " + names(r.left));
        check(files(r.imports).equals(List.of("locked.nsp", "d.nsz")), "to import: one file a game, never a game without a profile: " + files(r.imports));
        check(r.imports.get(1)[1].equals(D), "with its title ID");
        check(h.looks.equals(List.of("a.nup", "edition.nup", "x.nup", "b.nsp", "locked.nsp")), "no .xci or .nsz is opened: " + h.looks);

        // the next scan: nothing is opened again
        h.looks.clear();
        r = FoundList.take(all, h);
        check(h.looks.isEmpty() && r.added == 0 && h.cards.size() == 3, "a second scan opens no file: " + h.looks);
        check(names(r.left).equals(List.of("locked.xci", "locked.nsp", "d.nsz", "x.nup", "x.xci")), "and says the same: " + names(r.left));

        // the player takes one off: it stays off, in every file of it
        h.listed.remove(A);
        h.removed.add(A);
        h.cards.clear();
        r = FoundList.take(all, h);
        check(h.cards.isEmpty() && r.added == 0 && names(r.left).contains("a.nup") && !files(r.imports).contains("a.xci"), "a removed game does not come back: " + h.cards + files(r.imports));
        h.listed.add(ED); h.removed.add(E);
        check(FoundList.take(found(d, "edition.nup", E), h).added == 0, "an Edition's card: once");

        // a file that was being copied is opened again once it changed, and a card refused by the launcher leaves the file in the list
        Fake g = new Fake();
        r = FoundList.take(found(d, "broken.nup", D), g);
        check(r.added == 0 && r.imports.isEmpty() && names(r.left).equals(List.of("broken.nup")), "unreadable: left");
        FoundList.take(found(d, "broken.nup", D), g);
        check(g.looks.size() == 1, "not opened twice");
        Files.write(new File(d, "broken.nup").toPath(), new byte[5]);
        FoundList.take(found(d, "broken.nup", D), g);
        check(g.looks.size() == 2, "opened again when it changed");
        g.refuse = true;
        check(names(FoundList.take(found(d, "a.nup", A), g).left).equals(List.of("a.nup")), "no card: left");

        check(FoundList.with("", List.of(B, A.toLowerCase(java.util.Locale.ROOT))).equals(A + " " + B) && FoundList.with(A, List.of(A)).equals(A), "the removed games");
        check(FoundList.has(A + " " + B, B.toLowerCase(java.util.Locale.ROOT)) && !FoundList.has("", A) && !FoundList.has(null, A), "is one of them");
        System.out.println("ok " + n);
    }
}
