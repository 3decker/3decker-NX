package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Environment;
import android.provider.DocumentsContract;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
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
 * A game's Back up saves / Restore saves… / Import save… (its Manage sheet), over SaveStore. The save folder is the one the game's next start uses for the user
 * games start with (Folders.userSave: the game's save folder (Folders.save: the app's saves/&lt;id&gt;, the old default beside the game until it is copied in, or the picked one)
 * for the first user, else the &lt;save&gt;_user_&lt;uid&gt; folder beside it, Settings › Users). The running-game lock is the game's own save folder's. Each refuses while a game runs (the :game process is
 * alive): the host may be writing the save. While one works, Play waits for it (busy). Nothing here deletes a backup.
 * <ul>
 * <li><b>Back up</b>: to &lt;Switch2&gt;/save-backups/&lt;id&gt;/ on shared storage when the app may write there (All files access), so backups outlive an uninstall.
 *     Otherwise, or when that folder is in app storage (a game copied into the app, a .nup used where it is), the verified backup is made in the app's own
 *     save-backups/&lt;id&gt; and exported as one .zip to a place the user picks (ACTION_CREATE_DOCUMENT), read back and checked (SaveZip).</li>
 * <li><b>Restore</b> lists the backups the app can see: the shared folder's (with All files access) and the app's own; Import save… is offered there too.</li>
 * <li><b>Import</b> takes a .zip (from Back up saves, or a zip of a save folder) or a folder, both through the provider (ContentResolver streams, no /storage path),
 *     unpacked or copied into a staging folder in app storage (zip slip refused), then restored from as a backup is (SaveStore.restore: its manifest checked when
 *     it has one, the current save backed up first, the swap); the staging folder is removed afterwards.</li>
 * </ul>
 */
final class SaveUi {
    static final int PICK_IMPORT_ZIP = 30, PICK_IMPORT_DIR = 31, CREATE_EXPORT = 32;
    private static final Set<String> busy = new HashSet<>();
    private static Game pendingFor;

    private SaveUi() {}

    /** Whether a save operation of this game is running (MainActivity.launch waits) */
    static synchronized boolean busy(String titleId) { return busy.contains(titleId); }

    private static synchronized boolean take(String titleId) { return busy.add(titleId); }

    private static synchronized void give(String titleId) { busy.remove(titleId); }

    /**
     * Whether the game of this save runs now: its process holds the save's lock (GameActivity takes &lt;save&gt;.lock before the save is used and keeps it while the
     * process lives, and the kernel lets it go when the process ends, also after a crash). A :game process left idle, or another game's, does not count.
     * 3DECKER-NX: nor does a backup or restore of this app, an automatic one too (SaveStore.heldHere): it holds the same lock
     */
    static boolean gameRunning(Context c, Game g) { File save = Folders.save(c, g); return !SaveStore.heldHere(save) && SaveStore.inUse(save); }

    /** 3DECKER-NX: whether a backup or restore of this game's save works now, one a screen asked for or the automatic one (AutoBackup) */
    static boolean copying(Context c, Game g) { return busy(g.titleId) || SaveStore.heldHere(Folders.save(c, g)); }

