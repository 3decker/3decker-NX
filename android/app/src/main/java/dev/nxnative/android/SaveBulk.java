package dev.nxnative.android;
// 3DECKER-NX: new file. Settings › Library › Saves › Saves of every game: where the saves are, Export all saves (one .zip in an emulator's nand layout,
// nand/user/save/0000000000000000/<user>/<title ID>/, so Import save of a game, this page's import, or Eden, yuzu, Citron and Sudachi read it back), and Import
// from another emulator: the player picks the emulator's save folder once (or its nand folder, or a user's folder) and the app finds the save of every game
// in the library there (EmulatorSave.all: only the listing is read), copies those games' folders alone into app storage, and offers each one; each game's
// current save is backed up first (SaveStore.restore), as a game's own Import save does. Ryujinx keeps its saves by index (bis/user/save/<index>/0, matched
// through imkvdb.arc), which is not read here: a Ryujinx save goes in one game at a time, through the game's Import save with that game's folder picked.

import android.app.AlertDialog;
import android.content.ContentResolver;
import android.content.Intent;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.widget.Toast;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

final class SaveBulk {
    static final int PICK_EMULATOR = 33, CREATE_ALL = 34;
    /** The emulator layout's folders above a user's: what Export all saves writes and what EmulatorSave.way knows */
    static final String NAND = "nand/user/save/0000000000000000/";
    private static final String DEVICE_USER = "00000000000000000000000000000000";

    private SaveBulk() {}

    /** The library's games, one per title ID (two dumps of a game share its save) */
    static List<Game> games(MainActivity a) {
        Map<String, Game> m = new LinkedHashMap<>();
        for (Game g : Game.load(a)) m.putIfAbsent(g.titleId.toUpperCase(Locale.ROOT), g);
        return new ArrayList<>(m.values());
    }

    /** The settings row's sheet */
    static void sheet(MainActivity a) {
        List<Game> games = games(a);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        java.util.Set<String> where = new java.util.LinkedHashSet<>();
        StringBuilder each = new StringBuilder();
        for (Game g : games) {
            File s = Folders.save(a, g);
            if (s == null) continue;
            where.add(s.getParent());
            each.append(g.name).append(": ").append(s).append('\n');
        }
        if (games.isEmpty()) box.text("No games yet. Each game you add keeps its save in a folder of its own, named after its title ID.");
        else if (where.size() == 1) box.text("Each game's save is a folder named after its title ID, in:\n" + where.iterator().next());
        else box.text("Each game's save is a folder named after its title ID. Where each one is:\n" + each.toString().trim());
        box.note("A game's own Saves tab backs up, restores or imports that game's save. Settings › Library › Saves folder moves every save to a folder you pick.");
        AlertDialog[] d = {null};
        box.row(new Ui.Setting(a, "📦", "Export all saves", v -> { d[0].dismiss(); exportPick(a); })
                .value("One .zip with every game's save, in a place you pick").chevron(a).view);
        box.row(new Ui.Setting(a, "📥", "Import from another emulator", v -> { d[0].dismiss(); importPick(a); })
                .value("Another Switch 1 emulator: pick its save folder (nand › user › save), and the app finds your games' saves").chevron(a).view);
        box.row(new Ui.Setting(a, "🛟", "Backups before updates", v -> { d[0].dismiss(); UpdateSavesUi.sheet(a); })
                .value("Your saves are copied before each in-app update").chevron(a).view);   // UpdateSavesUi
        d[0] = Ui.sheet(a, "Saves of every game", box).setNegativeButton("Close", null).show();
    }

    /** MainActivity.onActivityResult */
    static boolean documentResult(MainActivity a, int request, Uri doc) {
        if (request == PICK_EMULATOR) { scan(a, doc); return true; }
        if (request == CREATE_ALL) { export(a, doc); return true; }
        if (request == UpdateSavesUi.CREATE_COPY) { UpdateSavesUi.copy(a, doc); return true; }
        return false;
    }

    // ---- Export all saves ----

