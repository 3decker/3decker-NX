package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * A game's update and DLC as .nup files of their own beside its .nup (dm/tools/tests/test_nup_beside.py makes the files): what the launcher joins, what Prepare takes,
 * and that a pack made before the update was there goes on as it was. {@code <games folder> <folder for the packs>}
 */
public final class NupBesideJvmTest {
    private static final String TID = "0100AAAA00002000", M0 = "main=" + "01".repeat(16), M1 = "main=" + "02".repeat(16);
    private static int n;

    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); n++; }

    static Pack pack(File dir, String version, String build, String... rows) throws IOException {
        Files.createDirectories(dir.toPath());
        Files.write(new File(dir, "pack.tsv").toPath(), ("format\t1\ntitle_id\t" + TID + "\nname\tFixture\nversion\t" + version + "\ntarget\tandroid\nbuild\t" + build + "\nmodules\tmain\nromfs\tgame.nup:"
                + (version.equals("0") ? "base" : "update/" + version) + "/romfs\n" + String.join("", rows)).getBytes(StandardCharsets.UTF_8));
        Files.write(new File(dir, "main.patched.bin").toPath(), new byte[0]);
        return Pack.read(dir);
    }

    static DumpLayout.Found find(File game, long only) { return DumpLayout.find(game, false, only); }

    public static void main(String[] a) throws Exception {
        File dir = new File(a[0]), packs = new File(a[1]), game = new File(dir, "game.nup"), one = new File(dir, "one.nup"), two = new File(dir, "two.nup"), extra = new File(dir, "extra.nup");
        List<String> beside = new ArrayList<>();
        for (Nup c : Nup.companions(game)) beside.add(c.file.getName());
        check(beside.equals(List.of("extra.nup", "one.nup", "two.nup")), "beside the game: " + beside);
        check(DumpLayout.versions(game).equals(List.of(0L, 65536L, 131072L)), "versions " + DumpLayout.versions(game));
        check(Nup.holder(game, "update/65536").equals(one) && Nup.holder(game, "base").equals(game), "holders");
        check(DumpLayout.path(game, 65536, "romfs").equals(one.getAbsolutePath() + ":update/65536/romfs"), "path " + DumpLayout.path(game, 65536, "romfs"));
        check(DumpLayout.hasRomfs(game, 65536) && DumpLayout.exists(game, 65536, "exefs/main"), "the update's parts");
        check(DumpLayout.npdmTitle(game, 65536).equals(TID), "the update's main.npdm");
        check(DumpLayout.addons(game) == 1, "DLC " + DumpLayout.addons(game));

        // Add game: the parts are not games of their own
        List<String> games = new ArrayList<>();
        for (File f : PackFind.gamesIn(dir)) games.add(f.getName());
        check(games.contains("game.nup") && games.contains("whole.nup"), "Add game lists " + games);
        check(!games.contains("one.nup") && !games.contains("two.nup") && !games.contains("extra.nup"), "Add game lists the parts too: " + games);

        // A card is told by its own file: an update put beside it does not make it another game
        check(DumpLayout.newestOwn(game) == 0 && BuildCheck.gameKey(game, TID).startsWith(TID + ":0:"), "key " + BuildCheck.gameKey(game, TID));

        // Prepare takes the newest listed build; an automatic update of a pack, or a job that began before, keeps its version
        DumpLayout.Found f = find(game, -1);
        check(f.error == null && f.dlc == 1, "find: " + f.error + " " + f.detail);
        check(f.version == 131072 && f.build == 0, "Prepare takes version " + f.version);   // the base's code (a listed build) with the update's files
        check(find(game, 0).version == 0 && find(game, 65536).version == 65536, "only a version");
        check(find(game, 999).version == 131072, "a version that is not there");

        // Packs made before the update was there
        Pack base = pack(new File(packs, "base"), "0", M0), upd = pack(new File(packs, "upd"), "131072", M0), other = pack(new File(packs, "other"), "65536", M1, "aoc\t1\textra.nup:addon/0100aaaa00003001/romfs\n");
        check(base.gameVersion(game).equals("0"), "the prepared base game now plays version " + base.gameVersion(game));
        check(base.romfsPath(game).equals(game.getAbsolutePath() + ":base/romfs"), "its RomFS: " + base.romfsPath(game));
        check(base.aocLinks(game).isEmpty(), "its DLC: " + base.aocLinks(game));
        check(BuildCheck.build(base, game).ok(), "the prepared base game still starts: " + BuildCheck.build(base, game).message);
        check(DumpLayout.played(base, game) == 0 && DumpLayout.moves(base, game, 131072) && !DumpLayout.moves(base, game, 0), "prepared again it is made whole");
        // Packs made with it
        check(upd.gameVersion(game).equals("131072") && upd.romfsPath(game).equals(two.getAbsolutePath() + ":update/131072/romfs"), "RomFS " + upd.romfsPath(game));
        check(!DumpLayout.moves(upd, game, 131072), "a pack of the update is that version's already");
        check(other.gameVersion(game).equals("65536") && BuildCheck.build(other, game).ok(), "the update's own code: " + BuildCheck.build(other, game).message);
        Map<String, String> dlc = other.aocLinks(game);
        check(dlc.size() == 1 && dlc.get("1.nup").equals(extra.getAbsolutePath()), "DLC links " + dlc);
        // What the library shows as new beside a prepared game, and which files a build joins as they are
        check(DumpLayout.addonsBeside(base, game).values().toString().equals("[0100AAAA00003001]") && DumpLayout.addonsBeside(other, game).isEmpty(), "new DLC " + DumpLayout.addonsBeside(base, game));
        check(DumpLayout.filesBeside(game).equals(java.util.Set.of(one.getAbsoluteFile(), two.getAbsoluteFile(), extra.getAbsoluteFile())), "files beside " + DumpLayout.filesBeside(game));
        // Without All files access the app says that it cannot see such files: for a game that may have them, not for an update's file
        check(Nup.mayHaveMore(game) && !Nup.mayHaveMore(one) && !Nup.mayHaveMore(new File(dir, "copying.nup")), "may have more");
        System.out.println("ok " + n);
    }
}
