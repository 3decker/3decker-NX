package dev.nxnative.android;
// 3DECKER-NX: new file. Settings › Library › Saves of every game › Backups before updates › one copy: restore all its saves or one game's (UpdateRestore), or save the .zip elsewhere.

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.util.Log;
import android.widget.LinearLayout;
import android.widget.ProgressBar;

import java.io.File;
import java.io.IOException;
import java.text.DateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import dev.peanuts.ui.Lang;

final class UpdateRestoreUi {
    private UpdateRestoreUi() {}

    private static final String TAG = "nxupdate";
    /** A restore is working: no second one, and no update meanwhile (UpdateSavesUi.beforeInstall) */
    static volatile boolean running;

    private static File state(Context c) { return new File(c.getFilesDir(), "restore"); }
    /** The copies of what a restore replaced; no update takes any of them away */
    static File aside(Context c) { return new File(UpdateSavesUi.folder(c), "before-restore"); }

    /** NxApp, in every process before anything opens a save: a restore that was stopped half way is finished (moves only; one look for a file when there is none) */
    static void atStart(Context c) {
        try { if (UpdateRestore.recover(state(c))) Log.i(TAG, "a stopped restore of saves was finished"); }
        catch (IOException | RuntimeException e) { Log.e(TAG, "[RED] a stopped restore of saves cannot be finished yet", e); }
    }

    /** NxApp, in the launcher's process: what a stopped restore left is cleared, off the main thread */
    static void tidy(Context c) {
        File s = state(c);
        if (!s.isDirectory()) return;
        new Thread(() -> {
            try { said(UpdateRestore.clean(s)); UpdateRestore.sweep(s, aside(c)); } catch (IOException | RuntimeException e) { Log.w(TAG, "restore of saves: " + e); }
        }, "nx-restore-tidy").start();
    }

    private static void said(List<String> kept) { for (String k : kept) Log.w(TAG, "restore of saves: kept, it is in no copy: " + k); }

