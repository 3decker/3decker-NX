package dev.peanuts.settings;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.Toast;

import java.io.File;
import java.io.IOException;
import java.util.List;

import dev.peanuts.CompanionLines;
import dev.peanuts.build.Companions;
import dev.peanuts.ui.CompanionGame;

/**
 * The Companion section of a game's page (its Game tab, GameSettings.build; a PEANUTS hook, HOOKS.md): the installed companion and the catalog's version, Install /
 * Update / Remove, and whether the companion loads ("Second screen": Physical / Off, On by default on every device, kept in the "peanuts" prefs as second_screen_&lt;title ID&gt; for
 * dev.peanuts.Companion to read: a second screen shows it, else a TV or the in-game menu's Companion row). Rows are upstream's Ui.Setting and Ui.button, reached through SectionUi.
 */
public final class CompanionSection {
    public static final String PREFS = "peanuts", KEY_SECOND_SCREEN = "second_screen_", PHYSICAL = "physical", OFF = "off";

    private CompanionSection() {}

    /** dev.peanuts.Games.Entry.companionRoot for a game's pack folder: &lt;pack&gt;/../peanuts, or null without a pack */
    public static File root(String packDir) {
        return packDir == null || packDir.isEmpty() ? null : new File(new File(packDir).getParentFile(), "peanuts");
    }

    /**
     * The package folder in a companion root whose manifest names this title, null when none does. The app's own packs share one root (packs/peanuts holds
     * every game's package), so "the first folder there" is another game's companion as often as not. The rule is the runtime's (dm/peanuts/peanuts.c
     * rt_scan_root): a folder that is not hidden and not a swap's ".new" or ".old", whose dualscreen/manifest.json has this title_id in its first 4 KiB.
     * Reads a small file per folder: off the main thread, or once per render as the section does
     */
    public static String packageFor(File root, String titleId) {
        long want;
        try { want = Long.parseUnsignedLong(titleId == null ? "" : titleId.trim(), 16); } catch (NumberFormatException e) { return null; }
        String[] names = root == null ? null : root.list();
        if (names == null || want == 0) return null;
        java.util.Arrays.sort(names);
        for (String n : names) {
            if (n.startsWith(".") || n.endsWith(".new") || n.endsWith(".old")) continue;
            if (manifestTitle(new File(new File(root, n), "dualscreen/manifest.json")) == want) return n;
        }
        return null;
    }

    /** 3DECKER-NX: every package folder of this title, in the same order: more than one only when two companions were left in place at once (Installer.settle) */
    public static List<String> packagesFor(File root, String titleId) {
        List<String> out = new java.util.ArrayList<>();
        long want;
        try { want = Long.parseUnsignedLong(titleId == null ? "" : titleId.trim(), 16); } catch (NumberFormatException e) { return out; }
        String[] names = root == null ? null : root.list();
        if (names == null || want == 0) return out;
        java.util.Arrays.sort(names);
        for (String n : names)
            if (!n.startsWith(".") && !n.endsWith(".new") && !n.endsWith(".old") && manifestTitle(new File(new File(root, n), "dualscreen/manifest.json")) == want) out.add(n);
        return out;
    }

    /** The title a package's manifest names (the hex digits of its first "title_id"), 0 when it names none or does not read */
    public static long manifestTitle(File manifest) {
        byte[] b = new byte[4095];
        int n = 0;
        try (java.io.InputStream in = new java.io.FileInputStream(manifest)) {
            for (int k; n < b.length && (k = in.read(b, n, b.length - n)) > 0; ) n += k;
        } catch (IOException e) {
            return 0;
        }
        String head = new String(b, 0, n, java.nio.charset.StandardCharsets.ISO_8859_1);
        int at = head.indexOf("\"title_id\"");
        at = at < 0 ? -1 : head.indexOf('"', at + 10);
        if (at < 0) return 0;
        int from = at + 1;
        while (from < head.length() && Character.isWhitespace(head.charAt(from))) from++;
        if (head.startsWith("0x", from) || head.startsWith("0X", from)) from += 2;
        int to = from;
        while (to < head.length() && to - from < 16 && Character.digit(head.charAt(to), 16) >= 0) to++;
        try { return to == from ? 0 : Long.parseUnsignedLong(head.substring(from, to), 16); } catch (NumberFormatException e) { return 0; }
    }

    public static String secondScreen(Context c, String titleId) {
        String v = prefs(c).getString(KEY_SECOND_SCREEN + titleId, null);
        return v != null ? v : PHYSICAL;   // not chosen: On, also without a second screen (a TV or the in-game menu shows it)
    }

