package dev.peanuts.mods;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

import dev.nxnative.android.CheatsBridge;
import dev.nxnative.android.R;
import dev.peanuts.ui.Feel;
import dev.peanuts.ui.Icons;
import dev.peanuts.ui.PUi;
import dev.peanuts.ui.Sheet;

/**
 * Mods &amp; Cheats › Add (SPEC-mod-menu.md, Package B 2): a file (.zip or .txt) or a folder from this device, read off the UI thread
 * (CheatImport), then one dialog in the app's AlertDialog look: the cheats for the game's version ("Add cheats"), or why not (another version, another game, no
 * build named, nothing found). A pick with romfs or exefs folders is a mod: it goes to the mod import (ModsSection) on the page's Mods tab. Download cheats (CheatFetch) and
 * Download mods (ModFetch, GameBanana) come from Cherry Native 1.2.0.
 * The pickers' results come back through MainActivity.onActivityResult → dev.peanuts.ui.LibrarySettings.result → {@link #result}.
 */
public final class CheatImportUi {
    private CheatImportUi() {}

    public static final int REQ_FILE = CheatsBridge.REQ_FILE, REQ_FOLDER = CheatsBridge.REQ_FOLDER;
    private static final int REQ_SAVE = 93;
    private static boolean waiting;   // a pick of this page is open (false after the app was killed under the picker: the result is left)
    private static android.content.Context lang;   // for tx's templates
    private static String saving;     // the source whose zip the open picker is for

    /** Add: a file or a folder */
    public static void add(Activity a, String titleId) {
        lang = a.getApplicationContext();
        Sheet.Body box = new Sheet.Body(a);
        AlertDialog[] d = new AlertDialog[1];
        box.text("Cheats or a mod for this game: from this device, or downloaded from the community databases and GameBanana.");
        PUi.Setting file = new PUi.Setting(a, "", "A file", Feel.row(v -> { d[0].dismiss(); pick(a, false); })).value("A .zip or a .txt").chevron(a);
        Icons.tile((TextView) file.view.getChildAt(0), "list");
        box.row(file.view);
        PUi.Setting folder = new PUi.Setting(a, "", "A folder", Feel.row(v -> { d[0].dismiss(); pick(a, true); })).value("With Atmosphère or emulator folders, or a mod's").chevron(a);
        Icons.tile((TextView) folder.view.getChildAt(0), "folder");
        box.row(folder.view);
        PUi.Setting web = new PUi.Setting(a, "", "Download cheats", Feel.row(v -> { d[0].dismiss(); download(a); })).value("From the community databases, for your version").chevron(a);
        Icons.tile((TextView) web.view.getChildAt(0), "list");
        box.row(web.view);
        PUi.Setting mods = new PUi.Setting(a, "", "Download mods", Feel.row(v -> { d[0].dismiss(); downloadMod(a); })).value("From GameBanana, ready to install").chevron(a);
        Icons.tile((TextView) mods.view.getChildAt(0), "folder");
        box.row(mods.view);
        d[0] = PUi.sheet(a, "Add cheats or mods", box).setNegativeButton("Cancel", null).create();
        Feel.dialog(d[0]);
        d[0].show();
    }

    /** An English text with its {} filled in order: dev.peanuts.ui.Lang translates it by the template */
    private static String tx(String t, Object... args) {
        android.content.Context c = lang;
        if (c != null) t = dev.peanuts.ui.Lang.t(c, t);   // the Spanish template when Spanish shows: a filled line no longer matches its row
        StringBuilder b = new StringBuilder(); int at = 0;
        for (Object o : args) { int i = t.indexOf("{}", at); if (i < 0) break; b.append(t, at, i).append(o); at = i + 2; }
        return b.append(t.substring(at)).toString();
    }