    private static String when(long ms) { return DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT).format(new Date(ms)); }

    private static String label(Context c, UpdateRestore.Saves s, Map<String, String> names) {
        String console = UpdateSavesUi.label(s.console);
        if (s.game.isEmpty()) return console;
        String n = names.get(s.console + s.game);
        if (n == null && s.game.matches("[0-9a-fA-F]{8}/[0-9a-fA-F]{8}")) {
            String low = s.game.substring(9);
            StringBuilder code = new StringBuilder();
            for (int i = 0; i < 8; i += 2) code.append((char) Integer.parseInt(low.substring(i, i + 2), 16));
            n = s.console.equals("dolphin") && code.toString().matches("[A-Z0-9]{4}") ? code.toString() : GameFinder.nameOf(c, s.game.replace("/", "").toUpperCase(java.util.Locale.ROOT));
        }
        if (n == null && s.game.matches("[0-9A-F]{16}")) n = GameFinder.nameOf(c, s.game);
        return n == null || n.isEmpty() ? s.game : n;
    }

    /** The names of the games in the two Switch lists, by console and title ID (a collection's save is under its own ID) */
    private static Map<String, String> names(Context c) {
        Map<String, String> m = new java.util.HashMap<>();
        for (Game g : Game.load(c)) { m.put("switch" + g.titleId.toUpperCase(java.util.Locale.ROOT), g.name); m.putIfAbsent("switch" + Folders.saveId(c, g).toUpperCase(java.util.Locale.ROOT), g.name); }
        for (AllGamesActivity.S2Game g : AllGamesActivity.s2Games(c)) m.put("switch2" + g.titleId, g.name);
        return m;
    }

    /** One copy: what can be done with it. Its list of games is read off the main thread */
    static void sheet(MainActivity a, File zip) {
        AlertDialog w = new dev.peanuts.ui.Sheet(a).setMessage("Reading the copy").setCancelable(false).show();
        new Thread(() -> {
            List<UpdateRestore.Saves> l = null;
            Map<String, String> names = Collections.emptyMap();
            Exception bad = null;
            try {
                l = UpdateRestore.read(zip);
                Map<String, String> listed = names(a), all = new java.util.HashMap<>();
                for (UpdateRestore.Saves s : l) all.put(s.console + s.game, label(a, s, listed));   // the compatibility list is read for them
                names = all;
            } catch (IOException | RuntimeException e) { bad = e; }
            List<UpdateRestore.Saves> games = l;
            Map<String, String> n = names;
            Exception why = bad;
            a.runOnUiThread(() -> {
                if (SaveUi.closed(a, w)) return;
                if (games == null) { damaged(a, zip, why); return; }
                dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
                box.text(Lang.format(a, "Made with version {} on {}. It has the saves of {} games.", UpdateSaves.version(zip), UpdateSavesUi.when(zip), games.size()));
                AlertDialog[] d = {null};
                if (!games.isEmpty()) {
                    box.row(new Ui.Setting(a, "♻️", Lang.any(a, "Restore all its saves"), v -> { d[0].dismiss(); ask(a, zip, games, null, false); })
                            .value(Lang.any(a, "A game that is not in this copy keeps the save it has")).chevron(a).view);
                    box.row(new Ui.Setting(a, "🎮", Lang.any(a, "Restore one game"), v -> { d[0].dismiss(); choose(a, zip, games, n); })
                            .value(Lang.any(a, "Choose it from the list")).chevron(a).view);
                }
                box.row(new Ui.Setting(a, "💾", Lang.any(a, "Save this copy somewhere else"), v -> { d[0].dismiss(); UpdateSavesUi.copyPick(a, zip); })
                        .value(Lang.any(a, "One .zip, in a place you pick")).chevron(a).view);
                d[0] = Ui.sheet(a, "Copy of your saves", box).setNegativeButton("Close", null).show();
            });
        }, "nx-restore-read").start();
    }

    private static void choose(MainActivity a, File zip, List<UpdateRestore.Saves> games, Map<String, String> names) {
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        AlertDialog[] d = {null};
        for (UpdateRestore.Saves s : games) {
            String n = names.get(s.console + s.game), console = UpdateSavesUi.label(s.console);
            box.row(new Ui.Setting(a, "🎮", n, v -> { d[0].dismiss(); ask(a, zip, Collections.singletonList(s), n, s.game.isEmpty()); })
                    .value((n.equals(console) ? Lang.any(a, "Memory cards and what its games share") : console) + ". " + Lang.format(a, "Saved on {}", when(s.newest))).chevron(a).view);
        }
        d[0] = Ui.sheet(a, "Restore one game", box).setNegativeButton("Cancel", null).show();
    }

    private static void ask(MainActivity a, File zip, List<UpdateRestore.Saves> games, String name, boolean shared) {
        String what = name != null ? Lang.format(a, "{} goes back to the save it had on {}, with version {}.", name, UpdateSavesUi.when(zip), UpdateSaves.version(zip))
                : Lang.format(a, "{} games go back to the saves they had on {}, with version {}.", games.size(), UpdateSavesUi.when(zip), UpdateSaves.version(zip));
        new dev.peanuts.ui.Sheet(a).setTitle("Restore these saves?")
                .setMessage(what + (shared ? " " + Lang.any(a, "That is every game with its save there, not only one.") : "") + "\n\n" + Lang.any(a, "What you have now is copied first, and that copy appears in the same list, so you can go back. No copy is deleted. Close your games before you go on."))
                .setPositiveButton("Restore", (d, w) -> run(a, zip, games)).setNegativeButton("Cancel", null).show();
    }

    private static void run(MainActivity a, File zip, List<UpdateRestore.Saves> games) {
        if (running || UpdateSavesUi.busy()) { dev.peanuts.ui.Toasts.makeText(a, "Your saves are being copied or restored. Wait a moment.", android.widget.Toast.LENGTH_SHORT).show(); return; }
        running = true;
        Context app = a.getApplicationContext();
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        box.addView(Ui.body(a, Lang.any(a, "Do not open a game until this ends. If the app closes, no save is lost.")));
        ProgressBar bar = Ui.progress(a);
        bar.setMax(1000);
        Ui.add(box, bar, 12);
        AlertDialog d = Ui.sheet(a, "Restoring your saves", box).setCancelable(false).show();
        new Thread(() -> {
            UpdateRestore.Env e = new UpdateRestore.Env(AppStorage.root(app), state(app), aside(app), BuildConfig.VERSION_NAME, SaveUi.stamp());
            e.free = () -> free(app);
            e.progress = (n, all) -> a.runOnUiThread(() -> bar.setProgress((int) (n * 1000 / Math.max(1, all))));
            UpdateRestore.Result r = null;
            Exception bad = null;
            try { r = UpdateRestore.restore(zip, games, places(app), e); said(r.kept); } catch (IOException | RuntimeException x) { bad = x; Log.w(TAG, "restore of saves from " + zip.getName(), x); }
            finally { running = false; }
            boolean half = bad != null && UpdateRestore.pending(e.state);
            UpdateRestore.Result res = r;
            Exception why = bad;
            a.runOnUiThread(() -> {
                if (SaveUi.closed(a, d)) return;
                a.refresh();
                if (half) unfinished(a, String.valueOf(why));
                else if (why != null) failed(a, zip, why);
                else Ui.explain(a, "Saves restored", res.aside == null ? Lang.any(a, "There was no save to copy first.")
                            : Lang.format(a, "The saves you had before are in the list, as the copy of {}.", UpdateSavesUi.when(res.aside)),
                            res.kept.isEmpty() ? null : String.join("\n", res.kept)).setPositiveButton("OK", null).show();
            });
        }, "nx-restore").start();
    }

    /** A restore that stopped and did not go on: why, and always a way to end it without what cannot be put back */
    private static AlertDialog unfinished(Activity a, String detail) {
        UpdateRestore.Stop stop = UpdateRestore.stop(state(a));
        boolean access = stop == UpdateRestore.Stop.GONE && !Compat.allFiles();
        if (stop == UpdateRestore.Stop.NONE) return Ui.explain(a, "Not finished yet", "The restore stopped half way. No save is lost. Close the app and open it again before you play: it goes on by itself.", detail).setPositiveButton("OK", null).show();
        String why = access ? "A restore of your saves stopped half way, and the app has no access to some of them. Allow file access, then open the app again: it goes on by itself."
                : stop == UpdateRestore.Stop.GONE ? "A restore of your saves stopped half way, and some of them are out of reach: their memory card is not in the phone, or a folder was deleted. Put the card back and open the app again: it goes on by itself."
                : stop == UpdateRestore.Stop.BLOCKED ? "A restore of your saves stopped half way, and some of them cannot be put in their place. Close the app and open it again: it tries once more."
                : "A restore of your saves stopped half way, and the note of how far it got cannot be read.";
        boolean card = stop == UpdateRestore.Stop.GONE && !access;
        dev.peanuts.ui.Sheet s = Ui.explain(a, "Not finished yet", Lang.any(a, why) + "\n\n" + Lang.any(a, card
                ? "If you no longer have the card, finish without it. Its saves are not restored; what they held is in the copy made before the restore."
                : "You can finish without them. Those saves may be missing or incomplete; what they held is in the copy made before the restore, and nothing is deleted."), detail);
        if (access) s.setNeutralButton("Finish without them", (d, w) -> without(a)).setPositiveButton("Allow file access", (d, w) -> {
            if (Compat.askStorage(a)) return;
            try { a.startActivity(new android.content.Intent(android.provider.Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, android.net.Uri.parse("package:" + a.getPackageName()))); }
            catch (RuntimeException e) { a.startActivity(new android.content.Intent(android.provider.Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION)); }
        });
        else s.setPositiveButton(card ? "Finish without it" : "Finish without them", (d, w) -> without(a));
        return s.setNegativeButton("Close", null).show();
    }

    private static void without(Activity a) {
        if (running) return;
        running = true;
        Context app = a.getApplicationContext();
        new Thread(() -> {
            List<String> out = null;
            Exception bad = null;
            try { free(app); out = UpdateRestore.without(state(app)); for (String s : out) Log.w(TAG, "restore of saves: finished without " + s); said(UpdateRestore.clean(state(app))); }
            catch (IOException | RuntimeException e) { bad = e; Log.w(TAG, "restore of saves: " + e); }
            finally { running = false; }
            String s = out != null ? out.isEmpty() ? "Saves restored" : "The restore is finished. Some saves were left out; what they held is in the copy made before the restore."
                    : bad instanceof UpdateRestore.Refused ? "A game is open, or its save is being used. Close it and try again." : "The saves could not be restored.";
            // the application's context: the shortcut's screen behind the question is gone by now
            new android.os.Handler(android.os.Looper.getMainLooper()).post(() -> dev.peanuts.ui.Toasts.makeText(app, Lang.any(app, s), android.widget.Toast.LENGTH_LONG).show());
        }, "nx-restore-without").start();
    }

    /**
     * Before a game of a console starts (ShortcutKeys' name): what is said instead when a restore is working, or stopped and could not go on with its save, which
     * may be half in; the game would begin a new one. ids: the title IDs its save may have on a Switch or Switch 2; the other consoles wait whole, for their saves are not told
     * apart by game. Null: it may start
     */
    static android.app.Dialog holds(Activity a, String console, String... ids) {
        if (running) return new dev.peanuts.ui.Sheet(a).setMessage("Your saves are being copied or restored. Wait a moment.").setPositiveButton("OK", null).show();
        File s = state(a);
        if (!UpdateRestore.pending(s)) return null;
        Exception bad = null;
        try { UpdateRestore.recover(s); } catch (IOException | RuntimeException e) { bad = e; }   // its card may be back
        try {
            boolean mine = false;
            for (String u : UpdateRestore.waiting(s)) {
                String k = u.substring(0, u.indexOf('/'));
                if (!(k.equals("dolphin") ? ShortcutKeys.GC : k.equals("cemu") ? ShortcutKeys.WIIU : k).equals(console)) continue;
                String id = UpdateRestore.title(u);
                mine |= id == null || ids.length == 0;
                for (String s1 : ids) mine |= s1 == null || s1.equalsIgnoreCase(id);
            }
            if (!mine) return null;
        } catch (IOException | RuntimeException e) { bad = e; }   // a journal that cannot be read: no console is known to be whole
        return unfinished(a, String.valueOf(bad));
    }

    private static void damaged(MainActivity a, File zip, Exception e) {
        Ui.explain(a, "Not restored", Lang.any(a, "This copy is damaged, so it is not used.") + " " + Lang.any(a, "Nothing was changed."), zip.getName() + "\n" + e).setPositiveButton("OK", null).show();
    }

    private static void failed(MainActivity a, File zip, Exception e) {
        String s = "The saves could not be restored.";
        if (e instanceof UpdateRestore.Refused) switch (((UpdateRestore.Refused) e).why) {
            case DAMAGED: damaged(a, zip, e); return;
            case IN_USE: s = "A game is open, or its save is being used. Close it and try again."; break;
            case NO_ROOM: s = "There is not enough room on the phone to do it safely."; break;
            case OUT_OF_REACH: s = "The folder of one of these saves is out of reach: check its memory card and the file access. You can still restore the other games one by one."; break;
            case CHANGED: s = "A save changed meanwhile. Close your games and try again."; break;
        }
        Ui.explain(a, "Not restored", Lang.any(a, s) + " " + Lang.any(a, "Nothing was changed."), String.valueOf(e.getMessage())).setPositiveButton("OK", null).show();
    }

    /**
     * No game is open, and no process of an emulator is left that could open one without waiting for the restore, or write a memory card it has in its memory: one without a
     * game is ended (Android keeps them for a while after a game)
     */
    private static void free(Context c) throws IOException {
        String open = OpenGame.console(c);
        if (open != null) throw new UpdateRestore.Refused(UpdateRestore.Refused.Why.IN_USE, "open: " + open);
        ActivityManager am = c.getSystemService(ActivityManager.class);
        long until = SystemClock.elapsedRealtime() + 3000;
        while (true) {
            List<ActivityManager.RunningAppProcessInfo> ps = am == null ? null : am.getRunningAppProcesses();
            String left = null;
            if (ps != null) for (ActivityManager.RunningAppProcessInfo p : ps) for (String k : OpenGameMark.CONSOLES) if ((c.getPackageName() + ShortcutKeys.processOf(k)).equals(p.processName)) {
                left = p.processName;
                android.os.Process.killProcess(p.pid);
            }
            if (left == null) return;
            if (SystemClock.elapsedRealtime() > until) throw new UpdateRestore.Refused(UpdateRestore.Refused.Why.IN_USE, left);
            SystemClock.sleep(100);
        }
    }

    /** Where each save is now: the folders UpdateSavesUi.sources copies from, and the save folder a Switch game plays from today, which may not be the one of then */
    private static UpdateRestore.Places places(Context c) {
        File root = AppStorage.root(c), own = Gba.dir(c).getParentFile();
        return new UpdateRestore.Places() {
            @Override public File folder(String prefix) { return new File(prefix.startsWith("dolphin/") || prefix.startsWith("cemu/") ? root : prefix.startsWith("psp/") ? Psp.dir(c).getParentFile() : own, prefix); }
            @Override public File save(boolean two, String id) {
                boolean access = Compat.allFiles();
                File f = null;
                if (two) {
                    @SuppressWarnings("deprecation") SharedPreferences p = c.getSharedPreferences(dev.peanuts.PrefsFiles.S2_LAUNCHER, Context.MODE_MULTI_PROCESS);
                    for (Map.Entry<String, ?> e : p.getAll().entrySet()) if (e.getKey().equalsIgnoreCase("folder_save_" + id) && e.getValue() instanceof String) f = new File((String) e.getValue());
                    if (f != null && !f.isDirectory()) return null;
                    if (f == null) f = new File(root, "s2/saves/" + id);
                } else {
                    Set<File> plays = new HashSet<>();
                    for (Game g : Game.load(c)) {
                        if (!g.titleId.equalsIgnoreCase(id) && !Folders.saveId(c, g).equalsIgnoreCase(id)) continue;
                        if (Folders.goneSave(c, g) != null || Folders.savesFolderProblem(c, g) != null || Folders.saveChoice(c, g).ask != SavePick.Ask.NONE) return null;
                        if (g.titleId.equalsIgnoreCase(id)) { plays.clear(); plays.add(Folders.save(c, g)); break; }
                        plays.add(Folders.save(c, g));
                    }
                    if (plays.size() > 1) return null;   // a collection whose games play from folders of their own
                    if (plays.isEmpty() && AppStorage.saveFolderProblem(c, id) != null) return null;
                    f = plays.isEmpty() ? AppStorage.save(c, id) : plays.iterator().next();
                }
                return f == null || SaveStore.unreachable(f, root, access) ? null : f;
            }
        };
    }
}
