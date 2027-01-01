package dev.nxnative.android;
// 3DECKER-NX: new file. The save backup before an in-app update (UpdateSaves; the idea from BananaNative's UpdateBackupUi, MIT, copyright seedds, Swap2-Native
// contributors, EddizEge), and Settings › Library › Saves of every game › Backups before updates.

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.util.Log;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Before the download is handed to Android (dev.peanuts.update.Updates.install, and Updater for the Mali version), every save folder in the app's storage, and each game's own save
 * folder picked elsewhere, goes into one .zip in {@link #folder} (UpdateSaves), with a progress window; a toast says the result and the install goes on. A
 * failure asks: Install anyway or Cancel. A console with more than 2 GB of saves is left out, the others are copied, and the player is told. Once a process for a version: Install again after a refusal does
 * not zip again. 3DS saves are not in it: Azahar keeps them in the folder the player picked in its setup, which no update changes.
 */
public final class UpdateSavesUi {
    private UpdateSavesUi() {}

    private static final String TAG = "nxupdate";
    static final int CREATE_COPY = 35;   // SaveBulk.documentResult: Save a copy of a backup
    private static String doneFor;       // the version whose backup was made (or tried) in this process
    private static boolean running;      // a backup is being made: one at a time, also when its page closed or turned meanwhile
    private static File copying;         // the backup Save a copy writes

    /** What the app weighs: its APK, and the consoles' beside it */
    private static long size(Context c) {
        android.content.pm.ApplicationInfo i = c.getApplicationInfo();
        long n = new File(i.sourceDir).length();
        if (i.splitSourceDirs != null) for (String s : i.splitSourceDirs) n += new File(s).length();
        return n;
    }

    /** Where the backups go: &lt;app storage&gt;/backups (an update keeps it; an uninstall deletes it) */
    public static File folder(Context c) { return new File(AppStorage.root(c), "backups"); }

    /** The small consoles and the new ones, which an app may not have (Pieces, new_consoles.tsv): their saves are copied whether this one has them or not, and no folder is made for one that was never here */
    private static final String[] MAY_BE_AWAY = {SmallFiles.WS, SmallFiles.NGP, SmallFiles.LYNX, SmallFiles.PCE, SmallFiles.PS2, SmallFiles.SATURN, SmallFiles.X360};

    /** Every save folder: the ones under app storage as whole folders, a game's own picked save folder (Folders; a Switch 2 game's in that side's preferences) on its own. missed: the picked ones out of reach; away: where their files are in a .zip (UpdateSaves.only) */
    static List<UpdateSaves.Source> sources(Context c, List<String> missed, List<String> away) {
        File root = AppStorage.root(c), files = c.getFilesDir();
        List<UpdateSaves.Source> l = new ArrayList<>();
        l.add(new UpdateSaves.Source("switch/saves/", new File(root, "saves")));
        l.add(new UpdateSaves.Source("switch/private-save/", new File(files, "save")));   // the first versions' (GameActivity.saveDir)
        l.add(new UpdateSaves.Source("switch2/saves/", new File(root, "s2/saves")));
        l.add(new UpdateSaves.Source("switch2/save/", new File(root, "s2/save")));
        l.add(new UpdateSaves.Source("switch2/private-saves/", new File(files, "s2/saves")));
        l.add(new UpdateSaves.Source("dolphin/GC/", new File(root, "dolphin/GC")));
        UpdateSaves.triforce(l, new File(root, "dolphin/Triforce"));
        l.add(new UpdateSaves.Source("dolphin/Wii/title/", new File(root, "dolphin/Wii/title")));
        l.add(new UpdateSaves.Source("dolphin/Wii/shared2/", new File(root, "dolphin/Wii/shared2")));   // the Miis and what Wii games share. Load/WiiSD.raw (the Wii's SD card) stays out: 128 MB or more
        l.add(new UpdateSaves.Source("dolphin/GBA/Saves/", new File(root, "dolphin/GBA/Saves")));   // Game Boy Advance games linked to a GameCube one
        l.add(new UpdateSaves.Source("dolphin/StateSaves/", new File(root, "dolphin/StateSaves")));
        l.add(new UpdateSaves.Source("cemu/mlc01/usr/save/", new File(root, "cemu/mlc01/usr/save")));
        for (File d : new File[] {Gba.dir(c), Nds.dir(c), N64.dir(c), Nes.dir(c), Snes.dir(c), Sega.dir(c), Ps1.dir(c), Dc.dir(c)}) {   // Game Boy, Nintendo DS, Nintendo 64, NES, Super Nintendo, Sega, PlayStation, Dreamcast (its memory cards): battery saves (with their backups) and save states
            l.add(new UpdateSaves.Source(d.getName() + "/saves/", new File(d, "saves")));
            l.add(new UpdateSaves.Source(d.getName() + "/states/", new File(d, "states")));
            l.add(new UpdateSaves.Source(d.getName() + "/resume/", new File(d, "resume")));   // the automatic ones (RetroState.auto)
        }
        // 3DECKER-NX: PSP: the memory stick's saves (beside them the core keeps its shaders) and the states
        File psp = Psp.dir(c);
        l.add(new UpdateSaves.Source("psp/saves/PSP/SAVEDATA/", new File(psp, "saves/PSP/SAVEDATA")));
        l.add(new UpdateSaves.Source("psp/states/", new File(psp, "states")));
        l.add(new UpdateSaves.Source("psp/resume/", new File(psp, "resume")));
        File own = Gba.dir(c).getParentFile();
        for (String k : MAY_BE_AWAY) for (String d : new String[] {"saves", "states", "resume", "system/pcsx2/memcards", "system/Xenia-Edge/content"}) {   // Saturn's memory is in saves; PlayStation 2's cards and Xbox 360's saves are in system
            File f = new File(own, k + "/" + d);
            if (f.isDirectory()) l.add(new UpdateSaves.Source(k + "/" + d + "/", f, d.endsWith("/content") ? UpdateSaves.X360_DOWNLOADS : null));
        }
        Set<String> seen = new HashSet<>();
        String saves = new File(root, "saves").getAbsolutePath() + File.separator;
        try {
            for (Game g : Game.load(c)) {
                File base = Folders.save(c, g);
                if (base == null || base.getAbsolutePath().startsWith(saves) || !seen.add(base.getAbsolutePath())) continue;
                picked(c, l, "switch/folders/" + g.titleId.toUpperCase(Locale.ROOT) + "/", base,
                        Folders.goneSave(c, g) != null || Folders.savesFolderProblem(c, g) != null, missed, away);   // gone as the game's start says it; a game without a save yet is no news
            }
        } catch (RuntimeException e) { Log.w(TAG, "save backup: the games' own save folders: " + e); missed.add(e.toString()); away.add("switch/folders/"); }
        @SuppressWarnings("deprecation") android.content.SharedPreferences s2 = c.getSharedPreferences(dev.peanuts.PrefsFiles.S2_LAUNCHER, Context.MODE_MULTI_PROCESS);
        @SuppressWarnings("deprecation") String games2 = c.getSharedPreferences("s2_games", Context.MODE_MULTI_PROCESS).getString("list", "");
        String app2 = new File(root, "s2/saves").getAbsolutePath() + File.separator;
        for (java.util.Map.Entry<String, ?> e : new java.util.TreeMap<>(s2.getAll()).entrySet()) {
            if (!e.getKey().matches("folder_save_[0-9A-Fa-f]{16}") || !(e.getValue() instanceof String)) continue;   // the Switch 2 side's Folders.pickedSave
            File base = new File((String) e.getValue());
            String id = e.getKey().substring(12).toUpperCase(Locale.ROOT);
            boolean listed = games2.toUpperCase(Locale.ROOT).contains(id.substring(2, 15));
            if (!base.getAbsolutePath().startsWith(app2) && seen.add(base.getAbsolutePath())) picked(c, l, "switch2/folders/" + id + "/", base, true, listed ? missed : new ArrayList<>(), away);   // (a game no longer in the list: a card that is out is no news)
        }
        // A save of the first versions, beside the game, that the game's next start copies into app storage (that side's Prefs.oldSaveDefault and SaveMigrate)
        for (AllGamesActivity.S2Game g : AllGamesActivity.s2Games(c)) {
            File up = g.game.isEmpty() ? null : new File(g.game).getAbsoluteFile().getParentFile();
            String app = !g.titleId.matches("0[0-9A-F]{15}") || g.titleId.endsWith("0") ? g.titleId : "01" + g.titleId.substring(2, 15) + "0";   // a program of an application may play its save (SavePick.application)
            for (String id : app.equals(g.titleId) ? new String[] {app} : new String[] {g.titleId, app}) for (String d : new String[] {"saves", "saves-test"}) {
                File old = up == null ? null : new File(up, d + "/" + id);
                if (old == null || seen.contains(old.getAbsolutePath()) || !SaveMigrate.needed(old, new File(root, "s2/saves/" + id))) continue;
                seen.add(old.getAbsolutePath());
                picked(c, l, "switch2/beside/" + d + "/", old, false, missed, away);
            }
        }
        return l;
    }

    private static void picked(Context c, List<UpdateSaves.Source> l, String prefix, File save, boolean expected, List<String> missed, List<String> away) {
        if (SaveStore.unreachable(save, AppStorage.root(c), Compat.allFiles()) | !UpdateSaves.add(l, prefix, save, expected)) { missed.add(save.getPath()); away.add(prefix + save.getName()); }
    }

    /** The backup first (once a process for this version), then install. Nothing is installed when the screen went away meanwhile: its Install goes on from the backup made */
    public static void beforeInstall(Activity a, String version, Runnable install) { beforeInstall(a, version, install, null); }

    /** gone: runs at the backup's end when the screen went away meanwhile and has no Install of its own to go on with (Updater); null when it has */
    static void beforeInstall(Activity a, String version, Runnable install, Runnable gone) {
        if (version != null && version.equals(doneFor)) { install.run(); return; }
        if (UpdateRestoreUi.running) { dev.peanuts.ui.Toasts.makeText(a, "Your saves are being copied or restored. Wait a moment.", Toast.LENGTH_SHORT).show(); return; }
        if (running) { dev.peanuts.ui.Toasts.makeText(a, dev.peanuts.ui.Lang.any(a, "Copying your saves before the update"), Toast.LENGTH_SHORT).show(); return; }
        Context app = a.getApplicationContext();
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        TextView st = Ui.body(a, dev.peanuts.ui.Lang.any(a, "Copying your saves before the update"));
        box.addView(st);
        ProgressBar bar = Ui.progress(a);
        bar.setMax(1000);
        Ui.add(box, bar, 12);
        AlertDialog d = Ui.sheet(a, "Backing up saves", box).setCancelable(false).show();
        running = true;
        String stamp = new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date());
        new Thread(() -> {
            List<String> missed = new ArrayList<>(), away = new ArrayList<>();
            UpdateSaves.Result r = UpdateSaves.update(sources(app, missed, away), folder(app), BuildConfig.VERSION_NAME, stamp, UpdateSaves.CAP,
                    size(app),   // about what the new version is
                    away,
                    (n, all) -> a.runOnUiThread(() -> bar.setProgress((int) (n * 1000 / Math.max(1, all)))));
            Log.i(TAG, "save backup before the update: " + r.outcome + " " + (r.zip != null ? r.zip : "") + " " + r.bytes + " bytes" + (r.detail != null ? " (" + r.detail + ")" : ""));
            a.runOnUiThread(() -> {
                running = false;
                if (missed.isEmpty() && (r.outcome == UpdateSaves.Outcome.DONE || r.outcome == UpdateSaves.Outcome.EMPTY)) doneFor = version;   // else the player says it (notAll)
                if (SaveUi.closed(a, d)) { if (gone != null) gone.run(); return; }
                if (!missed.isEmpty() || !r.left.isEmpty() || r.outcome == UpdateSaves.Outcome.FAILED) { notAll(a, version, r, missed, install); return; }   // never an update without a copy of them that does not say so
                switch (r.outcome) {
                    case DONE:
                        dev.peanuts.ui.Toasts.makeText(a, dev.peanuts.ui.Lang.any(a, "Saves backed up: {}").replace("{}", r.zip.getName() + ", " + UpdateSaves.size(r.zip.length())), Toast.LENGTH_LONG).show();
                        install.run();
                        break;
                    default:   // no saves yet
                        install.run();
                        break;
                }
            });
        }, "nx-update-saves").start();
    }

    /** A console by the name of its folder in the .zip */
    static String label(String k) { return "dolphin".equals(k) ? "GameCube / Wii" : "cemu".equals(k) ? "Wii U" : AllGamesActivity.consoleLabel(k); }

    private static final String FAILED = "The copy of your saves could not be written. Your saves were only read, never changed.";

    /** The update waits for the player: what was not copied, Install anyway or Cancel */
    private static void notAll(Activity a, String version, UpdateSaves.Result r, List<String> missed, Runnable install) {
        doneFor = null;
        List<String> big = new ArrayList<>(), room = new ArrayList<>(), all = new ArrayList<>(), more = new ArrayList<>();
        boolean sw = false;
        for (UpdateSaves.Left x : r.left) {
            String s = label(x.console) + (x.states ? ", " + dev.peanuts.ui.Lang.any(a, "Save states") : "") + ": " + UpdateSaves.size(x.bytes);
            all.add(s);
            (x.room ? room : big).add(s);
            sw |= x.console.equals("switch");
        }
        String what = dev.peanuts.ui.Lang.any(a, FAILED);
        if (!all.isEmpty()) {
            what = dev.peanuts.ui.Lang.format(a, "These saves are not in the copy: {}. They were only read, never changed.", String.join("; ", all));
            if (sw) what += " " + dev.peanuts.ui.Lang.any(a, "Export the Switch ones in Settings, Library, Saves of every game.");   // SaveBulk.export: Switch 1's only
            if (!missed.isEmpty()) what += " " + dev.peanuts.ui.Lang.any(a, "Others were out of reach: see Details.");
        }
        if (!big.isEmpty()) more.add(dev.peanuts.ui.Lang.format(a, "More than 2 GB:\n{}", String.join("\n", big)));
        if (!room.isEmpty()) more.add(dev.peanuts.ui.Lang.format(a, "No room on the phone for:\n{}", String.join("\n", room)));
        if (!missed.isEmpty()) more.add(dev.peanuts.ui.Lang.format(a, "Out of reach:\n{}", String.join("\n", missed)));
        if (r.zip != null) more.add(dev.peanuts.ui.Lang.format(a, "The other saves are in {}", r.zip.getPath()));
        if (r.detail != null) more.add(r.detail);
        Ui.explain(a, "Saves not backed up", what, String.join("\n\n", more))
                .setPositiveButton("Install anyway", (x, w) -> { doneFor = version; install.run(); })
                .setNegativeButton("Cancel", null).setCancelable(false).show();
    }

    // ---- Settings › Library › Saves of every game › Backups before updates

    static void sheet(MainActivity a) {
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        File dir = folder(a);
        List<File> l = UpdateSaves.list(dir);
        box.text(dev.peanuts.ui.Lang.any(a, "Before each update from inside the app, your saves (Switch, Switch 2, GameCube and Wii, Wii U, Game Boy, Nintendo DS, Nintendo 64, NES, Super Nintendo, Sega, PlayStation, PSP, Dreamcast) are copied to one .zip in {}")
                .replace("{}", dir.getPath()));
        if (Small.present()) box.text(dev.peanuts.ui.Lang.format(a, "Saves of these consoles are in it too: {}.", Small.words()));
        box.note("The newest 3 stay. Uninstalling the app deletes this folder: save a copy somewhere else first. 3DS saves stay in the folder you picked in Azahar.");
        AlertDialog[] d = {null};
        if (l.isEmpty()) box.note("No backup yet. The next update makes one.");
        for (File f : l) row(a, box, d, f);
        List<File> before = UpdateSaves.list(UpdateRestoreUi.aside(a));
        if (!before.isEmpty()) box.note("Made before a restore. They stay until you uninstall the app or clear its data.");
        for (File f : before) row(a, box, d, f);
        d[0] = Ui.sheet(a, "Backups before updates", box).setNegativeButton("Close", null).show();
    }

    private static void row(MainActivity a, dev.peanuts.ui.Sheet.Body box, AlertDialog[] d, File f) {
        box.row(new Ui.Setting(a, "🗄️", when(f), v -> { d[0].dismiss(); UpdateRestoreUi.sheet(a, f); })
                .value(dev.peanuts.ui.Lang.format(a, "Version {}, {}. Tap to restore it or save it somewhere else", UpdateSaves.version(f), UpdateSaves.size(f.length()))).chevron(a).view);
    }

    /** When a copy was made, as its name says, in the phone's way of writing it */
    static String when(File f) {
        String s = UpdateSaves.stamp(f.getName());
        try { return java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT).format(new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).parse(s)); }
        catch (java.text.ParseException | RuntimeException e) { return f.getName(); }
    }

    /** A copy of the saves is being made */
    static boolean busy() { return running; }

    static void copyPick(MainActivity a, File f) {
        copying = f;
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/zip").putExtra(Intent.EXTRA_TITLE, f.getName());
        a.startActivityForResult(i, CREATE_COPY);
    }

    /** SaveBulk.documentResult: the picked place for Save a copy */
    static void copy(MainActivity a, Uri doc) {
        File f = copying;
        copying = null;
        if (f == null || !f.isFile()) { SaveUi.forgotten(a, doc); return; }
        new Thread(() -> {
            String err = null;
            try (InputStream in = new FileInputStream(f); OutputStream o = a.getContentResolver().openOutputStream(doc, "wt")) {
                if (o == null) throw new IOException("the picked place gave nothing to write to");
                byte[] buf = new byte[1 << 16];
                for (int n; (n = in.read(buf)) > 0; ) o.write(buf, 0, n);
            } catch (IOException | RuntimeException e) { err = e.getMessage() != null ? e.getMessage() : e.toString(); }
            String fe = err;
            a.runOnUiThread(() -> {
                if (a.isFinishing() || a.isDestroyed()) {
                    dev.peanuts.ui.Toasts.makeText(a.getApplicationContext(), fe == null ? "Copy saved" : "Copy not saved", Toast.LENGTH_SHORT).show();
                    return;
                }
                if (fe == null) dev.peanuts.ui.Toasts.makeText(a, "Copy saved", Toast.LENGTH_SHORT).show();
                else Ui.explain(a, "Copy not saved", "The .zip could not be written there.", fe).setPositiveButton("OK", null).show();
            });
        }, "nx-update-saves-copy").start();
    }
}
