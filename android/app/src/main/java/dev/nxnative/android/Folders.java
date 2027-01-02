package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.Context;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.File;
import java.io.IOException;
import java.util.List;

/**
 * Folders… of one game (its Manage sheet, or Settings › Folders, which asks which game when there are several): the game folder, the pack folder (pack.tsv and
 * shaders/) and the save folder, each picked with the system folder picker and kept per title ID in the app's preferences (Prefs.folder), so an APK update keeps them
 * and the user never has to pick or pack again. Unset = the defaults: the best pack PackFind finds (the app's storage, packs/<id>, AppStorage, first, then
 * beside the game, then <id>-work/<any name> in the game's folder and up to three folders above it); the save in the app's storage (saves/<id>), into which an older version's save beside the game
 * (<Switch2 root>/saves(-test)/<id>) is copied at the game's next start (SaveMigrate; until then that folder is the save). A picked save folder is given to the
 * host as it is (GameActivity.saveDir); when it is empty and the current one has a save, the user is asked before anything is copied, and nothing is ever deleted
 * or moved.
 */
public final class Folders {
    static final int PICK_PACK = 20, PICK_SAVE = 21;

    /** The game whose folders the dialog shows: the pickers' results (activityResult) are for it */
    private static Game current;

    private Folders() {}

    /** The pack folder the user picked for a title (null: none). The older single-game key "pack" still counts for the title whose pack it holds */
    public static String pickedPack(Context a, String id) {
        String p = Prefs.folder(a, "pack_" + id);
        if (p != null) return p;
        String old = Prefs.folder(a, "pack");
        try {
            if (old != null && Pack.read(new File(old)).titleId.equals(id)) return old;
        } catch (IOException e) {
            // no longer a pack
        }
        return null;
    }

    public static void pickedPack(Context a, String id, String path) { Prefs.folder(a, "pack_" + id, path); }

    /**
     * The pack folder for a game folder: the best pack PackFind finds (the picked folder, the app's packs/&lt;id&gt;, beside and inside the game, then &lt;id&gt;-work/&lt;any&gt;
     * in the game's folder and its ancestors) that plays now or after the automatic shader update; else, as before, the picked one when it is a pack of this title,
     * else the app's, else Pack.find's (Prepare then redoes what does not fit there). null when there is no pack of this title at all. Reads pack.tsv files and the
     * game's module headers: call it off the main thread
     */
    public static File packFor(Context a, File game, String id) {
        String p = pickedPack(a, id);
        File picked = p != null && isPackOf(new File(p), id) ? new File(p) : null;   // a picked folder that lost its pack is not looked at
        PackFind.Found f = find(a, picked, game, id);
        if (f != null) return f.dir;
        return picked != null ? picked : oldDefault(a, game, id);
    }

    /**
     * A card whose remembered pack folder is gone (GameFile.packFix): the pack the usual search finds instead (app storage first), else the app's packs/&lt;id&gt;; a
     * picked pack folder that is gone is forgotten. The list entry is updated; returns the card as it is now. Reads packs: off the main thread
     */
    static Game repack(Context a, Game g) {
        File pd = new File(g.packDir);
        boolean there = new File(pd, "pack.tsv").isFile();
        if (there || !dev.nxnative.android.Compat.allFiles() && !CopyPlan.inApp(AppStorage.root(a), g.packDir)) return g;   // there, or not to be told without access
        String picked = Prefs.folder(a, "pack_" + g.titleId);
        if (picked != null && !new File(picked).exists()) pickedPack(a, g.titleId, null);   // a picked pack folder that is gone: the search below takes over
        File found = packFor(a, new File(g.gameDir), g.titleId);
        String fix = GameFile.packFix(g.packDir, false, found != null && isPackOf(found, g.titleId) ? found.getPath() : null, AppStorage.pack(a, g.titleId).getPath());
        if (fix == null) return g;
        android.util.Log.i("nxnative", g.titleId + ": the pack folder " + g.packDir + " is gone; using " + fix);
        Game n = new Game(g.titleId, g.name, g.gameDir, fix, g.used);
        synchronized (Game.class) {
            List<Game> list = Game.load(a);
            int i = GameFile.index(list, g.gameDir);
            if (i >= 0 && list.get(i).packDir.equals(g.packDir)) { list.set(i, new Game(g.titleId, g.name, g.gameDir, fix, list.get(i).used)); Game.save(a, list); }
        }
        return n;
    }

