package dev.nxnative.android;

import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.Context;

import java.io.File;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX (public issue 28): Clear this build on a Switch 2 game's page (Storage): one question that lists what goes with its size and what stays, then all of
 * it goes (BuildClean) and the page offers Prepare. The words are the app's own (S2Hooks.t: its language tables), the same as a Switch 1 game's
 */
final class BuildCleanUi {
    private BuildCleanUi() {}

    private static String t(Context c, String s) { return S2Hooks.t(c, s); }

    /** Whether the page shows it: a game this app prepares, whose file is there to prepare it again (an NX copy alone cannot be) */
    static boolean offered(Context c, Game g) {
        File f = new File(g.gameDir);
        return Profile.missing(g.titleId, g.name) == null && !NxPlayback.only(c, g.titleId, f) && Pack.isDump(f);
    }

    /** The game, and its Switch 2 Edition when its file has one. Reads files: off the main thread */
    private static List<BuildClean.Where> where(Context c, Game g) {
        List<BuildClean.Where> ws = new ArrayList<>();
        File f = new File(g.gameDir);
        List<String> ids = new ArrayList<>();
        ids.add(g.titleId);
        if (Edition.offered(g)) ids.add(Edition.program1(f));
        for (String id : ids) {
            BuildClean.Where w = new BuildClean.Where(id, f, Profile.dumpKey(f, id));
            w.modded = AppStorage.moddedPack(c, new Game(id, g.name, g.gameDir, g.packDir)).getParentFile().getName();
            File work = DumpCheck.workOf(f, id), old = new File(work, "android-pack"), jf = Job.fileOf(work);
            try {   // an older version's job made its pack there; without its word the folder may be one made on a computer
                if (jf.isFile() && old.isDirectory()) { Job j = Job.read(jf); w.oldPack = j.ownsPack() && GameList.samePath(j.pack().getPath(), old.getPath()); }
            } catch (java.io.IOException e) { /* not known to be the app's: it stays */ }
            ws.add(w);
        }
        return ws;
    }

    private static List<String> jobs(List<BuildClean.Where> ws) {
        List<String> l = new ArrayList<>();
        for (BuildClean.Where w : ws) l.add(Job.fileOf(new File(w.game.getParentFile(), w.work())).getPath());
        return l;
    }

