package dev.peanuts.update;
// 3DECKER-NX: new file

import java.io.IOException;
import java.util.Arrays;
import java.util.Map;
import java.util.TreeSet;

/** PieceList: the index of a release's pieces, and what goes in and out for the consoles ticked */
public final class PieceListJvmTest {
    private static final String SHA = "0123456789abcdef".repeat(4), OK = "version\t7\nbase\tn-base.split\t10\t" + SHA + "\npsp\tn-piece-psp.split\t20\t" + SHA + "\n3ds\tn-piece-3ds.split\t30\t" + SHA + "\n";

    private static void is(Object want, Object got) { if (!want.equals(got)) throw new AssertionError("want " + want + ", got " + got); }
    private static TreeSet<String> set(String... s) { return new TreeSet<>(Arrays.asList(s)); }

    private static void bad(String text) {
        try { PieceList.index(text, 7); } catch (IOException e) { return; }
        throw new AssertionError("taken: " + text);
    }

    public static void main(String[] a) throws IOException {
        Map<String, PieceList.Piece> m = PieceList.index(OK, 7);
        is(set("3ds", "base", "psp"), new TreeSet<>(m.keySet()));
        is(20L, m.get("psp").size);
        is("n-piece-psp.split", m.get("psp").file);
        bad(OK.replace("version\t7", "version\t8"));
        bad(OK.replace("version\t7\n", ""));
        bad(OK.replace("n-piece-psp", "../psp"));
        bad(OK.replace("n-piece-psp.split", "n-piece-psp.apk"));
        bad(OK.replace("\t20\t", "\t-1\t"));
        bad(OK.replace("\t20\t", "\t20\tx"));
        bad(OK + "psp\tother.split\t20\t" + SHA + "\n");

        PieceList.Plan p = new PieceList.Plan(false, set("psp", "gc"), set("psp", "3ds"));   // one in and one out, in one step
        is(set("3ds"), p.add); is(set("gc"), p.remove);
        p = new PieceList.Plan(false, set("psp"), set());   // the base alone is an app
        is(set(), p.add); is(set("psp"), p.remove); is(false, p.nothing());
        is(true, new PieceList.Plan(false, set("psp"), set("psp")).nothing());
        p = new PieceList.Plan(true, set(), set("psp"));   // from the full app: the base and what is wanted, and nothing to take out by name
        is(set("psp"), p.add); is(set(), p.remove); is(false, p.nothing());
        is(false, new PieceList.Plan(true, set(), set()).nothing());
    }
}