    /** A picked save folder that is gone (GameFile.saveGone), else null */
    static File goneSave(Context a, Game g) {
        if (g == null) return null;
        String s = pickedSave(a, g);
        if (s != null && gone(a, s)) return new File(s);
        String u = SavePick.member(g.titleId) && !settled(a, g.titleId) ? Prefs.folder(a, SavePick.key(saveId(a, g))) : null;   // 3DECKER-NX: asked about beside the pick (saveChoice): gone, it could not be offered
        return u != null && gone(a, u) ? new File(u) : null;
    }

    private static boolean gone(Context a, String s) {
        return GameFile.saveGone(s, new File(s).isDirectory(), dev.nxnative.android.Compat.allFiles() || CopyPlan.inApp(AppStorage.root(a), s));
    }

    // ---- 3DECKER-NX begin: the save of a card that is one program of an application (a game of a collection): SavePick ----

    /**
     * The title ID whose save a card plays, as GameActivity: its pack's application row, for a program of a collection; every other card's own. A card whose pack
     * cannot be read now takes the application by the rule of the IDs, so its saves are never looked for in another place while the pack is made again
     */
    static String saveId(Context a, Game g) { return saveId(g.titleId, g.packDir); }

    private static String saveId(String titleId, String packDir) {
        if (!SavePick.member(titleId)) return titleId;
        try {
            String app = Pack.read(new File(packDir)).application;
            return app.isEmpty() ? titleId : app;
        } catch (IOException | RuntimeException e) {
            return SavePick.application(titleId);
        }
    }

    /** Which save folder the card plays, and what the player must be asked first */
    static SavePick saveChoice(Context a, Game g) { return saveChoice(a, g.titleId, saveId(a, g), g.gameDir); }

    static SavePick saveChoice(Context a, String cardId, String saveId, String gameDir) {
        return SavePick.of(k -> Prefs.folder(a, k), cardId, saveId, ownSave(a, saveId, gameDir));
    }

    /** The folder picked for the card, else the one picked for its application (its save when the card has none of its own); null: none */
    static String pickedSave(Context a, Game g) {
        String s = Prefs.folder(a, SavePick.key(g.titleId));
        return s != null ? s : Prefs.folder(a, SavePick.key(saveId(a, g)));
    }

    /** The card's own pick is one the player settled (SavePick), or it has none */
    private static boolean settled(Context a, String titleId) {
        String s = Prefs.folder(a, SavePick.key(titleId));
        return s == null || s.equals(Prefs.folder(a, SavePick.settledKey(titleId)));
    }

    /** The card's save folder from now on, settled (null: the pick is forgotten) */
    static void pickSave(Context a, String titleId, String path) {
        if (SavePick.member(titleId)) Prefs.folder(a, SavePick.settledKey(titleId), path);
        Prefs.folder(a, SavePick.key(titleId), path);
    }

    /** Whether the card is a game of a collection that plays the collection's one save, not a folder of its own */
    static boolean collectionSave(Context a, Game g) {
        SavePick c = saveChoice(a, g);
        return !saveId(a, g).equals(g.titleId) && c.dir() == c.used;
    }

    /** Whether both folders of a pick that is not settled can be read (else a save there looks like none) */
    static boolean readable(Context a, SavePick c) {
        if (c.ask == SavePick.Ask.NONE && !c.settle || dev.nxnative.android.Compat.allFiles()) return true;
        return CopyPlan.inApp(AppStorage.root(a), c.picked.getPath()) && CopyPlan.inApp(AppStorage.root(a), c.used.getPath());
    }

    /**
     * Before a start: true when the player has to answer first which save plays (then runs once they have, not when they cancel). Only for a program of a
     * collection with a picked folder no start has honoured yet, while the folder used so far holds a save. Nothing is deleted, and copied only by their choice
     */
    static boolean askSave(MainActivity a, Game g, Runnable then) {
        SavePick c = saveChoice(a, g);
        if (!readable(a, c)) return a.needAccess();
        if (c.ask == SavePick.Ask.NONE) return false;
        question(a, g, c.picked, c.used, c.ask == SavePick.Ask.BOTH,
                "You picked a save folder for {}, but the app kept playing the save in another folder. That is corrected now, so choose which save plays.", then);
        return true;
    }