    /** (350) Download cheats: CheatFetch reads the databases for the game; the files of the build the game was prepared from are added as a picked folder's would be.
     *  None for that build: says so, with the versions there are cheats for (a cheat writes to fixed places, which are others in another build) */
    private static void download(Activity a) {
        CheatsPage.Game g = CheatsPage.shown();
        if (g == null) { dev.peanuts.ui.Toasts.makeText(a, "Open the game's Mods & Cheats again to add them.", Toast.LENGTH_LONG).show(); return; }
        java.util.Set<String> builds = CheatsBridge.builds(g.titleId, g.packDir);
        android.app.ProgressDialog wait = android.app.ProgressDialog.show(a, "Download cheats", tx("Looking for cheats for {}…", g.name), true, false);
        new Thread(() -> {
            CheatFetch.Got got = CheatFetch.fetch(g.titleId, builds);
            CheatImport.Found f = null; boolean bad = false;
            try { if (!got.in.isEmpty()) f = CheatImport.read(got.in, got.paths, g.titleId, builds, "Downloaded cheats"); }
            catch (RuntimeException e) { bad = true; android.util.Log.w("peanuts", "cheats: the download: " + e); }
            CheatImport.Found ff = f; boolean fbad = bad;
            a.runOnUiThread(() -> {
                try { wait.dismiss(); } catch (RuntimeException ignored) { }
                if (a.isFinishing() || a.isDestroyed()) return;
                if (fbad) { message(a, "Download cheats", "The downloaded cheats could not be read. Nothing was added."); return; }
                if (got.offline) { message(a, "No connection", "The site did not answer. Check the connection and try again."); return; }
                if (ff == null) { message(a, "No cheats found", tx(g.titleId.startsWith("04") ? "The cheat databases have no Switch 2 cheats yet. Cheats for the Switch 1 version do not work here: its code is different. You can still add a file made for the Switch 2 version." : "The cheat databases have nothing for this game yet. You can still add a file you have.")); return; }
                String build = builds.isEmpty() ? null : builds.iterator().next();
                if (build != null && ff.forGame.isEmpty() && !ff.otherVersion.isEmpty()) {
                    String mine = CheatsBridge.version(g.titleId, build);
                    if (mine == null && build.length() >= 16) mine = got.versions.get(build.substring(0, 16).toUpperCase(java.util.Locale.ROOT));
                    List<String> theirs = new ArrayList<>(); List<String> unnamed = new ArrayList<>();
                    for (CheatImport.Hit h : ff.otherVersion) {
                        String b16 = h.bid.length() < 16 ? null : h.bid.substring(0, 16).toUpperCase(java.util.Locale.ROOT), v = b16 == null ? null : CheatsBridge.version(g.titleId, b16);
                        if (v == null && b16 != null) v = got.versions.get(b16);   // 3DECKER-NX: the databases' update number when the profile does not name the build
                        if (v == null) { String k = b16 != null ? b16 : h.bid; if (!unnamed.contains(k)) unnamed.add(k); continue; }
                        if (!theirs.contains(v)) theirs.add(v);
                    }
                    // 3DECKER-NX: in order (update numbers by their number, the profile's names after them), and the builds no list names counted, not shown as codes
                    theirs.sort((x, y) -> {
                        boolean nx = x.matches("v\\d+"), ny = y.matches("v\\d+");
                        if (nx && ny) return Long.compare(Long.parseLong(x.substring(1)), Long.parseLong(y.substring(1)));
                        return nx ? -1 : ny ? 1 : x.compareTo(y);
                    });
                    if (!unnamed.isEmpty()) theirs.add(theirs.isEmpty() ? tx(unnamed.size() == 1 ? "{} build without a version name" : "{} builds without a version name", unnamed.size())
                            : tx(unnamed.size() == 1 ? "and {} other build" : "and {} other builds", unnamed.size()));
                    message(a, "No cheats found", tx("There are no cheats for your version ({}) yet. The databases have them for: {}. A cheat only works on the exact version it was made for, so none was added.", (mine == null ? "" : mine + ", ") + "build " + CheatsPage.shortBuild(build), String.join(", ", theirs)));
                    return;
                }
                decide(a, g, ff, String.join(", ", got.sources), CheatSources.FROM_FILE, null, null, false);
            });
        }, "3decker-cheat-fetch").start();
    }

