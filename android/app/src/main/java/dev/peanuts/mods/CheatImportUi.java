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
 * Download mods (ModListUi: ModFetch, GameBanana) come from Cherry Native 1.2.0.
 * The pickers' results come back through MainActivity.onActivityResult → dev.peanuts.ui.LibrarySettings.result → {@link #result}.
 */
public final class CheatImportUi {
    private CheatImportUi() {}

    public static final int REQ_FILE = CheatsBridge.REQ_FILE, REQ_FOLDER = CheatsBridge.REQ_FOLDER;
    private static final int REQ_SAVE = 93;
    private static boolean waiting;   // a pick of this page is open (false after the app was killed under the picker: the result is left)
    static android.content.Context lang;   // for tx's templates
    private static String saving;     // the source whose zip the open picker is for

    /** Add: a file or a folder */
    public static void add(Activity a, String titleId) {
        lang = a.getApplicationContext();
        Sheet.Body box = new Sheet.Body(a);
        AlertDialog[] d = new AlertDialog[1];
        box.text(ModFetch.GAMEBANANA ? "Cheats or a mod for this game: from this device, or downloaded from the community databases and GameBanana."
                : "Cheats or a mod for this game: from this device, or cheats downloaded from the community databases.");
        PUi.Setting file = new PUi.Setting(a, "", "A file", Feel.row(v -> { d[0].dismiss(); pick(a, false); })).value("A .zip or a .txt").chevron(a);
        Icons.tile((TextView) file.view.getChildAt(0), "list");
        box.row(file.view);
        PUi.Setting folder = new PUi.Setting(a, "", "A folder", Feel.row(v -> { d[0].dismiss(); pick(a, true); })).value("With Atmosphère or emulator folders, or a mod's").chevron(a);
        Icons.tile((TextView) folder.view.getChildAt(0), "folder");
        box.row(folder.view);
        PUi.Setting web = new PUi.Setting(a, "", "Download cheats", Feel.row(v -> { d[0].dismiss(); download(a); })).value("From the community databases, for your version").chevron(a);
        Icons.tile((TextView) web.view.getChildAt(0), "list");
        box.row(web.view);
        if (ModFetch.GAMEBANANA) {
            PUi.Setting mods = new PUi.Setting(a, "", "Download mods", Feel.row(v -> { d[0].dismiss(); ModListUi.open(a); })).value("From GameBanana, ready to install").chevron(a);
            Icons.tile((TextView) mods.view.getChildAt(0), "folder");
            box.row(mods.view);
        }
        d[0] = PUi.sheet(a, "Add cheats or mods", box).setNegativeButton("Cancel", null).create();
        Feel.dialog(d[0]);
        d[0].show();
    }

    /** The list of the game's mods on GameBanana (ModListUi), for the Mods section's row */
    public static void downloadMods(Activity a) { if (ModFetch.GAMEBANANA) ModListUi.open(a); }

    /** An English text with its {} filled in order: dev.peanuts.ui.Lang translates it by the template */
    static String tx(String t, Object... args) {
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

    static void message(Activity a, String title, String text) {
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
