package dev.peanuts.pack;

import android.content.Context;

import dev.nxnative.android.BuildCheck;
import dev.nxnative.android.DumpCheck;
import dev.nxnative.android.Folders;
import dev.nxnative.android.Game;
import dev.nxnative.android.GameList;
import dev.nxnative.android.Job;
import dev.nxnative.android.Pack;
import dev.nxnative.android.PackUi;
import dev.nxnative.android.PackZip;
import dev.nxnative.android.Prefs;
import dev.nxnative.android.SaveStore;
import dev.nxnative.android.SaveUi;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

/**
 * Upstream's launcher classes that {@link PackImport} works with (dev.nxnative.android: PackZip, Pack, BuildCheck, SaveStore, PackUi, SaveUi, Game, GameList,
 * Folders, Prefs, Job, DumpCheck), called directly: a rename there is a compile error here. An IOException upstream throws comes through as itself (its
 * sentence is the player's).
 */
final class Upstream {
    private Upstream() {}

    private static String str(Object o) { return o == null ? null : o.toString(); }

    // ---- PackZip: the import's own steps ----

    /** PackZip.titleOf(source): the title ID a zip's or a pack folder's pack.tsv names, upper case */
    static String titleOf(File source) throws IOException {
        return PackZip.titleOf(source);
    }

    /** PackZip.stage(source, packs, want): the pack unpacked or copied into &lt;packs&gt;/&lt;title ID&gt;.partial and checked; the Pack (its dir is the .partial folder) */
    static Pack stage(File source, File packs, String want) throws IOException {
        return PackZip.stage(source, packs, want);
    }

    /** PackZip.swapIn(part, target): the checked .partial folder in place of target, the pack that was there kept until the new one has its name */
    static void swapIn(File part, File target) throws IOException {
        PackZip.swapIn(part, target);
    }

    /** SaveStore.deleteTree(f) */
    static void deleteTree(File f) {
        SaveStore.deleteTree(f);
    }

    // ---- Pack and its checks ----

    /** A Pack's dir */
    static File packDir(Pack pack) { return pack.dir; }

    /** A Pack's version (pack.tsv's version row) */
    static String packVersion(Pack pack) { return pack.version; }

    /** BuildCheck.build(pack, game): {kind (OK, OTHER_BUILD, MISSING, UNREADABLE, UNSUPPORTED, ROMFS), message, detail} */
    static String[] buildCheck(Pack pack, File game) {
        BuildCheck.Result r = BuildCheck.build(pack, game);
        return new String[] {r.kind.name(), r.message, r.detail};
    }

    /** Pack.libraryProblem(dir, titleId): null when the pack has this app's shader library, else why not in a sentence */
    static String libraryProblem(File dir, String titleId) {
        return Pack.libraryProblem(dir, titleId);
    }

    /** Whether the pack's library is an older one the host plays while the app updates it (Pack.playableLibrary, Pack.legacyLibrary) */
    static boolean olderLibrary(File dir, String titleId) {
        return Pack.playableLibrary(dir, titleId) != null || Pack.legacyLibrary(dir, titleId) != null;
    }

    // ---- Who else works with the pack folder ----

    /** PackUi.busy(titleId): an export or import of this game's pack on its Storage tab is working */
    static boolean packUiBusy(String titleId) {
        return PackUi.busy(titleId);
    }

    /** SaveUi.gameRunning(c, game): the game's save is in use, so a game of this title runs (the save folder is the title's: Folders.save) */
    static boolean gameRunning(Context c, String titleId, String name, String gameDir, String packDir) {
        return SaveUi.gameRunning(c, new Game(titleId, name, gameDir, packDir));
    }

    /** The launcher's list rows of one title (Game.load): {name, gameDir, packDir} each */
    static List<String[]> listed(Context c, String titleId) {
        List<String[]> out = new ArrayList<>();
        for (Game g : Game.load(c))
            if (titleId.equalsIgnoreCase(str(g.titleId))) out.add(new String[] {g.name, g.gameDir, g.packDir});
        return out;
    }

    /** Game.put(c, game): the game into the launcher's list with this pack (replacing the entry of the same file or the same title and build) */
    static void addGame(Context c, String titleId, String name, String gameDir, String packDir) {
        Game.put(c, new Game(titleId, name, gameDir, packDir));
    }

    /** GameList.samePath(a, b): the same path once both are canonical */
    static boolean samePath(String a, String b) {
        return GameList.samePath(a, b);
    }

    // ---- A pack folder picked in Folders (it wins over the imported pack at the next build: Folders.packFor) ----

    /** Folders.pickedPack(c, id): the pack folder picked for this title, null when none */
    static String pickedPack(Context c, String titleId) {
        return Folders.pickedPack(c, titleId);
    }

    /** Folders.pickedPack(c, id, null): the title's picked pack folder let go (the folder stays on the storage as it is) */
    static void forgetPickedPack(Context c, String titleId) {
        Folders.pickedPack(c, titleId, null);
    }

    /** Prefs.folder(c, "pack"): the pack folder picked last (the next pick opens there) */
    static String lastPackFolder(Context c) {
        return Prefs.folder(c, "pack");
    }

    /** Prefs.folder(c, "pack", null) */
    static void forgetLastPackFolder(Context c) {
        Prefs.folder(c, "pack", null);
    }

    // ---- Prepare jobs (the on-device packer's job.json) ----

    /** DumpCheck.workOf(game, titleId): &lt;the game file's folder&gt;/&lt;title ID&gt;-work, where its job lives */
    static File workOf(File game, String titleId) {
        return DumpCheck.workOf(game, titleId);
    }

    /** Job.fileOf(work): &lt;work&gt;/ondevice/job.json */
    static File jobFileOf(File work) {
        return Job.fileOf(work);
    }

    /** Job.remembered(c): the job file Home's Prepare card shows, null when none */
    static File rememberedJob(Context c) {
        return Job.remembered(c);
    }

    /** Job.read(f): {state, pack folder} of a job file; IOException when it is not a job of this app's format */
    static String[] job(File f) throws IOException {
        Job j = Job.read(f);
        return new String[] {j.state(), j.pack().getPath()};
    }
}
