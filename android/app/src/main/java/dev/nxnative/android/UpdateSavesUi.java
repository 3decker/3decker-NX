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
 * Before the update page hands the download to Android (dev.peanuts.ui.UpdatePage's Install), every save folder in the app's storage, and each game's own save
 * folder picked elsewhere, goes into one .zip in {@link #folder} (UpdateSaves), with a progress window; a toast says the result and the install goes on. A
 * failure asks: Install anyway or Cancel. Saves over 2 GB are not zipped, and the player is told. Once a process for a version: Install again after a refusal does
 * not zip again. 3DS saves are not in it: Azahar keeps them in the folder the player picked in its setup, which no update changes.
 */
public final class UpdateSavesUi {
    private UpdateSavesUi() {}

    private static final String TAG = "nxupdate";
    static final int CREATE_COPY = 35;   // SaveBulk.documentResult: Save a copy of a backup
    private static String doneFor;       // the version whose backup was made (or tried) in this process
    private static File copying;         // the backup Save a copy writes

    /** Where the backups go: &lt;app storage&gt;/backups (an update keeps it; an uninstall deletes it) */
    public static File folder(Context c) { return new File(AppStorage.root(c), "backups"); }

    /** Every save folder: the ones under app storage as whole folders, a game's own picked save folder (Folders) on its own */
    static List<UpdateSaves.Source> sources(Context c) {
        File root = AppStorage.root(c), files = c.getFilesDir();
        List<UpdateSaves.Source> l = new ArrayList<>();
        l.add(new UpdateSaves.Source("switch/saves/", new File(root, "saves")));
        l.add(new UpdateSaves.Source("switch/private-save/", new File(files, "save")));   // the first versions' (GameActivity.saveDir)
        l.add(new UpdateSaves.Source("switch2/saves/", new File(root, "s2/saves")));
        l.add(new UpdateSaves.Source("switch2/save/", new File(root, "s2/save")));
        l.add(new UpdateSaves.Source("switch2/private-saves/", new File(files, "s2/saves")));
        l.add(new UpdateSaves.Source("dolphin/GC/", new File(root, "dolphin/GC")));
        l.add(new UpdateSaves.Source("dolphin/Wii/title/", new File(root, "dolphin/Wii/title")));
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
        for (Small.Console s : Small.all()) for (String d : new String[] {"saves", "states", "resume"})   // 3DECKER-NX: android/smalllib's consoles
            l.add(new UpdateSaves.Source(s.key + "/" + d + "/", new File(s.dir(c), d)));
        if (Ps2.present()) l.add(new UpdateSaves.Source("ps2/system/pcsx2/memcards/", new File(Ps2.ROW.dir(c), "system/pcsx2/memcards")));
        if (X360.present()) l.add(new UpdateSaves.Source("x360/system/Xenia-Edge/content/", X360.content(c)));
        if (Saturn.present()) l.add(new UpdateSaves.Source("saturn/saves/yabasanshiro/", new File(Saturn.ROW.dir(c), "saves/yabasanshiro")));
        Set<String> seen = new HashSet<>();
        String saves = new File(root, "saves").getAbsolutePath() + File.separator;
        try {
            for (Game g : Game.load(c)) {
                File base = Folders.save(c, g);
                if (base == null || base.getAbsolutePath().startsWith(saves) || !seen.add(base.getAbsolutePath())) continue;
                String tid = g.titleId.toUpperCase(Locale.ROOT), p = "switch/folders/" + tid + "/";
                for (UserSaves.Who u : UserSaves.who(c, g)) {
                    File s = Users.saveDir(base, u.uid);
                    l.add(new UpdateSaves.Source(p + s.getName() + "/", s));
                }
                File dev = SaveStore.device(base);
                l.add(new UpdateSaves.Source(p + dev.getName() + "/", dev));
            }
        } catch (RuntimeException e) { Log.w(TAG, "save backup: the games' own save folders: " + e); }
        return l;
    }

    /** The update page's Install: the backup first (once a process for this version), then install */
    public static void beforeInstall(Activity a, String version, Runnable install) {
        if (version != null && version.equals(doneFor)) { install.run(); return; }
        Context app = a.getApplicationContext();
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        TextView st = Ui.body(a, dev.peanuts.ui.Lang.any(a, "Copying your saves before the update"));
        box.addView(st);
        ProgressBar bar = Ui.progress(a);
        bar.setMax(1000);
        Ui.add(box, bar, 12);
        AlertDialog d = Ui.sheet(a, "Backing up saves", box).setCancelable(false).show();
        String stamp = new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date());
        new Thread(() -> {
            UpdateSaves.Result r = UpdateSaves.run(sources(app), folder(app), BuildConfig.VERSION_NAME, stamp, UpdateSaves.CAP,
                    (n, all) -> a.runOnUiThread(() -> bar.setProgress((int) (n * 1000 / Math.max(1, all)))));
            Log.i(TAG, "save backup before the update: " + r.outcome + " " + (r.zip != null ? r.zip : "") + " " + r.bytes + " bytes" + (r.detail != null ? " (" + r.detail + ")" : ""));
            a.runOnUiThread(() -> {
                if (SaveUi.closed(a, d)) return;
                doneFor = version;
                switch (r.outcome) {
                    case DONE:
                        dev.peanuts.ui.Toasts.makeText(a, dev.peanuts.ui.Lang.any(a, "Saves backed up: {}").replace("{}", r.zip.getName() + ", " + UpdateSaves.size(r.zip.length())), Toast.LENGTH_LONG).show();
                        install.run();
                        break;
                    case EMPTY:
                        install.run();
                        break;
                    case TOO_BIG:
                        dev.peanuts.ui.Toasts.makeText(a, dev.peanuts.ui.Lang.any(a, "Saves not backed up: {} is more than 2 GB. Export them in Settings, Library, Saves of every game.").replace("{}", UpdateSaves.size(r.bytes)), Toast.LENGTH_LONG).show();
                        install.run();
                        break;
                    default:
                        doneFor = null;
                        Ui.explain(a, "Saves not backed up", "The copy of your saves could not be written. Your saves were only read, never changed.", r.detail)
                                .setPositiveButton("Install anyway", (x, w) -> { doneFor = version; install.run(); })
                                .setNegativeButton("Cancel", null).setCancelable(false).show();
                        break;
                }
            });
        }, "nx-update-saves").start();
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
        for (File f : l) {
            box.row(new Ui.Setting(a, "💾", f.getName(), v -> { d[0].dismiss(); copyPick(a, f); })
                    .value(SaveStore.when(UpdateSaves.stamp(f.getName())) + ", " + UpdateSaves.size(f.length()) + ". " + dev.peanuts.ui.Lang.any(a, "Tap to save a copy")).chevron(a).view);
        }
        d[0] = Ui.sheet(a, "Backups before updates", box).setNegativeButton("Close", null).show();
    }

    private static void copyPick(MainActivity a, File f) {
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