    /** The two folders with their dates, and the choice (askSave; savePicked, where the folder was picked just now); cancelled, nothing changes */
    private static void question(MainActivity a, Game g, File picked, File used, boolean both, String why, Runnable then) {
        long tp = SavePick.newest(picked), tu = SavePick.newest(used);
        String p = picked.getPath(), u = used.getPath();
        StringBuilder s = new StringBuilder(dev.peanuts.ui.Lang.format(a, why, g.name));
        s.append("\n\n").append(both ? dev.peanuts.ui.Lang.format(a, tp > tu ? "The folder you picked: {}\nSaved {} (newer)" : "The folder you picked: {}\nSaved {}", p, saved(tp, SaveMove.size(picked)))
                : dev.peanuts.ui.Lang.format(a, "The folder you picked: {}\nIt has no save", p));
        s.append("\n\n").append(dev.peanuts.ui.Lang.format(a, both && tu > tp ? "The folder played until now: {}\nSaved {} (newer)" : "The folder played until now: {}\nSaved {}", u, saved(tu, SaveMove.size(used))));
        s.append("\n\n").append(dev.peanuts.ui.Lang.any(a, both ? "The other save stays in its folder: nothing is deleted or copied."
                : "The save played until now stays in its folder: nothing is deleted. It is copied only if you choose to copy it."));
        dev.peanuts.ui.Sheet b = Ui.explain(a, "Which save do you want to play?", s, "The times come from the save's files, and a folder that another app or a sync app writes can keep old times, so check them.");
        b.setNegativeButton("Keep the one played until now", (x, w) -> { pickSave(a, g.titleId, null); then.run(); });
        if (both) {
            b.setPositiveButton("Play the folder I picked", (x, w) -> { pickSave(a, g.titleId, p); then.run(); }).setNeutralButton("Cancel", null);
        } else {
            b.setPositiveButton("Copy it to my folder", (x, w) -> copySave(a, g, used, picked, then))
                    .setNeutralButton("Start a new save there", (x, w) -> { pickSave(a, g.titleId, p); then.run(); });
        }
        b.show();
    }

    /** The save copied into the picked folder (SavePick.copy: whole and checked, or not at all), which then is the card's; then runs after it, on failure nothing changes */
    private static void copySave(MainActivity a, Game g, File from, File to, Runnable then) {
        SaveUi.run(a, g, "Copying the save", "Save copied", "Save not copied", () -> {
            SavePick.copy(from, to);
            pickSave(a, g.titleId, to.getPath());   // here, not on the screen: a fold may have rebuilt it meanwhile
            return null;
        }, (r, err) -> {
            if (err != null) Ui.explain(a, "Save not copied", "The save folder was not changed, and your save is where it was.", err).setPositiveButton("OK", null).show();
            else then.run();
        });
    }

    /** A save left in the card's own default folder, saves/&lt;card ID&gt;: where Import and Restore put one up to 1.8.2 for a game of a collection, and no start looked. null: none */
    private static File strayed(Context a, Game g, File save) {
        String id = saveId(a, g);
        if (id.equals(g.titleId)) return null;
        File f = AppStorage.save(a, g.titleId);
        return SaveStore.same(f, save) || !SavePick.holds(f) ? null : f;
    }
    // ---- 3DECKER-NX end ----

    /** PEANUTS: why the saves folder of Settings › Library cannot be used for this game now (AppStorage.saveFolderProblem), null when it can or the game has
     *  a save folder of its own: the card says it before Play, as for a picked save folder that is gone */
    static String savesFolderProblem(Context a, Game g) {
        if (g == null) return null;
        String id = saveId(a, g);   // 3DECKER-NX: the save it plays
        if (Prefs.folder(a, SavePick.key(id)) != null || Prefs.folder(a, SavePick.key(g.titleId)) != null && (id.equals(g.titleId) || settled(a, g.titleId))) return null;
        return AppStorage.saveFolderProblem(a, id);
    }

