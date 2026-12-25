package dev.nxnative.android;

import java.io.File;
import java.nio.file.Files;
import java.util.Arrays;

/** RetroSave off Android: argv[0] is an empty folder. Throws when a rule does not hold */
public final class RetroSaveJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] a) throws Exception {
        File saves = new File(a[0], "saves");
        check(saves.mkdirs(), "saves folder");
        File f = new File(saves, "Tetris.srm");

        RetroSave s = RetroSave.open(f);   // a new game
        check(s.bytes() == null, "no save yet");
        check(!s.write(null) && !s.write(new byte[0]) && !f.exists(), "an empty save is never written");
        check(s.write(new byte[] {1}) && RetroSave.backups(f).length == 0, "the first save has nothing to back up");
        check(s.write(new byte[] {2}) && RetroSave.backups(f).length == 0, "nor has the session that made it");

        s = RetroSave.open(f);   // the next session
        check(Arrays.equals(s.bytes(), new byte[] {2}), "the save is read");
        long t = 1_000_000_000_000L;
        check(f.setLastModified(t), "file time");
        check(s.write(new byte[] {2}) && f.lastModified() == t && RetroSave.backups(f).length == 0, "the same bytes write nothing");
        check(s.write(new byte[] {3}) && s.write(new byte[] {4}), "changed saves are written");
        File[] b = RetroSave.backups(f);
        check(b.length == 1 && Arrays.equals(Files.readAllBytes(b[0].toPath()), new byte[] {2}), "one backup a session: the save as it was found");
        check(Arrays.equals(Files.readAllBytes(f.toPath()), new byte[] {4}), "the save is the last one");

        File dir = new File(saves, RetroSave.BACKUP);   // the oldest go, another game's stay
        for (int i = 0; i < 9; i++) Files.write(new File(dir, "Tetris-2020010" + i + "-000000.srm").toPath(), new byte[] {9});
        File other = new File(dir, "Tetris 2-20200101-000000.srm");
        Files.write(other.toPath(), new byte[] {9});
        s = RetroSave.open(f);
        check(s.write(new byte[] {5}), "written");
        b = RetroSave.backups(f);
        check(b.length == RetroSave.KEEP && !b[0].getName().contains("-2020") && other.isFile(), "the newest " + RetroSave.KEEP + " stay");

        // Restore an earlier save: the backup's bytes in the save, the save it had among the backups, and back again
        byte[] oldest = Files.readAllBytes(b[RetroSave.KEEP - 1].toPath());
        check(RetroSave.time(b[RetroSave.KEEP - 1]) > 0 && RetroSave.time(new File("x.srm")) == 0, "a backup's time is in its name");
        check(RetroSave.restore(f, b[RetroSave.KEEP - 1]) && Arrays.equals(Files.readAllBytes(f.toPath()), oldest), "the oldest backup restored, though the new one took its place");
        b = RetroSave.backups(f);
        check(b.length == RetroSave.KEEP && Arrays.equals(Files.readAllBytes(b[0].toPath()), new byte[] {5}), "the save it replaced is the newest backup");
        check(RetroSave.restore(f, b[0]) && Arrays.equals(Files.readAllBytes(f.toPath()), new byte[] {5}), "and comes back");
        b = RetroSave.backups(f);
        check(Arrays.equals(Files.readAllBytes(b[0].toPath()), oldest), "two in the same second are two backups");
        int n = b.length;
        check(RetroSave.restore(f, new File(dir, "gone.srm")) == false && Arrays.equals(Files.readAllBytes(f.toPath()), new byte[] {5}), "a missing backup changes nothing");
        Files.write(new File(dir, "Tetris-20300101-000000.srm").toPath(), new byte[] {5});
        check(RetroSave.restore(f, new File(dir, "Tetris-20300101-000000.srm")) && RetroSave.backups(f).length == n + 1, "the same bytes: nothing copied or written");
        File lost = new File(saves, "Lost.srm");
        check(RetroSave.restore(lost, b[0]) && Arrays.equals(Files.readAllBytes(lost.toPath()), oldest) && RetroSave.backups(lost).length == 0, "a save that is gone comes back");
        File blocked = new File(new File(a[0], "blocked"), "Tetris.srm");   // a file where the backup folder goes: the backup cannot be made
        check(blocked.getParentFile().mkdir(), "folder");
        Files.write(blocked.toPath(), new byte[] {7});
        Files.write(new File(blocked.getParentFile(), RetroSave.BACKUP).toPath(), new byte[] {1});
        check(!RetroSave.restore(blocked, b[0]) && Arrays.equals(Files.readAllBytes(blocked.toPath()), new byte[] {7}), "no copy of the save it has: not replaced");

        File bad = new File(saves, "Bad.srm");   // there, but not readable as a file
        check(bad.mkdir(), "a folder in the save's place");
        boolean threw = false;
        try { RetroSave.open(bad); } catch (java.io.IOException e) { threw = true; }
        check(threw, "a save that cannot be read is an error, not an empty save");
        File full = new File(saves, "Full.srm");   // a save that could not be written (here a folder where its temporary file goes): said, and written the next time
        Files.write(full.toPath(), new byte[] {1});
        RetroSave w = RetroSave.open(full);
        File block = new File(full.getPath() + ".tmp");
        check(block.mkdir() && Files.write(new File(block, "x").toPath(), new byte[] {0}) != null, "the write is blocked");
        check(!w.write(new byte[] {2}) && Arrays.equals(Files.readAllBytes(full.toPath()), new byte[] {1}), "a write that failed says so and leaves the save as it was");
        check(!w.write(new byte[] {2}), "the same data again is not taken as written");
        check(new File(block, "x").delete() && (!block.exists() || block.delete()), "room again");
        check(w.write(new byte[] {2}) && Arrays.equals(Files.readAllBytes(full.toPath()), new byte[] {2}), "the next pause writes it");
        check(!new File(saves, "Tetris.srm.tmp").exists(), "no temporary file is left");
        System.out.println("ok");
    }
}
