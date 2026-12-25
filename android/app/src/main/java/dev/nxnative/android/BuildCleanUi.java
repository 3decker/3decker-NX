package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.Context;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX (public issue 28): Clear this build, on a game's page (Build) and beside a stopped build: one question that lists what goes with its size and what
 * stays, then all of it goes (BuildClean) and the game is as if it had never been built. Refused while a game runs or this game builds or waits
 */
public final class BuildCleanUi {
    private BuildCleanUi() {}

    /** The game and where its builds wrote, as the library knows it (dev.peanuts.ui.BuildCleanPort) */
    public static final class Target {
        public final String titleId, name;
        public final List<File> homes = new ArrayList<>(), buildGames = new ArrayList<>(), imports = new ArrayList<>(), jobCopies = new ArrayList<>(), players = new ArrayList<>();
        /** The game's .nup (null: it has none), and whether this app made it and can make it again */
        public File nup;
        /** The folder made for a game played from its NSP/XCI in place, when its files are still there; else null */
        public File direct;
        public boolean nupMade, nupAgain;
        public Target(String titleId, String name) { this.titleId = titleId; this.name = name; }
    }

    /** Why this game's build cannot be cleared now, or null */
    private static String busy(Context c, String titleId) {
        dev.peanuts.build.BuildQueue q = dev.peanuts.build.BuildPipeline.queue(c);
        dev.peanuts.build.BuildQueue.Item it = q.of(titleId);
        if (it != null && it.running()) return "This game is being prepared now. Stop it first, then clear its build.";
        if (it != null && it.waiting()) return "This game waits in the queue. Remove it from the queue first, then clear it.";
        ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
        List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l) {
            if (p.processName == null) continue;
            if (p.processName.endsWith(":game")) return "A game is running. Close it first, then clear the build.";
            // a packer with nothing to do stays as a cached process after a build ends: not busy (BuildClean.delete asks for the game's build lock as well)
            if (p.processName.endsWith(":pack") && p.importance < ActivityManager.RunningAppProcessInfo.IMPORTANCE_CACHED) return "A game is being prepared now. Wait until it ends, then clear this one.";
        }
        if (dev.peanuts.build.ModBuildPipeline.running() != 0) return "A game is being prepared now. Wait until it ends, then clear this one.";
        if (GameCopy.running() || SaveUi.busy(titleId) || PackUi.busy(titleId)) return "A copy of this game's files is running. Wait until it ends, then clear the build.";
        return null;
    }

    /** target is made off the main thread (it reads the .nup); done runs after the deletion, with whether everything went */
    public static void ask(Activity act, String titleId, java.util.function.Supplier<Target> target, java.util.function.Consumer<Boolean> done) {
        if (!(act instanceof MainActivity)) return;
        MainActivity a = (MainActivity) act;
        String why = busy(a, titleId);
        if (why != null) { a.error(why); return; }
        List<Game> games = Game.load(a);
        Context app = a.getApplicationContext();
        AlertDialog wait = new dev.peanuts.ui.Sheet(a).setMessage("Looking at what this build left…").setCancelable(false).show();
        new Thread(() -> {
            Target t = target.get();
            BuildClean.Where w = new BuildClean.Where(t.titleId);
            w.homes.addAll(t.homes); w.buildGames.addAll(t.buildGames); w.imports.addAll(t.imports); w.jobCopies.addAll(t.jobCopies); w.players.addAll(t.players);
            if (t.nupMade && t.nupAgain) w.nup = t.nup;
            w.direct = t.direct;
            StorageScan.Roots r = StorageUi.roots(app, games);
            GameFiles.Folders fs = MainActivity.gameFolders(app);
            BuildClean.Plan p = BuildClean.plan(r, fs, w, StorageUi.listed(games));
            for (String s : p.skipped) android.util.Log.i("peanuts", "[clear build] stays: " + s);
            a.runOnUiThread(() -> { if (!SaveUi.closed(a, wait)) confirm(a, t, r, fs, w, p, done); });
        }, "nx-clear-plan").start();
    }

    private static void confirm(MainActivity a, Target t, StorageScan.Roots r, GameFiles.Folders fs, BuildClean.Where w, BuildClean.Plan p, java.util.function.Consumer<Boolean> done) {
        boolean nup = p.has(BuildClean.Kind.NUP);
        // each sentence a line of its own: the language tables look a text up line by line
        String nupLine = nup ? "The game's .nup goes too: you must add the game again from your own file, which stays."
                : p.has(BuildClean.Kind.DIRECT) ? "You must add the game again from your own file, which stays."
                : t.nup == null ? null
                : !t.nupMade ? "The game's .nup stays: the app can't tell that it made it, so it may be your own file."
                : !t.nupAgain ? "The game's .nup stays: your original files were not all found, so it may be your only copy."
                : "The game's .nup stays: another game uses it, or it can't be removed safely.";
        if (p.items.isEmpty()) {
            new dev.peanuts.ui.Sheet(a).setTitle("Clear this build").setMessage("There is nothing to clear for this game." + (nupLine == null ? "" : "\n" + nupLine)).setPositiveButton("OK", null).show();
            return;
        }
        Map<String, Long> sizes = new java.util.LinkedHashMap<>();
        for (BuildClean.Item it : p.items) sizes.merge(it.kind.label, it.bytes, Long::sum);
        StringBuilder m = new StringBuilder("This goes:\n");
        for (Map.Entry<String, Long> e : sizes.entrySet()) m.append(dev.peanuts.ui.Lang.any(a, e.getKey())).append(": ").append(StorageScan.bytes(e.getValue())).append('\n');
        m.append('\n');
        if (nupLine != null) m.append(nupLine).append('\n');
        m.append("Your saves, your original game files, updates, DLC, keys, settings, mods and cheats stay.\n");
        m.append("This can't be undone. To play again, the game must be prepared from the beginning.");
        Ui.confirmDanger(a, dev.peanuts.ui.Lang.format(a, "Clear the build of {}?", t.name), m, dev.peanuts.ui.Lang.format(a, "Clear {}", StorageScan.bytes(p.total())), () -> clear(a, t, r, fs, w, p, done));
    }

    private static void clear(MainActivity a, Target t, StorageScan.Roots r, GameFiles.Folders fs, BuildClean.Where w, BuildClean.Plan p, java.util.function.Consumer<Boolean> done) {
        String why = busy(a, t.titleId);   // something may have started while the question showed
        if (why != null) { a.error(why); return; }
        List<StorageScan.Listed> listed = StorageUi.listed(Game.load(a));
        AlertDialog wait = new dev.peanuts.ui.Sheet(a).setMessage("Clearing the build…").setCancelable(false).show();
        Context app = a.getApplicationContext();
        new Thread(() -> {
            BuildClean.Result res = BuildClean.delete(r, fs, w, listed, p);
            Job.forgetCleared(app, t.titleId);
            if (res.problems.isEmpty()) dev.peanuts.build.BuildPipeline.forget(app, t.titleId);   // else its stopped card stays, with this button on it
            for (String s : res.problems) android.util.Log.w("peanuts", "[clear build] " + s);
            a.runOnUiThread(() -> {
                boolean gone = SaveUi.closed(a, wait);
                if (res.gameGone) for (Game g : Game.load(a)) if (g.titleId.equalsIgnoreCase(t.titleId) && g.gameDir.equals((t.nup != null ? t.nup : t.direct).getPath())) a.dropEntry(g);   // its file is gone: the list entry too
                if (gone) return;
                Ondevice.reload(a);
                done.accept(res.problems.isEmpty());   // the library's last look still has the build: Home, Continue and the page follow now, then the folders are read again
                a.refresh();
                GamePagePort.cleared(a, t.titleId);
                String freed = dev.peanuts.ui.Lang.format(a, "{} freed.", StorageScan.bytes(res.freed));
                if (res.problems.isEmpty()) new dev.peanuts.ui.Sheet(a).setTitle("Build cleared").setMessage(freed + "\n" + (res.gameGone
                        ? "To play again, add the game from your own file and prepare it." : "To play again, prepare the game from the beginning.")).setPositiveButton("OK", null).show();
                else Ui.explain(a, "Not everything was cleared", freed + "\nTap Clear this build again to try once more.", String.join("\n", res.problems))
                        .setPositiveButton("OK", null).show();
            });
        }, "nx-clear-build").start();
    }
}