    /** PEANUTS: the saves folder out of reach (savesFolderProblem): try again once it is back; for a game whose own folder in it is gone, the app's own copy
     *  (or a new save) put there instead, the player's choice */
    static void savesFolderDialog(MainActivity a, Game g, String why) {
        String root = dev.peanuts.PeanutsPrefs.saveDir(a);
        if (DefaultSaves.unreachable(a, root) != null) {
            Ui.explain(a, "Saves folder out of reach", why, root).setPositiveButton("Try again", (x, w) -> a.refresh()).setNegativeButton("Cancel", null).show();
            return;
        }
        String id = saveId(a, g);   // 3DECKER-NX
        File app = AppStorage.appSave(a, id);
        boolean has = SavesFolder.holds(app);
        String more = has ? "Or play the app's own copy, saved " + DefaultSaves.when(SaveCompare.newest(app)) + ", from before the saves folder was set or last "
                + "turned off: it is copied into the saves folder, and the game plays it from there. The copy in the app stays as it is."
                : "Or start a new save there: the game starts with no save.";
        Ui.explain(a, "Game's save folder gone", why + "\n\n" + more, root)
                .setPositiveButton("Try again", (x, w) -> a.refresh())
                .setNeutralButton(has ? "Use the app's copy" : "Start a new save", (x, w) -> DefaultSaves.refill(a, id, a::refresh))
                .setNegativeButton("Cancel", null).show();
    }

    /** The picked save folder that is gone: the app's own save from now on (the picked one is forgotten), or the folder picker */
    static void saveGoneDialog(MainActivity a, Game g, File gone) {
        Ui.explain(a, "Save folder gone", GameFile.saveGoneText(gone.getName()), gone.getPath())
                .setPositiveButton("Use the app's save", (x, w) -> { forgetGone(a, g, gone); a.refresh(); })
                .setNeutralButton("Pick the folder", (x, w) -> { current = g; a.pickFolder(PICK_SAVE, "Pick the folder for " + g.name + "'s save"); })
                .setNegativeButton("Cancel", null).show();
    }

    /** 3DECKER-NX: the pick that names the gone folder forgotten: the card's, or its application's (then for every game of the collection: it is gone for them all) */
    private static void forgetGone(Context a, Game g, File gone) {
        String s = Prefs.folder(a, SavePick.key(g.titleId));
        if (s != null && new File(s).equals(gone)) pickSave(a, g.titleId, null);
        else Prefs.folder(a, SavePick.key(saveId(a, g)), null);
    }

    /** The default pack folder (the Folders "Default" button): packFor without the picked folder */
    static File defaultPack(Context a, File game, String id) {
        PackFind.Found f = find(a, null, game, id);
        return f != null ? f.dir : oldDefault(a, game, id);
    }

    /** PackFind over this game's candidates, with PackCheck.blocking as the judge of the code */
    static PackFind.Found find(Context a, File picked, File game, String id) {
        List<File> c = PackFind.candidates(picked, AppStorage.pack(a, id), game, id, PackFind.volumeRoot(game));
        for (File dir : dev.peanuts.PeanutsPrefs.buildGameDirs(a, id)) {   // PEANUTS: look for existing packs in all configured Build folders
            File pack = new File(dir, "pack");
            if (!c.contains(pack) && new File(pack, "pack.tsv").isFile()) c.add(pack);
        }
        return PackFind.best(c, id, Pack.isDump(game), p -> PackCheck.blocking(a, p, game));
    }

    /** The app's packs/&lt;id&gt; when it holds this title's pack, else the older places beside the game (Pack.find) */
    private static File oldDefault(Context a, File game, String id) {
        File app = AppStorage.pack(a, id);
        return isPackOf(app, id) ? app : Pack.find(game, id);
    }

    private static boolean isPackOf(File dir, String id) {
        try {
            return Pack.read(dir).titleId.equals(id);
        } catch (IOException e) {
            return false;
        }
    }

    /**
     * The save folder the next start of the game uses (the host's DM_SAVE: GameActivity.saveDir): the picked one, else the app's saves/<id>, except while an older
     * version's save beside the game waits to be copied in (SaveMigrate.needed): then that one, which the next start copies, and which Back up / Restore use until then
     */
    static File save(Context a, Game g) { return g == null ? null : saveChoice(a, g).dir(); }

    static File save(Context a, String titleId, String gameDir) {   // PEANUTS: the control interface's status file names it too (GamePagePort.saveFolder)
        String id = titleId;
        if (SavePick.member(titleId)) {   // 3DECKER-NX: a program of a collection: the list's card has its pack, which names the application
            String pack = null;
            for (Game g : Game.load(a)) if (g.titleId.equalsIgnoreCase(titleId)) { pack = g.packDir; if (g.gameDir.equals(gameDir)) break; }
            id = saveId(titleId, pack != null ? pack : AppStorage.pack(a, titleId).getPath());
        }
        return saveChoice(a, titleId, id, gameDir).dir();
    }

    /** The folder of the save titleId without a card's own pick: the title's pick, else its default save */
    private static File ownSave(Context a, String titleId, String gameDir) {
        String s = Prefs.folder(a, "save_" + titleId);
        return s != null ? new File(s) : unpickedSave(a, titleId, gameDir);
    }

