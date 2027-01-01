package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.List;

/** The reports that could not be sent (Unsent), on the JVM. Run by dm/tools/tests/test_android_unsent.py; args: an empty folder */
public final class UnsentJvmTest {
    private static int n;

    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); n++; }

    private static final String REPORT = "format: 1\ncategory: performance\nproblem: sound\ngame: Pokémon ポケモン (0100000000000001)\nsettings: a = b; c: d\\e\n#! odd = line";
    private static final long T = 1_800_000_000_000L, MIN = 60_000, DAY = 24 * 60 * MIN;

    public static void main(String[] a) throws Exception {
        File dir = new File(a[0], "unsent-reports");
        check(Unsent.list(dir, T).isEmpty() && Unsent.due(dir, T, T) == null && !dir.exists(), "none: nothing made");

        // what goes later is byte by byte what the first Send posted, whatever is in it
        StringBuilder l = new StringBuilder();
        while (l.length() < Feedback.LOG_MAX - 100) l.append("[dm] línea ").append(l.length()).append(" = \"x\"\t…\n");
        String log = l.toString(), what = "se cierra en /storage/emulated/0/a b.nsp\nescríbeme a yo@example.com \\o/";
        Unsent.keep(dir, Feedback.Kind.SOUND, "[Sound] Ñ · ★", REPORT, what, log, 41, T, true);
        Unsent.One o = Unsent.list(dir, T).get(0);
        String first = Feedback.sendBody(Feedback.Kind.SOUND, "[Sound] Ñ · ★", REPORT, what, log, 41);
        check(first.equals(Feedback.sendBody(Feedback.Kind.valueOf(o.kind), o.title, o.report, o.what, o.log, o.cont)), "the same request");
        String disk = new String(Files.readAllBytes(o.file.toPath()), StandardCharsets.UTF_8);
        check(!disk.contains("yo@example.com") && !disk.contains("storage/emulated"), "the player's words are kept as they go, cleaned");

        // while its Send runs it is not offered; one cut off with the app is, once no post can still run
        check(Unsent.due(dir, T + MIN, T + MIN / 2) == null, "being sent now");
        check(Unsent.due(dir, T + 4 * MIN, T + 3 * MIN) != null, "the app closed while it was sent");

        // it failed: kept once, not offered in the same run of the app at once, offered at the next one
        Unsent.keep(dir, Feedback.Kind.SOUND, "[Sound] Ñ · ★", REPORT, what, log, 41, T + 1000, false);
        check(Unsent.list(dir, T + 1000).size() == 1 && dir.list().length == 1, "one, not two");
        check(Unsent.due(dir, T + 5000, T - DAY) == null, "not right after its Could not send it");
        check(Unsent.due(dir, T + 5000, T + 2000) != null, "the app opens again");
        check(Unsent.due(dir, T + 2 * 60 * MIN, T - DAY) != null, "an app that was never closed");

        // tried again without a connection: its age goes on from the first time, and it goes after KEEP_MS
        long later = T + 13 * DAY;
        Unsent.keep(dir, Feedback.Kind.SOUND, o.title, o.report, o.what, null, 41, later, false);
        o = Unsent.list(dir, later).get(0);
        check(o.at == T && o.tried == later && o.log == null, "the same report, now without its log");
        check(Unsent.list(dir, T + Unsent.KEEP_MS).size() == 1 && Unsent.list(dir, T + Unsent.KEEP_MS + 1).isEmpty() && dir.list().length == 0, "too old: deleted");

        // the newest MAX; the oldest is offered first
        for (int i = 0; i < 5; i++) Unsent.keep(dir, Feedback.Kind.CRASH, "t" + i, "r" + i, "", null, 0, T + i, false);
        List<Unsent.One> all = Unsent.list(dir, T + 10);
        check(all.size() == Unsent.MAX && all.get(0).title.equals("t4") && all.get(2).title.equals("t2") && dir.list().length == Unsent.MAX, "the newest " + Unsent.MAX);
        check(Unsent.due(dir, T + 10, T + 9).title.equals("t2"), "the oldest first");

        // Delete, and a report that was sent: gone from the phone, the others stay
        Unsent.forget(dir, "t2", "r2", null, T + 10);
        check(Unsent.list(dir, T + 10).size() == 2 && Unsent.due(dir, T + 10, T + 9).title.equals("t3"), "deleted, that one alone");
        // sent without its log: the lines that came from the log are left out, and it is still the same report, so it is not offered again
        String whole = "game: G\nlast_files: a.pak 0x10+0x20\nphone: P", bare = Feedback.withoutLog(whole);
        check(bare.equals("game: G\nphone: P"), "without what came from the log");
        int before = Unsent.list(dir, T + 10).size();
        Unsent.keep(dir, Feedback.Kind.CRASH, "t4", whole, "w", "log", 0, T + 9, false);
        Unsent.keep(dir, Feedback.Kind.CRASH, "t4", bare, "w", null, 0, T + 10, true);
        check(Unsent.list(dir, T + 10).size() == before + 1, "kept once");
        Unsent.forget(dir, "t4", bare, "w", T + 10);
        check(Unsent.list(dir, T + 10).size() == before, "gone once it was sent");
        Unsent.forget(dir, "t3", "another", "", T + 10);
        check(Unsent.list(dir, T + 10).size() == 2, "another report is not touched");

        // a file that a sudden restart left empty or cut: deleted, never offered
        Files.write(new File(dir, "1-0.report").toPath(), new byte[0]);
        Files.write(new File(dir, "2-0.report").toPath(), "kind=NONE\ntitle=x\nreport=y\nat=1\ntried=1\n".getBytes(StandardCharsets.UTF_8));
        check(Unsent.list(dir, T + 10).size() == 2 && dir.list().length == 2, "damaged files go");
        File place = new File(a[0], "a-file");
        Files.write(place.toPath(), new byte[1]);
        try { Unsent.keep(new File(place, "x"), Feedback.Kind.CRASH, "t", "r", "", null, 0, T, false); check(false, "no place"); } catch (java.io.IOException e) { n++; }

        // one kept by an older version, with the amiibo's ID and UID, a made-up name and a made-up nickname: offered and sent without them, the rest as it was; once sent it goes
        File old = new File(a[0], "older");
        String placed = "[dm] amiibo: 0102030405060702-04a1b2c3d4e5f6 placed (the game was searching); game data on it: 0a0b0c0d", named = "I 3decker: amiibo: Nubecita77 placed (azul) placed (found)";
        Unsent.keep(old, Feedback.Kind.CRASH, "t", "format: 1\ncrash_line: " + placed, "", "[dm] before\n" + placed + "\n" + named + "\n[dm] amiibo: area 0a0b0c0d opened", 0, T, false);
        check(new String(Files.readAllBytes(old.listFiles()[0].toPath()), StandardCharsets.UTF_8).contains("0102030405060702"), "kept with it, as an older version did");
        Unsent.One m = Unsent.list(old, T + 1).get(0);
        String go = Feedback.sendBody(Feedback.Kind.CRASH, m.title, m.report, m.what, m.log, m.cont);
        for (String w : new String[] {"0102030405060702", "04a1b2c3d4e5f6", "Nubecita77", "azul"}) check(!go.contains(w), "which amiibo stays on the phone: " + w);
        check(m.log.equals("[dm] before\n[dm] amiibo: <amiibo> placed (the game was searching); game data on it: 0a0b0c0d\nI 3decker: amiibo: <amiibo> placed (found)\n[dm] amiibo: area 0a0b0c0d opened"), m.log);
        check(m.report.equals("format: 1\ncrash_line: [dm] amiibo: <amiibo> placed (the game was searching); game data on it: 0a0b0c0d"), m.report);
        Unsent.forget(old, m.title, m.report, m.what, T + 1);
        check(old.list().length == 0, "sent: gone");

        // the smaller log a Send asks for
        String part = Unsent.part(log, 16_000);
        check(part.length() <= 16_000 && part.length() > 12_000 && log.startsWith(part.substring(0, 3000)) && log.endsWith(part.substring(part.length() - 11_000)) && Unsent.part("x", 5).equals("x") && Unsent.part(null, 5) == null, "a smaller part");
        check(Unsent.part("y".repeat(20_000), 16_000).length() <= 16_000, "one long line");

        // answers to the developer (FollowUp)
        String k = Unsent.withAnswer("", "7:70", "sí | ya\nfunciona", T);
        check(Unsent.answer(k, "7:70", T).equals("sí | ya funciona") && Unsent.answer(k, "7:71", T).isEmpty() && Unsent.answer("", "7:70", T).isEmpty(), "an answer: " + k);
        k = Unsent.withAnswer(k, "7:70", "otra vez", T + 1);
        check(Unsent.answer(k, "7:70", T + 1).equals("otra vez") && k.split("\n").length == 1, "the newest words");
        for (int i = 0; i < 4; i++) k = Unsent.withAnswer(k, "8:" + i, "w" + i, T + 2 + i);
        check(k.split("\n").length == Unsent.MAX && Unsent.answer(k, "7:70", T).isEmpty() && Unsent.answer(k, "8:3", T).equals("w3"), "a few");
        check(Unsent.withAnswer(k, "8:3", null, T).split("\n").length == 2 && Unsent.answer(k, "8:3", T + 15 * DAY).isEmpty(), "sent or put away; too old");
        System.out.println("ok " + n);
    }
}
