package dev.nxnative.android;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Feedback on the JVM: each argument is scrubbed and printed on its own line ("scrub <text>"); then a sample report, its link's length and the report read back.
 * Run by dm/tools/tests/test_android_feedback.py.
 */
public final class FeedbackJvmTest {
    public static void main(String[] a) {
        for (String s : a) System.out.println("scrub\t" + Feedback.scrub(s, 300));
        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", "Game (0100000000000001)");
        f.put("gpu", "Adreno 750");
        f.put("empty", "");
        f.put("settings", "Resolution: 1x; Upscaler: SGSR 1");
        String r = Feedback.report(Feedback.Kind.PERFORMANCE, 4, f);
        System.out.println("parsed\t" + Feedback.parse(r));
        System.out.println("title\t" + Feedback.title(Feedback.Kind.PERFORMANCE, "Game", "Adreno 750", null, 4));
        StringBuilder big = new StringBuilder();
        for (int i = 0; i < 400; i++) big.append("k").append(i).append(": ").append("x".repeat(40)).append('\n');
        String u = Feedback.url(Feedback.Kind.CRASH, "t", big.toString().trim());
        System.out.println("long\t" + (u.length() <= Feedback.MAX_URL) + " " + u.startsWith(Feedback.NEW_ISSUE + "?template=1_crash.yml&title=t&report=k0%3A"));
        System.out.println("send\t" + Feedback.sendBody(Feedback.Kind.WORKS, "[Works] \"Q\"", "format: 1\nk: v", "line\tone\\ /storage/emulated/0/x.nsp"));
        // the player's words (report #128): a file name goes as one word, the clause around it stays
        System.out.println("words\t" + Feedback.scrubWords("Probé otra copia, el archivo FIFA 23 [01001C8016B4E000][v0].nsp solamente, no deja /storage/emulated/0/a b.xci y yo@example.com", 300));
        System.out.println("ram\t" + Feedback.ramGb(7_600_000_000L) + " " + Feedback.ramGb(11L << 30));
        try {   // a run log: its excerpt keeps the head and the end, drops ids, keys and file names
            java.io.File log = java.io.File.createTempFile("game", ".log");
            StringBuilder l = new StringBuilder("[nxlaunch] build 3decker-nx-1.4.3\n[nxlaunch] env DM_UID=1e977b330892972fff384f29d15db2d8\n"
                    + "[nxlaunch] env DM_ROMFS=nsp:/storage/emulated/0/Download/Some Game [0100ABC][v0].nsp\n[nxlaunch] env DM_ROMFS_OVERLAY=/storage/emulated/0/SWITCH/MY GAMES/mods/Sponge Bob/romfs\n[nxlaunch] device x; game /storage/emulated/0/SWITCH/MY GAMES/01/Some Game.nup; pack /storage/emulated/0/SWITCH/MY GAMES/01/pack\nprod key = 0123456789abcdef0123456789abcdef0123\n");
            for (int i = 0; i < 5000; i++) l.append("[dm] frame ").append(i).append(" ok\n");
            l.append("[dm] CRASH sig=7 reading /storage/emulated/0/Games/My Dump.xci\n");
            java.nio.file.Files.write(log.toPath(), l.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String x = Feedback.logExcerpt(log);
            log.delete();
            System.out.println("logx\t" + x.startsWith("[nxlaunch] build 3decker-nx-1.4.3") + " " + x.contains("CRASH sig=7") + " " + x.contains("lines not sent")
                    + " " + !x.contains("DM_UID") + " " + !x.contains("DM_ROMFS=") + " " + !x.contains("0123456789abcdef0123") + " " + !x.contains("My Dump") + " " + !x.contains("/storage")
                    + " " + (x.length() <= Feedback.LOG_MAX) + " " + !x.contains("frame 100 ok")
                    + " " + (!x.contains("MY GAMES") && !x.contains("Sponge") && x.contains("env DM_ROMFS_OVERLAY=<path>\n") && x.contains("game <path>; pack <path>\n")));
            // a crash followed by a long thread dump: the lines that ran before it and the [RED] lines before it come with its header
            StringBuilder d = new StringBuilder("[nxlaunch] build 3decker-nx-1.5.5\n");
            for (int i = 0; i < 3000; i++) d.append("[dm] frame ").append(i).append(" ok\n");
            d.append("[dm] [RED] vk: early red line\n");
            for (int i = 0; i < 3000; i++) d.append("[dm] step ").append(i).append(" ok\n");
            d.append("[dm] [RED] vk: late red line\n[dm] last line before\n[dm] CRASH sig=11 addr=0x10\n[dm] bt: main+0x1\n");
            for (int i = 0; i < 2000; i++) d.append("[dm] thread 0x").append(Integer.toHexString(0x1000 + i)).append(" '").append("w".repeat(60)).append("' waits\n");
            java.nio.file.Files.write(log.toPath(), d.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String y = Feedback.logExcerpt(log);
            log.delete();
            int at = y.indexOf("CRASH sig=11");
            System.out.println("logpre\t" + (at >= 0) + " " + y.contains("[dm] bt: main+0x1") + " " + (y.indexOf("last line before") > at) + " " + y.contains("late red line")
                    + " " + y.contains("early red line") + " " + y.contains("step 2999 ok") + " " + !y.contains("step 2900 ok") + " " + (y.length() <= Feedback.LOG_MAX));
            // spam (report #65): a block of six lines repeated hundreds of times, with logcat time/pid prefixes, between the useful lines
            StringBuilder m = new StringBuilder("[nxlaunch] build 3decker-nx-1.5.5\n");
            for (int i = 0; i < 100; i++) m.append("[dm] boot ").append(i).append('\n');
            m.append("[dm] useful one\n");
            for (int k = 0; k < 2; k++) {
                for (int i = 0; i < 400; i++) for (int j = 2; j < 8; j++)
                    m.append(String.format("12-20 10:%02d:%02d.%03d  4321  %d I nx: [dm] hid: the game disconnects npad 0x%d (player %d) /storage/emulated/0/x.nsp%n", i / 60, i % 60, j * 7, 4400 + j, j, j + 1));
                m.append(k == 0 ? "[dm] useful two\n" : "[dm] [RED] vk: useful red\n");
            }
            for (int i = 0; i < 50; i++) m.append("[dm] same line\n");
            m.append("[dm] useful three\n");
            java.nio.file.Files.write(log.toPath(), m.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            String z = Feedback.logExcerpt(log);
            log.delete();
            int npad = z.split("disconnects npad", -1).length - 1;
            System.out.println("logspam\t" + z.contains("useful one") + " " + z.contains("useful two") + " " + z.contains("useful red") + " " + z.contains("useful three")
                    + " " + z.contains("[dm] boot 99") + " " + (npad == 12) + " " + z.contains("[… the 6 lines above repeat 399 more times]")
                    + " " + z.contains("[… the line above repeats 49 more times]") + " " + !z.contains("/storage") + " " + (z.length() <= Feedback.LOG_MAX)
                    + " " + (z.indexOf("useful one") < z.indexOf("useful two") && z.indexOf("useful two") < z.indexOf("useful red") && z.indexOf("useful red") < z.indexOf("useful three")));
            System.out.println("sendlog\t" + Feedback.sendBody(Feedback.Kind.CRASH, "[Crash] G", "format: 1", "", "a\nb").endsWith(",\"log\":\"a\\nb\"}"));
        } catch (java.io.IOException e) { throw new RuntimeException(e); }
    }
}
