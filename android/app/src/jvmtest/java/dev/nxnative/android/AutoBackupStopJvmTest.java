package dev.nxnative.android;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.Map;
import java.util.TreeMap;

/**
 * SaveStore.autoBackup against a game start of another process (dm/tools/tests/test_android_auto_backup.py, for both launchers' SaveStore):
 * {@code run <dir> <files>}: a save of so many small files; {@code start <save> <app dir>}: a process that starts a game at each line it is given
 */
public final class AutoBackupStopJvmTest {
    static void yes(boolean b, String s) { if (!b) throw new AssertionError(s); }

    static void write(File f, String s) throws IOException { f.getParentFile().mkdirs(); Files.write(f.toPath(), s.getBytes()); }

    static int count(File d) { File[] l = d.listFiles(); int n = 0; if (l != null) for (File f : l) n += f.isDirectory() ? count(f) : 1; return n; }

    /** Every file under dir with its contents */
    static Map<String, String> tree(File dir) throws IOException { Map<String, String> m = new TreeMap<>(); tree(dir, "", m); return m; }
    private static void tree(File dir, String rel, Map<String, String> m) throws IOException {
        File[] l = dir.listFiles();
        if (l != null) for (File f : l) if (f.isDirectory()) { m.put(rel + f.getName() + "/", ""); tree(f, rel + f.getName() + "/", m); } else m.put(rel + f.getName(), new String(Files.readAllBytes(f.toPath())));
    }

    static File partial(File backups) { File[] l = backups.listFiles((d, n) -> n.startsWith(SaveStore.PARTIAL)); return l == null || l.length == 0 ? null : l[0]; }

    static void start(File save, File app) throws Exception {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        System.out.println("ready");
        while (in.readLine() != null) {
            long t0 = System.nanoTime();
            SaveStore.Lock l = SaveLockWait.await(save, SaveLockWait.WAIT_MS, SaveLockWait.STEP_MS, new SaveStore.Stop(app, save));
            System.out.println(l == null ? "refused" : "" + (System.nanoTime() - t0) / 1_000_000);
            if (l != null) l.close();
        }
    }

