package dev.peanuts;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import dev.peanuts.ui.CompanionGame;
import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * Companions (Settings › Screens › Companions): the catalog of Eden Duo companion packages, a Banana page (PUi.page, a header with Back) of list cards: the games in
 * the launcher's list first, with Install / Update / Remove, then every other companion. A package installs beside the game's pack (<title ID>-work/peanuts/<Name>/);
 * the game picks it up at its next start. Games without a pack yet are listed but cannot take a package. Install from file puts in a .dsmod.zip from the
 * device without the catalog (CompanionImport, the same installer); a game's Companion section opens this page for that with {@link #EXTRA_TITLE}.
 */
public final class CatalogActivity extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private LinearLayout list;
    private TextView status;
    private List<Games.Entry> games = new ArrayList<>();
    private List<Catalog.Item> items = new ArrayList<>();

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(PUi.col(this, dev.nxnative.android.R.color.bn_bg));
        setContentView(frame);
        LinearLayout content = PUi.page(this, frame, 640);
        content.addView(PUi.header(this, PUi.back(this, v -> finish()), "Dual-screen companions", PUi.button(this, "Refresh", PUi.Kind.TONAL, v -> load())));
        // Install from file: a .dsmod.zip on the device, for when the catalog cannot be reached (it shows with the catalog or without it)
        LinearLayout fileCard = PUi.add(content, PUi.listCard(this), 12);
        PUi.Setting file = new PUi.Setting(this, "", "Install from file", v -> pickFile()).value("A .dsmod.zip on this device. No internet needed.").chevron(this);
        dev.peanuts.ui.Icons.tile((TextView) file.view.getChildAt(0), "pack-in");
        fileCard.addView(file.view);
        status = PUi.small(this, "");
        PUi.add(content, status, 12);
        list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        PUi.add(content, list, 8);
        forTitle = getIntent().getStringExtra(EXTRA_TITLE);
        if (forTitle == null) load();
        else {   // opened by a game's Companion section for its Install from file: the picker at once, and back to the game when it is done
            status.setText("Pick the companion's .dsmod.zip file.");
            if (saved == null) pickFile();
        }
    }

    // ---- Install from file (CompanionImport: the catalog install's own checks and swap, Installer.installFile) ----

    /** A game's Companion section opens this page with its title ID: the picked file must be that game's companion, and the page closes when it is done */
    public static final String EXTRA_TITLE = "dev.peanuts.companion_title";
    private static final int REQ_FILE = 1;
    private static final String[] ZIP_TYPES = {"application/zip", "application/x-zip-compressed", "application/x-zip", "application/octet-stream"};   // a .dsmod.zip is often octet-stream
    private String forTitle;

    private void pickFile() {
        android.content.Intent i = new android.content.Intent(android.content.Intent.ACTION_OPEN_DOCUMENT).addCategory(android.content.Intent.CATEGORY_OPENABLE)
                .setType("*/*").putExtra(android.content.Intent.EXTRA_MIME_TYPES, ZIP_TYPES);
        try { startActivityForResult(i, REQ_FILE); }
        catch (android.content.ActivityNotFoundException e) { dev.peanuts.ui.Toasts.makeText(this, "This device has no file picker.", Toast.LENGTH_LONG).show(); if (forTitle != null) finish(); }
    }

    @Override protected void onActivityResult(int request, int code, android.content.Intent data) {
        super.onActivityResult(request, code, data);
        if (request != REQ_FILE) return;
        android.net.Uri uri = code == RESULT_OK && data != null ? data.getData() : null;
        if (uri == null) { if (forTitle != null) finish(); return; }   // cancelled
        status.setText("Reading the file…");
        new Thread(() -> {
            File zip = null; String err = null;
            String name = CompanionImport.displayName(this, uri);
            try { zip = CompanionImport.copy(this, uri); } catch (java.io.IOException e) { err = "The file could not be read: " + e.getMessage(); }
            final File fzip = zip; final String ferr = err;
            ui.post(() -> {
                if (isFinishing() || isDestroyed()) { if (fzip != null) fzip.delete(); return; }
                if (ferr != null) fileDone("Not installed", ferr, false);
                else installFile(fzip, name, false, false, false);
            });
        }, "peanuts-companion-file").start();
    }

    /** Installs the copied file (deleted at the end, also when the answer is No to an older version) */
    private void installFile(File zip, String name, boolean allowOlder, boolean anyway, boolean change) {
        status.setText("Installing from the file…");
        new Thread(() -> {
            CompanionImport.Done done = null; String err = null, older = null; boolean other = false; Installer.OtherInUse inUse = null;
            try {
                done = CompanionImport.install(this, zip, name, forTitle, allowOlder, anyway, change, (what, n, total) -> ui.post(() -> status.setText("Installing from the file… " + (total > 0 ? (n * 100 / total) + " %" : n + " files"))));
            } catch (CompanionFile.Refused e) {
                if (CompanionFile.Refused.OLDER.equals(e.code)) older = e.getMessage(); else err = e.getMessage();
            } catch (Installer.OtherGameVersion e) { other = true;
            } catch (Installer.OtherInUse e) { inUse = e;
            } catch (java.io.IOException | RuntimeException e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
            String title = null;
            if (other) try { title = CompanionFile.read(zip, name).titleId; } catch (java.io.IOException e) { other = false; err = e.getMessage(); }
            if (older == null && !other && inUse == null) zip.delete();
            final CompanionImport.Done fdone = done; final String ferr = err, folder = older, ftitle = title; final boolean fother = other; final Installer.OtherInUse fused = inUse;
            ui.post(() -> {
                if (isFinishing() || isDestroyed()) { zip.delete(); return; }
                if (fused != null) {   // 3DECKER-NX: the game's other companion is in use: never replaced without a word
                    CompanionGame.askChange(this, fused.now, fused.next, () -> installFile(zip, name, allowOlder, anyway, true), () -> { zip.delete(); fileDone(null, null, false); });
                    return;
                }
                if (fother) {   // 3DECKER-NX: not made for the game's version: asked first
                    CompanionGame.of(this, ftitle).askOtherVersion(this, "", () -> installFile(zip, name, allowOlder, true, change), () -> { zip.delete(); fileDone(null, null, false); });
                    return;
                }
                if (folder != null) {
                    new dev.peanuts.ui.Sheet(this).setTitle("Install an older version?").setMessage(folder + " Install it anyway? The installed version stays on this device, and Versions can switch back to it.")
                            .setPositiveButton("Install older", (d, w) -> installFile(zip, name, true, anyway, change))
                            .setNegativeButton("Cancel", (d, w) -> { zip.delete(); fileDone(null, null, false); })
                            .setOnCancelListener(d -> { zip.delete(); fileDone(null, null, false); }).show();
                    return;
                }
                if (ferr != null) fileDone("Not installed", ferr, false);
                else fileDone(fdone.result.changed() ? "Companion installed" : "Already installed", fdone.message(), true);
            });
        }, "peanuts-companion-file").start();
    }

    /** The answer in a dialog (title null: none, the user said No); a game's section gets its page back after it */
    private void fileDone(String title, String message, boolean ok) {
        status.setText("");
        if (title == null) { if (forTitle != null) finish(); else load(); return; }
        if (ok) dev.peanuts.ui.Feel.accepted(this); else dev.peanuts.ui.Feel.refused(this);
        new dev.peanuts.ui.Sheet(this).setTitle(title).setMessage(message).setPositiveButton("OK", null)
                .setOnDismissListener(d -> { if (forTitle != null) finish(); else load(); }).show();
    }

    private void load() {
        if (busy) return;
        status.setText("Loading the catalog…");
        list.removeAllViews();
        new Thread(() -> {
            List<Games.Entry> g = Games.load(this);
            List<Catalog.Item> it; String err = null;
            try { it = Catalog.fetch(); } catch (Exception e) { it = new ArrayList<>(); err = e.toString(); }
            long at = Catalog.savedAt();
            java.util.Map<String, CompanionGame> about = new java.util.HashMap<>();
            for (Games.Entry x : g) {   // 3DECKER-NX: each game's version; and of a game with two companions, each in its own folder and one in use
                List<Catalog.Item> lines = CompanionLines.ofTitle(it, x.titleId);
                if (!lines.isEmpty()) about.put(x.titleId, CompanionGame.of(this, x.titleId));
                if (lines.size() > 1) Installer.settle(x.companionRoot(), x.titleId, CompanionLines.names(lines), this);
            }
            final List<Catalog.Item> fit = it; final String ferr = err;
            ui.post(() -> {
                if (isFinishing() || isDestroyed()) return;
                games = g; items = fit; versions = about;
                String saved = at == 0 || ferr != null ? null : Lang.format(this, "The internet list could not be read. This is the one saved on {}.", Lang.date(this, at));   // 3DECKER-NX: the last good list
                status.setText(ferr != null ? "The catalog could not be loaded. Check the connection, then open it again." : saved != null ? saved
                        : PUi.joined(fit.size() + " dual-screen companions in the catalog", g.size() + (g.size() == 1 ? " game" : " games") + " in your list"));
                render();
            });
        }, "peanuts-catalog").start();
    }

    private java.util.Map<String, CompanionGame> versions = new java.util.HashMap<>();   // title ID → the game's version, of the games that have a companion
    private boolean busy;   // an install, an update or Update all runs: the page's buttons rest

    /** A companion in use that has a newer version of its own line */
    private static final class Newer {
        final Games.Entry game; final Catalog.Item item;
        Newer(Games.Entry game, Catalog.Item item) { this.game = game; this.item = item; }
    }

    private List<Newer> newer() {
        List<Newer> out = new ArrayList<>();
        java.util.Set<String> seen = new java.util.HashSet<>();
        for (Games.Entry g : games) {
            File root = g.companionRoot();
            if (root == null || !seen.add(root + "|" + g.titleId)) continue;   // a game can be in the list twice, with one place for its companion
            for (Catalog.Item i : CompanionLines.ofTitle(items, g.titleId)) if (CompanionLines.update(i, Installer.installedVersion(root, i.packageName))) out.add(new Newer(g, i));
        }
        return out;
    }

    /** Update all: one after the other. One that is not made for the game's version is left as it is, never put in by itself */
    private void updateAll(List<Newer> all) {
        busy = true;
        render();
        new Thread(() -> {
            int done = 0;
            List<String> other = new ArrayList<>(), failed = new ArrayList<>();
            for (int k = 0; k < all.size(); k++) {
                Newer n = all.get(k);
                int at = k + 1;
                ui.post(() -> status.setText(Lang.format(this, "Updating {}, {} of {}", n.game.name, at, all.size())));
                try { Installer.install(n.item, n.game.companionRoot(), getCacheDir(), null, CompanionGame.of(this, n.game.titleId).build, false, this); done++; }
                catch (Installer.OtherGameVersion e) { other.add(n.game.name); }
                catch (java.io.IOException | RuntimeException e) { failed.add(n.game.name + ": " + (e.getMessage() == null ? e.toString() : e.getMessage())); }
            }
            StringBuilder m = new StringBuilder(Lang.format(this, "Companions updated: {}.", done));
            if (!other.isEmpty()) m.append("\n\n").append(Lang.format(this, "Left as they are, because the new one is for another game version: {}.", String.join(", ", other)));
            if (!failed.isEmpty()) m.append("\n\n").append(Lang.any(this, "Not updated:")).append('\n').append(String.join("\n", failed));
            ui.post(() -> {
                busy = false;
                if (isFinishing() || isDestroyed()) return;
                status.setText("");
                if (failed.isEmpty()) dev.peanuts.ui.Feel.accepted(this); else dev.peanuts.ui.Feel.refused(this);
                new dev.peanuts.ui.Sheet(this).setTitle("Update all").setMessage(m.toString()).setPositiveButton("OK", null).show();
                render();
            });
        }, "peanuts-companion-update-all").start();
    }

    private void render() {
        list.removeAllViews();
        // The user's games first, then every other companion
        List<Catalog.Item> rest = new ArrayList<>(items);
        List<Newer> newer = newer();
        if (!newer.isEmpty()) {   // 3DECKER-NX: how many are behind, and all of them at once
            LinearLayout card = PUi.add(list, PUi.listCard(this), 0);
            PUi.Setting s = new PUi.Setting(this, "", Lang.format(this, "Updates: {}", newer.size()), null).value("For the companions you have installed.");
            dev.peanuts.ui.Icons.tile((TextView) s.view.getChildAt(0), "companion");
            Button b = PUi.button(this, "Update all", PUi.Kind.PRIMARY, v -> updateAll(newer));
            b.setEnabled(!busy);
            s.view.addView(b);
            card.addView(s.view);
        }
        if (!games.isEmpty()) {
            PUi.add(list, PUi.section(this, "Your games"), newer.isEmpty() ? 0 : PUi.SECTION_GAP);
            LinearLayout card = PUi.add(list, PUi.listCard(this), 8);
            for (Games.Entry g : games) {
                List<Catalog.Item> lines = CompanionLines.ofTitle(items, g.titleId);
                rest.removeAll(lines);
                if (lines.isEmpty()) card.addView(row(g, null, lines));
                for (Catalog.Item i : lines) card.addView(row(g, i, lines));   // 3DECKER-NX: a game with two companions: a row each
            }
        }
        if (!rest.isEmpty()) {
            PUi.add(list, PUi.section(this, "For games you have not added yet"), games.isEmpty() ? 0 : PUi.SECTION_GAP);
            LinearLayout card = PUi.add(list, PUi.listCard(this), 8);
            for (Catalog.Item i : rest) card.addView(row(null, i, CompanionLines.ofTitle(items, i.titleId)));
        }
        if (games.isEmpty() && items.isEmpty()) PUi.add(list, PUi.body(this, "Nothing to show."), 0);
    }

    /** lines: the game's companions, this item among them */
    private LinearLayout row(Games.Entry g, Catalog.Item item, List<Catalog.Item> lines) {
        String label = lines.size() < 2 ? null : CompanionLines.label(item.packageName, lines.get(0).packageName);
        String name = g != null ? g.name : item.gameName;
        File root = g != null ? g.companionRoot() : null;
        String installed = root != null && item != null ? Installer.installedVersion(root, item.packageName) : null;
        boolean update = item != null && CompanionLines.update(item, installed);   // a newer version of its own line; a test version from a file is not "updated" to an older one
        String first = g != null && root == null ? "build the game first" : null;
        CompanionGame about = g == null ? null : versions.get(g.titleId);
        String fits = item == null || installed != null && !update ? null : about != null ? about.line(this, item.notes) : CompanionGame.plain(this, item.notes);
        CharSequence line = item == null ? PUi.joined("No dual-screen companion for this game yet", first)
                    : installed == null ? PUi.joined(label, item.version, String.format(Locale.US, "%.0f KB", item.size / 1024.0), fits, first)
                    : !update ? PUi.joined(label, "installed " + installed, "up to date", first) : PUi.joined(label, "installed " + installed, "update " + item.version, fits, first);
        boolean hasVersions = item != null && root != null;
        PUi.Setting s = new PUi.Setting(this, "", name, !hasVersions ? null : v -> dev.peanuts.ui.CompanionVersions.open(this, item.titleId, item.packageName, this::render)).value(line);
        dev.peanuts.ui.Icons.tile((TextView) s.view.getChildAt(0), "companion");
        if (hasVersions) s.chevron(this);
        if (item != null && root != null) {
            boolean remove = installed != null && !update;
            Button b = PUi.button(this, installed == null ? "Install" : remove ? "Remove" : "Update", remove ? PUi.Kind.DANGER : PUi.Kind.TONAL, null);
            b.setEnabled(!busy);
            File froot = root;
            b.setOnClickListener(v -> {
                if (remove) {
                    PUi.confirmDanger(this, "Remove the companion?", name + "'s dual-screen companion is deleted from this device. The game and its saves stay.", "Remove", () -> {
                        new Thread(() -> {   // off the UI thread: the delete walks shared storage and waits for the package's lock
                            String err = null;
                            try { Installer.remove(froot, item.packageName, this); }   // ctx = this: refuses while the game is running (found in review)
                            catch (java.io.IOException | RuntimeException e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
                            final String ferr = err;
                            ui.post(() -> {
                                if (isFinishing() || isDestroyed()) return;
                                dev.peanuts.ui.Toasts.makeText(this, ferr == null ? "Removed" : "Remove failed: " + ferr, ferr == null ? Toast.LENGTH_SHORT : Toast.LENGTH_LONG).show();
                                render();
                            });
                        }, "peanuts-companion-remove").start();
                    });
                    return;
                }
                String used = installed != null ? null : Installer.inUse(froot, CompanionLines.names(lines));
                if (used == null && lines.size() > 1 && installed == null) used = dev.peanuts.settings.CompanionSection.packageFor(froot, item.titleId);   // one put in by hand, which the catalog does not name
                if (used == null || lines.size() < 2) install(item, froot, false);
                else CompanionGame.askChange(this, CompanionLines.label(used, lines.get(0).packageName), label, () -> install(item, froot, false), null);   // 3DECKER-NX: the game's other companion is in use
            });
            s.view.addView(b);
        }
        return s.view;
    }

    private void install(Catalog.Item item, File root, boolean anyway) {
        if (busy) return;
        busy = true;
        render();
        status.setText("Installing " + item.packageName + " " + item.version + "…");
        new Thread(() -> {
            String err = null; boolean other = false;
            try {
                if (!root.isDirectory() && !root.mkdirs()) throw new java.io.IOException("cannot create " + root);
                Installer.install(item, root, getCacheDir(), (what, done, total) -> ui.post(() -> status.setText(what + " " + (total > 0 ? (done * 100 / total) + " %" : done + " files"))), CompanionGame.of(this, item.titleId).build, anyway, this);   // ctx = this: refuses while the game is running
            } catch (Installer.OtherGameVersion e) { other = true;
            } catch (Exception e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
            final String ferr = err; final boolean fother = other;
            ui.post(() -> {
                busy = false;
                if (isFinishing() || isDestroyed()) return;   // the screen closed during the download: no dialog on a gone window
                if (fother) {
                    status.setText("");
                    render();
                    CompanionGame.of(this, item.titleId).askOtherVersion(this, item.notes, () -> install(item, root, true), null);
                    return;
                }
                if (ferr == null) { status.setText("Installed " + item.packageName + " " + item.version + " into " + root); dev.peanuts.ui.Toasts.makeText(this, "Start the game to use it", Toast.LENGTH_LONG).show(); }
                else new dev.peanuts.ui.Sheet(this).setTitle("Install failed").setMessage(ferr).setPositiveButton("OK", null).show();
                render();
            });
        }, "peanuts-install").start();
    }
}