    // ---- Download mods (ModFetch: GameBanana) ----

    private static void off(Activity a, CheatsPage.Game g, Runnable work, android.app.ProgressDialog wait, Runnable then) {
        new Thread(() -> {
            work.run();
            a.runOnUiThread(() -> {
                try { wait.dismiss(); } catch (RuntimeException ignored) { }
                if (!a.isFinishing() && !a.isDestroyed()) then.run();
            });
        }, "3decker-mod-fetch").start();
    }

    private static android.app.ProgressDialog busy(Activity a, String text) { return android.app.ProgressDialog.show(a, "Download mods", text, true, false); }

    private static void downloadMod(Activity a) {
        CheatsPage.Game g = CheatsPage.shown();
        if (g == null) { dev.peanuts.ui.Toasts.makeText(a, "Open the game's Mods & Cheats again to add them.", Toast.LENGTH_LONG).show(); return; }
        mods(a, g, 0, 1, null, new ArrayList<>());
    }

    /** The list: page n of the game's mods joined to what the pages before gave; game 0: the game is looked up first */
    private static void mods(Activity a, CheatsPage.Game g, long game, int n, String search, List<ModFetch.Mod> before) {
        long[] id = {game}; ModFetch.Page[] got = {null}; int[] at = {n}; int[] code = {0};
        off(a, g, () -> {
            try {
                if (id[0] == 0) {
                    String name = CheatsBridge.name(g.titleId);
                    id[0] = ModFetch.game(name != null ? name : g.name, g.titleId);
                    if (id[0] == 0) id[0] = -1;
                }
                if (id[0] < 0) return;
                for (int tries = 0; tries < 3; tries++) {   // a page with nothing for this game: the next ones, three in all
                    got[0] = ModFetch.page(id[0], at[0], search, g.titleId);
                    code[0] += got[0].code;
                    if (!got[0].mods.isEmpty() || !got[0].more) break;
                    if (tries < 2) at[0]++;
                }
            } catch (IOException | RuntimeException e) { got[0] = null; android.util.Log.w("peanuts", "mods: the list: " + e); }
        }, busy(a, tx("Looking for mods for {}…", g.name)), () -> {
            if (id[0] < 0) { message(a, "No mods found", tx("GameBanana has no page for {}. You can still add a zip or a folder you have.", g.name)); return; }
            if (got[0] == null) { message(a, "No connection", "The site did not answer. Check the connection and try again."); return; }
            List<ModFetch.Mod> all = new ArrayList<>(before);
            all.addAll(got[0].mods);
            boolean more = got[0].more;
            if (all.isEmpty() && !more) {
                message(a, "No mods found", tx(search != null ? "No mod for {} with those words can be installed here." : code[0] > 0 ? "The mods GameBanana has for {} change the game's code, which this app does not take for Switch 2 games yet." : "GameBanana has no mod for {} that this app can install (a zip with romfs, exefs or cheats folders).", g.name));
                return;
            }
            CharSequence[] names = new CharSequence[all.size()];
            for (int i = 0; i < names.length; i++) {
                ModFetch.Mod m = all.get(i);
                List<ModFetch.Download> ok = m.usable();
                names[i] = android.text.TextUtils.concat(m.name, "\n", PUi.joined(m.author, m.declined() ? "Only on its page, as its author asks" : ok.isEmpty() ? "7z or RAR, only on its page" : size(a, ok.get(0).size)));
            }
            AlertDialog.Builder b = new Sheet(a).setTitle("Mods from GameBanana")
                    .setNegativeButton("Cancel", null).setNeutralButton("Search", (x, w) -> search(a, g, id[0]));
            if (names.length == 0) b.setMessage("Nothing here can be installed. There are more mods to look through."); else b.setItems(names, (x, i) -> pickMod(a, g, all.get(i)));
            if (more) b.setPositiveButton("Show more", (x, w) -> mods(a, g, id[0], at[0] + 1, search, all));
            AlertDialog d = b.create();
            Feel.dialog(d);
            d.show();
            if (d.getListView() != null && !before.isEmpty()) d.getListView().setSelection(before.size());
        });
    }