    public static void secondScreen(Context c, String titleId, String v) {
        prefs(c).edit().putString(KEY_SECOND_SCREEN + titleId, v).apply();
    }

    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(PREFS, Context.MODE_MULTI_PROCESS); }

    /** The section: a label, the companion row with its buttons, the second-screen row. companionRoot null (no pack yet): Install is off and the row says so */
    public static View view(Context ctx, String titleId, File companionRoot) {
        LinearLayout box = new LinearLayout(ctx);
        box.setOrientation(LinearLayout.VERTICAL);
        SectionUi ui = new SectionUi(ctx);
        box.addView(ui.section("Companion"), SectionUi.lp(0, 12));
        new Rows(ctx, ui, titleId, companionRoot, box).render();
        return box;
    }

    /** The rows' state and async work; render() rebuilds them in place. Found in review: installedPkg/installedVersion/installedVerified are a cache, filled by
     * refreshInstalled() - a directory scan plus a reflective file read - and only ever refreshed there, never from render() itself. Without this, every single
     * progress tick of an install (several a second on a slow download) re-scanned the companion folder and re-read installed.json on the UI thread for no reason,
     * since render() during a busy install only ever shows busyText anyway. */
    private static final class Rows {
        final Context c;
        final SectionUi ui;
        final String titleId;
        final File root;
        final LinearLayout box;
        final Handler main = new Handler(Looper.getMainLooper());
        List<Companions.Item> catalog;
        String catalogError;
        boolean busy;
        String busyText = "", busyPkg;   // busyPkg: the companion that is being changed, for a game with two
        final LinearLayout body;
        View buttonsRow;   // the row of Install / Update / Remove / Versions of the last render (null: none)
        // The installed-state cache (found in review): stale until refreshInstalled() runs, which render() asks for only on its first call and after fetch/install/remove finish
        boolean installedKnown;
        String installedPkg, installedVersion;
        boolean installedVerified;
        final java.util.Map<String, String> kept = new java.util.HashMap<>();   // package → the newest version kept on this device, of a companion not in use
        final CompanionGame game;
        String[] packNotice;   // {title, sentence} when the pack lacks what the installed companion needs of it (dev.peanuts.pack.PackUpgrade.notice), else null

        Rows(Context c, SectionUi ui, String titleId, File root, LinearLayout box) {
            this.c = c; this.ui = ui; this.titleId = titleId; this.root = root; this.box = box;
            game = CompanionGame.of(c, titleId);
            body = new LinearLayout(c);
            body.setOrientation(LinearLayout.VERTICAL);
            box.addView(body, SectionUi.lp(0, 0));
            fetch();
        }

        void fetch() {
            new Thread(() -> {
                List<Companions.Item> it = null; String err = null;
                try {
                    it = Companions.fetch();
                    dev.peanuts.Installer.settle(root, titleId, CompanionLines.names(CompanionLines.ofTitle(it, titleId)), c);   // 3DECKER-NX: each companion in its own folder, one in use
                } catch (IOException | RuntimeException e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
                final List<Companions.Item> fit = it; final String ferr = err;
                main.post(() -> {
                    catalog = fit; catalogError = ferr; installedKnown = false;
                    View had = buttonsRow;
                    render();
                    if (had == null && buttonsRow != null) dev.peanuts.ui.Feel.appeared(buttonsRow);   // Install / Versions came with the catalog: they fade in, once (a progress tick's render never does)
                });
            }, "peanuts-catalog").start();
        }

        /** The one place that touches disk for the installed package's state (found in review): a directory scan (packageFor) plus installed.json's version
         * and verified flag. Called from render() only when installedKnown is false - set true right after, so a busy install's progress ticks (which call render()
         * every update) reuse the cached values instead of re-scanning. */
        void refreshInstalled(List<Companions.Item> lines) {
            // Self-heal before reading anything: a killed install/switch is completed or rolled back here, never left with no active companion. The package
            // name to repair can only come from the catalog item at this point (a fully-vanished active folder has no manifest for packageFor to find).
            for (Companions.Item item : lines) Companions.repair(root, item.packageName, c);   // ctx = c: skips while the game is running (the lock alone does not cover that; found in review)
            installedPkg = dev.peanuts.Installer.inUse(root, CompanionLines.names(lines));
            if (installedPkg == null) installedPkg = packageFor(root, titleId);   // without the catalog, or one the catalog does not name: the package of this title, not the first of the shared folder (another game's, with its Remove)
            installedVersion = installedPkg == null ? null : Companions.installedVersion(root, installedPkg);
            installedVerified = installedPkg != null && installedVersion != null && Companions.installedVerified(root, installedPkg);
            kept.clear();   // 3DECKER-NX: what the companion not in use has on this device: it goes back in without a download
            if (lines.size() > 1) for (Companions.Item item : lines) {
                List<String> v = item.packageName.equals(installedPkg) ? null : Companions.localVersions(root, item.packageName);
                if (v != null && !v.isEmpty()) kept.put(item.packageName, v.get(0));
            }
            packNotice = installedPkg == null || installedVersion == null || root == null ? null : dev.peanuts.pack.PackUpgrade.notice(c, titleId, new File(root, installedPkg));
            installedKnown = true;
        }

        void render() {
            body.removeAllViews();
            List<Companions.Item> lines = catalog == null ? java.util.Collections.emptyList() : CompanionLines.ofTitle(catalog, titleId);
            if (!installedKnown) refreshInstalled(lines);
            buttonsRow = null;
            if (lines.size() < 2) line(lines.isEmpty() ? null : lines.get(0), null, installedPkg, installedVersion, null);
            else for (Companions.Item item : lines) {   // 3DECKER-NX: a game with two companions: one row each, the first published first, compared only with itself
                boolean used = item.packageName.equals(installedPkg);
                line(item, CompanionLines.label(item.packageName, lines.get(0).packageName), used ? installedPkg : null, used ? installedVersion : null, kept.get(item.packageName));
            }
            if (root != null && c instanceof Activity) body.addView(ui.setting("📦", "Install from file", "A .dsmod.zip on this device. No internet needed.", busy ? null : v -> installFromFile()), SectionUi.lp(0, 0));
            // A pack built before the app kept the game's original code, which the last start could not add: the companion works with less, and only this row says so
            if (installedVersion != null && packNotice != null) body.addView(ui.setting("⚠️", packNotice[0], packNotice[1], null), SectionUi.lp(0, 0));
            String ss = secondScreen(c, titleId);
            body.addView(ui.setting("📱", "Second screen", ss.equals(OFF) ? "Off: the companion does not load" : dev.peanuts.Companion.hasSecondDisplay(c) ? "On: the companion shows on the second screen" : "On: Companion in the in-game menu opens it",
                    v -> new dev.peanuts.ui.Sheet(c).setTitle("Second screen").setSingleChoiceItems(new String[] {"On", "Off"}, ss.equals(OFF) ? 1 : 0, (d, w) -> {
                        dev.peanuts.ui.Feel.picked(d);
                        secondScreen(c, titleId, w == 1 ? OFF : PHYSICAL);
                        d.dismiss();
                        render();
                    }).setNegativeButton("Cancel", null).show()), SectionUi.lp(0, 0));
        }

        /** One companion's row and buttons. label: its name when the game has two, else null; have: its installed version when it is the one in use; keptVersion: one kept on this device */
        void line(Companions.Item item, String label, String pkg, String have, String keptVersion) {
            boolean update = item != null && CompanionLines.update(item, have);
            CharSequence value;
            if (busy && (label == null || item.packageName.equals(busyPkg))) value = busyText;
            else if (have != null) value = dev.peanuts.ui.PUi.joined("Installed: version " + have, !installedVerified ? "unverified" : null,
                    item == null ? (catalog == null && catalogError == null ? "checking the catalog…" : null) : update ? "update " + item.version + " available" : "up to date");
            else if (item != null) value = dev.peanuts.ui.PUi.joined(keptVersion != null ? dev.peanuts.ui.Lang.format(c, "On this device, not in use: version {}", keptVersion) : "Available: version " + item.version,
                    game.line(c, item.notes), root == null ? "build the game first" : null);
            else if (catalog == null && catalogError == null) value = "Checking the catalog…";
            else if (catalogError != null) value = "Catalog not loaded. Check the connection.";
            else value = "No dual-screen companion for this game yet";
            boolean hasVersions = root != null && (item != null || have != null) && c instanceof Activity;
            View.OnClickListener openVersions = !hasVersions ? null : v -> dev.peanuts.ui.CompanionVersions.open((Activity) c, titleId, item == null ? null : item.packageName, () -> { installedKnown = false; render(); });
            body.addView(ui.setting("🖥️", label == null ? "Dual-screen companion" : label, value, openVersions), SectionUi.lp(0, 0));
            LinearLayout buttons = SectionUi.buttons(c);
            if (have == null && keptVersion != null) SectionUi.add(buttons, ui.button("Use", SectionUi.PRIMARY, v -> ask(item, label, keptVersion)), !busy && root != null);
            else if (have == null && item != null) SectionUi.add(buttons, ui.button("Install", SectionUi.PRIMARY, v -> ask(item, label, null)), !busy && root != null);
            if (update) SectionUi.add(buttons, ui.button("Update", SectionUi.PRIMARY, v -> install(item, null, false)), !busy);
            if (have != null) SectionUi.add(buttons, ui.button("Remove", SectionUi.DANGER, v -> remove(pkg)), !busy);
            if (hasVersions) SectionUi.add(buttons, ui.button("Versions", SectionUi.QUIET, openVersions), !busy);
            if (buttons.getChildCount() == 0) return;
            if (buttonsRow == null) buttonsRow = buttons;
            body.addView(buttons, SectionUi.lp(0, 0));
        }

        /** Install or Use: with the game's other companion in use, that is asked first */
        void ask(Companions.Item item, String label, String keptVersion) {
            List<String> names = CompanionLines.names(CompanionLines.ofTitle(catalog, titleId));
            if (installedVersion == null || label == null) install(item, keptVersion, false);
            else CompanionGame.askChange(c, CompanionLines.label(installedPkg, names.get(0)), label, () -> install(item, keptVersion, false), null);
        }

        /** keptVersion: that version from this device (no download), null: the catalog's; anyway: also when it is not made for the game's version */
        void install(Companions.Item item, String keptVersion, boolean anyway) {
            if (root == null) { dev.peanuts.ui.Feel.refused(c); dev.peanuts.ui.Toasts.makeText(c, "Build the game first. Its companion is installed next to the build.", Toast.LENGTH_LONG).show(); return; }
            String version = keptVersion != null ? keptVersion : item.version;
            busyPkg = item.packageName;
            busy = true; busyText = keptVersion != null ? "Installing" : "Downloading version " + item.version + "…";
            render();
            new Thread(() -> {
                String err = null; boolean other = false;
                try {
                    if (keptVersion != null) Companions.activateLocal(root, item.packageName, keptVersion, game.build, anyway, c);
                    else Companions.install(item, root, c.getCacheDir(), (what, done, total) -> main.post(() -> { busyText = what + (total > 0 ? " " + (done * 100 / total) + " %" : ""); render(); }), game.build, anyway, c);   // ctx = c: refuses with "close the game first" while the game is running (found in review)
                } catch (dev.peanuts.Installer.OtherGameVersion e) { other = true;
                } catch (IOException | RuntimeException e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
                final String ferr = err; final boolean fother = other;
                main.post(() -> {
                    busy = false;
                    if (fother) { render(); if (box.isAttachedToWindow()) game.askOtherVersion(c, keptVersion != null && !keptVersion.equals(item.version) ? "" : item.notes, () -> install(item, keptVersion, true), null); return; }
                    installedKnown = false;   // Found in review: the one point this cache is invalidated - an install actually finished, not merely ticked
                    if (ferr == null) dev.peanuts.ui.Feel.accepted(c); else dev.peanuts.ui.Feel.refused(c);   // the install ended: done, or refused
                    dev.peanuts.ui.Toasts.makeText(c, ferr == null ? "Installed version " + version + ". It shows on the second screen the next time the game starts." : "Not installed: " + ferr, Toast.LENGTH_LONG).show();
                    render();
                });
            }, "peanuts-install").start();
        }

        /** Install from file: the companions page picks the file and installs it with the catalog's installer (dev.peanuts.CompanionImport), for this game
         *  only; the rows read the installed version again when this page has the focus back */
        void installFromFile() {
            c.startActivity(new android.content.Intent().setClassName(c.getPackageName(), "dev.peanuts.CatalogActivity").putExtra(dev.peanuts.CatalogActivity.EXTRA_TITLE, titleId));
            android.view.ViewTreeObserver.OnWindowFocusChangeListener[] back = new android.view.ViewTreeObserver.OnWindowFocusChangeListener[1];
            back[0] = has -> {
                if (!has) return;
                box.getViewTreeObserver().removeOnWindowFocusChangeListener(back[0]);
                installedKnown = false;
                render();
            };
            box.getViewTreeObserver().addOnWindowFocusChangeListener(back[0]);
        }

        void remove(String pkg) {
            new dev.peanuts.ui.Sheet(c).setTitle("Remove the companion?").setMessage("The dual-screen companion is deleted from this device. The catalog can install it again.")
                    .setPositiveButton("Remove", dev.peanuts.ui.Feel.confirm((d, w) -> {
                        // off the UI thread: the delete walks shared storage and waits for the package's lock (an install of it may be downloading).
                        // Meanwhile the row says so and its buttons rest, as for an install (it showed nothing, and Remove could be tapped again)
                        busyPkg = pkg;
                        busy = true; busyText = "Removing the companion…";
                        render();
                        Handler mainUi = new Handler(Looper.getMainLooper());
                        new Thread(() -> {
                            String err = null;
                            try { Companions.remove(root, pkg, c); } catch (IOException | RuntimeException e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
                            final String ferr = err;
                            mainUi.post(() -> {
                                busy = false;
                                if (ferr != null) dev.peanuts.ui.Feel.refused(c);
                                dev.peanuts.ui.Toasts.makeText(c, ferr == null ? "Removed" : "Remove failed: " + ferr, ferr == null ? Toast.LENGTH_SHORT : Toast.LENGTH_LONG).show();
                                installedKnown = false;
                                render();
                            });
                        }, "peanuts-companion-remove").start();
                    })).setNegativeButton("Cancel", null).show();
        }
    }
}
