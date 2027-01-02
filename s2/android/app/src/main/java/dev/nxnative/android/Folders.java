package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.Context;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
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
final class Folders {
    static final int PICK_PACK = 20, PICK_SAVE = 21;

    /** The game whose folders the dialog shows: the pickers' results (activityResult) are for it */
    private static Game current;

    private Folders() {}

    /** The pack folder the user picked for a title (null: none). The older single-game key "pack" still counts for the title whose pack it holds */
    static String pickedPack(Context a, String id) {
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

    static void pickedPack(Context a, String id, String path) { Prefs.folder(a, "pack_" + id, path); }

    /**
     * The pack folder for a game folder: the best pack PackFind finds (the picked folder, the app's packs/&lt;id&gt;, beside and inside the game, then &lt;id&gt;-work/&lt;any&gt;
     * in the game's folder and its ancestors) that plays now or after the automatic shader update; else, as before, the picked one when it is a pack of this title,
     * else the app's, else Pack.find's (Prepare then redoes what does not fit there). null when there is no pack of this title at all. Reads pack.tsv files and the
     * game's module headers: call it off the main thread
     */
    static File packFor(Context a, File game, String id) {
        String p = pickedPack(a, id);
        File picked = p != null && isPackOf(new File(p), id) ? new File(p) : null;   // a picked folder that lost its pack is not looked at
        PackFind.Found f = find(a, picked, game, id);
        if (f != null) return f.dir;
        return picked != null && Profile.dumpKey(game, id) == null ? picked : oldDefault(a, game, id);
    }

    /**
     * A card whose remembered pack folder is gone (GameFile.packFix): the pack the usual search finds instead (app storage first), else the app's packs/&lt;id&gt;; a
     * picked pack folder that is gone is forgotten. The list entry is updated; returns the card as it is now. Reads packs: off the main thread
     */
    static Game repack(Context a, Game g) {
        File pd = new File(g.packDir);
        boolean there = new File(pd, "pack.tsv").isFile();
        if (there || !android.os.Environment.isExternalStorageManager() && !CopyPlan.inApp(AppStorage.root(a), g.packDir)) return g;   // there, or not to be told without access
        String picked = Prefs.folder(a, "pack_" + g.titleId);
        if (picked != null && !new File(picked).exists()) pickedPack(a, g.titleId, null);   // a picked pack folder that is gone: the search below takes over
        File found = packFor(a, new File(g.gameDir), g.titleId);
        String fix = GameFile.packFix(g.packDir, false, found != null && isPackOf(found, g.titleId) ? found.getPath() : null, AppStorage.pack(a, new File(g.gameDir), g.titleId).getPath());
        if (fix == null) return g;
        Logs.i("nxnative", g.titleId + ": the pack folder " + g.packDir + " is gone; using " + fix);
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
        return GameFile.saveGone(s, new File(s).isDirectory(), android.os.Environment.isExternalStorageManager() || CopyPlan.inApp(AppStorage.root(a), s));
    }

    // ---- 3DECKER-NX begin: the save of a card that is one program of an application (a game of a collection): SavePick ----

    /**
     * The title ID whose save a card plays, as GameActivity: its pack's application row, for a program of an application; every other card's own. A card whose pack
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

    /** Whether both folders of a pick that is not settled can be read (else a save there looks like none) */
    static boolean readable(Context a, SavePick c) {
        if (c.ask == SavePick.Ask.NONE && !c.settle || android.os.Environment.isExternalStorageManager()) return true;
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
                R.string.save_pick_corrected, then);
        return true;
    }