    static String stamp() { return new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date()); }

    /** The shared backups folder: &lt;Switch2 root&gt;/save-backups/&lt;id&gt; (Prefs.backupsDir) */
    static File backups(Game g) { return Prefs.backupsDir(new File(g.gameDir), g.titleId); }

    /** The app's own backups folder (SaveZip.appBackups) */
    static File appBackups(Context c, Game g) { return SaveZip.appBackups(AppStorage.root(c), g.titleId); }

    /** Whether Back up saves exports a zip (SaveZip.export: no shared folder the app may write, or it is inside app storage) */
    static boolean exports(Context c, Game g) {
        File s = backups(g);
        return SaveZip.export(s, AppStorage.root(c), Environment.isExternalStorageManager() && SaveZip.writable(s));
    }

    /** Where backups go and where a restore's automatic backup goes: the shared folder, or the app's own when the backup is exported */
    static File target(Context c, Game g) { return exports(c, g) ? appBackups(c, g) : backups(g); }

    /** The Manage sheet's line under Back up saves */
    static String backupLine(Context c, Game g) { return exports(c, g) ? Tx.s(R.string.game_as_a_zip_to_a) : Tx.s(R.string.game_backup_to, backups(g).toString()); }

    private static boolean ready(MainActivity a, Game g, String what) {
        File save = Folders.save(a, g);
        if (save != null && !CopyPlan.inApp(AppStorage.root(a), save.getPath()) && a.needAccess()) return false;   // a save folder on shared storage (picked in Folders)
        if (copying(a, g)) { a.error(Tx.s(R.string.err_save_still_working, g.name)); return false; }
        if (gameRunning(a, g)) { a.error(Tx.s(R.string.err_game_running_holds_save, g.name, what)); return false; }
        return true;
    }

    /** Runs work off the main thread with a wait dialog; done gets null or the error */
    static void run(MainActivity a, Game g, String wait, String said, String failed, Work work, Done done) {   // 3DECKER-NX: said, failed: the result in a few words when the screen is gone
        if (!take(g.titleId)) return;
        AlertDialog w = new PadFocus.Builder(a).setMessage(wait).setCancelable(false).show();
        new Thread(() -> {
            String err = null;
            Object r = null;
            try { r = work.run(); } catch (IOException | RuntimeException e) { err = e.getMessage() != null ? e.getMessage() : e.toString(); }   // 3DECKER-NX: an exception without a message is not a success
            String fe = err;
            Object fr = r;
            a.runOnUiThread(() -> {
                give(g.titleId);
                if (closed(a, w)) {   // 3DECKER-NX: the screen was rebuilt meanwhile (a fold): done's sheets cannot show on the old one
                    Toast.makeText(a.getApplicationContext(), fe == null ? said : failed + ": " + fe, Toast.LENGTH_LONG).show();
                    return;
                }
                done.done(fr, fe);
            });
        }, "nx-save").start();
    }

    /**
     * 3DECKER-NX: the wait dialog closed, and whether its screen is gone (as Switch 1's SaveUi.closed). A phone folded during a backup or a restore rebuilds MainActivity: Android
     * has then taken the old one's dialog away, so dismiss() throws, and no sheet can be shown on it
     */
    static boolean closed(Activity a, AlertDialog w) {
        try { if (w.isShowing()) w.dismiss(); } catch (IllegalArgumentException e) { /* taken away with its screen */ }
        return a.isFinishing() || a.isDestroyed();
    }

    interface Work { Object run() throws IOException; }
    interface Done { void done(Object result, String error); }

    private static boolean hasSave(File save) { return VersionSave.hasSave(save); }

    // ---- 3DECKER-NX: the save copied before the first Play of a version the game's profile does not list (VersionSave) ----
    private static final String COPIED = "unlisted_saves";

    private static java.util.Set<String> copied(Context c) { return Prefs.of(c).getStringSet(COPIED, java.util.Collections.emptySet()); }

    private static void copied(Context c, String build, File save) { Prefs.of(c).edit().putStringSet(COPIED, VersionSave.with(copied(c), build, save)).apply(); }

    /** Whether this Play copies the save first. A game that runs already is only brought to the front */
    static boolean copyDue(Context c, Game g) {
        String build = VersionSave.build(new File(g.packDir), g.titleId);
        return build != null && VersionSave.due(copied(c), build, Folders.userSave(c, g)) && !gameRunning(c, g);
    }

    /**
     * Play's last step (MainActivity.start): true when the save is copied first. Then the player is told where the copy is and how to bring it back, and play runs from there;
     * when it could not be made, they are told that and choose. g: what plays; card: its card on Home, whose page lists the copy (the two differ for a Switch 2 Edition)
     */
    static boolean copyFirst(MainActivity a, Game g, Game card, Runnable play) {
        if (!copyDue(a, g)) return false;
        String build = VersionSave.build(new File(g.packDir), g.titleId);
        File save = Folders.userSave(a, g), to = target(a, card);
        run(a, g, Tx.s(R.string.game_backing_up_save, g.name), Tx.s(R.string.game_saves_backed_up) + ". " + Tx.s(R.string.unlisted_save_copied), Tx.s(R.string.game_no_backup_made), () -> {
            SaveStore.Backup b = SaveStore.backup(save, to, stamp());
            copied(a, build, save);   // here, not on the screen: a fold may have rebuilt it meanwhile
            return b;
        }, (r, err) -> {
            if (err != null) {
                Ui.explain(a, Tx.s(R.string.game_no_backup_made), Tx.s(R.string.unlisted_save_failed), err + "\nSave: " + save + "\n" + to)
                        .setPositiveButton(Tx.s(R.string.prepare_retry), (d, w) -> play.run())
                        .setNeutralButton(Tx.s(R.string.unlisted_save_play), (d, w) -> { copied(a, build, save); play.run(); })
                        .setNegativeButton(Tx.s(R.string.common_cancel), null).show();
                return;
            }
            Ui.explain(a, Tx.s(R.string.game_saves_backed_up), Tx.s(R.string.unlisted_save_copied), ((SaveStore.Backup) r).dir.getPath())
                    .setPositiveButton(Tx.s(R.string.common_play), (d, w) -> play.run()).setNegativeButton(Tx.s(R.string.common_cancel), null).show();
        });
        return true;
    }

    static void backup(MainActivity a, Game g) {
        if (!ready(a, g, Tx.s(R.string.game_back_up))) return;
        File save = Folders.userSave(a, g);
        if (!hasSave(save)) { a.error(Tx.s(R.string.err_no_save_yet, g.name)); return; }
        if (exports(a, g)) {   // the picker first: the backup is made when the user has said where its zip goes
            pendingFor = g;
            Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/zip")
                    .putExtra(Intent.EXTRA_TITLE, SaveZip.zipName(g.titleId, stamp()));
            Toast.makeText(a, Tx.s(R.string.game_pick_where_the_backup_goes), Toast.LENGTH_LONG).show();
            a.startActivityForResult(i, CREATE_EXPORT);
            return;
        }
        File to = backups(g);
        run(a, g, Tx.s(R.string.game_backing_up_save, g.name), Tx.s(R.string.game_saves_backed_up), Tx.s(R.string.game_no_backup_made), () -> SaveStore.backup(save, to, stamp()), (r, err) -> {
            if (err != null) { Ui.explain(a, Tx.s(R.string.game_no_backup_made), Tx.s(R.string.game_the_save_could_not_be), err + "\nSave: " + save).setPositiveButton(android.R.string.ok, null).show(); return; }
            SaveStore.Backup b = (SaveStore.Backup) r;
            Ui.explain(a, Tx.s(R.string.game_saves_backed_up), Tx.s(R.string.game_backup_summary, b.files, SaveStore.size(b.bytes), b.device ? Tx.s(R.string.game_with_the_device_save) : ""), b.dir.getPath()).setPositiveButton(android.R.string.ok, null).show();
        });
    }

    /** The backup made in app storage, then written as a zip to the picked document, read back and checked */
    private static void exportTo(MainActivity a, Game g, Uri doc) {
        if (!ready(a, g, Tx.s(R.string.game_back_up))) return;
        File save = Folders.userSave(a, g);
        ContentResolver cr = a.getContentResolver();
        run(a, g, Tx.s(R.string.game_backing_up_save, g.name), Tx.s(R.string.game_saves_backed_up), Tx.s(R.string.game_backup_not_exported), () -> {
            SaveStore.Backup b = SaveStore.backup(save, appBackups(a, g), stamp());
            try (OutputStream o = cr.openOutputStream(doc, "wt")) {
                if (o == null) throw new IOException("the picked place gave nothing to write to");
                SaveZip.write(b.dir, o);
            }
            String bad;
            try (InputStream in = cr.openInputStream(doc)) {
                if (in == null) throw new IOException("the zip cannot be read back");
                bad = SaveZip.check(in, b.dir);
            }
            if (bad != null) throw new IOException("the zip does not match the backup (" + bad + ")");
            return b;
        }, (r, err) -> {
            if (err != null) {
                Ui.explain(a, Tx.s(R.string.game_backup_not_exported), Tx.s(R.string.game_the_zip_could_not_be), err + "\nZip: " + doc)
                        .setPositiveButton(android.R.string.ok, null).show();
                return;
            }
            SaveStore.Backup b = (SaveStore.Backup) r;
            Ui.explain(a, Tx.s(R.string.game_saves_backed_up), Tx.s(R.string.game_backup_zip_summary, b.files, SaveStore.size(b.bytes), b.device ? Tx.s(R.string.game_with_the_device_save) : ""), "Zip: " + doc + Tx.s(R.string.game_nin_the_app) + b.dir)
                    .setPositiveButton(android.R.string.ok, null).show();
        });
    }

    /** Restore saves…: the backups the app can see (the shared folder's with All files access, the app's own), newest first, and Import save… */
    static void restoreList(MainActivity a, Game g) {
        if (!ready(a, g, "restore")) return;
        List<SaveStore.Backup> l = new ArrayList<>();
        if (Environment.isExternalStorageManager()) l.addAll(SaveStore.list(backups(g)));
        if (!SaveStore.same(appBackups(a, g), backups(g))) l.addAll(SaveStore.list(appBackups(a, g)));
        String app = Folders.saveId(a, g);   // 3DECKER-NX: the backups under its application's title ID too (the card of the game itself)
        if (!app.equals(g.titleId)) {
            File shared = Prefs.backupsDir(new File(g.gameDir), app), own = SaveZip.appBackups(AppStorage.root(a), app);
            if (Environment.isExternalStorageManager()) l.addAll(SaveStore.list(shared));
            if (!SaveStore.same(own, shared)) l.addAll(SaveStore.list(own));
        }
        l.sort((x, y) -> y.name.compareTo(x.name));
        String[] labels = new String[l.size() + 1];
        for (int i = 0; i < l.size(); i++) {
            SaveStore.Backup b = l.get(i);
            String from = b.source.isEmpty() ? "" : "\n" + Tx.s(R.string.game_backup_from, new File(b.source).getParentFile().getName() + "/" + new File(b.source).getName());
            labels[i] = SaveStore.when(b.name) + "\n" + Tx.s(R.string.game_files_size_device, b.files, SaveStore.size(b.bytes), b.device ? Tx.s(R.string.game_with_the_device_save) : "") + from;
        }
        labels[l.size()] = Tx.s(R.string.game_import_save_a_zip_or);
        new PadFocus.Builder(a).setTitle(l.isEmpty() ? Tx.s(R.string.game_no_backups_of_name, g.name) : Tx.s(R.string.game_restore_save_from, g.name))
                .setItems(labels, (d, w) -> {
                    if (w == l.size()) importPick(a, g);
                    else confirm(a, g, l.get(w).dir, SaveStore.when(l.get(w).name), null);
                })
                .setNegativeButton(Tx.s(R.string.common_cancel), null).show();
    }

    /** Import save…: a .zip or a folder, through the system picker */
    static void importPick(MainActivity a, Game g) {
        if (!ready(a, g, "import")) return;
        new PadFocus.Builder(a).setTitle(Tx.s(R.string.game_import_save_from, g.name))
                .setItems(new String[] {Tx.s(R.string.game_a_zip_from_back_up), Tx.s(R.string.game_a_save_folder)}, (d, w) -> {
                    pendingFor = g;
                    if (w == 0) {
                        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                        a.startActivityForResult(i, PICK_IMPORT_ZIP);
                    } else {
                        Toast.makeText(a, Tx.s(R.string.game_pick_the_save_folder_the), Toast.LENGTH_LONG).show();
                        a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), PICK_IMPORT_DIR);
                    }
                })
                .setNegativeButton(Tx.s(R.string.common_cancel), null).show();
    }

    /** MainActivity.onActivityResult: the documents of Back up saves (export) and Import save… */
    static boolean documentResult(MainActivity a, int request, Uri doc) {
        if (request != PICK_IMPORT_ZIP && request != PICK_IMPORT_DIR && request != CREATE_EXPORT) return false;
        Game g = pendingFor;
        pendingFor = null;
        if (g == null) return true;
        if (request == CREATE_EXPORT) exportTo(a, g, doc);
        else stage(a, g, doc, request == PICK_IMPORT_DIR);
        return true;
    }

    /** The picked zip unpacked (or folder copied) into a staging folder in app storage, then restored from (confirm); the staging folder goes afterwards */
    private static void stage(MainActivity a, Game g, Uri doc, boolean tree) {
        if (!ready(a, g, "import")) return;
        ContentResolver cr = a.getContentResolver();
        File base = new File(AppStorage.root(a), "save-import"), st = new File(base, stamp());
        run(a, g, Tx.s(R.string.game_reading_the_save), Tx.s(R.string.game_import_screen_changed), Tx.s(R.string.game_not_imported), () -> {
            SaveStore.deleteTree(base);   // an import left there when its question was cancelled
            if (tree) copyTree(cr, doc, new File(st, name(cr, DocumentsContract.buildDocumentUriUsingTree(doc, DocumentsContract.getTreeDocumentId(doc)), "save")));
            else try (InputStream in = cr.openInputStream(doc)) {
                if (in == null) throw new IOException("the zip cannot be opened");
                SaveZip.unpack(in, st);
            }
            List<File> several = SaveZip.backups(st, g.titleId);   // 3DECKER-NX: a folder of backups: the player picks one
            if (!several.isEmpty()) return SaveZip.ready(several);
            File from = SaveZip.importRoot(st);
            String app = Folders.saveId(a, g);
            if (!SaveZip.backupOf(from, Folders.save(a, g), app, g.titleId) && SaveZip.games(from, app, g.titleId) > 1) throw new IOException(SaveZip.GAMES);   // 3DECKER-NX: nothing here looks for this game's folder among them
            return from;
        }, (r, err) -> {
            if (err != null) {
                SaveStore.deleteTree(st);
                if (SaveZip.UPDATE_COPY.equals(err) || SaveZip.GAMES.equals(err)) {   // 3DECKER-NX: the saves of many games, not this one's
                    String say = S2Hooks.t(a, err).replaceFirst("\\{\\}", Folders.saveId(a, g)).replace("{}", "switch2");
                    Ui.explain(a, Tx.s(R.string.game_not_imported), say, String.valueOf(doc)).setPositiveButton(android.R.string.ok, null).show();
                    return;
                }
                Ui.explain(a, Tx.s(R.string.game_not_imported), SaveZip.SEVERAL.equals(err) ? S2Hooks.t(a, err) : tree ? Tx.s(R.string.game_folder_not_a_save) : Tx.s(R.string.game_zip_not_a_save), err + "\n" + doc).setPositiveButton(android.R.string.ok, null).show();
                return;
            }
            String what = tree ? Tx.s(R.string.game_the_picked_folder) : Tx.s(R.string.game_the_picked_zip);
            Runnable clean = () -> SaveStore.deleteTree(st);
            if (r instanceof List) {
                @SuppressWarnings("unchecked") List<File> list = (List<File>) r;
                String[] labels = new String[list.size()];
                for (int i = 0; i < labels.length; i++) labels[i] = SaveZip.backupLabel(list.get(i)) + (i == 0 ? " (" + S2Hooks.t(a, "newest") + ")" : "");
                boolean[] picked = {false};
                new PadFocus.Builder(a).setTitle(S2Hooks.t(a, "{} backups of {}. Import which?").replaceFirst("\\{\\}", String.valueOf(list.size())).replace("{}", g.name))
                        .setItems(labels, (d, w) -> { picked[0] = true; confirm(a, g, list.get(w), what + " (" + SaveZip.backupLabel(list.get(w)) + ")", clean); })
                        .setNegativeButton(Tx.s(R.string.common_cancel), null).setOnDismissListener(d -> { if (!picked[0]) clean.run(); }).show();
                return;
            }
            confirm(a, g, (File) r, what, clean);
        });
    }

    private static String name(ContentResolver cr, Uri u, String or) {
        try (Cursor c = cr.query(u, new String[] {DocumentsContract.Document.COLUMN_DISPLAY_NAME}, null, null, null)) {
            String n = c != null && c.moveToFirst() ? CopyPlan.safeName(c.getString(0)) : null;
            return n != null ? n : or;
        } catch (RuntimeException e) {
            return or;
        }
    }

    /** A picked folder's files copied through the provider into to (names checked: a name with a path separator is refused); at most SaveZip's limits */
    private static void copyTree(ContentResolver cr, Uri tree, File to) throws IOException {
        long[] left = {SaveZip.MAX_FILES, SaveZip.MAX_BYTES};
        copyTree(cr, tree, DocumentsContract.getTreeDocumentId(tree), to, left);
    }

    /** 3DECKER-NX: the size the provider gives for the row's file; 0 when it does not know it (none, 0, a negative one, or no such column): then nothing is compared */
    private static long size(Cursor c) {
        int i = c.getColumnIndex(DocumentsContract.Document.COLUMN_SIZE);
        return i < 0 || c.isNull(i) ? 0 : Math.max(0, c.getLong(i));
    }

    /** 3DECKER-NX: a provider still loading a folder (a cloud one), or that could not, lists only a part of it: never imported as the whole save. After Asterwake 6d982ff95 (Link-248) */
    private static void whole(Cursor c, String name) throws IOException {
        android.os.Bundle x = c.getExtras();
        if (x == null) return;
        String err = x.getString(DocumentsContract.EXTRA_ERROR);
        if (err != null) throw new IOException("cannot list all of " + name + ": " + err);
        if (x.getBoolean(DocumentsContract.EXTRA_LOADING)) throw new IOException(name + " is still loading: try again in a moment");
    }

    private static void copyTree(ContentResolver cr, Uri tree, String doc, File to, long[] left) throws IOException {
        if (!to.isDirectory() && !to.mkdirs()) throw new IOException("cannot make " + to);
        String[] cols = {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE, DocumentsContract.Document.COLUMN_SIZE};
        try (Cursor c = cr.query(DocumentsContract.buildChildDocumentsUriUsingTree(tree, doc), cols, null, null, null)) {
            if (c == null) throw new IOException("cannot list " + to.getName());
            whole(c, to.getName());
            byte[] buf = new byte[1 << 16];
            while (c.moveToNext()) {
                String n = CopyPlan.safeName(c.getString(1));
                if (n == null) throw new IOException("a file in " + to.getName() + " has a name the app cannot use: " + c.getString(1));
                File f = new File(to, n);
                if (DocumentsContract.Document.MIME_TYPE_DIR.equals(c.getString(2))) { copyTree(cr, tree, c.getString(0), f, left); continue; }
                if (--left[0] < 0) throw new IOException("the folder has more than " + SaveZip.MAX_FILES + " files: it is not a save");
                if (f.exists()) throw new IOException("the folder has " + n + " twice");
                long got = 0;
                try (InputStream in = cr.openInputStream(DocumentsContract.buildDocumentUriUsingTree(tree, c.getString(0))); OutputStream o = new FileOutputStream(f)) {
                    if (in == null) throw new IOException("cannot open " + n);
                    for (int k; (k = in.read(buf)) > 0; ) {
                        if ((left[1] -= k) < 0) throw new IOException("the folder holds more than " + (SaveZip.MAX_BYTES >> 30) + Tx.s(R.string.game_gib_it_is_not_a));
                        o.write(buf, 0, k);
                        got += k;
                    }
                }
                long said = size(c);
                if (got < said) throw new IOException(n + " was read only in part (" + got + " of " + said + " bytes)");
            }
        }
    }

    private static void confirm(MainActivity a, Game g, File from, String what, Runnable after) {
        File save = Folders.userSave(a, g);
        String why = SaveStore.refuseSource(from, save);
        if (why != null) { if (after != null) after.run(); a.error(Tx.s(R.string.err_not_restored, why)); return; }
        String st = stamp();
        File to = target(a, g);
        Ui.confirmDanger(a, Tx.s(R.string.game_restore_save_question, g.name), Tx.s(R.string.game_restore_save_message, what, save.toString(), new File(to, st + SaveStore.BEFORE_RESTORE).toString()),
                Tx.s(R.string.game_restore), () -> {
                    if (!ready(a, g, "restore")) { if (after != null) after.run(); return; }
                    run(a, g, Tx.s(R.string.game_restoring_save, g.name), Tx.s(R.string.game_save_restored), Tx.s(R.string.game_not_restored), () -> SaveStore.restore(from, save, to, st), (r, err) -> {
                        if (after != null) after.run();
                        if (err != null) {
                            Ui.explain(a, Tx.s(R.string.game_not_restored), SaveStore.pending(save) ? Tx.s(R.string.game_save_as_it_was_but_swap) : Tx.s(R.string.game_save_as_it_was), err + "\nSave: " + save).setPositiveButton(android.R.string.ok, null).show();
                            return;
                        }
                        SaveStore.Restored x = (SaveStore.Restored) r;
                        Toast.makeText(a, Tx.s(R.string.game_restored_files, x.now.files, SaveStore.size(x.now.bytes), x.parts.contains(SaveStore.DEVICE) ? Tx.s(R.string.game_with_the_device_save) : "")
                                + (x.before != null ? Tx.s(R.string.game_the_old_save_is_in, x.before.dir.toString()) : ""),
                                Toast.LENGTH_LONG).show();
                    });
                });
    }
}
