package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * SaveMove on the JVM: a save carried over to another folder, one that is empty or holds an older save, there and back, also with the process killed at many
 * moments. args[0]: an empty folder; "move" from to backups mark: the child process that is killed (mark: the file that stands for the folder picked)
 */
public final class SaveMoveJvmTest {
    static final String U1 = "_user_0123456789abcdef0123456789abcdef", U2 = "_user_fedcba9876543210fedcba9876543210";
    static final String[] PARTS = {"", "_device", U1};
    static int n;

    static void ok(boolean b, String what) { if (!b) throw new AssertionError(what); }

    static void put(File f, String s) throws IOException {
        Files.createDirectories(f.getAbsoluteFile().getParentFile().toPath());
        Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8));
    }

    static String get(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }

    static final class World {
        final File dir, app, shared, backups;
        boolean picked;
        World(File root) {
            dir = new File(root, "w" + n++);
            app = new File(dir, "saves/01009B90006DC000");
            shared = new File(dir, "shared/01009B90006DC000");
            backups = new File(dir, "backups");
        }
        void move(File from, File to, String stamp) throws IOException { picked = false; SaveMove.move(from, to, backups, stamp, () -> picked = true); }
        void refused(File from, File to, String what) { picked = false; try { SaveMove.move(from, to, backups, "r", () -> picked = true); ok(false, what); } catch (IOException e) { ok(!picked, what + ": not picked"); } }
    }

    static void fill(File save, String word) throws IOException {
        for (int i = 0; i < 40; i++) put(new File(save, "course_data_" + i + ".bcd"), word + " " + i);
        put(new File(save.getPath() + "_device/d.bin"), word + " device");
        put(new File(save.getPath() + U1 + "/s"), word + " user");
    }

    static String state(File save) throws IOException {
        StringBuilder b = new StringBuilder();
        for (String p : PARTS) { File f = new File(save.getPath() + p); b.append(p).append(f.exists() ? SaveStore.scan(f).entries.toString() : "none"); }
        return b.toString();
    }

    /** Whether some backup holds a file with this text */
    static boolean kept(File d, String text) throws IOException {
        File[] l = d.listFiles();
        if (l != null) for (File f : l) if (f.isDirectory() ? kept(f, text) : get(f).equals(text)) return true;
        return false;
    }

    public static void main(String[] a) throws Exception {
        if (a[0].equals("move")) {
            System.out.println("go");
            SaveMove.move(new File(a[1]), new File(a[2]), new File(a[3]), "k", () -> { try { put(new File(a[4]), "picked"); } catch (IOException e) { throw new java.io.UncheckedIOException(e); } });
            System.out.println("done");
            return;
        }
        if (a[0].equals("full")) { full(new File(a[1])); return; }
        File root = new File(a[0]);
        same(root);
        moves(root);
        refusals(root);
        killed(root);
        System.out.println("PASS");
    }

    static void same(File root) throws IOException {
        World w = new World(root);
        fill(w.app, "a");
        fill(w.shared, "a");
        ok(SaveMove.same(w.app, w.shared) && SaveMove.same(w.shared, w.app), "the same save, whatever its dates");
        ok(SaveMove.size(w.app) == SaveMove.size(w.shared) && SaveMove.size(w.app) > 40, "its size");
        for (String p : new String[] {"/course_data_7.bcd", "_device/d.bin", U1 + "/s"}) {
            String was = get(new File(w.shared.getPath() + p));
            put(new File(w.shared.getPath() + p), was.replace('a', 'b'));   // the same length
            ok(!SaveMove.same(w.app, w.shared) && !SaveMove.same(w.shared, w.app), "differs in " + p);
            put(new File(w.shared.getPath() + p), was);
        }
        put(new File(w.shared.getPath() + U2 + "/s"), "only there");
        ok(!SaveMove.same(w.app, w.shared) && !SaveMove.same(w.shared, w.app), "a user only one place has");
        ok(!SaveMove.same(w.app, new File(w.dir, "nothing/x")), "no save there");
    }

    static void moves(File root) throws IOException {
        // there, over nothing
        World w = new World(root);
        fill(w.app, "first");
        String was = state(w.app);
        w.move(w.app, w.shared, "1");
        ok(w.picked && SaveMove.same(w.app, w.shared) && state(w.app).equals(was), "copied whole, the source as it was");
        ok(kept(w.backups, "first 3") && kept(w.backups, "first device"), "backed up before");
        // another app changes a course, and back over the app's older one
        put(new File(w.shared, "course_data_3.bcd"), "another course");
        w.move(w.shared, w.app, "2");
        ok(w.picked && get(new File(w.app, "course_data_3.bcd")).equals("another course") && SaveMove.same(w.app, w.shared), "back with the change");
        ok(kept(w.backups, "another course") && kept(w.backups, "first 3"), "the change and the save it replaced are both in the backups");
        // the game plays on in the app, and a second time there: the older one there goes, after its backup
        put(new File(w.app, "course_data_3.bcd"), "played on");
        ok(new File(w.app, "course_data_39.bcd").delete(), "a course deleted in the game");
        put(new File(w.shared, "course_data_5.bcd"), "only in the shared one");
        put(new File(w.shared.getPath() + U1 + "/s"), "user, only in the shared one");
        w.move(w.app, w.shared, "3");
        ok(SaveMove.same(w.app, w.shared) && !new File(w.shared, "course_data_39.bcd").exists(), "nothing of the older save is mixed in");
        ok(kept(w.backups, "only in the shared one") && kept(w.backups, "user, only in the shared one"), "what was replaced is in the backups, the user's too");
        // the same save already: nothing is written there, and it is still backed up and picked
        int had = SaveStore.list(w.backups).size();
        w.move(w.app, w.shared, "4");
        ok(w.picked && SaveStore.list(w.backups).size() == had + 1, "the same save: one backup, no more");
        // a device save that only the older one has does not stay beside the newer save
        World d = new World(root);
        put(new File(d.app, "s"), "main");
        fill(d.shared, "older");
        d.move(d.app, d.shared, "1");
        ok(d.picked && !SaveStore.hasFiles(SaveStore.device(d.shared)) && kept(d.backups, "older device"), "the older device save is in the backup only");
        ok(get(new File(d.shared.getPath() + U1 + "/s")).equals("older user"), "a user only the other place has stays");
        // only a device save: over nothing, over an older main save and over an older device save, with or without an (empty) main folder
        for (int i = 0; i < 8; i++) {
            World x = new World(root);
            if (i % 2 == 0) Files.createDirectories(x.app.toPath());
            put(new File(x.app.getPath() + "_device/island.dat"), "island");
            if ((i / 2 & 1) != 0) put(new File(x.shared, "s"), "older main");
            if ((i / 2 & 2) != 0) put(new File(x.shared.getPath() + "_device/island.dat"), "older island");
            x.move(x.app, x.shared, "1");
            ok(x.picked && get(new File(x.shared.getPath() + "_device/island.dat")).equals("island") && !new File(x.shared, "s").exists(), "the device save alone, case " + i);
            ok(((i / 2 & 1) == 0 || kept(x.backups, "older main")) && ((i / 2 & 2) == 0 || kept(x.backups, "older island")), "what it replaced is in the backups, case " + i);
            ok(get(new File(x.app.getPath() + "_device/island.dat")).equals("island") && kept(x.backups, "island"), "the source whole and backed up, case " + i);
        }
        // only another user played
        World v = new World(root);
        put(new File(v.app.getPath() + U1 + "/s"), "user");
        v.move(v.app, v.shared, "1");
        ok(v.picked && get(new File(v.shared.getPath() + U1 + "/s")).equals("user") && !SaveStore.hasFiles(v.shared), "another user's save alone");
        put(new File(v.shared, "s"), "main");
        v.refused(v.app, v.shared, "no main save over one");
        ok(get(new File(v.shared, "s")).equals("main"), "left as it was");
    }

    static void refusals(File root) throws IOException {
        World w = new World(root);
        w.refused(w.app, w.shared, "no save");
        fill(w.app, "a");
        fill(w.shared, "b");
        String was = state(w.app), there = state(w.shared);
        w.refused(w.app, w.app, "itself");
        w.refused(w.app, new File(w.app, "in"), "inside it");
        for (File f : new File[] {w.app, w.shared}) try (SaveStore.Lock l = SaveStore.lock(f)) { w.refused(w.app, w.shared, "while a game runs on " + f); }
        ok(state(w.app).equals(was) && state(w.shared).equals(there), "both as they were");
        try { SaveMove.move(w.app, w.shared, w.backups, "x", () -> { throw new IllegalStateException("the pick was not written"); }); ok(false, "a pick that fails"); } catch (IllegalStateException e) { /* said */ }
        ok(state(w.app).equals(was) && kept(w.backups, "b 3"), "the source whole, the other one in the backups");
    }

    /** No room: whatever step fails, the source is whole, nothing is picked, and the older save is there or in a backup; with room again the retry ends it. root: a storage of a few MB */
    static void full(File root) throws Exception {
        int failed = 0, went = 0;
        StringBuilder pad = new StringBuilder();
        while (pad.length() < 5000) pad.append("course ");
        for (int room = 0; room <= 1400; room += 40) {
            World w = new World(root);
            for (File s : new File[] {w.app, w.shared}) for (int i = 0; i < 40; i++) put(new File(s, "course_data_" + i + ".bcd"), (s == w.app ? "new " : "old ") + i + pad);
            put(new File(w.shared.getPath() + U1 + "/s"), "old user");
            put(new File(w.app.getPath() + U1 + "/s"), "new user");
            String was = state(w.app);
            File fill = new File(root, "fill");
            try (java.io.FileOutputStream o = new java.io.FileOutputStream(fill)) { byte[] b = new byte[4096]; while (root.getUsableSpace() > room * 1024L) o.write(b); } catch (IOException e) { /* full */ }
            boolean ok = true;
            try { w.move(w.app, w.shared, "1"); } catch (IOException e) { ok = false; }
            ok(state(w.app).equals(was), "the source is only read, room " + room);
            ok(w.picked == ok, "picked only when it went well, room " + room);
            if (ok) went++;
            else {
                failed++;
                for (int i = 0; i < 40; i++) ok(get(new File(w.shared, "course_data_" + i + ".bcd")).startsWith("old " + i) || kept(w.backups, "old " + i + pad), "the older save, course " + i + ", room " + room);
            }
            ok(fill.delete(), "room again");
            if (!ok) w.move(w.app, w.shared, "2");
            ok(w.picked && SaveMove.same(w.app, w.shared) && kept(w.backups, "old 7" + pad) && kept(w.backups, "old user"), "ended, room " + room);
            SaveStore.deleteTree(w.dir);
        }
        ok(failed > 5 && went > 0, "both happened: " + failed + " and " + went);
        System.out.println("no room: " + failed + " failed whole, " + went + " had enough");
    }

    /** The app closed in the middle: the source stays whole, the folder is not picked before the copy is, what was there is there or in a backup, and a retry ends it */
    static void killed(File root) throws Exception {
        String java = new File(System.getProperty("java.home"), "bin/java").getPath();
        int stopped = 0, mixed = 0, rounds = 24;
        long all = 0;   // a whole move on this machine, in ms: the first rounds are not stopped, the others at moments spread over it
        for (int i = -2; i < rounds; i++) {
            World w = new World(root);
            fill(w.app, "new");
            boolean over = i < 0 || i % 4 != 0;
            if (over) fill(w.shared, "old");
            String was = state(w.app), there = state(w.shared);
            File mark = new File(w.dir, "mark");
            Process p = new ProcessBuilder(java, "-cp", System.getProperty("java.class.path"), SaveMoveJvmTest.class.getName(), "move", w.app.getPath(), w.shared.getPath(), w.backups.getPath(), mark.getPath()).redirectErrorStream(true).start();
            ok(p.getInputStream().read() == 'g', "the child started");
            if (i < 0) { long t = System.nanoTime(); ok(p.waitFor() == 0, "a whole move"); all = (System.nanoTime() - t) / 1_000_000; }
            else { Thread.sleep(all * i / rounds); p.destroyForcibly().waitFor(); }
            ok(state(w.app).equals(was), "the source is only read");
            if (mark.exists()) ok(SaveMove.same(w.app, w.shared), "picked: the copy is whole");
            else {
                stopped++;
                if (over && !state(w.shared).equals(there)) {
                    mixed++;
                    ok(kept(w.backups, "old user") || get(new File(w.shared.getPath() + U1 + "/s")).equals("old user"), "the user's older save is there or in a backup");
                    for (int k : new int[] {0, 39}) ok(kept(w.backups, "old " + k) || get(new File(w.shared, "course_data_" + k + ".bcd")).equals("old " + k), "the older save is there or in a backup");
                }
                w.move(w.app, w.shared, "again");
                ok(w.picked, "the retry picks");
            }
            ok(SaveMove.same(w.app, w.shared), "round " + i);
            if (over) ok(kept(w.backups, "old 3") && kept(w.backups, "old user") && kept(w.backups, "old device"), "the older save is in the backups, round " + i);
        }
        ok(stopped > 0, "some were stopped before the pick");
        System.out.println("killed " + rounds + " moves, " + stopped + " before the pick, " + mixed + " with the other folder changed");
    }
}
