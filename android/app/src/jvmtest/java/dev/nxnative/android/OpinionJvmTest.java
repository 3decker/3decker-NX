package dev.nxnative.android;

/** Opinion (the app's opinion window) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_opinion.py. */
public final class OpinionJvmTest {
    private static final long D = 24L * 3600 * 1000, T = 1_700_000_000_000L;

    private static void due(String name, boolean off, long at, long installed, long updated, long now) {
        System.out.println(name + "\t" + Opinion.due(off, name.contains("kept"), at, installed, updated, now));
        System.out.println("why " + name + "\t" + Opinion.notDue(off, name.contains("kept"), at, installed, updated, now));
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
        System.out.println("body\t" + Opinion.sendBody(4, "", " \"Bien\"\nver /storage/emulated/0/a.nsp ", "3decker-NX 1.8.0 standard", "P X", "Adreno 750", "16 (SDK 36)", "es"));
        System.out.println("cut\t" + (Opinion.sendBody(1, "", "x".repeat(3000), "", "", "", "", "en").length() < Opinion.TEXT_MAX + 120));
        System.out.println("lines\t" + Opinion.lines(0, "", "A", "D", "", "16", "en").replace('\n', '|') + " " + Opinion.lines(5, "yes", "A", "D", "G", "16", "en").replace('\n', '|'));
        System.out.println("recommend\t" + Opinion.sendBody(5, "maybe", "", "", "", "", "", "en").startsWith("{\"kind\":\"opinion\",\"stars\":5,\"recommend\":\"maybe\","));
        System.out.println("tap\t" + ShareLink.tap(ShareLink.COPY));
        System.out.println("link\t" + ShareLink.link(ShareLink.QR));
        System.out.println("offer\t" + ShareLink.offer(0, T) + ShareLink.offer(T, T + 29 * D) + ShareLink.offer(T, T + 30 * D) + ShareLink.offer(T + 90 * D, T));
        StringBuilder q = new StringBuilder();
        for (int y = -1; y <= ShareLink.SIDE; y++) { for (int x = -1; x <= ShareLink.SIDE; x++) q.append(ShareLink.dark(x, y) ? '1' : '0'); q.append('/'); }
        System.out.println("qr\t" + q);
    }
}
