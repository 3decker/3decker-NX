package dev.peanuts.launch;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.concurrent.atomic.AtomicInteger;

/** FileMemo: Home's play times read once and again only when the file changed (PlayTime.all) */
public final class FileMemoJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] a) throws Exception {
        File dir = Files.createTempDirectory("filememo").toFile();
        File f = new File(dir, "peanuts-playtime.tsv");
        AtomicInteger parses = new AtomicInteger();
        FileMemo<String> m = new FileMemo<>(t -> { parses.incrementAndGet(); return t == null ? "<none>" : t; }, 1 << 20);
        check(m.get(f).equals("<none>") && parses.get() == 1, "missing file: parsed as none");
        check(m.get(f).equals("<none>") && parses.get() == 1, "still missing: kept");
        Files.write(f.toPath(), "one".getBytes(StandardCharsets.UTF_8));
        check(m.get(f).equals("one") && parses.get() == 2, "the file came: read");
        for (int i = 0; i < 5; i++) check(m.get(f).equals("one"), "same file");
        check(parses.get() == 2, "same file: not parsed again");
        // a save renames a new file over it (PlayTime.write), here one of another size
        File tmp = new File(dir, "peanuts-playtime.tsv.tmp");
        Files.write(tmp.toPath(), "two two".getBytes(StandardCharsets.UTF_8));
        Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        check(m.get(f).equals("two two") && parses.get() == 3, "a save: read again");
        m.invalidate();
        check(m.get(f).equals("two two") && parses.get() == 4, "invalidate: read again");
        // the same size, a later time
        Files.write(f.toPath(), "TWO TWO".getBytes(StandardCharsets.UTF_8));
        Files.setLastModifiedTime(f.toPath(), java.nio.file.attribute.FileTime.fromMillis(System.currentTimeMillis() + 5000));
        check(m.get(f).equals("TWO TWO"), "same size, newer time: read again");
        FileMemo<String> small = new FileMemo<>(t -> t == null ? "<none>" : t, 4);
        check(small.get(f).equals("<none>"), "too large: none");
        check(f.delete(), "delete");
        check(m.get(f).equals("<none>"), "the file went: none");
        dir.delete();
        System.out.println("ok");
    }
}
