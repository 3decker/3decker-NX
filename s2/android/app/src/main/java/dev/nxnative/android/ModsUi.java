package dev.nxnative.android;

import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.widget.Toast;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Game settings' Mods row, for every game: a sheet that lists the game's mods (one switch for all, a switch and a bin for each) and imports a .zip as a
 * new one. The folders and the checks are Mods.java's; this class is the picker and the dialogs. Only &lt;files&gt;/mods/&lt;title ID&gt;/ is written, never a dump or a save.
 */
final class ModsUi {
    private ModsUi() {}

    static final int PICK_MOD = 63;
    private static Game pendingFor;

    static File root(Context c, String titleId) { return Mods.root(c.getFilesDir(), titleId); }

    /** The row, into Game settings' Game options */
    static void row(MainActivity a, Game g, java.util.function.Consumer<Ui.Setting> add, Runnable again) {
        File root = root(a, g.titleId);
        int on = Mods.on(root, Prefs.modsOff(a, g.titleId)), all = Mods.list(root).size();
        add.accept(new Ui.Setting(a, "🧩", Tx.s(R.string.game_mods), v -> sheet(a, g, again))
                .value(all == 0 ? Tx.s(R.string.game_mods_none) : Tx.s(R.string.game_mods_on_of, on, all))
                .badge(Tx.s(R.string.game_experimental)).note(Tx.s(R.string.game_mods_note)).chevron(a));
    }

    /** The Mods sheet: one switch for all, a row per mod with its switch and its bin, then Add. again: the page under it, when something changed */
    static void sheet(MainActivity a, Game g, Runnable again) { new Sheet(a, g, again).show(); }

    /** An English text in the app's language with each {} filled in order (3DECKER-NX: the app's own tables, S2Hooks.t) */
    private static String say(String s, Object... values) {
        StringBuilder out = new StringBuilder();
        int from = 0;
        for (Object v : values) {
            int i = s.indexOf("{}", from);
            if (i < 0) break;
            out.append(s, from, i).append(v);
            from = i + 2;
        }
        return out.append(s.substring(from)).toString();
    }

    /** 3DECKER-NX: the list as the Switch 1 page has it (dev.peanuts.settings.ModsSection) */
    private static final class Sheet {
        private final MainActivity a;
        private final Game g;
        private final Runnable again;
        private final File root;
        private final android.widget.LinearLayout body;
        private final java.util.Map<String, Long> sizes = new java.util.concurrent.ConcurrentHashMap<>();
        private android.app.AlertDialog dialog;
        private boolean changed;

        Sheet(MainActivity a, Game g, Runnable again) {
            this.a = a; this.g = g; this.again = again;
            root = root(a, g.titleId);
            body = new android.widget.LinearLayout(a);
            body.setOrientation(android.widget.LinearLayout.VERTICAL);
        }

        void show() {
            fill();
            dialog = Ui.sheet(a, Tx.s(R.string.game_mods_title, g.name), body).setNegativeButton(Tx.s(R.string.common_close), null)
                    .setOnDismissListener(d -> { if (changed && !a.isFinishing() && !a.isDestroyed()) again.run(); }).create();
            dialog.show();
            List<File> mods = Mods.list(root);
            if (!mods.isEmpty()) new Thread(() -> {
                for (File f : mods) sizes.put(f.getName(), Mods.bytes(f));
                a.runOnUiThread(() -> { if (dialog.isShowing()) fill(); });
            }, "s2-mod-sizes").start();
        }

