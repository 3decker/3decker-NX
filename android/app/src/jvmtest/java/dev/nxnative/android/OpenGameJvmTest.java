package dev.nxnative.android;

import java.io.File;
import java.io.InputStream;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.CountDownLatch;

/**
 * OpenGameMark (dm/tools/tests/test_android_open_game.py): which console's game is open, each console in turn, and the mark a game's screen holds from another process.
 * {@code <scratch folder>}: the checks, which start this class again as {@code hold <folder> <process>}: the game's process, told by a letter what its screen does
 */
public final class OpenGameJvmTest {
    private static final String PKG = "dev.test";
    private static int n;

    private static void eq(Object want, Object got, String what) {
        n++;
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError(what + ": " + got + ", not " + want);
    }

    private static Set<String> set(String... s) { return new HashSet<>(Arrays.asList(s)); }

    public static void main(String[] a) throws Exception {
        if (a[0].equals("hold")) { hold(new File(a[1]), a[2]); return; }
        File dir = new File(a[0], "open-game");
        String[][] all = {{"switch", ":game", "dev.nxnative.android.GameActivity"}, {"switch2", ":game_s2", "dev.nxnative.android.s2.GameActivity"},
                {"gc", ":gc", "org.dolphinemu.dolphinemu.activities.EmulationActivity"}, {"wiiu", ":wiiu_emu", "info.cemu.cemu.emulation.EmulationActivity"},
                {"3ds", ":n3ds", "org.citra.citra_emu.activities.EmulationActivity"}, {"n64", ":n64", "dev.nxnative.android.N64Activity"}, {"gba", ":retro", "dev.nxnative.android.GbaActivity"}};
        Set<String> app = set(PKG, PKG + ":pack", PKG + ":wiiu", PKG + ":readiness"), home = set("dev.nxnative.android.MainActivity", "org.dolphinemu.dolphinemu.ui.main.MainActivity");
        eq(null, OpenGameMark.open(PKG, app, home, dir), "nothing but the app");
        eq(false, dir.exists(), "asking makes no folder");
        eq(all.length, OpenGameMark.CONSOLES.length, "every process is here");
        for (String[] c : all) {
            Set<String> alive = new HashSet<>(app), screens = new HashSet<>(home);
            screens.add(c[2]);
            eq(null, OpenGameMark.open(PKG, alive, screens, dir), c[0] + ": its screen in a task whose process is gone");
            alive.add(PKG + c[1]);
            eq(c[0], OpenGameMark.open(PKG, alive, screens, dir), c[0] + ": its screen there");
            boolean sw = c[0].startsWith("switch");
            eq(sw ? c[0] : null, OpenGameMark.open(PKG, alive, home, dir), c[0] + ": the process without a game's screen");
            eq(!sw, OpenGameMark.byScreen(c[1]), c[0] + ": by its screen");
            if (sw) continue;
            // the game's own process, its screen under another one (its settings) so that the tasks do not name it
            Process p = new ProcessBuilder(System.getProperty("java.home") + "/bin/java", "-cp", System.getProperty("java.class.path"), OpenGameJvmTest.class.getName(), "hold", dir.getPath(), c[1])
                    .redirectError(ProcessBuilder.Redirect.INHERIT).start();
            try {
                eq(c[0], after(p, 'c', alive, home, dir), c[0] + ": open, left in the background");
                eq(c[0], after(p, 'c', alive, home, dir), c[0] + ": made again");
                eq(c[0], after(p, 'd', alive, home, dir), c[0] + ": the earlier screen of the two gone");
                eq(null, after(p, 'd', alive, home, dir), c[0] + ": closed by Android without an end, the process there");
                eq(c[0], after(p, 'c', alive, home, dir), c[0] + ": another game");
                boolean writes = c[0].equals("gba") || c[0].equals("n64") || c[0].equals("wiiu");   // the process ends with the game, after the screen's end
                eq(writes ? c[0] : null, after(p, 'f', alive, home, dir), c[0] + ": finished, the process there");
                eq(c[0], after(p, 'c', alive, home, dir), c[0] + ": a third");
                File mark = OpenGameMark.file(dir, c[1]);
                eq(true, mark.setLastModified(System.currentTimeMillis() - 3_600_000), "an hour ago");
                eq(c[0], OpenGameMark.open(PKG, alive, home, dir), c[0] + ": open for an hour has no limit");
                // its thread is still writing (the 3DS: nothing waits for it) when the screen ends
                after(p, 't', alive, home, dir);
                eq(c[0], after(p, 'f', alive, home, dir), c[0] + ": finished, still writing");
                eq(c[0], after(p, 'c', alive, home, dir), c[0] + ": another opened meanwhile");
                eq(c[0], after(p, 'w', alive, home, dir), c[0] + ": the earlier one written, the new one open");
                after(p, 't', alive, home, dir);
                eq(c[0], after(p, 'f', alive, home, dir), c[0] + ": that one finished, still writing");
                if (!writes) {
                    after(p, 'w', alive, home, dir);
                    for (int i = 0; i < 100 && OpenGameMark.open(PKG, alive, home, dir) != null; i++) Thread.sleep(50);
                    eq(null, OpenGameMark.open(PKG, alive, home, dir), c[0] + ": written, the process there");
                    after(p, 'c', alive, home, dir);
                    after(p, 't', alive, home, dir);
                    eq(c[0], after(p, 'f', alive, home, dir), c[0] + ": a last one, still writing");
                }
                eq(true, mark.setLastModified(System.currentTimeMillis() - OpenGameMark.ENDING_MS), "as long as it may take");
                eq(null, OpenGameMark.open(PKG, alive, home, dir), c[0] + ": stuck or frozen while ending does not stop updates for good");
            } finally { p.destroyForcibly().waitFor(); }
            eq(null, OpenGameMark.open(PKG, alive, home, dir), c[0] + ": the process ended, its mark with it");
        }
        eq(false, OpenGameMark.byScreen(null), "the app's own process"); eq(false, OpenGameMark.byScreen(":wiiu"), "Wii U's list"); eq(false, OpenGameMark.byScreen(":pack"), "the packer");
        for (String k : new String[] {"nds", "nes", "snes", "sega", "ps1", "psp", "dc", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"}) eq(":retro", ShortcutKeys.processOf(k), k + " is on the Game Boy's screen");
        System.out.println("ok " + n);
    }

    private static String after(Process p, char what, Set<String> alive, Set<String> screens, File dir) throws Exception {
        p.getOutputStream().write(what);
        p.getOutputStream().flush();
        if (p.getInputStream().read() != what) throw new AssertionError("the game's process did not answer");
        return OpenGameMark.open(PKG, alive, screens, dir);
    }

    private static void hold(File dir, String process) throws Exception {
        OpenGameMark m = new OpenGameMark(dir, process);
        InputStream in = System.in;
        CountDownLatch written = null;
        for (int c; (c = in.read()) >= 0; ) {
            if (c == 'c') { String bad = m.created(); if (bad != null) throw new AssertionError(bad); }
            else if (c == 't') {   // the game's thread, as Dolphin and Azahar start it
                CountDownLatch w = written = new CountDownLatch(1);
                Thread t = new Thread(() -> { try { w.await(); } catch (InterruptedException ignored) { } }, "NativeEmulation");
                t.setDaemon(true);
                t.start();
            } else if (c == 'w') written.countDown();
            else m.destroyed(c == 'f');
            System.out.write(c);
            System.out.flush();
        }
    }
}