    /** 3DECKER-NX: ", 1.2 MB/s, about 3 min left" from the bytes got in ms since the download started; empty in its first two seconds */
    private static String speed(Activity a, long got, long ms, long left) {
        if (ms < 2000 || got <= 0) return "";
        long perSecond = got * 1000 / ms;
        String out = ", " + size(a, perSecond) + "/s";
        if (left > 0 && perSecond > 0) {
            long sec = left / perSecond;
            out += ", " + (sec < 60 ? tx("about {} s left", Math.max(1, sec)) : tx("about {} min left", (sec + 59) / 60));
        }
        return out;
    }

    private static String size(Activity a, long n) { return android.text.format.Formatter.formatShortFileSize(a, n); }

    private static void search(Activity a, CheatsPage.Game g, long game) {
        android.widget.EditText e = new android.widget.EditText(a);
        e.setSingleLine(true);
        e.setHint("Words in the mod's name");
        AlertDialog d = new Sheet(a).setTitle("Search").setView(e).setNegativeButton("Cancel", null)
                .setPositiveButton("Search", (x, w) -> { String s = e.getText().toString().trim(); mods(a, g, game, 1, s.isEmpty() ? null : s, new ArrayList<>()); }).create();
        Feel.dialog(d);
        d.show();
    }

    /** A mod of the list: its files (and, in a zip with several mods or variants, its folders) to pick from when there is more than one */
    private static void pickMod(Activity a, CheatsPage.Game g, ModFetch.Mod m) {
        List<ModFetch.Download> files = new ArrayList<>(); List<ModFetch.Root> roots = new ArrayList<>(); List<CharSequence> names = new ArrayList<>();
        for (ModFetch.Download d : m.usable()) {
            if (d.judged.whole) { files.add(d); roots.add(null); names.add(android.text.TextUtils.concat(d.file, "\n", PUi.joined(size(a, d.size), d.note))); continue; }
            for (ModFetch.Root r : d.judged.roots) {
                files.add(d); roots.add(r);
                names.add(android.text.TextUtils.concat(d.judged.roots.size() > 1 ? r.path.isEmpty() ? d.file : r.path : d.file, "\n", PUi.joined(size(a, d.size), d.note)));
            }
        }
        if (files.isEmpty()) {
            AlertDialog d = new Sheet(a).setTitle(m.name).setMessage(m.declined() ? "The author of this mod asks apps not to download it. Download it on its page, then add the zip with “A file”." : "This mod comes as 7z or RAR, which the app cannot open. Download it on its page, make a zip of it, and add the zip with “A file”.").setNegativeButton("Cancel", null)
                    .setPositiveButton("Open page", (x, w) -> page(a, m)).create();
            Feel.dialog(d);
            d.show();
            return;
        }
        if (files.size() == 1) { confirm(a, g, m, files.get(0), roots.get(0)); return; }
        AlertDialog d = new Sheet(a).setTitle(m.name).setItems(names.toArray(new CharSequence[0]), (x, i) -> confirm(a, g, m, files.get(i), roots.get(i)))
                .setNegativeButton("Cancel", null).create();
        Feel.dialog(d);
        d.show();
    }