        /** The rows again from what is kept; a controller stays on the row it was on */
        private void fill() {
            int focused = -1;
            for (int i = 0; i < body.getChildCount(); i++) if (body.getChildAt(i).hasFocus()) focused = i;
            body.removeAllViews();
            List<File> mods = Mods.list(root);
            List<String> all = Mods.names(root);
            Set<String> off = Prefs.modsOff(a, g.titleId);
            if (!mods.isEmpty()) Ui.add(body, allMods(all, off), 4);
            for (File f : mods) Ui.add(body, row(f, !off.contains(f.getName())), 4);
            List<File> code = ModVariant.enabled(a, g);
            if (!code.isEmpty()) {
                button(Tx.s(R.string.mods_build), Ui.Kind.TONAL, () -> build(code, true));
                button(Tx.s(R.string.mods_play), Ui.Kind.TONAL, () -> build(code, false));
                button(Tx.s(R.string.mods_play_normal), Ui.Kind.TONAL, () -> a.launch(g));
                if (Job.ModBuildService.log(a, g).isFile()) button(Tx.s(R.string.common_details), Ui.Kind.QUIET, () -> a.error(ExitWatch.tail(Job.ModBuildService.log(a, g), 4096)));
            }
            button(S2Hooks.t(a, "Add mod (.zip)"), Ui.Kind.PRIMARY, () -> {
                pendingFor = g;
                a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), PICK_MOD);
            });
            if (!mods.isEmpty()) Ui.add(body, Ui.small(a, S2Hooks.t(a, "Changes show the next time you open the game. Deleting a mod asks first and does not touch your saves.")), 6);
            android.view.View v = focused < 0 ? null : body.getChildAt(focused);
            if (v != null && !v.isInTouchMode()) v.requestFocus();
        }

        /** A button of the list; the sheet closes first */
        private void button(String label, Ui.Kind k, Runnable r) { Ui.add(body, Ui.button(a, label, k, v -> { dialog.dismiss(); r.run(); }), 10); }

        private android.view.View allMods(List<String> all, Set<String> off) {
            int on = 0;
            for (String n : all) if (!off.contains(n)) on++;
            int back = Mods.comeBack(all, off, Prefs.modsBack(a, g.titleId)).size();
            android.widget.LinearLayout card = Ui.card(a);
            Ui.Setting s = new Ui.Setting(a, "🧩", S2Hooks.t(a, "All mods"), null).toggle(a, on > 0, (b, x) -> {
                if (!x && !ModVariant.enabled(a, g).isEmpty()) ask(S2Hooks.t(a, "Turn off all mods?"), () -> setAll(all, false)); else setAll(all, x);
            });
            s.view.setPadding(0, 0, 0, 0);
            card.addView(s.view);
            Ui.add(card, Ui.small(a, on > 0 && back > 0 ? say(S2Hooks.t(a, "{} of {} on. Turn this off and on again to bring back the {} from before too."), on, all.size(), back)
                    : on > 0 ? say(S2Hooks.t(a, "{} of {} on. Turn them all off with one tap: nothing is deleted."), on, all.size())
                    : back == 1 ? S2Hooks.t(a, "All off. One tap brings back the one you had on.")
                    : back > 1 ? say(S2Hooks.t(a, "All off. One tap brings back the {} you had on."), back) : S2Hooks.t(a, "All off. One tap turns them all on.")), 4);
            return card;
        }

        private android.view.View row(File f, boolean on) {
            String name = f.getName();
            boolean code = Mods.codeMod(f);
            Long size = sizes.get(name);
            String what = S2Hooks.t(a, code ? "Code: needs a build with mods" : "Files");
            Ui.Setting s = new Ui.Setting(a, code ? "⚙️" : "🧩", name, null).value(size == null ? what : what + " · " + Mods.size(size)).toggle(a, on, (b, x) -> {
                if (!x && code) ask(S2Hooks.t(a, "Turn off this mod?"), () -> set(name, false)); else set(name, x);
            });
            android.widget.TextView bin = new android.widget.TextView(a);
            bin.setText("🗑");
            bin.setTextSize(17);
            bin.setGravity(android.view.Gravity.CENTER);
            bin.setContentDescription(Tx.s(R.string.game_mods_remove) + " " + name);
            bin.setFocusable(true);
            bin.setOnClickListener(v -> Ui.confirmDanger(a, Tx.s(R.string.game_mods_remove_q, name), Tx.s(R.string.game_mods_remove_note), Tx.s(R.string.game_mods_remove), () -> {
                Mods.remove(root, name);
                Prefs.modGone(a, g.titleId, name);
                changed = true;
                fill();
            }));
            android.widget.LinearLayout.LayoutParams p = new android.widget.LinearLayout.LayoutParams(Ui.dp(a, 44), Ui.dp(a, 44));
            p.setMarginStart(Ui.dp(a, 4));
            s.view.addView(bin, p);
            return s.view;
        }

        private void set(String name, boolean on) { Prefs.modOff(a, g.titleId, name, !on); changed = true; fill(); }
        private void setAll(List<String> all, boolean on) { Prefs.allMods(a, g.titleId, all, on); changed = true; fill(); }

        /** Before a mod that changes the game's code is turned off: the game without it can write over the save made with it. No: the switch goes back */
        private void ask(String title, Runnable yes) {
            boolean[] sure = {false};
            new PadFocus.Builder(a).setTitle(title).setMessage(S2Hooks.t(a, "Without a mod that changes the game's code, the game can write over the save you made with it."))
                    .setPositiveButton(S2Hooks.t(a, "Turn off"), (d, w) -> { sure[0] = true; yes.run(); }).setNegativeButton(Tx.s(R.string.common_cancel), null)
                    .setOnDismissListener(d -> { if (!sure[0]) fill(); }).show();
        }

        /** Prepare with mods, or Play with mods when that is ready */
        private void build(List<File> code, boolean prepare) {
            try {
                Pack normal = Pack.read(new File(g.packDir));
                ModVariant variant = new ModVariant(a, g, normal, code);
                if (prepare) {
                    S2Hooks.prepare(a, g.titleId, () -> {
                        a.startForegroundService(Job.ModBuildService.intent(a, g, variant));
                        Toast.makeText(a, Tx.s(R.string.prepare_starting), Toast.LENGTH_SHORT).show();
                    });
                } else if (variant.ready()) {
                    a.launch(new Game(g.titleId, g.name, g.gameDir, variant.pack.getPath()));
                } else a.error(Tx.s(R.string.mods_build_first));
            } catch (IOException | RuntimeException e) { a.error(e.getMessage()); }
        }
    }

    /** MainActivity.onActivityResult: the zip of Import mod… */
    static boolean documentResult(MainActivity a, int request, Uri doc) {
        if (request != PICK_MOD) return false;
        Game g = pendingFor;
        pendingFor = null;
        if (g == null || doc == null) return true;
        ContentResolver cr = a.getContentResolver();
        try (InputStream in = cr.openInputStream(doc)) {
            if (in == null) throw new IOException("the file cannot be opened");
            Mods.Imported r = Mods.importZip(in, root(a, g.titleId), name(cr, doc));
            Toast.makeText(a, Tx.s(Mods.codeMod(r.dir) ? R.string.mods_imported : R.string.game_mods_imported, r.dir.getName(), r.files), Toast.LENGTH_LONG).show();
            a.gameSettingsTop();
            sheet(a, g, a::gameSettingsTop);   // 3DECKER-NX: back on the list, with the new one in it
            return true;
        } catch (IOException | RuntimeException e) {
            a.error(Tx.s(R.string.game_mods_refused, String.valueOf(e.getMessage())));
        }
        a.gameSettingsTop();
        return true;
    }

    private static String name(ContentResolver cr, Uri doc) {
        try (Cursor c = cr.query(doc, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst() && !c.isNull(0)) return c.getString(0);
        } catch (RuntimeException ignored) { }
        String p = doc.getLastPathSegment();
        return p == null ? "mod" : p;
    }

    /** The overlay folders for a start: the mods that are on, "" when the game has none */
    static String overlay(Context c, String titleId) {
        return Mods.overlay(root(c, titleId), Prefs.modsOff(c, titleId));
    }

    /** The selected code inputs and the identity of the variant built from them. */
    static final class ModVariant {
        final ArrayList<String> args = new ArrayList<>();
        final File pack;
        final String selection;

        static List<File> enabled(Context c, Game game) {
            List<File> mods = new ArrayList<>();
            Set<String> off = Prefs.modsOff(c, game.titleId);
            for (File mod : Mods.list(ModsUi.root(c, game.titleId)))
                if (!off.contains(mod.getName()) && Mods.codeMod(mod)) mods.add(mod);
            return mods;
        }

        ModVariant(Context c, Game game, Pack normal, List<File> mods) throws IOException {
            pack = AppStorage.moddedPack(c, game);
            Map<String, String> builds = BuildCheck.builds(normal);
            StringBuilder id = new StringBuilder(normal.dir.getPath()).append('\n').append(normal.version).append(normal.builds);
            args.add("--modules");
            args.add(String.join(",", normal.modules));
            for (File mod : mods) {
                File installed = new File(mod, ".installation");
                id.append('\n').append(mod.getName());
                if (installed.isFile()) id.append(':').append(new String(Files.readAllBytes(installed.toPath()), StandardCharsets.US_ASCII));
                List<File> payloads = new ArrayList<>(Mods.children(new File(mod, "exefs")));
                for (File entry : Mods.children(new File(mod, "exefs_patches"))) {
                    if (entry.isDirectory()) payloads.addAll(Mods.children(entry));
                    else payloads.add(entry);
                }
                int before = args.size();
                for (File file : payloads) {
                    String module = file.getName();
                    if (Mods.patchFile(file)) {
                        module = target(file, builds);
                        args.add("--mod-patches");
                    } else if (Mods.moduleName(module) && file.getParentFile().getName().equals("exefs") && file.isFile()) {
                        args.add("--mod-exefs");
                    } else continue;
                    String arg = module + "=" + file.getPath();
                    args.add(arg);
                    File sidecar = new File(file.getPath() + ".sha256");
                    id.append('\n').append(arg).append(':').append(file.length()).append(':').append(file.lastModified())
                            .append(':').append(sidecar.length()).append(':').append(sidecar.lastModified());
                }
                if (args.size() == before) throw new IOException(Tx.s(R.string.mods_no_target, mod.getName()));
            }
            selection = Verdict.stamp(id.toString(), BuildConfig.NX_COMMIT + "/" + BuildConfig.NX_DMSH_VK_CHAIN);
        }

        private static String target(File file, Map<String, String> builds) throws IOException {
            String dir = file.getParentFile().getName();
            if (Mods.moduleName(dir)) return dir;
            String name = file.getName().toLowerCase(Locale.ROOT);
            String stem = name.substring(0, name.lastIndexOf('.'));
            String found = null;
            if (!stem.matches("(?:[0-9a-f]{2}){8,32}")) throw new IOException(Tx.s(R.string.mods_no_target, file.getName()));
            String full = stem + "0".repeat(64 - stem.length());
            for (Map.Entry<String, String> entry : builds.entrySet()) {
                if (!full.startsWith(entry.getValue())) continue;
                if (found != null) throw new IOException(Tx.s(R.string.mods_no_target, file.getName()));
                found = entry.getKey();
            }
            if (found == null) throw new IOException(Tx.s(R.string.mods_no_target, file.getName()));
            return found;
        }

        boolean ready() {
            File file = new File(pack, "selection");
            try {
                return new File(pack, "pack.tsv").isFile() && file.length() == selection.length()
                        && Arrays.equals(Files.readAllBytes(file.toPath()), selection.getBytes(StandardCharsets.US_ASCII));
            } catch (IOException e) { return false; }
        }
    }
}