    /** The default save of titleId, whatever is picked for it: in the app, or still beside the game while the next start waits to copy it */
    private static File unpickedSave(Context a, String titleId, String gameDir) {
        File app = AppStorage.save(a, titleId), old = Prefs.oldSaveDefault(new File(gameDir), titleId);
        return Prefs.migratedFrom(a, titleId) == null && SaveMigrate.needed(old, app) ? old : app;
    }

    /** The default save folder and its state in words: in app storage (and copied there from where), or still beside the game until the next start copies it */
    static String saveState(Context a, Game g, File save) {
        String id = saveId(a, g);   // 3DECKER-NX: the save it plays
        if (Prefs.folder(a, SavePick.key(id)) != null) return dev.peanuts.ui.Lang.format(a, "{} (picked for the whole collection)", save);
        File app = AppStorage.save(a, id);
        if (!SaveStore.same(save, app)) return dev.peanuts.ui.Lang.format(a, "{} (default: your save from an earlier version, beside the game. The game's next start copies it into the app's storage, "
                + "{}, and plays it from there; this folder is never changed)", save, app);
        if (!SaveStore.same(app, AppStorage.appSave(a, id)))   // PEANUTS: Settings › Library › Saves folder (DefaultSaves)
            return dev.peanuts.ui.Lang.format(a, "{} (default: in the saves folder set in Settings › Library)", save);
        String from = Prefs.migratedFrom(a, id);
        if (dev.peanuts.PeanutsPrefs.saveDir(a) != null)
            return dev.peanuts.ui.Lang.format(a, "{} (default: in the app's storage. A saves folder is set in Settings › Library, but this game's save stays here until it is copied there: "
                    + "Settings › Library › Saves folder › Pick another, and pick the same folder, copies it.)", save);
        return (from != null ? dev.peanuts.ui.Lang.format(a, "{} (default: in the app's storage; copied from {}, which is kept as it was).", save, from)
                : dev.peanuts.ui.Lang.format(a, "{} (default: in the app's storage).", save)) + " "
                + (SaveUi.exports(a, g) ? dev.peanuts.ui.Lang.any(a, "Back up saves makes a .zip in a place you pick, so it stays when the app is uninstalled.")
                : dev.peanuts.ui.Lang.format(a, "Back up saves puts copies in {}, on shared storage: they stay when the app is uninstalled.", SaveUi.backups(g)));
    }

    /** Settings › Folders: the only game's folders, else the user picks the game first */
    static void dialog(MainActivity a) {
        List<Game> list = Game.load(a);
        if (list.isEmpty()) { a.error("No games yet: + Add game first. Each game has its own folders (tap its tile, then Storage › Folders…)."); return; }
        if (list.size() == 1) { dialog(a, list.get(0)); return; }
        String[] names = new String[list.size()];
        for (int i = 0; i < names.length; i++) names[i] = list.get(i).name + "  (" + list.get(i).titleId + ")";
        new dev.peanuts.ui.Sheet(a).setTitle("Folders of which game?").setItems(names, (d, w) -> dialog(a, list.get(w))).setNegativeButton("Cancel", null).show();
    }