    private static void page(Activity a, ModFetch.Mod m) {
        try { a.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(m.page))); } catch (android.content.ActivityNotFoundException e) { message(a, m.name, m.page); }
    }

    private static void confirm(Activity a, CheatsPage.Game g, ModFetch.Mod m, ModFetch.Download f, ModFetch.Root root) {
        String build = CheatsBridge.builds(g.titleId, g.packDir).stream().findFirst().orElse(null), v = build == null ? null : CheatsBridge.version(g.titleId, build);
        AlertDialog d = new Sheet(a).setTitle(m.name)
                .setMessage(tx("By {}, on GameBanana. Download: {}.\n\nYour game is version {}. GameBanana does not say which version a mod is for: see its page if the game does not start or the mod does not show.\n\nMods are made by players. Turn one off if it gives problems.", m.author, size(a, f.size), v != null ? v : build == null ? "?" : "build " + CheatsPage.shortBuild(build)))
                .setNegativeButton("Cancel", null).setNeutralButton("Open page", (x, w) -> page(a, m))
                .setPositiveButton("Download", (x, w) -> fetchMod(a, g, m, f, root)).create();
        Feel.dialog(d);
        d.show();
    }

    private static void fetchMod(Activity a, CheatsPage.Game g, ModFetch.Mod m, ModFetch.Download f, ModFetch.Root root) {
        File[] old = a.getCacheDir().listFiles((dir, n) -> n.startsWith("mod_dl_"));
        if (old != null) for (File o : old) if (System.currentTimeMillis() - o.lastModified() > 3600_000L) o.delete();   // an earlier download, installed long since
        File zip = new File(a.getCacheDir(), "mod_dl_" + System.nanoTime() + ".zip");
        if (a.getCacheDir().getUsableSpace() < f.size * 2) { message(a, m.name, tx("Needs about {} free to download and unpack.", size(a, f.size * 2))); return; }
        String[] err = {null}, much = {null};
        boolean[] stop = {false}; int[] shown = {-1}; long[] seen = {0, 0, 0};   // 3DECKER-NX: when the line was last written; the speed's sample (time, bytes)
        android.app.ProgressDialog wait = new android.app.ProgressDialog(a);
        wait.setTitle("Download mods");
        wait.setMessage(tx("Downloading {}…", m.name));
        wait.setCancelable(false);
        wait.setButton(android.content.DialogInterface.BUTTON_NEGATIVE, "Cancel", (x, w) -> stop[0] = true);
        wait.show();
        off(a, g, () -> {
            try {
                ModFetch.download(f, root, zip, n -> {
                    int p = f.size <= 0 ? 0 : (int) Math.min(100, n * 100 / f.size);
                    long now = android.os.SystemClock.elapsedRealtime();
                    if (seen[1] == 0) { seen[1] = now; seen[2] = n; }
                    if (p != shown[0] || now - seen[0] >= 1000) {
                        shown[0] = p; seen[0] = now;
                        String line = tx("Downloading {}…", m.name) + " " + p + "%" + speed(a, n - seen[2], now - seen[1], f.size - n);
                        a.runOnUiThread(() -> { if (wait.isShowing()) wait.setMessage(line); });
                    }
                    return !stop[0];
                });
            } catch (ModImporter.TooMuch e) { much[0] = "Could not extract the zip: " + e.getMessage(); zip.delete(); }
            catch (IOException | RuntimeException e) { err[0] = String.valueOf(e.getMessage()); zip.delete(); }
        }, wait, () -> {
            if (stop[0]) { zip.delete(); return; }
            if (much[0] != null) { message(a, m.name, much[0]); return; }
            if (err[0] != null) { message(a, m.name, tx("The download failed ({}). Nothing was installed.", err[0])); return; }
            String name = m.name.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", " ").trim();
            if (name.length() > 60) name = name.substring(0, 60).trim();
            if (!CheatsPage.showMods() || !dev.peanuts.settings.ModsSection.installPicked(a, Uri.fromFile(zip), (name.isEmpty() ? "Mod" : name) + ".zip", false)) {
                zip.delete();
                dev.peanuts.ui.Toasts.makeText(a, "Open the game's Mods & Cheats again to install the mod.", Toast.LENGTH_LONG).show();
            }
        });
    }

    private static void pick(Activity a, boolean folder) {
        Intent i = folder ? new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE) : new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                .putExtra(Intent.EXTRA_MIME_TYPES, new String[] {"application/zip", "application/x-zip-compressed", "text/plain", "application/octet-stream"});
        i.putExtra(android.provider.DocumentsContract.EXTRA_INITIAL_URI, Uri.parse("content://com.android.externalstorage.documents/document/primary%3A"));
        try { waiting = true; a.startActivityForResult(i, folder ? REQ_FOLDER : REQ_FILE); }
        catch (android.content.ActivityNotFoundException e) { dev.peanuts.ui.Toasts.makeText(a, "This device has no file picker.", Toast.LENGTH_LONG).show(); }
    }

    /** A source's sheet › Save as a ZIP: the system's file picker makes the file, named as the source so an import names it the same ({@link #save}) */
    static void saveZip(Activity a, CheatSources.Source s) {
        saving = s.id;
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/zip")
                .putExtra(Intent.EXTRA_TITLE, s.name.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "-") + ".zip");
        try { a.startActivityForResult(i, REQ_SAVE); }
        catch (android.content.ActivityNotFoundException e) { dev.peanuts.ui.Toasts.makeText(a, "This device has no file picker.", Toast.LENGTH_LONG).show(); }
    }

    /** The zip is made whole before the picked file is opened, so a source that cannot be read leaves no half zip */
    private static void save(Activity a, Uri to) {
        CheatsPage.Game g = CheatsPage.shown();
        CheatSources.Source s = g == null || saving == null ? null : CheatSources.find(CheatsBridge.folder(a, g.titleId), saving);
        saving = null;
        if (s == null) { dev.peanuts.ui.Toasts.makeText(a, "Not saved. Open the game's Mods & Cheats again and save once more.", Toast.LENGTH_LONG).show(); return; }
        android.content.Context app = a.getApplicationContext();
        new Thread(() -> {
            String msg;
            ByteArrayOutputStream zip = new ByteArrayOutputStream();
            try {
                int n = CheatSources.exportSource(zip, g.titleId, s);
                try (OutputStream os = app.getContentResolver().openOutputStream(to, "wt")) {
                    if (os == null) throw new IOException("the folder took no file");
                    zip.writeTo(os);
                }
                msg = "Saved " + CheatsPage.count(n, "file") + " of " + s.name + ".";
            } catch (IOException | RuntimeException e) {
                android.util.Log.w("peanuts", "cheats: save a source: " + e);
                msg = "Not saved: the file could not be written. " + s.name + " is as it was.";
            }
            String fm = msg;
            new android.os.Handler(android.os.Looper.getMainLooper()).post(() -> dev.peanuts.ui.Toasts.makeText(app, fm, Toast.LENGTH_LONG).show());
        }, "peanuts-cheats-save").start();
    }

    /** LibrarySettings.result (PEANUTS: Mods & Cheats' pickers, asked before CheatsBridge's): true when the request was Add's or Save's, the ones this page started */
    public static boolean result(Activity a, int request, int result, Intent data) {
        if (request == REQ_SAVE) {
            if (result == Activity.RESULT_OK && data != null && data.getData() != null) save(a, data.getData());
            return true;
        }
        if (request != REQ_FILE && request != REQ_FOLDER) return false;
        if (!waiting) return true;
        waiting = false;
        if (result != Activity.RESULT_OK || data == null || data.getData() == null) return true;
        CheatsPage.Game g = CheatsPage.shown();
        if (g == null) { dev.peanuts.ui.Toasts.makeText(a, "Open the game's Mods & Cheats again to add them.", Toast.LENGTH_LONG).show(); return true; }
        Uri u = data.getData();
        boolean folder = request == REQ_FOLDER;
        CheatPick.read(a, u, folder, g.titleId, CheatsBridge.builds(g.titleId, g.packDir), "Add cheats or mods", r -> {
            if (r.error != null) { Feel.refused(a); message(a, "Not added", r.error); return; }
            decide(a, g, r.found, r.name == null ? "it" : r.name, r.from, u, r.display, folder);
        });
        return true;
    }

    /** One dialog for what the pick holds */
    static void decide(Activity a, CheatsPage.Game g, CheatImport.Found f, String what, String from, Uri u, String display, boolean folder) {
        String build = CheatsBridge.builds(g.titleId, g.packDir).stream().findFirst().orElse(null);
        String version = build == null ? null : CheatsBridge.version(g.titleId, build);
        String yours = version != null ? version : "your version";
        String kind = folder ? "folder" : CheatSources.FROM_ZIP.equals(from) ? "zip" : "file";
        if (f.mod) {   // romfs or exefs: the mod import, which takes a mod's cheats along
            if (!CheatsPage.showMods() || !dev.peanuts.settings.ModsSection.installPicked(a, u, display, folder)) dev.peanuts.ui.Toasts.makeText(a, "Open the game's Mods & Cheats again to install the mod.", Toast.LENGTH_LONG).show();
            return;
        }
        if (build == null) { message(a, "Build the game first", "Cheats are made for one build of the game, and this game's build is not known yet. Prepare the game, then add them."); return; }
        File folderOf = CheatsBridge.folder(a, g.titleId);
        if (!f.forGame.isEmpty()) {
            for (CheatImport.Hit h : f.forGame) {
                CheatSources.Source same = CheatSources.sameAs(folderOf, h.bid, h.text);
                if (same != null && f.forGame.size() == 1) { message(a, "Added already", same.name + " has the same cheats. Nothing was added."); return; }
            }
            int n = f.cheats();
            List<String[]> lines = new ArrayList<>();
            lines.add(new String[] {"check", CheatsPage.count(n, "cheat") + " for your version",
                    "Build " + CheatsPage.shortBuild(build) + ", the one your game was built from." + (f.groups() > 0 ? " " + CheatsPage.count(f.groups(), "group") + "." : "")});
            if (f.unsupported() > 0) lines.add(new String[] {"info", f.unsupported() + " more " + (f.unsupported() == 1 ? "is" : "are") + " not supported",
                    "They use a part of the cheat format 3decker-NX does not run. They are listed and stay off."});
            if (f.restores()) lines.add(new String[] {"info", "Restore Code is left out", "3decker-NX puts the original code back by itself when you turn a cheat off."});
            if (!f.otherVersion.isEmpty()) lines.add(new String[] {"info", CheatsPage.count(f.otherVersion.size(), "file") + " for another version",
                    "Kept with them: they work when the game is that version."});
            if (!folder && CheatSources.FROM_ZIP.equals(from)) lines.add(new String[] {"info", "No mods in this zip", "Mods go in the same way: a zip with romfs or exefs folders."});
            dialog(a, "Add cheats", "From " + what + " for " + g.name + (version != null ? " " + version : "") + ".", lines,
                    "Cancel", null, "Add " + CheatsPage.count(n, "cheat"), () -> take(a, f, from, n));
            return;
        }
        if (!f.otherVersion.isEmpty()) {
            List<String> theirs = new ArrayList<>();
            int n = 0;
            for (CheatImport.Hit h : f.otherVersion) { if (!theirs.contains(CheatsPage.shortBuild(h.bid))) theirs.add(CheatsPage.shortBuild(h.bid)); n += h.cheats(); }
            List<String[]> lines = new ArrayList<>();
            lines.add(new String[] {"warning", "In the " + kind + ": build " + String.join(", ", theirs),
                    "Your game: " + yours + ", build " + CheatsPage.shortBuild(build) + ". None of the " + CheatsPage.count(n, "cheat") + " would hit the right places."});
            lines.add(new String[] {"info", "Look for cheats for " + yours, "The file has to be named " + build + ".txt or start with that build."});
            dialog(a, "These cheats are for another version", "Cheats only work on the exact build they were made for.", lines,
                    "Keep them anyway", () -> take(a, f, from, 0), "OK", null);
            return;
        }
        if (!f.otherGame.isEmpty()) {
            message(a, "These cheats are for another game", "The " + kind + " has them under the title ID " + f.otherGame.get(0).tid + ", not this game's. Nothing was added.");
            return;
        }
        if (!f.noBuild.isEmpty()) {
            List<String[]> lines = new ArrayList<>();
            lines.add(new String[] {"info", "Name it " + build + ".txt", "Or start it with the line build " + build + ", if it was made for " + yours + "."});
            dialog(a, "These cheats do not name their version", "A cheat file has to say which build of the game it was made for. Nothing was added.", lines, null, null, "OK", null);
            return;
        }
        message(a, "No cheats in it", "There is no cheat file in the " + kind + ". Cheats are text files in Atmosphère or emulator cheat folders; a mod is a zip or a folder with romfs or exefs folders.");
    }

    /** The pick's sources added (one per Eden or Ryujinx set, else one), on; n: the game's cheats, for the line after */
    private static void take(Activity a, CheatImport.Found f, String from, int n) {
        CheatsPage.Game g = CheatsPage.shown();
        if (g == null) return;
        File folder = CheatsBridge.folder(a, g.titleId);
        List<String> added = new ArrayList<>();
        try {
            long now = System.currentTimeMillis();
            for (Map.Entry<String, Map<String, String>> e : f.sources().entrySet()) added.add(CheatSources.add(folder, e.getKey(), from, e.getValue(), now++).name);
        } catch (IOException | RuntimeException e) {
            Feel.refused(a);
            android.util.Log.w("peanuts", "cheats: adding a source: " + e);
            message(a, "Not added", "The cheats could not be kept in the app's storage" + (added.isEmpty() ? "" : " (" + String.join(", ", added) + " was)") + ". Free some space and add them again.");
            CheatsPage.rebuild();
            return;
        }
        Feel.accepted(a);
        dev.peanuts.ui.Toasts.makeText(a, n > 0 ? "Added " + CheatsPage.count(n, "cheat") + ". Turn on the ones you want." : "Kept for another version.", Toast.LENGTH_LONG).show();
        CheatsPage.rebuild();
    }

    // ---- The dialogs, in the app's AlertDialog look ----

    private static void message(Activity a, String title, String text) {
        AlertDialog d = new dev.peanuts.ui.Sheet(a).setTitle(title).setMessage(text).setPositiveButton("OK", null).create();
        Feel.dialog(d);
        d.show();
    }

    /** A dialog with a lead and lines of an icon, a heading and a line under it (icon: check, info, warning) */
    private static void dialog(Activity a, String title, String lead, List<String[]> lines, String negative, Runnable onNegative, String positive, Runnable onPositive) {
        Sheet.Body box = new Sheet.Body(a);
        box.text(lead).setLineSpacing(0, 1.15f);
        for (String[] line : lines) {
            LinearLayout r = PUi.row(a);
            r.setGravity(android.view.Gravity.TOP);
            TextView tile = PUi.text(a, "", 12, R.color.bn_text, 400);
            tile.setBackground(PUi.round(PUi.col(a, R.color.bn_tint), PUi.dp(a, 10), 0, 0));
            r.addView(tile, new LinearLayout.LayoutParams(PUi.dp(a, 32), PUi.dp(a, 32)));
            Icons.tile(tile, line[0]);
            LinearLayout col = new LinearLayout(a);
            col.setOrientation(LinearLayout.VERTICAL);
            col.setPaddingRelative(PUi.dp(a, 12), PUi.dp(a, 1), 0, 0);
            col.addView(PUi.text(a, line[1], 15, R.color.bn_text, 600));
            TextView sub = PUi.small(a, line[2]);
            sub.setLineSpacing(0, 1.1f);
            col.addView(sub);
            r.addView(col, PUi.weight());
            box.group(r);   // a line, not a pressable row: no inner room of its own to stand on
        }
        AlertDialog.Builder b = PUi.sheet(a, title, box);
        if (positive != null) b.setPositiveButton(positive, onPositive == null ? null : Feel.confirm((x, w) -> onPositive.run()));
        if (negative != null) b.setNegativeButton(negative, onNegative == null ? null : (x, w) -> onNegative.run());
        AlertDialog d = b.create();
        Feel.dialog(d);
        d.show();
    }

}
