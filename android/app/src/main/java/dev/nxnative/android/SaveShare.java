package dev.nxnative.android;
// 3DECKER-NX: new file. A game's save in a folder another app can open, and back (the Saves tab of a game whose save other apps change: Super Mario Maker 2's courses). The app's own
// storage is closed to other apps, and they look for a folder with the game's title ID. Every copy is SaveMove's: a backup first, checked, the folder picked last.

import android.os.Environment;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.File;
import java.lang.ref.WeakReference;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

import dev.peanuts.ui.Lang;

final class SaveShare {
    private SaveShare() {}

    private static final Set<String> GAMES = new HashSet<>(Arrays.asList("01009B90006DC000"));   // Super Mario Maker 2
    /** The folder to choose in the other app, at the top of the shared storage; the game's own is in it, and its working files stay in it too */
    static final String OUTER = "3decker-NX-SMM2";
    static final String TITLE = "Save in a folder for other apps", BACK = "Back to the app";

    private static WeakReference<Ui.Setting> row = new WeakReference<>(null);
    private static WeakReference<TextView> where = new WeakReference<>(null);

    static boolean offered(Game g) { return GAMES.contains(g.titleId); }

    static File folder(Game g) { return new File(new File(Environment.getExternalStorageDirectory(), OUTER), g.titleId); }

    private static boolean on(MainActivity a, Game g) { return SaveStore.same(Folders.save(a, g), folder(g)); }

    /** MainActivity.gameTab: the row, for the games above */
    static void row(MainActivity a, LinearLayout saves, Game g) {
        if (!offered(g)) return;
        Ui.Setting[] held = new Ui.Setting[1];   // the row's listener holds it, so it lives as long as its view
        Ui.Setting s = new Ui.Setting(a, "📂", "Save in a folder for other apps", v -> { if (held[0] != null) open(a, g); }).value(line(a, g)).chevron(a);
        held[0] = s;
        row = new WeakReference<>(s);
        saves.addView(s.view);
    }

    /** MainActivity.gameTab: the line that names the save folder, said again once the folder changes */
    static void where(TextView t, Game g) { where = new WeakReference<>(offered(g) ? t : null); }

    private static String line(MainActivity a, Game g) {
        return on(a, g) ? Lang.format(a, "On: {}", folder(g)) : Lang.any(a, "For an app that changes this game's courses");
    }

    private static void changed(MainActivity a, Game g) {
        Ui.Setting s = row.get();
        if (s != null) s.value(line(a, g));
        TextView t = where.get();
        File save = UserSaves.save(a, g);
        if (t != null && save != null) t.setText(Lang.format(a, "The save: {}", save));
    }

    private static void open(MainActivity a, Game g) {
        File save = Folders.save(a, g);
        File gone = Folders.goneSave(a, g);
        if (gone != null) { Folders.saveGoneDialog(a, g, gone); return; }
        String problem = Folders.savesFolderProblem(a, g);
        if (problem != null) { Folders.savesFolderDialog(a, g, problem); return; }
        if (CopyPlan.inApp(AppStorage.root(a), save.getPath())) { enter(a, g, save); return; }
        if (save.getName().equalsIgnoreCase(g.titleId)) { told(a, g, save); return; }
        new dev.peanuts.ui.Sheet(a).setTitle(TITLE)
                .setMessage(Lang.format(a, "The save is in a folder you picked, {}. Other apps look for a folder named {}. Go back to the default folder first (Files › Folders › Save folder › Default), then open this again.", save, g.titleId))
                .setPositiveButton("OK", null).show();
    }

    private static void enter(MainActivity a, Game g, File save) {
        if (!dev.nxnative.android.Compat.allFiles()) { a.needAccess(); return; }
        if (!SaveUi.ready(a, g, "copy the save")) return;
        if (!SaveStore.hasFiles(save)) { a.error(Lang.format(a, "This game has no save yet. Start it once, save a course, and come back.")); return; }
        File to = folder(g);
        Runnable pick = () -> Folders.pickSave(a, g.titleId, to.getPath()), then = () -> { changed(a, g); told(a, g, to); };
        new dev.peanuts.ui.Sheet(a).setTitle(TITLE)
                .setMessage(Lang.format(a, "Your save is backed up and copied into this folder, and the game plays it from there:\n{}\n\nAnother app can then change its courses. The save in the app stays as it is, and you can go back at any time.", to))
                .setPositiveButton("Copy and use", (x, w) -> {
                    if (!SaveUi.ready(a, g, "copy the save")) return;
                    if (SavePick.holds(to)) Folders.twoSaves(a, g, save, to, false, () -> Folders.carry(a, g, save, to, pick, then), pick, then, () -> {});   // from the last time: which one plays is the player's choice
                    else Folders.carry(a, g, save, to, pick, then);
                })
                .setNegativeButton("Cancel", null).show();
    }

    /** What to do in the other app, and the way back when the folder is this page's own */
    private static void told(MainActivity a, Game g, File save) {
        dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(a).setTitle(TITLE)
                .setMessage(Lang.format(a, "1. In the other app, choose this folder:\n{}\n\n2. Before you change anything there, stop the game from its menu. With the game open, the change can be lost.\n\n"
                        + "3. Use Back up saves before each change: Restore saves can then undo it.\n\nThe other app sees only the save of the first user of this app.", save.getParent()));
        s.setPositiveButton("OK", null);
        if (on(a, g)) s.setNeutralButton(BACK, (x, w) -> back(a, g, save));
        s.show();
    }

    private static void back(MainActivity a, Game g, File save) {
        if (!SaveUi.ready(a, g, "copy the save")) return;
        String why = AppStorage.saveFolderProblem(a, g.titleId);
        if (why != null) { a.error(why); return; }
        if (!SaveStore.hasFiles(save)) { a.error(Lang.format(a, "There is no save in {}. To play the app's own save: Files › Folders › Save folder › Default.", save)); return; }
        File to = AppStorage.save(a, g.titleId);
        new dev.peanuts.ui.Sheet(a).setTitle(BACK)
                .setMessage(Lang.format(a, "The save you play now, with what the other app changed, is backed up and copied into the app, and the game plays it from there. The older save in the app is backed up first.\n\nThe copy in {} stays: nothing is deleted.", save))
                .setPositiveButton(BACK, (x, w) -> {
                    if (!SaveUi.ready(a, g, "copy the save")) return;
                    Folders.carry(a, g, save, to, () -> Folders.pickSave(a, g.titleId, null), () -> {
                        changed(a, g);
                        new dev.peanuts.ui.Sheet(a).setTitle(BACK).setMessage("Done. The game plays the save in the app again.").setPositiveButton("OK", null).show();
                    });
                })
                .setNegativeButton("Cancel", null).show();
    }
}
