package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.Map;

/**
 * SavePick on the JVM: which save folder a game of a collection plays in every state a player can be in, and the copy into the picked folder, also with the
 * process killed in the middle of it. args[0]: an empty folder; "copy" from to: the child process that is killed
 */
public final class SavePickJvmTest {
    static final String CARD = "010049900F546002", APP = "010049900F546000";   // Super Mario Sunshine, program 2 of Super Mario 3D All-Stars
    static int n;

    static void ok(boolean b, String what) { if (!b) throw new AssertionError(what); }

    static void put(File f, String s) throws IOException {
        Files.createDirectories(f.getAbsoluteFile().getParentFile().toPath());
        Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8));
    }

    static String get(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }

    static final class World {
        final File dir, app, picked;
        final Map<String, String> prefs = new HashMap<>();
        World(File root) throws IOException {
            dir = new File(root, "w" + n++);
            app = new File(dir, "saves/" + APP);
            picked = new File(dir, "mine/sunshine");
            Files.createDirectories(app.getParentFile().toPath());
        }
        World pick() throws IOException { Files.createDirectories(picked.toPath()); prefs.put(SavePick.key(CARD), picked.getPath()); return this; }
        SavePick now() { return SavePick.of(prefs::get, CARD, APP, app); }
        void settle() { prefs.put(SavePick.settledKey(CARD), prefs.get(SavePick.key(CARD))); }
    }

    public static void main(String[] a) throws Exception {
        if (a[0].equals("copy")) { System.out.println("go"); SavePick.copy(new File(a[1]), new File(a[2])); System.out.println("done"); return; }
        File root = new File(a[0]);
        ids();
        states(root);
        copies(root);
        killed(root);
        System.out.println("PASS");
    }

    static void ids() {
        ok(SavePick.member(CARD) && !SavePick.member(APP) && !SavePick.member(null), "a program of a collection by its ID");
        ok(SavePick.application(CARD).equals(APP) && SavePick.application(APP).equals(APP), "its application");
        ok(SavePick.application("040015100B514001").equals("010015100B514000"), "a Switch 2 Edition's program 1");
    }

    static void states(File root) throws IOException {
        // the bug, as 1.8.2 had it: the pick is under the card's ID and the start looked under the application's
        World w = new World(root).pick();
        ok(w.prefs.get("save_" + APP) == null && w.prefs.get("save_" + CARD) != null, "the start's old key finds no pick");

        // never picked a folder: the application's save, nothing asked, whatever is in it
        w = new World(root);
        ok(w.now().dir().equals(w.app) && w.now().ask == SavePick.Ask.NONE && !w.now().settle, "no pick, no save yet");
        put(new File(w.app, "save.bin"), "played");
        ok(w.now().dir().equals(w.app) && w.now().ask == SavePick.Ask.NONE && !w.now().settle, "no pick: as before");

        // picked an empty folder, plays the other one: asked, and until the answer nothing changes
        w.pick();
        ok(w.now().ask == SavePick.Ask.PICKED_EMPTY && w.now().dir().equals(w.app), "picked, empty");
        Files.createDirectories(new File(w.picked, "empty/deeper").toPath());
        ok(w.now().ask == SavePick.Ask.PICKED_EMPTY, "folders alone are no save");
        put(new File(w.picked.getPath() + "_device/d.bin"), "x");
        ok(w.now().ask == SavePick.Ask.PICKED_EMPTY, "a device save alone is what a stopped copy leaves");

        // both hold a save, the used one newer or older: asked both times, never chosen by the date
        put(new File(w.picked, "save.bin"), "picked");
        for (long t : new long[] {1_000_000_000_000L, 1_900_000_000_000L}) {
            ok(new File(w.picked, "save.bin").setLastModified(t), "time");
            ok(w.now().ask == SavePick.Ask.BOTH && w.now().dir().equals(w.app), "both hold a save");
        }
        ok(new File(w.app, "save.bin").setLastModified(1_950_000_000_000L), "time");
        ok(SavePick.newest(w.app) == 1_950_000_000_000L, "the date shown is the newest file's");

        // the answers: the picked one from now on, or the pick forgotten
        w.settle();
        ok(w.now().ask == SavePick.Ask.NONE && w.now().dir().equals(w.picked) && !w.now().settle, "settled: the picked one plays");
        w.prefs.remove(SavePick.key(CARD));
        ok(w.now().dir().equals(w.app), "kept the one played until now");
        w.prefs.put(SavePick.key(CARD), new File(w.dir, "another").getPath());
        Files.createDirectories(new File(w.dir, "another").toPath());
        ok(w.now().ask == SavePick.Ask.PICKED_EMPTY, "an answer counts for its folder alone");

        // the used one holds nothing: the pick simply counts, and the start settles it
        w = new World(root).pick();
        ok(w.now().ask == SavePick.Ask.NONE && w.now().dir().equals(w.picked) && w.now().settle, "nothing to lose sight of");
        put(new File(w.picked, "save.bin"), "picked");
        ok(w.now().dir().equals(w.picked) && w.now().settle, "only the picked one holds a save");
        w.settle();
        put(new File(w.app, "save.bin"), "another game of the collection, later");
        ok(w.now().ask == SavePick.Ask.NONE && w.now().dir().equals(w.picked), "settled: a save made there later asks nothing");

        // the used save holds only another user's, or an unfinished commit
        w = new World(root).pick();
        put(new File(w.app.getPath() + "_user_0123456789abcdef0123456789abcdef/s"), "u");
        ok(w.now().ask == SavePick.Ask.PICKED_EMPTY, "another user's save counts");
        w = new World(root).pick();
        put(new File(w.app.getPath() + ".pend1"), "x");
        ok(w.now().ask == SavePick.Ask.PICKED_EMPTY, "an unfinished commit counts");

        // the picked folder is gone (its own question), or it is the used one
        w = new World(root).pick();
        put(new File(w.app, "save.bin"), "played");
        ok(w.picked.delete() && w.now().ask == SavePick.Ask.NONE && w.now().dir().equals(w.picked), "gone: named, never replaced");
        w.prefs.put(SavePick.key(CARD), w.app.getPath());
        ok(w.now().ask == SavePick.Ask.NONE && w.now().dir().equals(w.app), "the same folder");

        // a card whose ID is its application's: a pick is used as it is, as ever
        Map<String, String> p = new HashMap<>();
        p.put(SavePick.key(APP), w.dir.getPath());
        SavePick s = SavePick.of(p::get, APP, APP, w.app);
        ok(s.ask == SavePick.Ask.NONE && s.dir().equals(w.dir) && !s.settle, "single program");
    }

    static void full(World w) throws IOException {
        for (int i = 0; i < 60; i++) put(new File(w.app, "slot" + i % 7 + "/f" + i), "main " + i);
        put(new File(w.app.getPath() + "_device/d.bin"), "device");
        put(new File(w.app.getPath() + "_user_0123456789abcdef0123456789abcdef/s"), "user");
    }

    static String all(File save) throws IOException {
        StringBuilder b = new StringBuilder();
        SaveStore.Manifest m = SaveStore.scan(save);
        b.append(m.files).append(' ').append(m.bytes);
        return b.toString();
    }

    static void whole(World w, String what) throws IOException {
        for (String part : new String[] {"", "_device", "_user_0123456789abcdef0123456789abcdef"}) {
            String d = SaveStore.scan(new File(w.app.getPath() + part)).diff(SaveStore.scan(new File(w.picked.getPath() + part)));
            ok(d == null, what + ", part '" + part + "': " + d);
        }
    }

    static void copies(File root) throws IOException {
        World w = new World(root).pick();
        full(w);
        SavePick.copy(w.app, w.picked);
        whole(w, "copied whole");
        ok(w.now().ask == SavePick.Ask.BOTH, "closed before the answer was kept: asked again, both whole");

        // never over a save, whole or in part
        try { SavePick.copy(w.app, w.picked); ok(false, "over a save"); } catch (IOException e) { /* refused */ }
        World v = new World(root).pick();
        full(v);
        put(new File(v.picked.getPath() + "_device/d.bin"), "another");
        try { SavePick.copy(v.app, v.picked); ok(false, "over a device save"); } catch (IOException e) { /* refused */ }
        ok(get(new File(v.picked.getPath() + "_device/d.bin")).equals("another") && !SaveStore.hasFiles(v.picked), "left as it was");
        World u = new World(root).pick();
        full(u);
        put(new File(u.picked.getPath() + "_user_0123456789abcdef0123456789abcdef/s"), "other");
        try { SavePick.copy(u.app, u.picked); ok(false, "over a user's save"); } catch (IOException e) { /* refused */ }
        ok(get(new File(u.picked.getPath() + "_user_0123456789abcdef0123456789abcdef/s")).equals("other"), "left as it was");

        // the save in use (its game runs): no copy, nothing in the target
        World r = new World(root).pick();
        full(r);
        try (SaveStore.Lock l = SaveStore.lock(r.app)) {
            try { SavePick.copy(r.app, r.picked); ok(false, "while the game runs"); } catch (IOException e) { /* refused */ }
        }
        ok(!SaveStore.hasFiles(r.picked) && r.now().ask == SavePick.Ask.PICKED_EMPTY, "still to be asked");
        try { SavePick.copy(r.app, new File(r.app, "inside")); ok(false, "into itself"); } catch (IOException e) { /* refused */ }
    }

    /** The app closed in the middle: a child process copies and is killed at many moments; the source stays whole, the target has a whole main save or none, and a retry ends it */
    static void killed(File root) throws Exception {
        String java = new File(System.getProperty("java.home"), "bin/java").getPath();
        int stopped = 0, rounds = 14;
        for (int i = 0; i < rounds; i++) {
            World w = new World(root).pick();
            full(w);
            String was = all(w.app);
            Process p = new ProcessBuilder(java, "-cp", System.getProperty("java.class.path"), SavePickJvmTest.class.getName(), "copy", w.app.getPath(), w.picked.getPath()).redirectErrorStream(true).start();
            ok(p.getInputStream().read() == 'g', "the child started");
            Thread.sleep(i * 12L);
            p.destroyForcibly().waitFor();
            ok(all(w.app).equals(was), "the source is only read");
            if (!SaveStore.hasFiles(w.picked)) {
                stopped++;
                ok(w.now().ask == SavePick.Ask.PICKED_EMPTY && w.now().dir().equals(w.app), "stopped: the same question, the old save until then");
                SavePick.copy(w.app, w.picked);
            } else ok(w.now().ask == SavePick.Ask.BOTH, "done, not noted: asked, both whole");
            whole(w, "round " + i);
        }
        System.out.println("killed " + rounds + " copies, " + stopped + " before the main save was in place");
    }
}
