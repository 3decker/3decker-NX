package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.Random;

/** SteadyFile on the JVM (dm/tools/tests/test_steady_copies.py): when it waits for the storage, a failed wait, and the file's bytes */
public final class SteadyFileJvmTest {
    private static final class Counting extends SteadyFile {
        int syncs; boolean full;
        Counting(File f, long step) throws IOException { super(f, step); }
        @Override void stored() throws IOException { syncs++; if (full) throw new IOException("no space"); super.stored(); }
    }
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] a) throws IOException {
        File f = File.createTempFile("steady", ".bin");
        try {
            byte[] b = new byte[1000]; new Random(3).nextBytes(b);
            try (Counting o = new Counting(f, 300)) {
                o.write(b, 0, 299); check(o.syncs == 0, "nothing before a step is full");
                o.write(b, 299, 1); check(o.syncs == 1, "a full step");
                o.write(b, 300, 650); check(o.syncs == 2, "a longer write waits once");
                o.write(b, 950, 50); check(o.syncs == 2, "counted from there");
            }
            check(Arrays.equals(Files.readAllBytes(f.toPath()), b), "the same bytes");
            try (Counting o = new Counting(f, 300)) {
                o.full = true;
                try { o.write(b); check(false, "a storage that refuses the bytes is an error"); } catch (IOException e) { check("no space".equals(e.getMessage()), e.toString()); }
            }
        } finally { check(f.delete(), "deleted"); }
        System.out.println("ok");
    }
}
