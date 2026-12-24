package dev.nxnative.android;

import java.io.File;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.Random;

/** RetroState and RetroSpeed off Android: argv[0] is an empty folder. Throws when a rule does not hold */
public final class RetroStateJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    private static RetroState.Info info(String core, String game, byte[] picture, byte[] save) {
        RetroState.Info i = new RetroState.Info();
        i.core = core; i.game = game; i.time = 1_700_000_000_123L; i.picture = picture;
        i.save = save != null;
        i.saveCrc = save == null ? 0 : RetroState.crc(save);
        return i;
    }

    public static void main(String[] a) throws Exception {
        long free = 1L << 40;
        File dir = new File(a[0]), states = new File(dir, "states");
        check(states.mkdirs(), "states folder");

        // names: slot 1 is the file of the versions before; no game's slot is another game's
        check(RetroState.slot(states, "Tetris", 1).getName().equals("Tetris.state"), "slot 1 keeps its name");
        check(!RetroState.slot(states, "Tetris", 2).equals(RetroState.slot(states, "Tetris.state2", 1)) && !RetroState.slot(states, "Tetris", 2).equals(RetroState.slot(states, "Tetris 2", 1)), "names apart");
        check(!RetroState.auto(dir, "Tetris", "aa").equals(RetroState.auto(dir, "Tetris", "bb")), "one name, two games: two automatic states");
        check(!RetroState.auto(dir, "Tetris", "aa").getParentFile().equals(states), "the automatic state is not among the slots");
        check(!RetroState.game(new byte[] {1}, 10).equals(RetroState.game(new byte[] {1}, 11)) && RetroState.game(new byte[] {1}, 10).length() == 8, "fingerprint");

        // a state of the versions before
        File one = RetroState.slot(states, "Tetris", 1);
        check(RetroState.info(one) == null && RetroState.state(one) == null, "no state yet");
        byte[] raw = {5, 6, 7};
        Files.write(one.toPath(), raw);
        RetroState.Info i = RetroState.info(one);
        check(i.old && !i.broken && i.time == one.lastModified() && Arrays.equals(RetroState.state(one), raw), "an old state is slot 1 and loads");
        check(!RetroState.otherCore(i, "x") && !RetroState.otherGame(i, "x") && !RetroState.offer(i, "", ""), "it loads without a question and is never the automatic one");
        byte[] longRaw = new byte[5000];
        new Random(2).nextBytes(longRaw);
        Files.write(one.toPath(), longRaw);
        check(RetroState.info(one).old && Arrays.equals(RetroState.state(one), longRaw), "a long old state too");

        // written and read back
        byte[] state = new byte[3 << 20], picture = {1, 2, 3, 4}, save = {9, 9};
        new Random(1).nextBytes(state);
        Arrays.fill(state, 100, 2 << 20, (byte) 0);
        check(RetroState.write(one, info("mGBA 0.10.5", "aa", picture, save), state, free) == RetroState.Result.OK, "written");
        i = RetroState.info(one);
        check(!i.old && !i.broken && i.time == 1_700_000_000_123L && i.core.equals("mGBA 0.10.5") && i.game.equals("aa") && Arrays.equals(i.picture, picture), "its words");
        check(Arrays.equals(RetroState.state(one), state) && one.length() < state.length, "its bytes, packed");
        check(!new File(one.getPath() + ".tmp").exists(), "nothing left beside it");
        check(RetroState.offer(i, "mGBA 0.10.5", "aa") && !RetroState.offer(i, "mGBA 0.10.6", "aa") && !RetroState.offer(i, "mGBA 0.10.5", "bb") && !RetroState.offer(null, "", ""), "offered only to its own game and core");
        check(!RetroState.saveChanged(i, save) && RetroState.saveChanged(i, new byte[] {9}) && RetroState.saveChanged(i, null), "the save since then");
        check(!RetroState.saveChanged(info("", "", picture, null), null) && RetroState.saveChanged(info("", "", picture, null), save), "a game without a save");

        // what fails leaves the state there was
        byte[] before = Files.readAllBytes(one.toPath());
        check(RetroState.write(one, info("c", "g", picture, null), new byte[100], free) == RetroState.Result.FAILED, "a core that refused gives empty memory");
        check(RetroState.write(one, info("c", "g", picture, null), new byte[0], free) == RetroState.Result.FAILED && RetroState.write(one, info("c", "g", picture, null), null, free) == RetroState.Result.FAILED, "or nothing");
        check(RetroState.write(one, info("c", "g", picture, null), state, 1 << 20) == RetroState.Result.NO_SPACE, "a full phone");
        check(new File(one.getPath() + ".tmp").mkdir(), "a write that cannot be made");
        check(RetroState.write(one, info("c", "g", picture, null), raw, free) == RetroState.Result.FAILED, "is told");
        check(Arrays.equals(Files.readAllBytes(one.toPath()), before), "and the old state is whole");

        // killed while writing: only the .tmp is cut short. A file cut or changed by something else is never given to the core
        File two = RetroState.slot(states, "Tetris", 2);
        Files.write(new File(two.getPath() + ".tmp").toPath(), Arrays.copyOf(before, 1000));
        check(RetroState.info(two) == null, "a half-written file is no state");
        check(RetroState.write(two, info("c", "g", new byte[0], null), raw, free) == RetroState.Result.OK && Arrays.equals(RetroState.state(two), raw), "and the next write goes over it");
        for (int n : new int[] {8, 9, 20, 60, before.length - 1}) {
            Files.write(two.toPath(), Arrays.copyOf(before, n));
            check(RetroState.info(two).broken && RetroState.state(two) == null, "cut at " + n);
        }
        byte[] bad = before.clone();
        bad[bad.length - 2000] ^= 1;
        Files.write(two.toPath(), bad);
        check(RetroState.state(two) == null, "one changed bit");

        check(RetroState.keepOld(true, 5_000) && !RetroState.keepOld(true, 60_000) && !RetroState.keepOld(false, 5_000), "a short game that was not continued");

        // the picture: the black around it goes
        int w = 40, h = 30;
        int[] px = new int[w * h];
        Arrays.fill(px, 0xFF000000);
        check(Arrays.equals(RetroState.trim(px, w, h), new int[] {0, 0, w, h}), "a black picture stays whole");
        for (int y = 5; y < 20; y++) for (int x = 10; x < 35; x++) px[y * w + x] = 0xFF204060;
        check(Arrays.equals(RetroState.trim(px, w, h), new int[] {10, 5, 35, 20}), "trimmed");

        check(RetroSpeed.of(0) == 2 && RetroSpeed.of(3) == 3 && RetroSpeed.of(9) == 4, "kept speeds");
        check(RetroSpeed.audioMax(4, false) == 4 && RetroSpeed.audioMax(20, false) == 3 && RetroSpeed.audioMax(40, false) == 2 && RetroSpeed.audioMax(0, false) == 2 && RetroSpeed.audioMax(4, true) == 2, "the sound's limit");
        for (double ms = 1; ms <= 30; ms += 0.5) check(RetroSpeed.audioMax(ms, false) * ms * 1.023 < 66, "inside the buffer at " + ms);
        check(RetroSpeed.sustained(4, 25) == 3 && RetroSpeed.sustained(3, 29) == 2 && RetroSpeed.sustained(2, 5) == 2 && RetroSpeed.sustained(4, 50) == 4, "the phone's limit");
        System.out.println("ok");
    }
}