    public static void main(String[] a) throws Exception {
        if (a[0].equals("start")) { start(new File(a[1]), new File(a[2])); return; }
        File root = new File(a[1]), save = new File(root, "saves/0400"), backups = new File(root, "backups"), app = new File(root, "app");
        int all = Integer.parseInt(a[2]), n = 200;   // a small save first: every copy waits for the storage after each file
        app.mkdirs();
        for (int i = 0; i < n; i++) write(new File(save, "d" + i % 40 + "/f" + i), "contents " + i);
        write(new File(root, "saves/0400_device/dev"), "device");
        SaveStore.Stop stop = new SaveStore.Stop(app, save);

        // a request an earlier start left behind (its process was killed) does not stop a copy
        stop.ask();
        SaveStore.Auto first = SaveStore.autoBackup(save, backups, "t0", "-auto", null, stop, null);
        yes(first.backup != null && first.backup.files == n + 1 && partial(backups) == null, "the first copy");
        yes(new File(first.backup.dir, "main/d1/f1").isFile() && SaveStore.list(backups).size() == 1, "whole");
        // the save as it was: nothing read, nothing copied; the same contents under new times: read, not copied; the copy gone: made again
        SaveStore.Auto r = SaveStore.autoBackup(save, backups, "t1", "-auto", first.state, stop, null);
        yes(r.backup == null && r.state.equals(first.state), "unchanged");
        yes(new File(save, "d1/f1").setLastModified(1_000_000_000_000L), "set up");
        r = SaveStore.autoBackup(save, backups, "t1", "-auto", first.state, stop, null);
        yes(r.backup == null && !r.state.equals(first.state) && SaveStore.list(backups).size() == 1, "the same contents");
        String state = r.state;
        // a file deleted, and nothing else, is a change; so is one of the device save, or one with its old time and size
        yes(new File(save, "d1/f1").delete(), "set up");
        r = SaveStore.autoBackup(save, backups, "t2", "-auto", state, stop, null);
        yes(r.backup != null && r.backup.files == n, "a deleted file");
        write(new File(root, "saves/0400_device/dev"), "device 2");
        r = SaveStore.autoBackup(save, backups, "t3", "-auto", r.state, stop, null);
        yes(r.backup != null, "the device save");
        SaveStore.deleteTree(r.backup.dir); new File(r.backup.dir.getPath() + SaveStore.MANIFEST).delete();
        r = SaveStore.autoBackup(save, backups, "t3", "-auto", r.state, stop, null);
        yes(r.backup != null, "the last copy deleted by hand: made again");

        // a game starts at several points of a copy
        write(new File(save, "d2/f2"), "changed");
        for (int i = n; i < all; i++) write(new File(save, "d" + i % 40 + "/f" + i), "contents " + i);
        n = all;
        Map<String, String> kept = tree(backups), before = tree(save);
        Process p = new ProcessBuilder(System.getProperty("java.home") + "/bin/java", "-cp", System.getProperty("java.class.path"), AutoBackupStopJvmTest.class.getName(), "start", save.getPath(), app.getPath())
                .redirectError(ProcessBuilder.Redirect.INHERIT).start();
        BufferedReader out = new BufferedReader(new InputStreamReader(p.getInputStream()));
        yes("ready".equals(out.readLine()), "the other process");
        long worst = 0;
        for (int at : new int[] {-1, 0, n / 100, n / 2, n - n / 50, n}) {   // -1: as it reads the save; n: as it checks the copy
            Throwable[] end = new Throwable[1];
            SaveStore.Auto[] done = new SaveStore.Auto[1];
            String was = r.state;
            Thread t = new Thread(() -> { try { done[0] = SaveStore.autoBackup(save, backups, "s", "-auto", was, stop, null); } catch (Throwable e) { end[0] = e; } });
            t.start();
            while (t.isAlive()) {
                File f = partial(backups);
                if (at < 0 ? SaveStore.heldHere(save) : f != null && count(f) >= at) break;
            }
            p.getOutputStream().write('\n'); p.getOutputStream().flush();
            String ms = out.readLine();
            t.join();
            yes(!"refused".equals(ms), "the start got the save");
            worst = Math.max(worst, Long.parseLong(ms));
            if (done[0] != null) throw new AssertionError("the copy ended before the start asked, at " + at);
            yes(end[0] instanceof SaveStore.Stopped, "stopped at " + at + ": " + end[0]);
            yes(tree(backups).equals(kept) && tree(save).equals(before), "nothing left of it, the older copies and the save as they were, at " + at);
            yes(app.list().length == 0, "no request left");
        }
        yes(worst < 3000, "a start waited " + worst + " ms");
        long t1 = System.nanoTime();
        r = SaveStore.autoBackup(save, backups, "s", "-auto", r.state, stop, null);
        yes(r.backup != null && tree(new File(r.backup.dir, "main")).equals(before), "made the next time");
        System.err.println(all + " files: " + (System.nanoTime() - t1) / 1_000_000 + " ms");
        for (int i = 200; i < all; i++) yes(new File(save, "d" + i % 40 + "/f" + i).delete(), "set up");
        r = SaveStore.autoBackup(save, backups, "s2", "-auto", r.state, stop, null);
        Map<String, String> small = tree(save);

        // a copy the player asked for, and a restore, are waited for, never stopped
        Throwable[] end = new Throwable[1];
        for (int what = 0; what < (File.separatorChar == '\\' ? 1 : 2); what++) {   // (the restore's swap renames onto files, which Windows refuses)
            final int w = what;
            File from = r.backup.dir;
            Thread t = new Thread(() -> { try { if (w == 0) SaveStore.backup(save, backups, "mine"); else SaveStore.restore(from, save, backups, "before"); } catch (Throwable e) { end[0] = e; } });
            t.start();
            while (t.isAlive() && !SaveStore.heldHere(save)) Thread.sleep(1);   // (not inUse: it takes the lock for a moment, which could refuse the copy)
            p.getOutputStream().write('\n'); p.getOutputStream().flush();
            String ms = out.readLine();
            t.join();
            yes(end[0] == null && !"refused".equals(ms) && tree(save).equals(small), "whole: " + end[0] + " " + ms);
        }
        yes(tree(new File(backups, "mine/main")).equals(small), "the player's copy");

        // the lock of the game's own folder (another user's save) is let go with the save's, and a save in use is not waited for
        SaveStore.Lock game = SaveStore.tryLock(new File(root, "saves/own"));
        write(new File(save, "d3/f3"), "changed");
        SaveStore.autoBackup(save, backups, "u", "-auto", r.state, stop, game);
        yes(!SaveStore.inUse(new File(root, "saves/own")), "both locks");
        try (SaveStore.Lock l = SaveStore.tryLock(save)) {
            try { SaveStore.autoBackup(save, backups, "v", "-auto", null, stop, null); yes(false, "in use"); } catch (SaveStore.Stopped e) { /* as it must */ }
        }
        p.getOutputStream().close();
        yes(p.waitFor() == 0, "the other process ended");
        System.out.println("ok " + worst);
    }
}
