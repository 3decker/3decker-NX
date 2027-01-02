package dev.nxnative.android;

/** Opinion (the app's opinion window) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_opinion.py. */
public final class OpinionJvmTest {
    private static final long D = 24L * 3600 * 1000, T = 1_700_000_000_000L;

    private static void due(String name, boolean off, long at, long installed, long updated, long now) {
        System.out.println(name + "\t" + Opinion.due(off, name.contains("kept"), at, installed, updated, now));
        System.out.println("why " + name + "\t" + Opinion.notDue(off, name.contains("kept"), at, installed, updated, now));
    }

    private static java.util.Set<String> set(String... s) { java.util.Set<String> x = new java.util.HashSet<>(); for (String k : s) Opinion.pick(x, k, true); return x; }

    private static void survey() {
        System.out.println("survey turn\t" + Opinion.survey(false, 0) + Opinion.survey(false, 1) + Opinion.survey(false, 2) + Opinion.survey(true, 0));
        System.out.println("survey line\t" + Opinion.surveyText(set("chat", "interface"), set("mods"), "", "", null));
        System.out.println("survey none\t" + Opinion.surveyText(set(), set("mods", "none"), "fr", "", "") + "#" + Opinion.surveyText(set(), set("none", "saves"), "fr", "", ""));
        System.out.println("survey picks\t" + set("mods", "chat", "saves", "help").size() + Opinion.full(set("mods", "chat", "saves")) + Opinion.full(set("mods")));
        System.out.println("survey ready\t" + Opinion.surveyReady(0, set("mods"), set()) + Opinion.surveyReady(5, set(), set()) + Opinion.surveyReady(5, set(), set("none")) + Opinion.surveyReady(1, set("mods"), set()));
        String id = "0123456789abcdef0123456789abcdef";
        String[] words = {"Es *r\u00e1pida* | y /storage/emulated/0/a.nsp me@x.com\nbien", "x".repeat(900)};
        System.out.println("survey words\t" + Opinion.sendBody(4, "", "", Opinion.surveyText(set("mods"), set("chat"), "es", words[0], "M\u00e1s [colores]"), id, "3decker-NX 2.1.8 standard", "P X", "Adreno 750", "16", "es"));
        // the longest: the longest keys, both texts full, and words the scrubber makes longer
        for (String w : new String[] {words[1], "a@b.co ".repeat(200), "| ".repeat(400), "\ud55c\uae00 ".repeat(300)}) {
            String t = Opinion.surveyText(set("translation", "interface", "textures"), set("translation", "interface", "textures"), "ko", w, w);
            System.out.println("survey long\t" + t.length());
            if (t.length() > Opinion.TEXT_MAX || !t.contains(" | change: ")) throw new AssertionError(t.length() + " " + t);
            System.out.println("survey longest " + (int) w.charAt(0) + "\t" + Opinion.sendBody(4, "", "", t, id, "3decker-NX 2.1.8 standard", "P X", "Adreno 750", "16", "en"));
        }
    }

    public static void main(String[] args) {
        due("new installation", false, 0, T, T, T + D);
        due("new installation, a week later", false, 0, T, T, T + 7 * D);
        due("updated to the first version that asks", false, 0, T - 30 * D, T, T + 1);
        due("asked", false, T, T - 30 * D, T - D, T + 6 * D);
        due("asked, a week later", false, T, T - 30 * D, T - D, T + 7 * D);
        due("asked, then updated", false, T, T - 30 * D, T + D, T + D + 1);
        due("asked, updated, a week later", false, T, T - 30 * D, T + D, T + 7 * D);
        due("off", true, T, T - 30 * D, T + D, T + 90 * D);
        due("clock a little back", false, T, T - 30 * D, T - D, T - D);
        due("clock was far ahead", false, T + 900 * D, T - 30 * D, T - D, T);
        long full = 1_798_190_000_000L;   // 2026-12-25 09:13 UTC
        due("asked while the page was full", false, full, full - 30 * D, full - D, full + D / 24);
        due("asked while the page was full, off", true, full, full - 30 * D, full - D, full + D);
        due("asked the evening before", false, full - D / 2, full - 30 * D, full - D, full + D / 24);
        due("asked once it was mended", false, Opinion.FULL_TO, full - 30 * D, full - D, full + D);
        due("kept, an hour later", false, T, T - 30 * D, T - D, T + D / 24);
        due("kept, a day later", false, T, T - 30 * D, T - D, T + D);
        String id = "0123456789abcdef0123456789abcdef";
        System.out.println("thanks\t" + Opinion.thanksBody(id, "1.8.3", false, " \u00a1Feliz \"Navidad\"! /storage/emulated/0/a.nsp "));
        System.out.println("thanks, test app\t" + Opinion.thanksBody(id, "1.8.3-test", true, null));
        System.out.println("body\t" + Opinion.sendBody(4, "", "slow", " \"Bien\"\nver /storage/emulated/0/a.nsp ", "0123456789abcdef0123456789abcdef", "3decker-NX 1.8.0 standard", "P X", "Adreno 750", "16 (SDK 36)", "es"));
        System.out.println("cut\t" + (Opinion.sendBody(1, "", "", "x".repeat(3000), "", "", "", "", "", "en").length() < Opinion.TEXT_MAX + 130));
        System.out.println("lines\t" + Opinion.lines(0, "", "", "A", "D", "", "16", "en").replace('\n', '|') + " " + Opinion.lines(5, "yes", "slow", "A", "D", "G", "16", "en").replace('\n', '|'));
        System.out.println("low lines\t" + Opinion.lines(2, "", "crash", "A", "D", "", "16", "en").replace('\n', '|'));
        System.out.println("low body\t" + Opinion.sendBody(3, "no", "other", "x", "ab", "", "", "", "", "en"));
        System.out.println("ready\t" + Opinion.ready(0, "", "") + Opinion.ready(4, "", "") + Opinion.ready(3, "", "a lot of words") + Opinion.ready(1, "slow", "") + Opinion.ready(2, "other", " a ") + Opinion.ready(2, "other", "it stops"));
        System.out.println("recommend\t" + Opinion.sendBody(5, "maybe", "", "", "", "", "", "", "", "en").startsWith("{\"kind\":\"opinion\",\"stars\":5,\"recommend\":\"maybe\","));
        survey();
        System.out.println("tap\t" + ShareLink.tap(ShareLink.COPY));
        System.out.println("link\t" + ShareLink.link(ShareLink.QR));
        System.out.println("offer\t" + ShareLink.offer(0, T) + ShareLink.offer(T, T + 29 * D) + ShareLink.offer(T, T + 30 * D) + ShareLink.offer(T + 90 * D, T));
        StringBuilder q = new StringBuilder();
        for (int y = -1; y <= ShareLink.SIDE; y++) { for (int x = -1; x <= ShareLink.SIDE; x++) q.append(ShareLink.dark(x, y) ? '1' : '0'); q.append('/'); }
        System.out.println("qr\t" + q);
    }
}