    static void dialog(MainActivity a, Game g) {
        current = g;
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        AlertDialog[] d = new AlertDialog[1];

        String pack = pickedPack(a, g.titleId);
        String lp = Pack.libraryProblem(new File(g.packDir), g.titleId);
        String packState = "\n" + (lp == null ? dev.peanuts.ui.Lang.format(a, "Shader library {}: present.", BuildConfig.NX_DMSH_VK_CHAIN) : dev.peanuts.ui.Lang.any(a, lp));
        File save = save(a, g);
        SavePick choice = saveChoice(a, g);   // 3DECKER-NX

        row(a, box, Nup.isNup(new File(g.gameDir)) ? "Game (.nup file)" : "Game folder", g.gameDir, "Pick…", v -> { d[0].dismiss(); a.addGame(); }, null, null);
        boolean inApp = SaveStore.inside(new File(g.packDir), AppStorage.packs(a));
        row(a, box, "Pack and shader folder (pack.tsv, shaders/)", dev.peanuts.ui.Lang.format(a, pack != null ? "{} (picked)" : inApp ? "{} (default: in the app's storage)" : "{} (default: beside the game)", g.packDir) + packState,
                "Pick…", v -> { d[0].dismiss(); a.pickFolder(PICK_PACK, "Pick the folder of the prepared game (the one with pack.tsv and shaders/)"); },
                pack == null ? null : "Default", v -> {
                    d[0].dismiss();
                    pickedPack(a, g.titleId, null);
                    if (pack.equals(Prefs.folder(a, "pack"))) Prefs.folder(a, "pack", null);   // the older single-game key, when it was this game's
                    File f = defaultPack(a, new File(g.gameDir), g.titleId);
                    if (f != null) setPack(a, g.titleId, f);
                    dialog(a, g);
                });
        boolean savePicked = choice.picked != null;
        row(a, box, "Save folder", choice.ask != SavePick.Ask.NONE ? save.getPath() + "\n\n" + dev.peanuts.ui.Lang.format(a, "You picked {}: Play asks which save to use.", choice.picked)
                : savePicked ? dev.peanuts.ui.Lang.format(a, "{} (picked)", save) : saveState(a, g, save),
                "Pick…", v -> { d[0].dismiss(); a.pickFolder(PICK_SAVE, "Pick the folder for " + g.name + "'s save"); },
                savePicked ? "Default" : null, v -> { d[0].dismiss(); saveDefault(a, g, choice); });
        File strayed = strayed(a, g, save);   // 3DECKER-NX: a save imported where no start looked
        if (strayed != null) row(a, box, "Another save of this game", dev.peanuts.ui.Lang.format(a, "{}\nSaved {}. The game does not play it.", strayed, DefaultSaves.when(SavePick.newest(strayed))),
                "Use this folder", v -> { d[0].dismiss(); savePicked(a, strayed); }, null, null);
        box.note("These are kept when the app is updated. Picking a folder never moves, copies or deletes anything without asking.");
        d[0] = Ui.sheet(a, "Folders · " + g.name, box).setPositiveButton("Done", null).show();
    }

    /** One folder: a soft card with its name, its path (selectable) and its buttons */
    private static void row(MainActivity a, dev.peanuts.ui.Sheet.Body box, String title, String value, String b1, View.OnClickListener l1, String b2, View.OnClickListener l2) {
        LinearLayout c = Ui.inner(a, R.color.bn_tint);
        c.addView(Ui.text(a, title, 16, R.color.bn_text, 700));
        TextView v = Ui.small(a, value);
        v.setTextIsSelectable(true);
        Ui.add(c, v, 4);
        LinearLayout r = Ui.row(a);
        r.addView(Ui.button(a, b1, Ui.Kind.PRIMARY, l1));
        if (b2 != null) {
            LinearLayout.LayoutParams lp = Ui.wrap();
            lp.setMarginStart(Ui.dp(a, 10));
            r.addView(Ui.button(a, b2, Ui.Kind.QUIET, l2), lp);
        }
        Ui.add(c, r, 10);
        box.group(c);
    }

    /** Every list entry of this title uses the pack folder from now on */
    static void setPack(MainActivity a, String id, File pack) {
        List<Game> list = Game.load(a);
        for (int i = 0; i < list.size(); i++) {
            Game x = list.get(i);
            if (x.titleId.equals(id)) list.set(i, new Game(x.titleId, x.name, x.gameDir, pack.getPath()));
        }
        Game.save(a, list);
        a.refresh();
    }

    /** Pick a pack folder for whichever game it holds (Prepare's "Pick another pack folder"), not for the game the dialog showed last */
    static void pickPack(MainActivity a) {
        current = null;
        a.pickFolder(PICK_PACK, "Pick the folder of the prepared game (the one with pack.tsv and shaders/)");
    }

    static boolean activityResult(MainActivity a, int request, File dir) {
        if (request == PICK_PACK) { packPicked(a, dir); return true; }
        if (request == PICK_SAVE) { savePicked(a, dir); return true; }
        return false;
    }