    /** Why this game's build cannot be cleared now, or null */
    private static String busy(MainActivity a, Game g, List<String> jobs) {
        Map<String, Boolean> ps = new HashMap<>();
        ActivityManager am = (ActivityManager) a.getSystemService(Context.ACTIVITY_SERVICE);
        List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l)
            if (p.processName != null) ps.put(p.processName, p.importance >= ActivityManager.RunningAppProcessInfo.IMPORTANCE_CACHED);
        String why = BuildClean.busy(ps, jobs, PackService.active(a), PackService.queued(a));
        if (why == null && (Ondevice.busy(a) || Ondevice.sampling(new File(g.packDir)))) why = BuildClean.OTHER;
        if (why == null && (GameCopy.running() || SaveUi.busy(g.titleId) || PackUi.busy(g.titleId))) why = "A copy of this game's files is running. Wait until it ends, then clear the build.";
        return why == null ? null : t(a, why);
    }

    static void ask(MainActivity a, Game g) {
        if (a.needAccess(new File(g.gameDir))) return;
        List<Game> games = Game.load(a);
        Context app = a.getApplicationContext();
        AlertDialog wait = new PadFocus.Builder(a).setMessage(t(a, "Looking at what this build left…")).setCancelable(false).show();
        new Thread(() -> {
            List<BuildClean.Where> ws = where(app, g);
            StorageScan.Roots r = StorageUi.roots(app, games);
            BuildClean.Plan p = BuildClean.plan(r, ws, StorageUi.listed(games));
            for (String s : p.skipped) android.util.Log.i("nxnative", "[clear build] stays: " + s);
            a.runOnUiThread(() -> {
                if (a.isFinishing() || a.isDestroyed()) return;
                wait.dismiss();
                String why = busy(a, g, jobs(ws));
                if (why != null) a.error(why); else confirm(a, g, r, ws, p);
            });
        }, "nx-clear-plan").start();
    }

    private static void confirm(MainActivity a, Game g, StorageScan.Roots r, List<BuildClean.Where> ws, BuildClean.Plan p) {
        String shared = p.shared ? t(a, "Another copy of this game on your list uses the same prepared game, so it stays.") + "\n" : "";
        if (p.items.isEmpty()) {
            new PadFocus.Builder(a).setTitle(t(a, "Clear this build")).setMessage(shared + t(a, "There is nothing to clear for this game.")).setPositiveButton(android.R.string.ok, null).show();
            return;
        }
        Map<String, Long> sizes = new LinkedHashMap<>();
        for (BuildClean.Item it : p.items) sizes.merge(it.kind.label, it.bytes, Long::sum);
        StringBuilder m = new StringBuilder(t(a, "This goes:")).append('\n');
        for (Map.Entry<String, Long> e : sizes.entrySet()) m.append(t(a, e.getKey())).append(": ").append(StorageScan.bytes(e.getValue())).append('\n');
        m.append('\n').append(shared);
        boolean goes = false;
        for (BuildClean.Item it : p.items) goes |= it.kind == BuildClean.Kind.PACK && GameList.samePath(it.file.getPath(), g.packDir);
        if (!goes && new File(g.packDir, "pack.tsv").isFile()) m.append(t(a, "The prepared game in its own folder stays: the app can't tell that it made it.")).append('\n');
        if (Nup.isNup(new File(g.gameDir)) && CopyPlan.isCopy(AppStorage.root(a), g.gameDir))   // a copy or an import: nothing says that all it was made from is still there
            m.append(t(a, "The game's .nup stays: your original files were not all found, so it may be your only copy.")).append('\n');
        m.append(t(a, "Your saves, your original game files, updates, DLC, keys, settings, mods and cheats stay.")).append('\n');
        m.append(t(a, "This can't be undone. To play again, the game must be prepared from the beginning."));
        Ui.confirmDanger(a, t(a, "Clear the build of {}?").replace("{}", g.name), m, t(a, "Clear {}").replace("{}", StorageScan.bytes(p.total())), () -> clear(a, g, r, ws, p));
    }

    private static void clear(MainActivity a, Game g, StorageScan.Roots r, List<BuildClean.Where> ws, BuildClean.Plan p) {
        List<String> jobs = jobs(ws);
        String why = busy(a, g, jobs);   // something may have started while the question showed
        if (why != null) { a.error(why); return; }
        List<StorageScan.Listed> listed = StorageUi.listed(Game.load(a));
        AlertDialog wait = new PadFocus.Builder(a).setMessage(t(a, "Clearing the build…")).setCancelable(false).show();
        Context app = a.getApplicationContext();
        new Thread(() -> {
            BuildClean.Result res = BuildClean.delete(r, ws, listed, p);
            for (String j : jobs) if (!new File(j).exists()) Job.forget(app, new File(j));
            for (String s : res.problems) android.util.Log.w("nxnative", "[clear build] " + s);
            a.runOnUiThread(() -> {
                if (a.isFinishing() || a.isDestroyed()) return;
                wait.dismiss();
                Ondevice.forgetCleared(a);
                a.refresh();   // Home's tile
                a.gameSettingsAgainFor(g.titleId);   // the page: Prepare in place of Play
                String freed = t(a, "{} freed.").replace("{}", StorageScan.bytes(res.freed));
                if (res.problems.isEmpty()) new PadFocus.Builder(a).setTitle(t(a, "Build cleared")).setMessage(freed + "\n" + t(a, "To play again, prepare the game from the beginning."))
                        .setPositiveButton(android.R.string.ok, null).show();
                else Ui.explain(a, t(a, "Not everything was cleared"), freed + "\n" + t(a, "Tap Clear this build again to try once more."), String.join("\n", res.problems))
                        .setPositiveButton(android.R.string.ok, null).show();
            });
        }, "nx-clear-build").start();
    }
}
