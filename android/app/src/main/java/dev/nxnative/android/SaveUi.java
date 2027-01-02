package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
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
 * A game's Back up saves / Restore saves… / Import save… (its Manage sheet), over SaveStore. The save folder is the one the game's next start uses (Folders.save:
 * the app's saves/&lt;id&gt;, the old default beside the game until it is copied in, or the picked one). Each refuses while a game runs (the :game process is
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
public final class SaveUi {
    static final int PICK_IMPORT_ZIP = 30, PICK_IMPORT_DIR = 31, CREATE_EXPORT = 32;
    private static final Set<String> busy = new HashSet<>();
    private static Game pendingFor;

    private SaveUi() {}

    /** Whether a save operation of this game is running (MainActivity.launch waits) */
    static synchronized boolean busy(String titleId) { return busy.contains(titleId); }

    static synchronized boolean take(String titleId) { return busy.add(titleId); }

    static synchronized void give(String titleId) { busy.remove(titleId); }

    /**
     * Whether the game of this save runs now: its process holds the save's lock (GameActivity takes &lt;save&gt;.lock before the save is used and keeps it while the
     * process lives, and the kernel lets it go when the process ends, also after a crash). A :game process left idle, or another game's, does not count.
     * 3DECKER-NX: nor does a backup or restore of this app, an automatic one too (SaveStore.heldHere): it holds the same lock
     */
    public static boolean gameRunning(Context c, Game g) { File save = Folders.save(c, g); return !SaveStore.heldHere(save) && SaveStore.inUse(save); }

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
        return SaveZip.export(s, AppStorage.root(c), dev.nxnative.android.Compat.allFiles() && SaveZip.writable(s));
    }

    /** Where backups go and where a restore's automatic backup goes: the shared folder, or the app's own when the backup is exported */
    static File target(Context c, Game g) { return exports(c, g) ? appBackups(c, g) : backups(g); }

    /** The Manage sheet's line under Back up saves */
    static String backupLine(Context c, Game g) { return exports(c, g) ? "As a .zip, to a place you pick" : "To " + backups(g); }

    static boolean ready(MainActivity a, Game g, String what) {   // PEANUTS: not private (UserSaves.copy)
        File save = UserSaves.save(a, g);   // PEANUTS: the picked user's save (UserSaves), the game's own save folder for the first user
        if (!UserSaves.ready(a, g, what)) return false;   // PEANUTS: a removed user's save is not restored or imported into
        if (save != null && !CopyPlan.inApp(AppStorage.root(a), save.getPath()) && a.needAccess()) return false;   // a save folder on shared storage (picked in Folders)
        if (copying(a, g)) { a.error("A save backup or restore of " + g.name + " is still working."); return false; }
        if (gameRunning(a, g)) { a.error(g.name + " is running (it holds its save): stop it first (its in-game panel › Stop the game), then " + what + ". The game may be writing its save."); return false; }
        return true;
    }

    /** Runs work off the main thread with a wait dialog; done gets null or the error */
    static void run(MainActivity a, Game g, String wait, String said, String failed, Work work, Done done) {   // 3DECKER-NX: said, failed: the result in a few words when the screen is gone
          // PEANUTS: not private (UserSaves.copy)
        if (!take(g.titleId)) return;
        AlertDialog w = new dev.peanuts.ui.Sheet(a).setMessage(wait).setCancelable(false).show();
        new Thread(() -> {
            String err = null;
            Object r = null;
            try { r = work.run(); } catch (IOException | RuntimeException e) { err = e.getMessage() != null ? e.getMessage() : e.toString(); }   // 3DECKER-NX: an exception without a message is not a success
            String fe = err;
            Object fr = r;
            a.runOnUiThread(() -> {
                give(g.titleId);
                if (closed(a, w)) {   // 3DECKER-NX: the screen was rebuilt meanwhile (a fold): done's sheets cannot show on the old one
                    dev.peanuts.ui.Toasts.makeText(a.getApplicationContext(), fe == null ? said : dev.peanuts.ui.Lang.any(a, failed) + ": " + fe, Toast.LENGTH_LONG).show();
                    return;
                }
                done.done(fr, fe);
                UserSaves.changed(a, g);   // PEANUTS: the Saves tab's user cards again (their sizes)
            });
        }, "nx-save").start();
    }

    /**
     * 3DECKER-NX: the wait dialog closed, and whether its screen is gone. A phone folded during a backup or a restore rebuilds MainActivity: Android has then
     * taken the old one's dialog away, so dismiss() throws, and no sheet can be shown on it
     */
    static boolean closed(Activity a, AlertDialog w) {
        try { if (w.isShowing()) w.dismiss(); } catch (IllegalArgumentException e) { /* taken away with its screen */ }
        return a.isFinishing() || a.isDestroyed();
    }

    interface Work { Object run() throws IOException; }
    interface Done { void done(Object result, String error); }

    /** Whether the save, or the device save beside it, has a file: empty folders are no save */
    private static boolean hasSave(File save) {
        try {
            for (File p : SaveStore.parts(save).values()) if (SaveStore.holdsFiles(p)) return true;
            return false;
        } catch (java.io.IOException e) { return true; }   // cannot be read: not "no save"; what is done with it says so
    }

    /** 3DECKER-NX: for a game of a collection that plays the collection's save (no folder of its own): what a restore or a delete does to the other games, else "" */
    private static String shared(Context c, Game g) {
        return !Folders.collectionSave(c, g) ? "" : " " + dev.peanuts.ui.Lang.any(c, "The other games of the collection keep their progress in this same save.");
    }

    static void backup(MainActivity a, Game g) {
        if (!ready(a, g, "back up")) return;
        File save = UserSaves.save(a, g);   // PEANUTS: the picked user's save
        if (!hasSave(save)) { a.error(UserSaves.noSave(a, g) + " yet: nothing to back up."); return; }   // PEANUTS: UserSaves.noSave (upstream: g.name + " has no save")
        if (exports(a, g)) {   // the picker first: the backup is made when the user has said where its zip goes
            pendingFor = g;
            Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/zip")
                    .putExtra(Intent.EXTRA_TITLE, UserSaves.zipName(a, g, stamp()));   // PEANUTS: the user's name in it (upstream: SaveZip.zipName(g.titleId, stamp()))
            dev.peanuts.ui.Toasts.makeText(a, "Pick where the backup goes (a .zip)", Toast.LENGTH_LONG).show();
            a.startActivityForResult(i, CREATE_EXPORT);
            return;
        }
        File to = backups(g);
        run(a, g, "Backing up " + UserSaves.saveOf(a, g, "save") + "…", "Saves backed up", "No backup made", () -> UserSaves.locked(a, g, save, () -> SaveStore.backup(save, to, stamp())), (r, err) -> {   // PEANUTS: whose; the game's lock for another user's
            if (err != null) { Ui.explain(a, "No backup made", "The save could not be backed up. It was only read, never changed.", err + "\nSave: " + save).setPositiveButton("OK", null).show(); return; }
            SaveStore.Backup b = (SaveStore.Backup) r;
            Ui.explain(a, "Saves backed up", b.files + " files, " + SaveStore.size(b.bytes) + (b.device ? ", with the device save" : "") + ", checked file by file. "
                    + "The app never deletes a backup.", b.dir.getPath()).setPositiveButton("OK", null).show();
        });
    }

    // PEANUTS begin: Delete save data (the game page's Saves tab). The save is backed up first, checked, where Back up saves puts its copies (or in app
    // storage when backups go out as a .zip), so Restore saves can bring it back; then every file of the save's parts is deleted and the game starts as new.
    // With users it is the picked user's save (UserSaves, #422); the device save, every user's, stays then
    static void delete(MainActivity a, Game g) {
        if (!ready(a, g, "delete the save")) return;
        File save = UserSaves.save(a, g);   // the picked user's save (UserSaves)
        boolean keepDevice = save != null && UserSaves.several(a, g) && SaveStore.hasFiles(SaveStore.device(save));   // with users the device save is every user's: it stays
        if (save == null || !(keepDevice ? SaveStore.hasFiles(save) : hasSave(save))) { a.error(UserSaves.noSave(a, g) + ": nothing to delete."); return; }
        String st = stamp();
        File to = target(a, g);
        String whom = UserSaves.forWhom(a, g);   // taken now: a removed user's save, once deleted, is no longer on the tab
        Ui.confirmDanger(a, "Delete " + UserSaves.saveOf(a, g, "save data") + "?", (UserSaves.removed(a, g) ? "" : "The game starts from the beginning" + whom + " the next time. ") + "The save is backed up first (checked), so "
                + "Restore saves can bring it back. No backup is deleted." + UserSaves.deleteNote(a, g)
                + (keepDevice ? " The game's device save, which every user shares, stays as it is." : "") + shared(a, g)
                + "\n\nSave: " + save + "\nBackup of it: " + new File(to, st),
                "Delete", () -> {
                    if (!ready(a, g, "delete the save")) return;
                    run(a, g, "Backing up, then deleting " + UserSaves.saveOf(a, g, "save") + "…", "Save data deleted", "Save not deleted", () -> UserSaves.locked(a, g, save, () -> {
                        SaveStore.Backup b = SaveStore.backup(save, to, st);
                        try (SaveStore.Lock l = SaveStore.lock(save)) {   // the save's lock again for the delete (a game started since the backup holds it: nothing is deleted then)
                            for (java.util.Map.Entry<String, File> part : SaveStore.parts(save).entrySet()) {
                                if (keepDevice && part.getKey().equals(SaveStore.DEVICE)) continue;
                                File[] kids = part.getValue().listFiles(); if (kids != null) for (File k : kids) wipe(k);
                            }
                        }
                        return b;
                    }), (r, err) -> {
                        if (err != null) {
                            Ui.explain(a, "Save not deleted", r == null && !hasSave(save) ? "The save is gone, but something went wrong at the end." : "Something went wrong. What is left of the save is as it was; "
                                    + "if a backup was made it is in Restore saves.", err + "\nSave: " + save).setPositiveButton("OK", null).show();
                            return;
                        }
                        SaveStore.Backup b = (SaveStore.Backup) r;
                        Ui.explain(a, "Save data deleted", g.name + " starts from the beginning" + whom + ". The old save (" + b.files + " files, " + SaveStore.size(b.bytes)
                                + ") is in Restore saves.", b.dir.getPath()).setPositiveButton("OK", null).show();
                    });
                });
    }

    private static void wipe(File f) throws IOException {
        File[] kids = f.listFiles();
        if (kids != null) for (File k : kids) wipe(k);
        if (!f.delete() && f.exists()) throw new IOException("could not delete " + f);
    }
    // PEANUTS end

    /** The backup made in app storage, then written as a zip to the picked document, read back and checked */
    private static void exportTo(MainActivity a, Game g, Uri doc) {
        if (!ready(a, g, "back up")) return;
        File save = UserSaves.save(a, g);   // PEANUTS: the picked user's save
        ContentResolver cr = a.getContentResolver();
        run(a, g, "Backing up " + UserSaves.saveOf(a, g, "save") + "…", "Saves backed up", "Backup not exported", () -> {   // PEANUTS: whose
            SaveStore.Backup b = (SaveStore.Backup) UserSaves.locked(a, g, save, () -> SaveStore.backup(save, appBackups(a, g), stamp()));   // PEANUTS: the game's lock for another user's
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
                Ui.explain(a, "Backup not exported", "The zip could not be written or did not check out. The save was only read, never changed.", err + "\nZip: " + doc)
                        .setPositiveButton("OK", null).show();
                return;
            }
            SaveStore.Backup b = (SaveStore.Backup) r;
            Ui.explain(a, "Saves backed up", b.files + " files, " + SaveStore.size(b.bytes) + (b.device ? ", with the device save" : "") + ", in the zip you picked, checked "
                    + "file by file. Import save… brings it back. A copy stays in the app (Restore saves lists it).", "Zip: " + doc + "\nIn the app: " + b.dir)
                    .setPositiveButton("OK", null).show();
        });
    }

    /** Restore saves…: the backups the app can see (the shared folder's with All files access, the app's own), newest first, and Import save… */
    static void restoreList(MainActivity a, Game g) {
        if (!ready(a, g, "restore")) return;
        List<SaveStore.Backup> l = new ArrayList<>();
        if (dev.nxnative.android.Compat.allFiles()) l.addAll(SaveStore.list(backups(g)));
        if (!SaveStore.same(appBackups(a, g), backups(g))) l.addAll(SaveStore.list(appBackups(a, g)));
        String app = Folders.saveId(a, g);   // 3DECKER-NX: a game of a collection: the backups under its application's title ID too (GameActivity.beforeNewBuild, the other games' cards)
        if (!app.equals(g.titleId)) {
            File shared = Prefs.backupsDir(new File(g.gameDir), app), own = SaveZip.appBackups(AppStorage.root(a), app);
            if (dev.nxnative.android.Compat.allFiles()) l.addAll(SaveStore.list(shared));
            if (!SaveStore.same(own, shared)) l.addAll(SaveStore.list(own));
        }
        l.sort(UserSaves.order(a, g));   // PEANUTS: the picked user's backups first, each part newest first (upstream: newest first)
        String[] labels = new String[l.size() + 1];
        for (int i = 0; i < l.size(); i++) {
            SaveStore.Backup b = l.get(i);
            String from = b.source.isEmpty() ? "" : "\nfrom " + new File(b.source).getParentFile().getName() + "/" + new File(b.source).getName();
            labels[i] = UserSaves.label(a, g, b) + SaveStore.when(b.name) + "\n" + b.files + " files, " + SaveStore.size(b.bytes) + (b.device ? " (with the device save)" : "") + from;   // PEANUTS: whose save it is (UserSaves.label)
        }
        labels[l.size()] = "Import save… (a .zip or a folder)";
        new dev.peanuts.ui.Sheet(a).setTitle(l.isEmpty() ? "No backups of " + g.name + " here yet" : "Restore " + UserSaves.saveOf(a, g, "save") + " from")   // PEANUTS: whose
                .setItems(labels, (d, w) -> {
                    if (w == l.size()) importPick(a, g);
                    else confirm(a, g, l.get(w).dir, SaveStore.when(l.get(w).name), null);
                })
                .setNegativeButton("Cancel", null).show();
    }

    /** Import save…: a .zip or a folder, through the system picker */
    static void importPick(MainActivity a, Game g) {
        if (!ready(a, g, "import")) return;
        new dev.peanuts.ui.Sheet(a).setTitle("Import " + UserSaves.saveOf(a, g, "save") + " from")   // PEANUTS: whose
                .setItems(new String[] {"A .zip (from Back up saves, or a zipped save folder)", "A save folder"}, (d, w) -> {
                    pendingFor = g;
                    if (w == 0) {
                        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                        a.startActivityForResult(i, PICK_IMPORT_ZIP);
                    } else {
                        dev.peanuts.ui.Toasts.makeText(a, "Pick the save folder (the one that holds the save's files)", Toast.LENGTH_LONG).show();
                        a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), PICK_IMPORT_DIR);
                    }
                })
                .setNegativeButton("Cancel", null).show();
    }

    /** MainActivity.onActivityResult: the documents of Back up saves (export) and Import save… */
    static boolean documentResult(MainActivity a, int request, Uri doc) {
        if (request != PICK_IMPORT_ZIP && request != PICK_IMPORT_DIR && request != CREATE_EXPORT) return false;
        Game g = pendingFor;
        pendingFor = null;
        if (g == null) { forgotten(a, request == CREATE_EXPORT ? doc : null); return true; }
        if (request == CREATE_EXPORT) exportTo(a, g, doc);
        else stage(a, g, doc, request == PICK_IMPORT_DIR);
        return true;
    }

    /**
     * 3DECKER-NX: Android closed the app while its file picker was open, so what the picked place was for is gone. An empty file the picker just made
     * (created; null: none) is deleted, or it looks like a backup; the player is told to do it again
     */
    static void forgotten(MainActivity a, Uri created) {
        if (created != null) new Thread(() -> {
            try { DocumentsContract.deleteDocument(a.getContentResolver(), created); }
            catch (IOException | RuntimeException e) { android.util.Log.w("nxsave", "the empty picked file stays: " + e); }
        }, "nx-save-empty").start();
        a.error("Android closed the app while you were picking the place, so nothing was done. Try again.");
    }

    /** The picked zip unpacked (or folder copied) into a staging folder in app storage, then restored from (confirm); the staging folder goes afterwards */
    private static void stage(MainActivity a, Game g, Uri doc, boolean tree) {
        if (!ready(a, g, "import")) return;
        ContentResolver cr = a.getContentResolver();
        File base = new File(AppStorage.root(a), "save-import"), st = new File(base, stamp());
        run(a, g, "Reading the save…", "The save was not imported because the screen changed. Import it again.", "Not imported", () -> {
            SaveStore.deleteTree(base);   // an import left there when its question was cancelled
            if (tree) emulatorCopy(cr, doc, new File(st, name(cr, DocumentsContract.buildDocumentUriUsingTree(doc, DocumentsContract.getTreeDocumentId(doc)), "save")), g.titleId, Folders.saveId(a, g));   // PEANUTS: of an emulator's tree, this game's folders alone (#375)
            else try (InputStream in = cr.openInputStream(doc)) {
                if (in == null) throw new IOException("the zip cannot be opened");
                SaveZip.unpack(in, st);
            }
            if (SaveZip.pack(st)) return PACK;   // 3DECKER: a game pack, never restored as a save
            String app = Folders.saveId(a, g);   // 3DECKER-NX: a game of a collection: the console and other apps name its save after the application
            List<File> several = SaveZip.backups(st, g.titleId);
            if (several.isEmpty() && !app.equals(g.titleId)) several = SaveZip.backups(st, app);   // 3DECKER: a folder of backups (Back up saves of Peanuts Native): the player picks one
            if (!several.isEmpty()) return SaveZip.ready(several);
            return SaveZip.importRoot(st);
        }, (r, err) -> {
            if (err != null) {
                SaveStore.deleteTree(st);
                if (SaveZip.UPDATE_COPY.equals(err)) {   // 3DECKER-NX: every game's saves, not this one's
                    Ui.explain(a, "Not imported", dev.peanuts.ui.Lang.format(a, err, Folders.saveId(a, g), "switch"), String.valueOf(doc)).setPositiveButton("OK", null).show();
                    return;
                }
                Ui.explain(a, "Not imported", SaveZip.SEVERAL.equals(err) ? dev.peanuts.ui.Lang.any(a, err) : "That " + (tree ? "folder" : "zip") + " could not be read as a save. Nothing was changed.", err + "\n" + doc).setPositiveButton("OK", null).show();
                return;
            }
            String what = tree ? "the picked folder" : "the picked zip";
            Runnable clean = () -> SaveStore.deleteTree(st);
            // 3DECKER begin
            if (r == PACK) {
                clean.run();
                Ui.explain(a, "That is a game pack, not a save", "The " + (tree ? "folder" : "zip") + " holds the prepared game (Export pack…), not a save. "
                        + "Nothing was changed.\n\nTo use the pack: the game's Pack › Import pack…\nTo bring a save from another Switch 1 app: there, the game's Saves › "
                        + "Back up saves, then here Import save › A save folder, and pick save-backups › " + g.titleId + " in your games folder.", null)
                        .setPositiveButton("OK", null).show();
                return;
            }
            if (r instanceof List) {
                @SuppressWarnings("unchecked") List<File> list = (List<File>) r;
                String[] labels = new String[list.size()];
                for (int i = 0; i < labels.length; i++) labels[i] = SaveZip.backupLabel(list.get(i)) + (i == 0 ? " (newest)" : "");
                boolean[] picked = {false};
                new dev.peanuts.ui.Sheet(a).setTitle(list.size() + " backups of " + g.name + ". Import which?")
                        .setItems(labels, (d, w) -> { picked[0] = true; emulator(a, g, list.get(w), "the backup of " + labels[w] + " in " + what, clean); })
                        .setNegativeButton("Cancel", null).setOnDismissListener(d -> { if (!picked[0]) clean.run(); }).show();
                return;
            }
            // 3DECKER end
            emulator(a, g, (File) r, what, clean);   // PEANUTS: this game's save inside an emulator's save folder (#375)
        });
    }
    private static final Object PACK = new Object();   // 3DECKER: stage's answer for a game pack

    // PEANUTS begin: Import save… from a Switch emulator's save folder (issue #375, EmulatorSave). The picked folder (or zip) may be the emulator's tree of every
    // game and user, not one save: this game's folder inside it is what is restored from, the player picking the user when several have one. A folder of other
    // games alone is refused, where it was restored as it is and the game then found no save.
    // The picked folder listed where it is (EmulatorSave.scan: no file is read), then copied: whole when it may be the save itself, as before; of an emulator's
    // tree only this game's folders, the folders on the way and the other games' made empty, so the copy says what the tree would (EmulatorSave.look, refuse)
    // without the other games' saves and the firmware being copied into the app.
    static final class DocNode implements EmulatorSave.Node {
        final ContentResolver cr; final Uri tree; final String doc, name; final boolean dir;
        DocNode(ContentResolver cr, Uri tree, String doc, String name, boolean dir) { this.cr = cr; this.tree = tree; this.doc = doc; this.name = name; this.dir = dir; }
        @Override public String name() { return name; }
        @Override public boolean dir() { return dir; }
        @Override public List<DocNode> children() throws IOException {
            List<DocNode> out = new ArrayList<>();
            String[] cols = {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE};
            try (Cursor c = cr.query(DocumentsContract.buildChildDocumentsUriUsingTree(tree, doc), cols, null, null, null)) {
                if (c == null) throw new IOException("cannot list " + name);
                whole(c, name);
                while (c.moveToNext()) out.add(new DocNode(cr, tree, c.getString(0), c.getString(1) == null ? "" : c.getString(1), DocumentsContract.Document.MIME_TYPE_DIR.equals(c.getString(2))));
            } catch (RuntimeException e) {
                throw new IOException("cannot list " + name + ": " + e);
            }
            return out;
        }
    }

    private static void emulatorCopy(ContentResolver cr, Uri tree, File to, String titleId, String app) throws IOException {
        DocNode root = new DocNode(cr, tree, DocumentsContract.getTreeDocumentId(tree), to.getName(), true);
        EmulatorSave.Scan s = EmulatorSave.scan(root, app);   // 3DECKER-NX: the application's folder first (a game of a collection), else the card's own (this app's export up to 1.8.2)
        if (s.found.isEmpty() && !app.equals(titleId)) { EmulatorSave.Scan own = EmulatorSave.scan(root, titleId); if (!own.found.isEmpty()) s = own; }
        if (!s.narrow()) { copyTree(cr, tree, to); return; }
        if (!to.isDirectory() && !to.mkdirs()) throw new IOException("cannot make " + to);
        List<List<EmulatorSave.Node>> empty = new ArrayList<>(s.ways);
        empty.addAll(s.others);
        for (List<EmulatorSave.Node> p : empty) { File d = under(to, p); if (!d.isDirectory() && !d.mkdirs()) throw new IOException("cannot make " + d); }
        long[] left = {SaveZip.MAX_FILES, SaveZip.MAX_BYTES};
        for (List<EmulatorSave.Node> p : s.found) copyTree(cr, tree, ((DocNode) p.get(p.size() - 1)).doc, under(to, p), left);
    }

    private static File under(File to, List<EmulatorSave.Node> path) throws IOException {
        File f = to;
        for (EmulatorSave.Node n : path) {
            String safe = CopyPlan.safeName(n.name());
            if (safe == null) throw new IOException("a folder in " + f.getName() + " has a name the app cannot use: " + n.name());
            f = new File(f, safe);
        }
        return f;
    }

    private static void emulator(MainActivity a, Game g, File from, String what, Runnable after) {
        String app = Folders.saveId(a, g);
        if (SaveZip.backupOf(from, Folders.save(a, g), app, g.titleId)) { confirm(a, g, from, what, after); return; }   // 3DECKER-NX: this game's own backup, whatever folders its save has
        EmulatorSave.Look at = EmulatorSave.look(from, app);
        if (at.found.isEmpty() && !app.equals(g.titleId)) { EmulatorSave.Look own = EmulatorSave.look(from, g.titleId); if (!own.found.isEmpty()) at = own; }   // 3DECKER-NX: as emulatorCopy
        EmulatorSave.Look look = at;
        String why = EmulatorSave.refuse(from, look, app);
        if (why != null) {
            after.run();
            Ui.explain(a, "Not imported", "That is not the save of " + g.name + ". Nothing was changed.", why).setPositiveButton("OK", null).show();
            return;
        }
        if (look.found.isEmpty() && SaveZip.games(from, app, g.titleId) > 1) {   // 3DECKER-NX: other games' saves with a file beside them, or under folders no emulator has (one with this game's found goes on below)
            after.run();
            Ui.explain(a, "Not imported", dev.peanuts.ui.Lang.format(a, SaveZip.GAMES, app), null).setPositiveButton("OK", null).show();
            return;
        }
        if (look.found.isEmpty()) { confirm(a, g, from, what, after); return; }
        if (look.found.size() == 1) { confirm(a, g, look.found.get(0).dir, "the save of " + g.name + " found in " + what, after); return; }
        String[] labels = new String[look.found.size()];
        for (int i = 0; i < labels.length; i++) labels[i] = EmulatorSave.label(look.found.get(i));
        boolean[] picked = {false};
        new dev.peanuts.ui.Sheet(a).setTitle(look.found.size() + " users have a save of " + g.name + ". Import which?")
                .setItems(labels, (d, w) -> { picked[0] = true; confirm(a, g, look.found.get(w).dir, "the save of " + g.name + " found in " + what, after); })
                .setNegativeButton("Cancel", null).setOnDismissListener(d -> { if (!picked[0]) after.run(); }).show();
    }
    // PEANUTS end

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

    static void copyTree(ContentResolver cr, Uri tree, String doc, File to, long[] left) throws IOException {
        if (!to.isDirectory() && !to.mkdirs()) throw new IOException("cannot make " + to);
        String[] cols = {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE,
                         DocumentsContract.Document.COLUMN_LAST_MODIFIED, DocumentsContract.Document.COLUMN_SIZE};   // PEANUTS: a file keeps its time, which tells one user's save from another's (EmulatorSave.label)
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
                        if ((left[1] -= k) < 0) throw new IOException("the folder holds more than " + (SaveZip.MAX_BYTES >> 30) + " GiB: it is not a save");
                        o.write(buf, 0, k);
                        got += k;
                    }
                }
                long said = size(c);
                if (got < said) throw new IOException(n + " was read only in part (" + got + " of " + said + " bytes), so nothing is imported: try again");
                if (!c.isNull(3) && c.getLong(3) > 0) f.setLastModified(c.getLong(3));   // PEANUTS: the file's own time (EmulatorSave.label)
            }
        }
    }

    private static void confirm(MainActivity a, Game g, File from, String what, Runnable after) {
        File save = UserSaves.save(a, g);   // PEANUTS: the picked user's save
        String why = SaveStore.refuseSource(from, save);
        if (why != null) { if (after != null) after.run(); a.error("Not restored: " + why + "."); return; }
        String st = stamp();
        File to = target(a, g);
        Ui.confirmDanger(a, "Restore " + UserSaves.saveOf(a, g, "save") + "?", UserSaves.yours(a, g) + " is replaced with " + what + ". It is backed up first (checked), so Restore "   // PEANUTS: whose
                + "saves… can undo this. No backup is deleted." + UserSaves.restoreNote(a, g, from) + shared(a, g) + "\n\nSave: " + save + "\nBackup of it: " + new File(to, st + SaveStore.BEFORE_RESTORE),   // PEANUTS: restoreNote
                "Restore", () -> {
                    if (!ready(a, g, "restore")) { if (after != null) after.run(); return; }
                    run(a, g, "Restoring " + UserSaves.saveOf(a, g, "save") + "…", "Save restored", "Not restored", () -> UserSaves.locked(a, g, save, () -> SaveStore.restore(from, save, to, st)), (r, err) -> {   // PEANUTS: whose; the game's lock for another user's
                        if (after != null) after.run();
                        if (err != null) {
                            Ui.explain(a, "Not restored", "The save is as it was" + (SaveStore.pending(save) ? ", but for a swap that finishes at the next backup, restore or game start" : "")
                                    + ".", err + "\nSave: " + save).setPositiveButton("OK", null).show();
                            return;
                        }
                        SaveStore.Restored x = (SaveStore.Restored) r;
                        dev.peanuts.ui.Toasts.makeText(a, "Restored " + x.now.files + " files (" + SaveStore.size(x.now.bytes) + (x.parts.contains(SaveStore.DEVICE) ? ", with the device save" : "") + ")"
                                + (x.before != null ? "; the old save is in " + x.before.dir : ""),
                                Toast.LENGTH_LONG).show();
                    });
                });
    }
}