    private static void packPicked(MainActivity a, File dir) {
        Pack p;
        try {
            p = Pack.read(dir);
        } catch (IOException e) {
            a.error("Not a pack folder: " + e.getMessage());
            return;
        }
        String why = Profile.missing(p.titleId, p.name);
        if (why != null) { a.error(why); return; }
        Game g = current;
        if (g != null && !p.titleId.equals(g.titleId)) { a.error("That pack is for " + p.titleId + ", not " + g.name + " (" + g.titleId + ")."); return; }
        pickedPack(a, p.titleId, dir.getPath());
        setPack(a, p.titleId, dir);
        String lp = Pack.libraryProblem(dir, p.titleId);
        // PEANUTS: plain words first (build-text-style.md); the folder and the technical sentence behind Details
        Ui.explain(a, "Build folder set", lp == null ? "It has this app version's shaders. The game is ready to play." : Pack.libraryText(dir, p.titleId),
                "Build folder: " + dir + (lp == null ? "\nShaders: v-" + BuildConfig.NX_DMSH_VK_CHAIN : "\n" + lp))
                .setPositiveButton("OK", (x, w) -> { if (g != null) dialog(a, g); }).show();
    }

    private static void savePicked(MainActivity a, File dir) {
        Game g = current;
        if (g == null) return;
        SavePick c = saveChoice(a, g);   // 3DECKER-NX: the save the game plays now, which a pick no start has honoured yet is not
        boolean open = c.settle || c.ask != SavePick.Ask.NONE;
        File old = open ? c.used : c.dir();
        if (old != null && unread(a, old) || unread(a, dir)) return;   // the picked one too: an older save in it would be called an empty folder
        if (old != null && old.getAbsolutePath().equals(dir.getAbsolutePath())) {
            if (open) pickSave(a, g.titleId, null);   // the folder played until now picked: that is the answer
            dialog(a, g);
            return;
        }
        if (old != null && !SaveStore.hasFiles(dir) && SavePick.holds(old)) {
            new dev.peanuts.ui.Sheet(a).setTitle("Copy the save?")
                    .setMessage("The folder you picked is empty. Your current save is in " + old + ".\n\nCopy it into " + dir + "? The current folder stays as it is: nothing is deleted.")
                    .setPositiveButton("Copy and use", (x, w) -> copySave(a, g, old, dir, () -> dialog(a, g)))   // 3DECKER-NX: whole and checked, or not at all: an app closed in the middle left half a save there
                    .setNeutralButton("Use it empty", (x, w) -> { pickSave(a, g.titleId, dir.getPath()); dialog(a, g); })
                    .setNegativeButton("Cancel", null).show();
            return;
        }
        if (!saveId(a, g).equals(g.titleId) && old == c.used && SavePick.ask(dir, old) == SavePick.Ask.BOTH) {   // 3DECKER-NX: a game of a collection, a save in each folder
            question(a, g, dir, old, true, "The folder you picked for {} holds a save, and so does the one the game plays now. Choose which save plays.", () -> dialog(a, g));
            return;
        }
        Runnable pick = () -> pickSave(a, g.titleId, dir.getPath()), then = () -> dialog(a, g);
        twoSaves(a, g, old, dir, false, () -> { pick.run(); then.run(); }, pick, then, then);
    }

    // ---- 3DECKER-NX begin: no older save plays unasked when the folder changes (Default, and a picked folder that holds a save): SaveMove ----

    /** A save folder outside the app's storage while the app has no All files access: it cannot be listed, so it would look empty. The access is asked for, and nothing else happens */
    private static boolean unread(MainActivity a, File save) { return !CopyPlan.inApp(AppStorage.root(a), save.getPath()) && a.needAccess(); }

    /** Folders › Save folder › Default: the save the game plays is asked about when the default folder holds another one, or none */
    private static void saveDefault(MainActivity a, Game g, SavePick c) {
        Runnable pick = () -> pickSave(a, g.titleId, null), then = () -> dialog(a, g);
        String id = saveId(a, g);
        File gone = goneSave(a, g);
        if (gone != null) { saveGoneDialog(a, g, gone); return; }   // it looks empty only because it cannot be read: its own question
        if (unread(a, c.dir())) return;
        // what plays once the pick is forgotten. c.used is the card's own pick again for every card that is not a program of a collection
        File from = c.dir(), to = id.equalsIgnoreCase(g.titleId) ? unpickedSave(a, id, g.gameDir) : c.used;
        if (SaveStore.same(from, to) || !SavePick.holds(from)) { pick.run(); then.run(); return; }
        String why = Prefs.folder(a, SavePick.key(id)) == null || id.equalsIgnoreCase(g.titleId) ? AppStorage.saveFolderProblem(a, id) : null;
        if (why != null) { a.error(why); return; }   // the saves folder of Settings is out of reach: what it holds cannot be compared, and nothing is made in its place
        if (SavePick.holds(to)) { twoSaves(a, g, from, to, true, () -> { pick.run(); then.run(); }, pick, then, then); return; }
        new dev.peanuts.ui.Sheet(a).setTitle("Copy the save?")
                .setMessage(dev.peanuts.ui.Lang.format(a, "The default folder has no save. Your current save is in {}.\n\nCopy it into {}? The current folder stays as it is: nothing is deleted.", from, to))
                .setPositiveButton("Copy and use", (x, w) -> { if (SaveUi.ready(a, g, "copy the save")) carry(a, g, from, to, pick, then); })
                .setNeutralButton("Use it empty", (x, w) -> { pick.run(); then.run(); })
                .setNegativeButton("Cancel", (x, w) -> then.run()).show();
    }

