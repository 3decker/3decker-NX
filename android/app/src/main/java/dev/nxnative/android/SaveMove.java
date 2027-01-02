package dev.nxnative.android;
// 3DECKER-NX: new file. A game's save carried over to another folder that may hold an older one (Folders: the default folder again, a picked folder with a save; SaveShare: the
// folder for other apps). No Android classes: SaveMoveJvmTest runs it on the JVM. The Switch 2 module holds the same file, byte for byte (peanuts/tests/test_save_move.py).

import java.io.File;
import java.io.IOException;

/**
 * The save the game plays (from) copied whole into another place (to): the main save, its device save and the other users' saves. Nothing is deleted: from is only read, and
 * what to held is backed up first (SaveStore.restore), where Restore saves lists it. The caller's pick (then) is written last, with from locked, so a stop anywhere before it
 * (the app closed, the phone off) leaves the game playing from, which is whole; the next try starts again and finishes what the stop left in to.
 */
final class SaveMove {
    private SaveMove() {}

    /** Whether both places hold the same save: every file of the main save, the device save and the other users' (paths, sizes, SHA-256) */
    static boolean same(File a, File b) throws IOException {
        if (!sameParts(a, b)) return false;
        for (File u : SavePick.others(a)) if (differ(u, at(u, a, b))) return false;
        for (File u : SavePick.others(b)) if (SaveStore.hasFiles(u) && !SaveStore.hasFiles(at(u, b, a))) return false;
        return true;
    }

    private static boolean sameParts(File a, File b) throws IOException {
        if (SaveStore.hasFiles(SaveStore.device(a)) != SaveStore.hasFiles(SaveStore.device(b))) return false;
        return !differ(a, b) && (!SaveStore.hasFiles(SaveStore.device(a)) || !differ(SaveStore.device(a), SaveStore.device(b)));
    }

    private static boolean differ(File a, File b) throws IOException { return files(a).diff(files(b), true) != null; }   // shared storage may keep the case a name had (as restore checks)

    private static SaveStore.Manifest files(File d) throws IOException { return d.exists() ? SaveStore.scan(d) : new SaveStore.Manifest(); }

    /** The folder beside b that stands for u, a folder beside a */
    private static File at(File u, File a, File b) { return new File(b.getPath() + u.getName().substring(a.getName().length())); }

    private static boolean onlyUsers(File save) { return !SaveMigrate.hasSave(save) && !SaveMigrate.oldPending(save); }

    /** The bytes of a save, its device save's and the other users' included (the question shows them) */
    static long size(File save) {
        long n = sizeIn(save) + sizeIn(SaveStore.device(save));
        for (File u : SavePick.others(save)) n += sizeIn(u);
        return n;
    }

    private static long sizeIn(File d) {
        long n = 0;
        File[] l = d.listFiles();
        if (l != null) for (File f : l) n += f.isDirectory() ? sizeIn(f) : f.length();
        return n;
    }

    /**
     * to gets from's save, then then runs. backups and stamp: where a backup of from, and of each save in to that is replaced, goes. Refused while a game runs on either, when
     * from has no save (or only other users' while to has one of its own), or when one is inside the other
     */
    static void move(File from, File to, File backups, String stamp, Runnable then) throws IOException {
        if (SaveStore.same(from, to) || SaveStore.inside(to, from) || SaveStore.inside(from, to)) throw new IOException(to + " and " + from + " are one inside the other");
        boolean own = SaveMigrate.hasSave(from) || SaveMigrate.oldPending(from);   // the main save or the device save: some games have only that one
        if (!own && (!SavePick.holds(from) || SavePick.holds(to) && !onlyUsers(to))) throw new IOException("there is no save in " + from);   // only other users played: theirs go over, to a place without a save of its own
        // a part that only to has (a device save, or the main one) belongs to its older save: the backup of from says that there is none, and is what is restored
        boolean bare = !SaveStore.hasFiles(from) || !SaveStore.hasFiles(SaveStore.device(from)) && SaveStore.hasFiles(SaveStore.device(to));
        File b = !own ? null : (bare ? SaveStore.backupWhole(from, backups, stamp) : SaveStore.backup(from, backups, stamp)).dir;   // it ends an unfinished restore or commit of from first
        try (SaveStore.Lock l = SaveStore.lock(from)) {   // a game that started meanwhile holds it: nothing was changed
            if (SaveMigrate.oldPending(from)) throw new IOException("the save in " + from + " has an unfinished commit or restore: start the game once, which finishes it");
            try (SaveStore.Lock t = SaveStore.lock(to)) {   // a game start takes this one, whichever of its users plays
                for (File u : SavePick.others(from)) {
                    File v = at(u, from, to);
                    if (!SaveStore.hasFiles(u) || !SaveStore.pending(v) && !differ(u, v)) continue;
                    SaveStore.backup(u, backups, stamp);
                    SaveStore.restore(u, v, backups, stamp);
                }
            }
            if (own && (SaveStore.pending(to) || !sameParts(from, to))) SaveStore.restore(bare ? b : from, to, backups, stamp);
            // whatever was copied or not: nothing is picked unless all of from is in to
            if (!sameParts(from, to)) throw new IOException("the copy in " + to + " does not match the save");
            for (File u : SavePick.others(from)) if (SaveStore.hasFiles(u) && differ(u, at(u, from, to))) throw new IOException("the copy in " + at(u, from, to) + " does not match the save");
            then.run();
        }
    }
}