    /** The two folders with their dates, and the choice (askSave; savePicked, where the folder was picked just now); cancelled, nothing changes */
    private static void question(MainActivity a, Game g, File picked, File used, boolean both, int why, Runnable then) {
        long tp = SavePick.newest(picked), tu = SavePick.newest(used);
        String p = picked.getPath(), u = used.getPath();
        StringBuilder s = new StringBuilder(Tx.s(why, g.name));
        s.append("\n\n").append(both ? Tx.s(tp > tu ? R.string.save_pick_picked_newer : R.string.save_pick_picked, p, saved(tp, SaveMove.size(picked)))
                : Tx.s(R.string.save_pick_picked_empty, p));
        s.append("\n\n").append(Tx.s(both && tu > tp ? R.string.save_pick_used_newer : R.string.save_pick_used, u, saved(tu, SaveMove.size(used))));
        s.append("\n\n").append(Tx.s(both ? R.string.save_pick_both_note : R.string.save_pick_empty_note));
        AlertDialog.Builder b = Ui.explain(a, Tx.s(R.string.save_pick_title), s, Tx.s(R.string.save_pick_times));
        b.setNegativeButton(Tx.s(R.string.save_pick_keep), (x, w) -> { pickSave(a, g.titleId, null); then.run(); });
        if (both) {
            b.setPositiveButton(Tx.s(R.string.save_pick_play), (x, w) -> { pickSave(a, g.titleId, p); then.run(); }).setNeutralButton(Tx.s(R.string.common_cancel), null);
        } else {
            b.setPositiveButton(Tx.s(R.string.save_pick_copy), (x, w) -> copySave(a, g, used, picked, then))
                    .setNeutralButton(Tx.s(R.string.save_pick_new), (x, w) -> { pickSave(a, g.titleId, p); then.run(); });
        }
        b.show();
    }

