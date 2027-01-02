package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.TreeMap;
import java.util.stream.Stream;

/** WiiUCopy on folders made here: args[0] an empty folder. Prints ok */
public final class WiiUCopyJvmTest {
    static final long LOTS = 1L << 40;
    static final String E = "cemu-f1e764ea", SAVE = "mlc01/usr/save/00050000/1019e500/user/80000001/save.bin";

    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    static void write(File f, String s) throws IOException { Files.createDirectories(f.getParentFile().toPath()); Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8)); }
    static String text(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }
    static TreeMap<String, String> all(File d) throws IOException {
        TreeMap<String, String> m = new TreeMap<>();
        if (!d.exists()) return m;
        try (Stream<Path> s = Files.walk(d.toPath())) {
            for (Path p : (Iterable<Path>) s::iterator) m.put(d.toPath().relativize(p).toString().replace('\\', '/'), Files.isDirectory(p) ? "/" : text(p.toFile()) + Files.getLastModifiedTime(p));
        }
        return m;
    }

    public static void main(String[] a) throws Exception {
        File root = new File(a[0]), cemu = new File(root, "cemu"), b = new File(root, "backups"), to = new File(b, "wiiu-before-" + E);
        write(new File(cemu, SAVE), "hero");
        write(new File(cemu, "mlc01/usr/save/system/act/80000001/account.dat"), "account");
        Files.createDirectories(new File(cemu, "mlc01/usr/save/00050000/empty").toPath());
        write(new File(cemu, "mlc01/usr/title/big.bin"), "an installed update, not a save");
        write(new File(cemu, "settings.xml"), "<content/>");
        TreeMap<String, String> before = all(cemu);

        for (String none : new String[] {null, "", "  \n", "../x", "a/b"}) check(WiiUCopy.run(none, cemu, b, LOTS) == WiiUCopy.Outcome.SAME, "today's engine: " + none);
        check(!b.exists() && all(cemu).equals(before), "today's engine touches nothing");

        check(WiiUCopy.run(E, cemu, b, 1000) == WiiUCopy.Outcome.NO_ROOM && !to.exists() && !new File(cemu, WiiUCopy.MARK).exists(), "no room: nothing made, tried again");
        write(new File(b, to.getName() + ".part/mlc01/usr/save/half.bin"), "what a stopped copy left");
        check(WiiUCopy.run(E + "\n", cemu, b, LOTS) == WiiUCopy.Outcome.COPIED, "copied");
        check(text(new File(to, SAVE)).equals("hero") && text(new File(to, "settings.xml")).equals("<content/>") && new File(to, "mlc01/usr/save/00050000/empty").isDirectory(), "what it holds");
        check(!new File(to, "mlc01/usr/title").exists() && !new File(to, "mlc01/usr/save/half.bin").exists() && !new File(b, to.getName() + ".part").exists(), "and nothing else");
        check(new File(to, SAVE).lastModified() == new File(cemu, SAVE).lastModified(), "the time of a save");
        check(Files.deleteIfExists(new File(cemu, WiiUCopy.MARK).toPath()) && all(cemu).equals(before), "the saves are as they were");

        write(new File(cemu, SAVE), "played with the new engine");
        check(WiiUCopy.run(E, cemu, b, LOTS) == WiiUCopy.Outcome.THERE && text(new File(to, SAVE)).equals("hero"), "the copy is never written over");
        check(WiiUCopy.run(E, cemu, b, LOTS) == WiiUCopy.Outcome.SAME, "once");
        check(WiiUCopy.run("cemu-later", cemu, b, LOTS) == WiiUCopy.Outcome.COPIED && text(new File(b, "wiiu-before-cemu-later/" + SAVE)).startsWith("played") && to.isDirectory(), "a later engine: a copy of its own");

        File fresh = new File(root, "fresh");
        check(WiiUCopy.run(E, fresh, new File(root, "b2"), LOTS) == WiiUCopy.Outcome.NOTHING && !new File(root, "b2").exists(), "a new install");
        write(new File(fresh, "settings.xml"), "made by the new engine");
        check(WiiUCopy.run(E, fresh, new File(root, "b2"), LOTS) == WiiUCopy.Outcome.SAME, "and nothing later");

        write(new File(root, "b3"), "a file where the folder goes");
        Files.delete(new File(cemu, WiiUCopy.MARK).toPath());
        check(WiiUCopy.run(E, cemu, new File(root, "b3"), LOTS) == WiiUCopy.Outcome.FAILED && !new File(cemu, WiiUCopy.MARK).exists(), "a failure is no mark");
        System.out.println("ok");
    }
}
