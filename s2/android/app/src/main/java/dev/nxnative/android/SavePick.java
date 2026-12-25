package dev.nxnative.android;
// 3DECKER-NX: new file (the picked folder of a collection's game counting for its start: after Peanuts Native's 3af28cb9 and c4e8254d, GPL-3). No Android
// classes: SavePickJvmTest runs it on the JVM. The Switch 2 module holds the same file, byte for byte (peanuts/tests/test_save_pick.py).

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

/**
 * Which save folder a start of a card plays, when the card is one program of an application (a game of a collection, a Switch 2 Edition's program 1). Folders keeps
 * a picked save folder under the card's title ID, while the save is the application's (pack.tsv's application row): Super Mario Sunshine (010049900F546002) is
 * program 2 of Super Mario 3D All-Stars (010049900F546000). Up to 1.8.2 a start looked the pick up under the application's ID alone, so it played another folder
 * than the one Folders showed, and the Saves tab worked on a third one, saves/&lt;card ID&gt;, that no start opened.
 * <p>
 * The card's pick now counts. One made before that (not settled) never replaces, unasked, the save the player has been playing: while the folder used so far
 * holds a save, the player is asked first (Ask), and until the answer everything keeps to the folder used so far. A card whose ID is its application's, and a
 * card without a pick, are as they were.
 */
final class SavePick {
    enum Ask {
        /** nothing to ask: dir plays */
        NONE,
        /** the picked folder and the one used so far both hold a save */
        BOTH,
        /** the picked folder holds no save, the one used so far does */
        PICKED_EMPTY
    }

    /** The folder picked for the card (null: none), the folder used without it, and whether the card's pick was settled (picked or answered since this rule) */
    final File picked, used;
    final Ask ask;
    /** The card has a pick of its own that no start has honoured yet and no question is needed: the start that plays it settles it */
    final boolean settle;

    private SavePick(File picked, File used, Ask ask, boolean settle) { this.picked = picked; this.used = used; this.ask = ask; this.settle = settle; }

    /** The save folder that plays now, and that Back up, Restore, Import and the users' saves work on */
    File dir() { return picked != null && ask == Ask.NONE ? picked : used; }

    /** The Prefs.folder key of a title's picked save folder */
    static String key(String titleId) { return "save_" + titleId; }

    /** The Prefs.folder key of the card's pick the player settled (its path): asked again only for another pick */
    static String settledKey(String titleId) { return "save_settled_" + titleId; }

    /** Whether a title ID is a program n &gt; 0 of an application (its last digit): only such a card's save can be another title's */
    static boolean member(String titleId) { return titleId != null && titleId.length() == 16 && titleId.charAt(15) != '0'; }

    /** The application's title ID by the rule of the IDs (its programs are it + n; a Switch 2 Edition's program 1 is 04… of the application 01…), for a card whose pack cannot be read now */
    static String application(String titleId) {
        if (!member(titleId)) return titleId;
        return (titleId.startsWith("04") ? "01" + titleId.substring(2, 15) : titleId.substring(0, 15)) + '0';
    }

    /**
     * The choice for a card: folder reads a Prefs.folder key, cardId is the card's title ID, saveId the one whose save it plays, used the folder that plays
     * without a pick of the card's own (the application's pick, else its default save)
     */
    static SavePick of(Function<String, String> folder, String cardId, String saveId, File used) {
        String p = folder.apply(key(cardId));
        if (p == null) return new SavePick(null, used, Ask.NONE, false);
        File picked = new File(p);
        if (cardId.equalsIgnoreCase(saveId) || p.equals(folder.apply(settledKey(cardId)))) return new SavePick(picked, used, Ask.NONE, false);
        Ask ask = ask(picked, used);
        return new SavePick(picked, used, ask, ask == Ask.NONE);
    }

    /** What the player must be asked before picked plays in place of used. A picked folder that is gone is another question (Folders.saveGoneDialog) */
    static Ask ask(File picked, File used) {
        if (SaveStore.same(picked, used) || !picked.isDirectory() || !holds(used)) return Ask.NONE;
        // the main save decides: a device or user save alone is what a copy (below) that was stopped leaves
        return SaveStore.hasFiles(picked) || SaveMigrate.oldPending(picked) ? Ask.BOTH : Ask.PICKED_EMPTY;
    }

    /** Whether a save folder holds anything: the main save, its device save, another user's, or an unfinished swap */
    static boolean holds(File save) {
        if (SaveMigrate.hasSave(save) || SaveMigrate.oldPending(save)) return true;
        for (File u : others(save)) if (SaveStore.hasFiles(u)) return true;
        return false;
    }

    /** The other users' save folders beside a save: &lt;save&gt;_user_&lt;32 hex digits&gt; */
    static List<File> others(File save) {
        List<File> out = new ArrayList<>();
        String pre = save.getName() + USER;
        File[] l = save.getAbsoluteFile().getParentFile() == null ? null : save.getAbsoluteFile().getParentFile().listFiles();
        if (l != null) for (File f : l) if (f.getName().startsWith(pre) && f.getName().substring(pre.length()).matches("[0-9a-f]{32}") && f.isDirectory()) out.add(f);
        out.sort(null);
        return out;
    }

    private static final String USER = "_user_";

    /** The time of the newest file of a save, its device save's and the other users' included; 0 for none */
    static long newest(File save) {
        long t = Math.max(newestIn(save), newestIn(SaveStore.device(save)));
        for (File u : others(save)) t = Math.max(t, newestIn(u));
        return t;
    }

    private static long newestIn(File d) {
        long t = 0;
        File[] l = d.listFiles();
        if (l != null) for (File f : l) t = Math.max(t, f.isDirectory() ? newestIn(f) : f.lastModified());
        return t;
    }

    /**
     * Copies a whole save into a folder without one: the other users' saves, the device save, and last the main save, whose appearing makes it a save. Each part
     * goes through a staging folder, is checked file by file and renamed into place (SaveMigrate, under both saves' locks), so a copy that is stopped anywhere
     * (the app closed, the phone off) leaves the source as it was and the target without a main save: the same question comes again, and the copy with it. from
     * is only read, and nothing in to is written over: a part there that differs fails the copy
     */
    static void copy(File from, File to) throws IOException {
        if (SaveStore.same(from, to) || SaveStore.inside(to, from) || SaveStore.inside(from, to)) throw new IOException(to + " and " + from + " are one inside the other");
        if (SaveStore.hasFiles(to) || SaveMigrate.oldPending(to)) throw new IOException(to + " holds files already: nothing is written over");
        if (SaveMigrate.oldPending(from)) throw new IOException("the save in " + from + " has an unfinished commit or restore: start the game once, which finishes it");
        for (File u : others(from)) {
            if (!SaveStore.hasFiles(u)) continue;
            File t = new File(to.getPath() + u.getName().substring(from.getName().length()));
            if (SaveStore.hasFiles(t)) {
                String d = SaveStore.scan(u).diff(SaveStore.scan(t));
                if (d != null) throw new IOException(t + " holds another save (" + d + "): nothing is written over");
                continue;
            }
            part(u, t);
        }
        if (SaveMigrate.hasSave(from)) part(from, to);
        else if (!to.isDirectory() && !to.mkdirs()) throw new IOException("cannot create " + to);
    }

    private static void part(File from, File to) throws IOException {
        SaveMigrate.Result r = SaveMigrate.migrate(from, to);
        if (r.state != SaveMigrate.State.COPIED) throw new IOException(r.message != null ? r.message : "nothing was copied into " + to);
    }
}