    /**
     * The game goes from the folder it plays (from) to another (to; def: the default one). Where both hold a save and they differ, the player chooses, the one played until now
     * first: it is copied into to, and the one there is backed up first. For a game that shares its collection's save nothing is copied over: the other games keep their progress in
     * it. equal: both hold the same save. pick makes to the game's folder; then runs after it; cancel after a Cancel, which changes nothing (and when the one played until now stays without a copy)
     */
    static void twoSaves(MainActivity a, Game g, File from, File to, boolean def, Runnable equal, Runnable pick, Runnable then, Runnable cancel) {
        if (from == null || !SavePick.holds(from) || !SavePick.holds(to)) { pick.run(); then.run(); return; }
        if (!SaveUi.ready(a, g, "copy the save")) return;
        long[] size = new long[2];
        SaveUi.run(a, g, "Comparing the two saves", "The save folder was not changed, and your save is where it was.", "Save not copied", () -> {
            if (SaveMove.same(from, to)) return true;
            size[0] = SaveMove.size(from); size[1] = SaveMove.size(to);
            return false;
        }, (r, err) -> {
            if (err != null) { Ui.explain(a, "Save not copied", "The save folder was not changed, and your save is where it was.", err).setPositiveButton("OK", null).show(); return; }
            if ((Boolean) r) { equal.run(); return; }
            boolean copies = saveId(a, g).equals(g.titleId);
            long tf = SavePick.newest(from), tt = SavePick.newest(to);
            StringBuilder s = new StringBuilder(dev.peanuts.ui.Lang.format(a, tf > tt ? "The folder played until now: {}\nSaved {} (newer)" : "The folder played until now: {}\nSaved {}", from, saved(tf, size[0])));
            s.append("\n\n").append(def ? dev.peanuts.ui.Lang.format(a, tt > tf ? "The default folder: {}\nSaved {} (newer)" : "The default folder: {}\nSaved {}", to, saved(tt, size[1]))
                    : dev.peanuts.ui.Lang.format(a, tt > tf ? "The folder you picked: {}\nSaved {} (newer)" : "The folder you picked: {}\nSaved {}", to, saved(tt, size[1])));
            s.append("\n\n").append(dev.peanuts.ui.Lang.any(a, copies ? "If you keep the one played until now, it is copied into the new folder, and the save there is backed up first: Restore saves lists it. Nothing is deleted."
                    : "The other save stays in its folder: nothing is deleted or copied."));
            Ui.explain(a, "Which save do you want to play?", s, "The times come from the save's files, and a folder that another app or a sync app writes can keep old times, so check them.")
                    .setPositiveButton("Keep the one played until now", (x, w) -> { if (!copies) cancel.run(); else if (SaveUi.ready(a, g, "copy the save")) carry(a, g, from, to, pick, then); })
                    .setNeutralButton("Keep the one there", (x, w) -> { pick.run(); then.run(); })
                    .setNegativeButton("Cancel", (x, w) -> cancel.run()).show();
        });
    }

    /** A save's date and size for the question */
    private static String saved(long time, long size) { return DefaultSaves.when(time) + " · " + SaveStore.size(size); }

    /** from's save copied into to, whatever to holds backed up first, and to picked (SaveMove.move); on failure nothing changes */
    static void carry(MainActivity a, Game g, File from, File to, Runnable pick, Runnable then) {
        File backups = SaveUi.target(a, g);
        SaveUi.run(a, g, "Copying the save", "Save copied", "Save not copied", () -> { SaveMove.move(from, to, backups, SaveUi.stamp(), pick); return null; }, (r, err) -> {
            if (err != null) Ui.explain(a, "Save not copied", "The save folder was not changed, and your save is where it was.", err).setPositiveButton("OK", null).show();
            else then.run();
        });
    }
    // ---- 3DECKER-NX end ----
}
