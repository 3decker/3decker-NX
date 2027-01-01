package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** 3DECKER-NX: the driver a run had, from its log. Prints "ok" or throws */
public final class RunDriverJvmTest {
    private static final String NX = "[nx" + "launch] ";   // in two: report_lines.py takes a whole one for a line of the launcher
    private static final String DIR = "/data/user/0/app/files/gpu_drivers/";
    private static final String END = " (picked in the launcher; a DM_VK_DRIVER line in env.txt wins, the host's [vk] driver line says which ran)\n";

    private static void is(String want, String what, String... lines) throws Exception {
        File f = File.createTempFile("run", ".log");
        try {
            Files.write(f.toPath(), String.join("", lines).getBytes(StandardCharsets.UTF_8));
            String got = RunDriver.of(f);
            if (want == null ? got != null : !want.equals(got)) throw new AssertionError(what + ": " + got);
        } finally { f.delete(); }
    }
    private static String env(String v) { return NX + "env DM_VK_DRIVER=" + v + "\n"; }
    private static String picked(String label, String dir) { return NX + "GPU driver: " + label + " (" + DIR + dir + "), hooks in /data/user/0/app/files/hooks" + END; }
    private static String ran(String name, boolean custom) {
        return "[dm] [vk] driver: " + name + ", driver ID 18, conformance 1.4.6.1, driver version 0x6863063; " + (custom ? "custom (DM_VK_DRIVER)" : "the system's") + "\n";
    }

    public static void main(String[] args) throws Exception {
        String t31 = "Turnip Adreno Driver T31v2 (@Mr_Purple_666) (27.0.0-T31v2-1.4.368)", own = "PurpleVK public driver (PurpleVK 27.0.0-devel (git-4679de8e41))";
        String e = env(DIR + "T31v2"), p = picked(t31, "T31v2"), sys = NX + "GPU driver: system" + END;
        is(t31, "the picked one ran (#7919)", NX + "build x\n", e, p, ran(own, true), "more\n");
        is(t31, "the lines in the other order", p, e, ran(own, true));
        is("Turnip A", "without the hooks (Switch 2)", env(DIR + "A"), NX + "GPU driver: Turnip A (" + DIR + "A)" + END);
        is(RunDriver.SYSTEM, "it did not load: the phone's own ran", e, p, ran("Adreno (512.744)", false));
        is(RunDriver.SYSTEM, "it did not load, and only that line says it", e, p, "[dm] [RED] vk: DM_VK_DRIVER: adrenotools could not load /x/y.so (hooks in /h; logcat tags say why): the system driver is used\n");
        is(RunDriver.SYSTEM, "the phone's own", sys, ran("Adreno (512.744)", false));
        is(RunDriver.SYSTEM, "the phone's own, stopped before the engine's line", sys);
        is(RunDriver.SYSTEM, "the phone's own, in the app's language (Switch 2)", NX + "Driver de GPU: sistema" + END);
        is(t31, "stopped before the engine's line", e, p);
        is(own, "env.txt's", e, env("/data/x/Other"), p, ran(own, true));
        is(own, "env.txt's, over the phone's own", env("/data/x/Other"), sys, ran(own, true));
        is(null, "env.txt's, and nothing says what it is", env("/data/x/Other"), p);
        is(RunDriver.SYSTEM, "env.txt's system, over a picked one", e, env("system"), p, ran("Adreno (512.744)", false));
        is(own, "no launcher's line", e, ran(own, true));
        is(null, "a log of something else", "[dm] hello\n", "[dm] [vk] custom GPU driver: /x/y.so (hooks in /h)\n");
        is(null, "an empty log", "");
        if (RunDriver.of(null) != null || RunDriver.of(new File("no-such.log")) != null) throw new AssertionError("no log");
        System.out.println("ok");
    }
}