    static void exportPick(MainActivity a) {
        if (games(a).isEmpty()) { a.error("No games yet, so no saves to export."); return; }
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/zip")
                .putExtra(Intent.EXTRA_TITLE, "saves-" + SaveUi.stamp() + ".zip");
        dev.peanuts.ui.Toasts.makeText(a, "Pick where the .zip of every save goes", Toast.LENGTH_LONG).show();
        a.startActivityForResult(i, CREATE_ALL);
    }

    private static void export(MainActivity a, Uri doc) {
        List<Game> games = games(a);
        ContentResolver cr = a.getContentResolver();
        AlertDialog w = new dev.peanuts.ui.Sheet(a).setMessage("Exporting every save").setCancelable(false).show();
        new Thread(() -> {
            List<String> done = new ArrayList<>(), skipped = new ArrayList<>();
            long[] fb = new long[2];
            String err = null;
            try (OutputStream o = cr.openOutputStream(doc, "wt")) {
                if (o == null) throw new IOException("the picked place gave nothing to write to");
                ZipOutputStream z = new ZipOutputStream(o);
                byte[] buf = new byte[1 << 16];
                java.util.Set<String> bases = new java.util.HashSet<>(), named = new java.util.HashSet<>();   // 3DECKER-NX: the games of a collection share one save: once, under the application's ID
                for (Game g : games) {
                    File base = Folders.save(a, g);
                    if (base == null) continue;
                    if (bases.contains(SaveStore.canon(base))) { done.add(g.name); continue; }
                    if (SaveUi.copying(a, g)) { skipped.add(g.name + ": a backup or restore of it is working"); continue; }
                    List<UserSaves.Who> who = UserSaves.who(a, g);
                    boolean any = SaveStore.hasFiles(SaveStore.device(base));
                    for (UserSaves.Who u : who) any |= SaveStore.hasFiles(Users.saveDir(base, u.uid));
                    if (!any) continue;
                    try (SaveStore.Lock l = SaveStore.tryLock(base)) {   // the game's own lock: a game start takes it too, so no save is read while its game writes it
                        if (l == null) { skipped.add(g.name + ": it is running"); continue; }
                        String tid = Folders.saveId(a, g).toUpperCase(Locale.ROOT);
                        if (!named.add(tid)) tid = g.titleId.toUpperCase(Locale.ROOT);   // another game of the collection with a save folder of its own
                        bases.add(SaveStore.canon(base));
                        for (UserSaves.Who u : who) {
                            File s = Users.saveDir(base, u.uid);
                            if (SaveStore.hasFiles(s)) put(z, NAND + u.uid.toUpperCase(Locale.ROOT) + "/" + tid + "/", s, buf, fb);
                        }
                        File dev = SaveStore.device(base);
                        if (SaveStore.hasFiles(dev)) put(z, NAND + DEVICE_USER + "/" + tid + "/", dev, buf, fb);
                        done.add(g.name);
                    }
                }
                z.finish();
                z.flush();
            } catch (IOException | RuntimeException e) {
                err = e.getMessage() == null ? e.toString() : e.getMessage();
            }
            String fe = err;
            a.runOnUiThread(() -> {
                if (SaveUi.closed(a, w)) {   // a fold rebuilt the screen meanwhile
                    dev.peanuts.ui.Toasts.makeText(a.getApplicationContext(), fe == null ? "Saves exported" : "Saves not exported", Toast.LENGTH_LONG).show();
                    return;
                }
                if (fe != null) {
                    Ui.explain(a, "Saves not exported", "The .zip could not be written. The saves were only read, never changed.", fe + "\n" + doc).setPositiveButton("OK", null).show();
                    return;
                }
                String msg = done.isEmpty() ? "No game has a save yet, so the .zip is empty."
                        : done.size() + (done.size() == 1 ? " game's save" : " games' saves") + ", " + fb[0] + " files, " + SaveStore.size(fb[1]) + ". The .zip uses the usual "
                        + "Switch 1 emulator save folders, so a game's Import save, Import from another emulator, or another emulator can read it back.";
                Ui.explain(a, "Saves exported", msg, (skipped.isEmpty() ? "" : "Left out:\n" + String.join("\n", skipped) + "\n\n") + String.join("\n", done))
                        .setPositiveButton("OK", null).show();
            });
        }, "nx-save-all").start();
    }