    /** The save copied into the picked folder (SavePick.copy: whole and checked, or not at all), which then is the card's; then runs after it, on failure nothing changes */
    private static void copySave(MainActivity a, Game g, File from, File to, Runnable then) {
        SaveUi.run(a, g, Tx.s(R.string.save_pick_copying), Tx.s(R.string.save_pick_copied), Tx.s(R.string.save_pick_not_copied), () -> {
            SavePick.copy(from, to);
            pickSave(a, g.titleId, to.getPath());   // here, not on the screen: a fold may have rebuilt it meanwhile
            return null;
        }, (r, err) -> {
            if (err != null) Ui.explain(a, Tx.s(R.string.save_pick_not_copied), Tx.s(R.string.save_pick_unchanged), err).setPositiveButton(android.R.string.ok, null).show();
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

    private static String when(long t) {
        return t <= 0 ? "-" : java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT).format(new java.util.Date(t));
    }
    // ---- 3DECKER-NX end ----

    /** The picked save folder that is gone: the app's own save from now on (the picked one is forgotten), or the folder picker */
    static void saveGoneDialog(MainActivity a, Game g, File gone) {
        Ui.explain(a, Tx.s(R.string.prepare_save_folder_gone), GameFile.saveGoneText(gone.getName()), gone.getPath())
                .setPositiveButton(Tx.s(R.string.prepare_use_the_app_s_save), (x, w) -> { forgetGone(a, g, gone); a.refresh(); })
                .setNeutralButton(Tx.s(R.string.prepare_pick_the_folder), (x, w) -> { current = g; a.pickFolder(PICK_SAVE, Tx.s(R.string.prepare_pick_folder_for_save, g.name)); })
                .setNegativeButton(Tx.s(R.string.common_cancel), null).show();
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
        List<File> c = PackFind.candidates(picked, AppStorage.pack(a, game, id), game, id, PackFind.volumeRoot(game));
        return PackFind.best(c, id, Pack.isDump(game), p -> PackCheck.blocking(a, p, game), Profile.dumpKey(game, id) == null && ShaderLibs.layerCovers(id, Prefs.layerEnv(a, id)));   // (a game the shader layer covers plays with no library of this version)
    }

    /** The app's packs/&lt;id&gt; when it holds this title's pack, else the older places beside the game (Pack.find) */
    private static File oldDefault(Context a, File game, String id) {
        File app = AppStorage.pack(a, game, id);
        return isPackOf(app, id) ? app : Profile.dumpKey(game, id) == null ? Pack.find(game, id) : null;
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

    /**
     * The save of the user games start with (Settings › Users): save(a, g) for the first user, else the folder beside it the host mounts for that user (DM_SAVE_user_&lt;uid&gt;,
     * Users.saveDir). Back up / Restore / Import act on this one; the lock that tells a running game is the one of save(a, g) (gameRunning), the game's own save folder
     */
    static File userSave(Context a, Game g) { return Users.activeSave(a, save(a, g)); }

    /** The default save folder's state in words: in app storage (and copied there from where), or still beside the game until the next start copies it */
    static String saveState(Context a, Game g, File save) {
        String id = saveId(a, g);   // 3DECKER-NX: the save it plays
        if (Prefs.folder(a, SavePick.key(id)) != null) return Tx.s(R.string.prepare_picked_paren);
        File app = AppStorage.save(a, id);
        if (!SaveStore.same(save, app)) return Tx.s(R.string.prepare_save_default_earlier, app.toString());
        String from = Prefs.migratedFrom(a, id);
        return Tx.s(from != null ? R.string.prepare_save_default_in_app_copied : R.string.prepare_save_default_in_app, from) + (SaveUi.exports(a, g) ? " " + Tx.s(R.string.prepare_backup_makes_zip)
                : " " + Tx.s(R.string.prepare_backup_puts_copies, SaveUi.backups(g).toString()));
    }

    /** Settings › Folders: the only game's folders, else the user picks the game first */
    static void dialog(MainActivity a) {
        List<Game> list = Game.load(a);
        if (list.isEmpty()) { a.error(Tx.s(R.string.prepare_no_games_yet_add_game)); return; }
        if (list.size() == 1) { dialog(a, list.get(0)); return; }
        String[] names = new String[list.size()];
        for (int i = 0; i < names.length; i++) names[i] = list.get(i).name + "  (" + list.get(i).titleId + ")";
        new PadFocus.Builder(a).setTitle(Tx.s(R.string.prepare_folders_of_which_game)).setItems(names, (d, w) -> dialog(a, list.get(w))).setNegativeButton(Tx.s(R.string.common_cancel), null).show();
    }

    static void dialog(MainActivity a, Game g) {
        current = g;
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        AlertDialog[] d = new AlertDialog[1];

        String pack = pickedPack(a, g.titleId);
        String lp = Pack.libraryProblem(new File(g.packDir), g.titleId);
        String packState = "\n" + (lp == null ? "Shader library " + BuildConfig.NX_DMSH_VK_CHAIN + ": present." : lp
                + (Pack.shadersOnDemand(new File(g.packDir), g.titleId, Prefs.layerEnv(a, g.titleId)) ? " The game plays anyway and builds its shaders as you play." : ""));
        File save = save(a, g);
        SavePick choice = saveChoice(a, g);   // 3DECKER-NX

        row(a, box, Nup.isNup(new File(g.gameDir)) ? "Game (.nup file)" : "Game folder", g.gameDir, Tx.s(R.string.prepare_pick), v -> { d[0].dismiss(); a.addGame(); }, null, null);
        boolean inApp = SaveStore.inside(new File(g.packDir), AppStorage.packs(a));
        row(a, box, Tx.s(R.string.prepare_pack_and_shader_folder_pack), g.packDir + (pack != null ? Tx.s(R.string.prepare_picked_paren) : inApp ? Tx.s(R.string.prepare_default_in_app_paren) : Tx.s(R.string.prepare_default_beside_game_paren)) + packState,
                Tx.s(R.string.prepare_pick), v -> { d[0].dismiss(); a.pickFolder(PICK_PACK, Tx.s(R.string.common_pick_the_pack_folder_the)); },
                pack == null ? null : Tx.s(R.string.home_default), v -> {
                    d[0].dismiss();
                    pickedPack(a, g.titleId, null);
                    if (pack.equals(Prefs.folder(a, "pack"))) Prefs.folder(a, "pack", null);   // the older single-game key, when it was this game's
                    File f = defaultPack(a, new File(g.gameDir), g.titleId);
                    if (f != null) setPack(a, g.titleId, f);
                    dialog(a, g);
                });
        boolean savePicked = choice.picked != null;
        row(a, box, Tx.s(R.string.prepare_save_folder), save.getPath() + (choice.ask != SavePick.Ask.NONE ? "\n\n" + Tx.s(R.string.save_pick_waits, choice.picked.getPath()) : savePicked ? Tx.s(R.string.prepare_picked_paren) : saveState(a, g, save)),
                Tx.s(R.string.prepare_pick), v -> { d[0].dismiss(); a.pickFolder(PICK_SAVE, Tx.s(R.string.prepare_pick_folder_for_save, g.name)); },
                savePicked ? Tx.s(R.string.home_default) : null, v -> { d[0].dismiss(); saveDefault(a, g, choice); });
        File strayed = strayed(a, g, save);   // 3DECKER-NX: a save imported where no start looked
        if (strayed != null) row(a, box, Tx.s(R.string.save_pick_stray), Tx.s(R.string.save_pick_stray_note, strayed.getPath(), when(SavePick.newest(strayed))),
                Tx.s(R.string.save_pick_use), v -> { d[0].dismiss(); savePicked(a, strayed); }, null, null);
        Ui.add(box, Ui.small(a, Tx.s(R.string.prepare_these_are_kept_when_the)), 16);
        d[0] = Ui.sheet(a, Tx.s(R.string.game_title_for, Tx.s(R.string.common_folders), g.name), box).setPositiveButton(Tx.s(R.string.common_done), null).show();
    }

    /** One folder: a soft card with its name, its path (selectable) and its buttons */
    private static void row(MainActivity a, LinearLayout box, String title, String value, String b1, View.OnClickListener l1, String b2, View.OnClickListener l2) {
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
        Ui.add(box, c, 12);
    }

    /** Every list entry of this title uses the pack folder from now on */
    static void setPack(MainActivity a, String id, File pack) {
        List<Game> list = Game.load(a);
        Profile profile = Pack.profileFor(pack, id);
        Profile title = Pack.host(pack, id);
        if (title != null && title.generated && profile == null) return;
        for (int i = 0; i < list.size(); i++) {
            Game x = list.get(i);
            if (profile != null && profile.generated && !profile.buildKey.equals(Profile.dumpKey(new File(x.gameDir), id))) continue;
            if (profile != null && !profile.generated && Profile.dumpKey(new File(x.gameDir), id) != null) continue;   // 3DECKER-NX: another card of the game, whose version the profile does not list
            if (x.titleId.equals(id)) list.set(i, new Game(x.titleId, x.name, x.gameDir, pack.getPath()));
        }
        Game.save(a, list);
        a.refresh();
    }

    /** Pick a pack folder for whichever game it holds (Prepare's "Pick another pack folder"), not for the game the dialog showed last */
    static void pickPack(MainActivity a) {
        current = null;
        a.pickFolder(PICK_PACK, Tx.s(R.string.common_pick_the_pack_folder_the));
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
            a.error(Tx.s(R.string.err_not_a_pack_folder, e.getMessage()));
            return;
        }
        String why = Profile.missing(p.titleId, p.name);
        if (why != null) { a.error(why); return; }
        Game g = current;
        if (g != null && !p.titleId.equals(g.titleId)) { a.error(Tx.s(R.string.err_pack_is_for_other, p.titleId, g.name, g.titleId)); return; }
        pickedPack(a, p.titleId, dir.getPath());
        setPack(a, p.titleId, dir);
        String lp = Pack.libraryProblem(dir, p.titleId);
        new PadFocus.Builder(a).setTitle(Tx.s(R.string.prepare_pack_folder_set)).setMessage(dir + "\n\n" + (lp == null ? Tx.s(R.string.prepare_has_this_apps_library, BuildConfig.NX_DMSH_VK_CHAIN)
                        : Pack.shadersOnDemand(dir, p.titleId, Prefs.layerEnv(a, p.titleId)) ? ShaderState.onDemandNote(g == null || Pack.isDump(new File(g.gameDir))) : lp))
                .setPositiveButton(android.R.string.ok, (x, w) -> { if (g != null) dialog(a, g); }).show();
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
            new PadFocus.Builder(a).setTitle(Tx.s(R.string.prepare_copy_the_save))
                    .setMessage(Tx.s(R.string.prepare_copy_save_question, old.toString(), dir.toString()))
                    .setPositiveButton(Tx.s(R.string.prepare_copy_and_use), (x, w) -> copySave(a, g, old, dir, () -> dialog(a, g)))   // 3DECKER-NX: whole and checked, or not at all: an app closed in the middle left half a save there
                    .setNeutralButton(Tx.s(R.string.prepare_use_it_empty), (x, w) -> { pickSave(a, g.titleId, dir.getPath()); dialog(a, g); })
                    .setNegativeButton(Tx.s(R.string.common_cancel), null).show();
            return;
        }
        if (!saveId(a, g).equals(g.titleId) && old == c.used && SavePick.ask(dir, old) == SavePick.Ask.BOTH) {   // 3DECKER-NX: a game of a collection, a save in each folder
            question(a, g, dir, old, true, R.string.save_pick_two, () -> dialog(a, g));
            return;
        }
        Runnable pick = () -> pickSave(a, g.titleId, dir.getPath()), then = () -> dialog(a, g);
        twoSaves(a, g, old, dir, false, () -> { pick.run(); then.run(); }, pick, then, then);
    }

    // ---- 3DECKER-NX begin: no older save plays unasked when the folder changes (Default, and a picked folder that holds a save): SaveMove, as in the Switch 1 app ----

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
        if (SavePick.holds(to)) { twoSaves(a, g, from, to, true, () -> { pick.run(); then.run(); }, pick, then, then); return; }
        new PadFocus.Builder(a).setTitle(Tx.s(R.string.prepare_copy_the_save)).setMessage(Tx.s(R.string.save_pick_default_empty, from.toString(), to.toString()))
                .setPositiveButton(Tx.s(R.string.prepare_copy_and_use), (x, w) -> { if (SaveUi.ready(a, g, Tx.s(R.string.prepare_copy_and_use))) carry(a, g, from, to, pick, then); })
                .setNeutralButton(Tx.s(R.string.prepare_use_it_empty), (x, w) -> { pick.run(); then.run(); })
                .setNegativeButton(Tx.s(R.string.common_cancel), (x, w) -> then.run()).show();
    }

