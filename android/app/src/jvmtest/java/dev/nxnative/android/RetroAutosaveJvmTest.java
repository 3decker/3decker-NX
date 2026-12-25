package dev.nxnative.android;

import java.io.File;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/** RetroAutosave (when) with RetroSave (how) off Android: args[0] is an empty folder. Throws when a rule does not hold */
public final class RetroAutosaveJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    private static byte[] b(int... v) { byte[] r = new byte[8]; for (int i = 0; i < v.length; i++) r[i] = (byte) v[i]; return r; }

    static long t;
    static RetroAutosave s;
    static byte[] disk;

    static void begin(byte[] d, byte[] core) { t = 1000; s = new RetroAutosave(); disk = d; check(!s.look(core, disk, t, false), "the first look writes nothing"); }
    static boolean look(byte[] core) { t += RetroAutosave.LOOK_MS; boolean w = s.look(core, disk, t, false); if (w) disk = core.clone(); return w; }
    static boolean menu(byte[] core, long after) { t += after; boolean w = s.look(core, disk, t, true); if (w) disk = core.clone(); return w; }

    public static void main(String[] a) throws Exception {
        // nothing changed: nothing is written, however long
        begin(b(1), b(1));
        for (int i = 0; i < 100; i++) check(!look(b(1)), "the same bytes");
        // the core arranged the save it was given: not the player's doing
        begin(b(1), b(1, 9));
        for (int i = 0; i < 20; i++) check(!look(b(1, 9)), "as the core got it");

        // the game saves: written once it holds still, 30 s apart at the soonest
        begin(b(1), b(1));
        for (int i = 0; i < 6; i++) look(b(1));
        check(!look(b(2)), "just changed: maybe half-way");
        check(!look(b(2, 2)), "still changing");
        check(look(b(2, 2)) && Arrays.equals(disk, b(2, 2)), "still: written");
        int n = 0;
        for (int i = 0; i < 6; i++) if (look(b(3))) n++;
        check(n == 1 && disk[0] == 3, "the next one, 30 s after");
        check(!look(b(3)), "not again");
        begin(null, b());
        look(b(1));
        for (int i = 0; i < 8; i++) look(b(1));
        check(disk != null && disk[0] == 1, "a new game's first save");

        // a save memory that never holds still is left for the player's leaving
        begin(b(1), b(1));
        for (int i = 0; i < 100; i++) check(!look(b(1, i + 1)), "always changing");

        // the menu: a save made some seconds ago is written at once, one that may be going on is not, and what the menu saw does not count as a look
        begin(b(1), b(1));
        look(b(2));
        check(menu(b(2), 3000), "the menu writes a save that holds still");
        begin(b(1), b(1));
        look(b(2));
        check(!menu(b(2), 100), "a look a moment ago says nothing yet");
        check(!s.look(b(2), disk, t + 10, false), "nor does the menu's own, the game stood still");
        begin(b(1), b(1));
        look(b(2));
        check(!menu(b(2, 1), 3000), "half-way when the menu opened");
        s.still();
        for (int i = 0; i < 6; i++) look(b(2, 2));
        check(disk[1] == 2, "written after the game went on and finished");

        // never an empty, shorter or blank one over the file
        begin(b(1), b(1));
        for (byte[] bad : new byte[][] {null, new byte[0], new byte[] {5, 5}, b(), b(-1, -1, -1, -1, -1, -1, -1, -1)})
            for (int i = 0; i < 10; i++) check(!look(bad), "not over a good save");
        check(disk.length == 8 && disk[0] == 1, "the file as it was");

        // a save state brings an older save: not written by itself, only once the game saves after it
        begin(b(1), b(1));
        for (int i = 0; i < 8; i++) look(b(7));
        check(disk[0] == 7, "saved in the game");
        s.loaded(b(1));
        for (int i = 0; i < 50; i++) check(!look(b(1)), "the state's older save stays out of the file");
        check(!menu(b(1), 5000) && disk[0] == 7, "nor by the menu");
        for (int i = 0; i < 8; i++) look(b(8));
        check(disk[0] == 8, "the game saved after it");
        s.loaded(null);   // its save memory could not be read then: the state's older save stays out of the file all the same
        for (int i = 0; i < 50; i++) check(!look(b(1)), "a state whose save memory was not read");
        for (int i = 0; i < 8; i++) look(b(9));
        check(disk[0] == 9, "the game saved after that one");

        order(new File(a[0], "saves"));
        System.out.println("ok");
    }

    /** Off the screen's thread: a write that waited behind the one the player left with is not made, so the older bytes never go over the newer */
    static void order(File dir) throws Exception {
        check(dir.mkdirs(), "folder");
        File f = new File(dir, "Game.srm");
        Files.write(f.toPath(), b(1));
        RetroSave r = RetroSave.open(f);
        ExecutorService files = Executors.newSingleThreadExecutor();
        AtomicBoolean on = new AtomicBoolean(true);
        java.util.concurrent.CountDownLatch gate = new java.util.concurrent.CountDownLatch(1);
        files.execute(() -> { try { gate.await(); } catch (InterruptedException e) { /* ends */ } });
        java.util.concurrent.Future<Boolean> late = files.submit(() -> r.write(b(2), on::get));
        on.set(false);   // the player leaves
        check(r.write(b(3)), "written as the player leaves");
        gate.countDown();
        check(late.get(5, TimeUnit.SECONDS) && Files.readAllBytes(f.toPath())[0] == 3 && r.bytes()[0] == 3, "the late one is dropped, and is no failure");
        on.set(true);
        check(files.submit(() -> r.write(b(4), on::get)).get(5, TimeUnit.SECONDS) && Files.readAllBytes(f.toPath())[0] == 4, "written off the screen's thread");
        files.shutdown();
        check(RetroSave.backups(f).length == 1 && Files.readAllBytes(RetroSave.backups(f)[0].toPath())[0] == 1, "the session's one backup: the save as it was found");
        check(!new File(f.getPath() + ".tmp").exists(), "no temporary file left");
        // the write fails (a folder where the temporary file goes): the save as it was
        check(new File(f.getPath() + ".tmp/x").mkdirs(), "blocked");
        check(!r.write(b(5), on::get) && Files.readAllBytes(f.toPath())[0] == 4 && r.bytes()[0] == 4, "a failed write changes nothing");
    }
}
