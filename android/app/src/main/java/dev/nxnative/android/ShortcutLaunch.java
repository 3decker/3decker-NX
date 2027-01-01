package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.Dialog;
import android.content.ComponentName;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;

import java.io.File;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: where every game's home-screen shortcut goes (ConsoleShortcuts; GameShortcuts and Shortcuts for a Switch game). Not exported: a pinned or dynamic
 * shortcut starts as this app, so only the launcher's shortcuts and the app itself reach it. Draws nothing of its own but its sheets.
 * <p>
 * The intent's one extra, "key" (ShortcutKeys), names the game: a Switch game's title ID goes on to FrontendLaunch (its own checks: on Home, built, pack, mods,
 * driver); a Switch 2 game's to the Switch 2 side's FrontendLaunch when it is still on that side's list; any other console's game is looked up in the app's
 * private record (ConsoleShortcuts.record), checked to be still there, and started as All consoles starts it (OtherGames.start). One game at a time
 * (ShortcutKeys.decide): while another game's screen runs (its task in this app and its process alive) the shortcut says so and offers to go back to it; the
 * same game is brought back. A game that is gone opens All consoles on its console with a note that says why.
 */
public final class ShortcutLaunch extends Activity {
    static final String GONE = "tdx_shortcut_gone", GONE_WHY = "tdx_shortcut_why";
    static final String WHY_GONE = "gone", WHY_NO_CONSOLE = "no_console";

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (saved != null) { finish(); return; }
        String key = getIntent().getStringExtra("key");
        String console = ShortcutKeys.console(key);
        if (console == null) { gone(null, null, WHY_GONE); return; }
        new Thread(() -> {
            Runnable next = resolve(key, console);
            runOnUiThread(() -> { if (!isFinishing()) next.run(); });
        }, "nx-shortcut").start();
    }

    /** Off the UI thread: what the shortcut does (files and the process list are read here) */
    private Runnable resolve(String key, String console) {
        String tid = ShortcutKeys.titleIdOf(key);
        if (ShortcutKeys.SWITCH.equals(console)) {
            if (!Pieces.switch1()) return () -> gone(null, console, WHY_NO_CONSOLE);
            Intent i = new Intent(Intent.ACTION_MAIN).setClassName(getPackageName(), "dev.nxnative.android.FrontendLaunch").putExtra("title_id", tid)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            return guarded(console, false, () -> handOn(i));
        }
        if (ShortcutKeys.SWITCH2.equals(console)) {
            if (!S2.present()) return () -> gone(null, console, WHY_NO_CONSOLE);
            AllGamesActivity.S2Game found = null;
            for (AllGamesActivity.S2Game g : AllGamesActivity.s2Games(getApplicationContext())) if (g.titleId.equals(tid) && (found == null || g.used > found.used)) found = g;
            if (found == null) return () -> gone(null, console, WHY_GONE);
            AllGamesActivity.S2Game game = found;
            return guarded(console, false, () -> {
                Dialog held = UpdateRestoreUi.holds(this, console, tid);
                if (held != null) held.setOnDismissListener(x -> finish());
                else handOn(game.start(this).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            });
        }
        ShortcutKeys.Record r = ConsoleShortcuts.record(this, key);
        if (r == null || !r.console.equals(console)) return () -> gone(null, console, WHY_GONE);
        if (!present(console)) return () -> gone(r.name, console, WHY_NO_CONSOLE);
        if (Boolean.FALSE.equals(there(r.place))) return () -> gone(r.name, console, WHY_GONE);
        boolean same = (console + ":" + r.place).equals(lastStarted(console));
        OtherGames.Game g = ConsoleShortcuts.game(r);
        GameArt.gbaVirtualConsole(this, g);   // read here, off the UI thread: the start asks it
        return guarded(console, same, () -> {
            Dialog d = OtherGames.start(this, g, Intent.FLAG_ACTIVITY_NEW_TASK);
            if (d != null) d.setOnDismissListener(x -> finish());
            else finish();
        });
    }

    /** The start, unless another game runs (ShortcutKeys.decide) */
    private Runnable guarded(String want, boolean same, Runnable start) {
        Running run = running();
        ShortcutKeys.Act act = ShortcutKeys.decide(want, run == null ? null : run.console, same);
        if (act == ShortcutKeys.Act.START) return start;
        if (act == ShortcutKeys.Act.BACK) return () -> { back(run); finish(); };
        return () -> busy(run);
    }

    private void handOn(Intent i) {
        try { startActivity(i); }
        catch (RuntimeException e) { android.util.Log.w("nxnative", "ShortcutLaunch: " + e); }
        finish();
    }

    private static boolean present(String console) {
        switch (console) {
            case ShortcutKeys.GC: return Gc.present();
            case ShortcutKeys.WIIU: return WiiU.present();
            case ShortcutKeys.N3DS: return N3ds.present();
            case ShortcutKeys.GBA: return Gba.present();
            case ShortcutKeys.NDS: return Nds.present();
            case ShortcutKeys.N64: return N64.present();
            case ShortcutKeys.NES: return Nes.present();
            case ShortcutKeys.SNES: return Snes.present();
            case ShortcutKeys.SEGA: return Sega.present();
            case ShortcutKeys.PS1: return Ps1.present();
            case ShortcutKeys.PSP: return Psp.present();
            case ShortcutKeys.DC: return Dc.present();
            default: return Small.of(console) != null;   // 3DECKER-NX: android/smalllib
        }
    }

    /** Whether the game's file or folder is still there: a document is asked for its name (a folder no longer granted counts as gone), a path looked at;
     *  null when the app cannot tell (a path outside its reach without All files access: the emulator says) */
    private Boolean there(String place) {
        if (place.startsWith("content://")) {
            try (Cursor q = getContentResolver().query(Uri.parse(place), new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
                return q != null && q.moveToFirst();
            } catch (RuntimeException e) {   // SecurityException (its folder's grant was taken back), IllegalArgumentException (the document is gone)
                return false;
            }
        }
        File f = new File(place);
        if (f.exists()) return true;
        return Compat.allFiles() || place.startsWith(getFilesDir().getParent()) ? Boolean.FALSE : null;
    }

    /** The key (console:place) of the game started last from the app (AllGamesPlay) on the console's screen (Game Boy and Nintendo DS share one), else null */
    private String lastStarted(String console) {
        String best = null;
        long at = 0;
        String screen = ShortcutKeys.screenConsole(console);
        for (Map.Entry<String, AllGamesPlay.Entry> e : AllGamesPlay.all(this).entrySet()) {
            String k = e.getKey(), c = k.indexOf(':') > 0 ? k.substring(0, k.indexOf(':')) : k;
            if (screen.equals(ShortcutKeys.screenConsole(c)) && e.getValue().last > at) { at = e.getValue().last; best = k; }
        }
        return best;
    }

    // ---- The game that runs ----

    private static final class Running {
        final String console;
        final ActivityManager.AppTask task;
        Running(String console, ActivityManager.AppTask task) { this.console = console; this.task = task; }
    }

    /** A game screen of this app that runs: a task of the app whose top (or first) screen is one (ShortcutKeys.consoleOfScreen), with that screen's process alive */
    private Running running() {
        try {
            ActivityManager am = getSystemService(ActivityManager.class);
            if (am == null) return null;
            Set<String> alive = new HashSet<>();
            List<ActivityManager.RunningAppProcessInfo> ps = am.getRunningAppProcesses();
            if (ps != null) for (ActivityManager.RunningAppProcessInfo p : ps) alive.add(p.processName);
            for (ActivityManager.AppTask t : am.getAppTasks()) {
                ActivityManager.RecentTaskInfo i;
                try { i = t.getTaskInfo(); } catch (RuntimeException e) { continue; }   // a task that ended meanwhile
                if (i == null || !i.isRunning) continue;
                for (ComponentName cn : new ComponentName[] {i.topActivity, i.baseActivity}) {
                    String k = ShortcutKeys.consoleOfScreen(cn == null ? null : cn.getClassName());
                    if (k != null && alive.contains(getPackageName() + ShortcutKeys.processOf(k))) return new Running(k, t);
                }
            }
        } catch (RuntimeException e) {
            android.util.Log.w("nxnative", "ShortcutLaunch: no task list: " + e);
        }
        return null;
    }

    private static void back(Running run) {
        try { run.task.moveToFront(); } catch (RuntimeException e) { android.util.Log.w("nxnative", "ShortcutLaunch: back to the game: " + e); }
    }

    private static String word(String console) {
        return ShortcutKeys.SWITCH.equals(console) ? "Switch" : ShortcutKeys.SWITCH2.equals(console) ? "Switch 2" : OtherGames.consoleWord(console);
    }

    private void busy(Running run) {
        new dev.peanuts.ui.Sheet(this).setTitle(Lang.any(this, "A game is running"))
                .setMessage(Lang.format(this, "A {} game is running. Close it first, then use the shortcut again. One game runs at a time.", word(run.console)))
                .setPositiveButton(Lang.any(this, "Go back to the game"), (d, w) -> back(run))
                .setNegativeButton(Lang.any(this, "Close"), null)
                .setOnDismissListener(d -> finish())
                .show();
    }

    /** The game is not there any more (or its console is not in this app): All consoles on its console, with a note that says why */
    private void gone(String name, String console, String why) {
        if (WHY_NO_CONSOLE.equals(why) && ConsolesPage.need(this, console, this::finish)) return;   // 3DECKER-NX: it can be added
        Intent i = new Intent(this, AllGamesActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra(GONE, name == null ? "" : name).putExtra(GONE_WHY, why);
        if (console != null && WHY_GONE.equals(why) && !ShortcutKeys.SWITCH.equals(console)) i.putExtra(AllGamesActivity.CONSOLE, console);
        startActivity(i);
        finish();
    }
}