    /**
     * The game goes from the folder it plays (from) to another (to; def: the default one). Where both hold a save and they differ, the player chooses, the one played until now
     * first: it is copied into to, and the one there is backed up first. For a game that shares its collection's save nothing is copied over: the other games keep their progress in
     * it. equal: both hold the same save. pick makes to the game's folder; then runs after it; cancel after a Cancel, which changes nothing (and when the one played until now stays without a copy)
     */
    private static void twoSaves(MainActivity a, Game g, File from, File to, boolean def, Runnable equal, Runnable pick, Runnable then, Runnable cancel) {
        if (from == null || !SavePick.holds(from) || !SavePick.holds(to)) { pick.run(); then.run(); return; }
        if (!SaveUi.ready(a, g, Tx.s(R.string.prepare_copy_and_use))) return;
        long[] size = new long[2];
        SaveUi.run(a, g, Tx.s(R.string.save_pick_comparing), Tx.s(R.string.save_pick_unchanged), Tx.s(R.string.save_pick_not_copied), () -> {
            if (SaveMove.same(from, to)) return true;
            size[0] = SaveMove.size(from); size[1] = SaveMove.size(to);
            return false;
        }, (r, err) -> {
            if (err != null) { Ui.explain(a, Tx.s(R.string.save_pick_not_copied), Tx.s(R.string.save_pick_unchanged), err).setPositiveButton(android.R.string.ok, null).show(); return; }
            if ((Boolean) r) { equal.run(); return; }
            boolean copies = saveId(a, g).equals(g.titleId);
            long tf = SavePick.newest(from), tt = SavePick.newest(to);
            String s = Tx.s(tf > tt ? R.string.save_pick_used_newer : R.string.save_pick_used, from.getPath(), saved(tf, size[0])) + "\n\n"
                    + Tx.s(def ? (tt > tf ? R.string.save_pick_default_newer : R.string.save_pick_default) : tt > tf ? R.string.save_pick_picked_newer : R.string.save_pick_picked, to.getPath(), saved(tt, size[1]))
                    + "\n\n" + Tx.s(copies ? R.string.save_pick_copy_note : R.string.save_pick_both_note);
            Ui.explain(a, Tx.s(R.string.save_pick_title), s, Tx.s(R.string.save_pick_times))
                    .setPositiveButton(Tx.s(R.string.save_pick_keep), (x, w) -> { if (!copies) cancel.run(); else if (SaveUi.ready(a, g, Tx.s(R.string.prepare_copy_and_use))) carry(a, g, from, to, pick, then); })
                    .setNeutralButton(Tx.s(R.string.save_pick_keep_there), (x, w) -> { pick.run(); then.run(); })
                    .setNegativeButton(Tx.s(R.string.common_cancel), (x, w) -> cancel.run()).show();
        });
    }

    /** A save's date and size for the question */
    private static String saved(long time, long size) { return when(time) + " · " + SaveStore.size(size); }

    /** from's save copied into to, whatever to holds backed up first, and to picked (SaveMove.move); on failure nothing changes */
    private static void carry(MainActivity a, Game g, File from, File to, Runnable pick, Runnable then) {
        File backups = SaveUi.target(a, g);
        SaveUi.run(a, g, Tx.s(R.string.save_pick_copying), Tx.s(R.string.save_pick_copied), Tx.s(R.string.save_pick_not_copied), () -> { SaveMove.move(from, to, backups, SaveUi.stamp(), pick); return null; }, (r, err) -> {
            if (err != null) Ui.explain(a, Tx.s(R.string.save_pick_not_copied), Tx.s(R.string.save_pick_unchanged), err).setPositiveButton(android.R.string.ok, null).show();
            else then.run();
        });
    }
    // ---- 3DECKER-NX end ----
}