    private static void put(ZipOutputStream z, String prefix, File dir, byte[] buf, long[] fb) throws IOException {
        z.putNextEntry(new ZipEntry(prefix));
        z.closeEntry();
        File[] l = dir.listFiles();
        if (l == null) throw new IOException("cannot list " + dir);
        for (File f : l) {
            if (java.nio.file.Files.isSymbolicLink(f.toPath())) continue;
            if (f.isDirectory()) { put(z, prefix + f.getName() + "/", f, buf, fb); continue; }
            ZipEntry e = new ZipEntry(prefix + f.getName());
            e.setTime(f.lastModified());
            z.putNextEntry(e);
            try (InputStream in = new FileInputStream(f)) { for (int n; (n = in.read(buf)) > 0; ) { z.write(buf, 0, n); fb[1] += n; } }
            z.closeEntry();
            fb[0]++;
        }
    }

    // ---- Import from another emulator ----

    static void importPick(MainActivity a) {
        if (games(a).isEmpty()) { a.error("No games yet. Add your games first: the app looks for the saves of the games in your library."); return; }
        new dev.peanuts.ui.Sheet(a).setTitle("Import from another emulator")
                .setMessage("Pick the emulator's save folder: in most Switch 1 emulators it is nand › user › save. Its nand folder, or one user's folder in it, "
                        + "works too. The app finds the saves of the games in your library and asks before it changes any. Each current save is backed up first.\n\n"
                        + "Android lets no app open another app's own data folder. If the picker cannot reach the emulator's folder, use the emulator's own "
                        + "Open user folder or export, or copy its save folder somewhere the picker reaches.\n\n"
                        + "Some emulators keep saves by number, not by game: import such a save from the game's own Saves tab › Import save.")
                .setPositiveButton("Pick the folder", (x, y) -> a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), PICK_EMULATOR))
                .setNegativeButton("Cancel", null).show();
    }

    /** A game whose save was found and copied into app storage */
    private static final class Hit {
        final Game g;
        final EmulatorSave.Found found;
        final int users;
        Hit(Game g, EmulatorSave.Found found, int users) { this.g = g; this.found = found; this.users = users; }
    }

    private static void scan(MainActivity a, Uri tree) {
        List<Game> games = games(a);
        ContentResolver cr = a.getContentResolver();
        File base = new File(AppStorage.root(a), "save-import-all"), st = new File(base, SaveUi.stamp());
        AlertDialog w = new dev.peanuts.ui.Sheet(a).setMessage("Looking for your games' saves in the picked folder").setCancelable(false).show();
        new Thread(() -> {
            List<Hit> hits = new ArrayList<>();
            List<String> problems = new ArrayList<>();
            int[] others = {0};
            String err = null;
            try {
                SaveStore.deleteTree(base);   // what an import left there when its question was cancelled
                String root = DocumentsContract.getTreeDocumentId(tree);
                List<List<EmulatorSave.Node>> ways = new ArrayList<>();
                Map<String, List<List<EmulatorSave.Node>>> all = EmulatorSave.all(new SaveUi.DocNode(cr, tree, root, "picked", true), ways);
                for (List<EmulatorSave.Node> p : ways) mk(under(st, p));
                List<Game> mine = new ArrayList<>();
                Map<Game, String> ids = new java.util.HashMap<>();   // 3DECKER-NX: whose folder is a game's: its application's (a game of a collection), else its own title ID's
                java.util.Set<String> bases = new java.util.HashSet<>();
                for (Game g : games) {
                    String tid = Folders.saveId(a, g).toUpperCase(Locale.ROOT);
                    if (!all.containsKey(tid)) tid = g.titleId.toUpperCase(Locale.ROOT);
                    if (!all.containsKey(tid)) continue;
                    ids.put(g, tid);
                    if (bases.add(SaveStore.canon(Folders.save(a, g)))) mine.add(g);   // the games that share one save: once
                }
                others[0] = all.size() - new java.util.HashSet<>(ids.values()).size();
                for (Game g : mine) {
                    try {
                        long[] left = {SaveZip.MAX_FILES, SaveZip.MAX_BYTES};
                        for (List<EmulatorSave.Node> p : all.get(ids.get(g)))
                            SaveUi.copyTree(cr, tree, ((SaveUi.DocNode) p.get(p.size() - 1)).doc, under(st, p), left);
                    } catch (IOException e) {
                        problems.add(g.name + ": " + e.getMessage());
                        continue;
                    }
                    EmulatorSave.Look look = EmulatorSave.look(st, ids.get(g));
                    if (look.found.isEmpty()) problems.add(g.name + ": only the emulator's device save, or an empty folder");
                    else hits.add(new Hit(g, look.found.get(0), look.found.size()));
                }
            } catch (IOException | RuntimeException e) {
                err = e.getMessage() == null ? e.toString() : e.getMessage();
            }
            String fe = err;
            a.runOnUiThread(() -> {
                if (SaveUi.closed(a, w)) {   // a fold rebuilt the screen meanwhile: the question about what was found has nowhere to show
                    SaveStore.deleteTree(base);
                    dev.peanuts.ui.Toasts.makeText(a.getApplicationContext(), "The save was not imported because the screen changed. Import it again.", Toast.LENGTH_LONG).show();
                    return;
                }
                if (fe != null) {
                    SaveStore.deleteTree(base);
                    Ui.explain(a, "Nothing imported", "That folder could not be read. Nothing was changed.", fe + "\n" + tree).setPositiveButton("OK", null).show();
                    return;
                }
                offer(a, hits, problems, others[0], () -> SaveStore.deleteTree(base));
            });
        }, "nx-save-scan").start();
    }

    private static void mk(File d) throws IOException { if (!d.isDirectory() && !d.mkdirs()) throw new IOException("cannot make " + d); }

    private static File under(File to, List<EmulatorSave.Node> path) throws IOException {
        File f = to;
        for (EmulatorSave.Node n : path) {
            String safe = CopyPlan.safeName(n.name());
            if (safe == null) throw new IOException("a folder in " + f.getName() + " has a name the app cannot use: " + n.name());
            f = new File(f, safe);
        }
        return f;
    }

    private static void offer(MainActivity a, List<Hit> hits, List<String> problems, int others, Runnable clean) {
        String notes = (problems.isEmpty() ? "" : "Not offered:\n" + String.join("\n", problems) + "\n\n")
                + (others > 0 ? others + " other games in the folder are not in your library." : "");
        if (hits.isEmpty()) {
            clean.run();
            Ui.explain(a, "No saves of your games there", "The picked folder holds no save of a game in your library. Nothing was changed. Pick the emulator's "
                    + "nand › user › save folder, or its nand folder.", notes.trim()).setPositiveButton("OK", null).show();
            return;
        }
        String[] labels = new String[hits.size()];
        boolean[] on = new boolean[hits.size()];
        for (int i = 0; i < labels.length; i++) {
            Hit h = hits.get(i);
            labels[i] = h.g.name + "\n" + EmulatorSave.label(h.found) + (h.users > 1 ? "\n" + h.users + " users have one there: the newest is taken" : "");
            on[i] = true;
        }
        boolean[] going = {false};
        AlertDialog d = new dev.peanuts.ui.Sheet(a).setTitle("Saves found: tick the ones to import")
                .setMultiChoiceItems(labels, on, (x, w, c) -> on[w] = c)
                .setPositiveButton("Import", (x, y) -> {
                    List<Hit> pick = new ArrayList<>();
                    for (int i = 0; i < on.length; i++) if (on[i]) pick.add(hits.get(i));
                    if (pick.isEmpty()) { clean.run(); return; }
                    going[0] = true;
                    confirm(a, pick, clean);
                })
                .setNegativeButton("Cancel", null)
                .setOnDismissListener(x -> { if (!going[0]) clean.run(); })
                .show();
        if (!notes.trim().isEmpty()) dev.peanuts.ui.Toasts.makeText(a, notes.trim(), Toast.LENGTH_LONG).show();
        d.setCanceledOnTouchOutside(false);
    }

    private static void confirm(MainActivity a, List<Hit> pick, Runnable clean) {
        for (Hit h : pick) {
            File save = UserSaves.save(a, h.g);
            if (save != null && !CopyPlan.inApp(AppStorage.root(a), save.getPath()) && a.needAccess()) { clean.run(); return; }   // a save folder on shared storage
        }
        StringBuilder names = new StringBuilder();
        for (Hit h : pick) names.append(h.g.name).append('\n');
        boolean[] going = {false};
        AlertDialog d = new dev.peanuts.ui.Sheet(a).setTitle(pick.size() == 1 ? "Import 1 save?" : "Import " + pick.size() + " saves?")
                .setMessage("Each game's current save is replaced with the one found. It is backed up first (checked), so the game's Restore saves can undo this. "
                        + "No backup is deleted. A game that is running is left out.\n\n" + names.toString().trim())
                .setPositiveButton("Import", (x, y) -> { going[0] = true; restore(a, pick, clean); })
                .setNegativeButton("Cancel", null)
                .setOnDismissListener(x -> { if (!going[0]) clean.run(); })
                .show();
        d.setCanceledOnTouchOutside(false);
    }

    private static void restore(MainActivity a, List<Hit> pick, Runnable clean) {
        List<Hit> go = new ArrayList<>();
        List<String> skipped = new ArrayList<>();
        for (Hit h : pick) {
            if (UserSaves.removed(a, h.g)) { skipped.add(h.g.name + ": its Saves tab shows a removed user's save"); continue; }
            if (SaveUi.gameRunning(a, h.g)) { skipped.add(h.g.name + ": it is running"); continue; }
            if (SaveUi.copying(a, h.g) || !SaveUi.take(h.g.titleId)) { skipped.add(h.g.name + ": a backup or restore of it is working"); continue; }
            go.add(h);
        }
        AlertDialog w = new dev.peanuts.ui.Sheet(a).setMessage("Importing the saves").setCancelable(false).show();
        new Thread(() -> {
            List<String> done = new ArrayList<>(), failed = new ArrayList<>();
            String st = SaveUi.stamp();
            for (Hit h : go) {
                try {
                    File save = UserSaves.save(a, h.g);
                    if (save == null) throw new IOException("no save folder");
                    String why = SaveStore.refuseSource(h.found.dir, save);
                    if (why != null) throw new IOException(why);
                    File to = SaveUi.target(a, h.g);
                    UserSaves.locked(a, h.g, save, () -> SaveStore.restore(h.found.dir, save, to, st));
                    done.add(h.g.name);
                } catch (IOException | RuntimeException e) {
                    failed.add(h.g.name + ": " + (e.getMessage() == null ? e.toString() : e.getMessage()));
                }
            }
            a.runOnUiThread(() -> {
                for (Hit h : go) { SaveUi.give(h.g.titleId); UserSaves.changed(a, h.g); }
                boolean closed = SaveUi.closed(a, w);
                clean.run();
                List<String> not = new ArrayList<>(skipped);
                not.addAll(failed);
                String title = done.isEmpty() ? "No save imported" : (done.size() == 1 ? "1 save imported" : done.size() + " saves imported");
                if (closed) { dev.peanuts.ui.Toasts.makeText(a.getApplicationContext(), title, Toast.LENGTH_LONG).show(); return; }
                String msg = (done.isEmpty() ? "" : "Each game's old save is in its Restore saves. ")
                        + (not.isEmpty() ? "" : (not.size() == 1 ? "1 game was left as it was" : not.size() + " games were left as they were") + ": see Details.");
                Ui.explain(a, title, msg.trim().isEmpty() ? "Nothing was changed." : msg.trim(),
                        (done.isEmpty() ? "" : "Imported:\n" + String.join("\n", done) + "\n\n") + (not.isEmpty() ? "Left as it was:\n" + String.join("\n", not) : ""))
                        .setPositiveButton("OK", null).show();
            });
        }, "nx-save-import-all").start();
    }
}
