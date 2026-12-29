package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;
import android.widget.Toast;

import java.io.File;
import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Restore an earlier save, on the page of a Game Boy, NES, Super Nintendo, Sega, PlayStation, Nintendo DS or Nintendo 64 game in All consoles: the copies RetroSave made (one a session, the
 * newest five), by their date. The save the game has now is copied into the same list first, so a restore can be undone the same way. Not while a game screen that
 * could hold the save is open: it writes its own at the next pause.
 */
final class RetroRestore {
    private RetroRestore() {}

    /** The game's battery save, as its screen names it (GbaActivity, N64Activity); null for another console's game */
    static File save(Context c, OtherGames.Game g) {
        if (g == null || g.file == null) return null;
        if (Small.of(g.console) != null) return new File(new File(Small.of(g.console).dir(c), "saves"), SmallFiles.saveName(g.file) + ".srm");
        if (OtherGames.N64K.equals(g.console)) return new File(new File(N64.dir(c), "saves"), N64.saveName(g.file) + ".srm");
        if (OtherGames.NDS.equals(g.console)) return new File(new File(Nds.dir(c), "saves"), Gba.saveName(g.file) + ".srm");
        if (OtherGames.GBA.equals(g.console)) return new File(new File(Gba.dir(c), "saves"), Gba.saveName(g.file) + ".srm");
        if (OtherGames.NES.equals(g.console)) return new File(new File(Nes.dir(c), "saves"), Gba.saveName(g.file) + ".srm");
        if (OtherGames.SEGA.equals(g.console)) return new File(new File(Sega.dir(c), "saves"), DiscFiles.segaSaveName(g.file, g.sub) + ".srm");
        if (OtherGames.PS1.equals(g.console)) return new File(new File(Ps1.dir(c), "saves"), DiscFiles.saveName(g.file) + ".srm");
        if (OtherGames.SNES.equals(g.console)) return new File(new File(Snes.dir(c), "saves"), Gba.saveName(g.file) + ".srm");
        return null;
    }

    static boolean has(Context c, OtherGames.Game g) {
        File f = save(c, g);
        return f != null && RetroSave.backups(f).length > 0;
    }

    static void open(Activity a, OtherGames.Game g) {
        File save = save(a, g);
        File[] all = save == null ? new File[0] : RetroSave.backups(save);
        if (all.length == 0) return;
        if (playing(a, g)) { closeFirst(a, g); return; }
        String[] items = new String[all.length];
        for (int i = 0; i < all.length; i++) items[i] = when(a, all[i]);
        new dev.peanuts.ui.Sheet(a).setTitle(Lang.any(a, "Restore an earlier save"))
                .setItems(items, (d, w) -> confirm(a, g, save, all[w], items[w]))
                .setNegativeButton(Lang.any(a, "Cancel"), null).show();
    }

    private static void confirm(Activity a, OtherGames.Game g, File save, File backup, String when) {
        new dev.peanuts.ui.Sheet(a).setTitle(g.name)
                .setMessage(Lang.format(a, "Go back to the save copied on {}? The save the game has now is copied to this list first, so you can come back to it.", when))
                .setPositiveButton(Lang.any(a, "Restore"), (d, w) -> {
                    if (playing(a, g)) { closeFirst(a, g); return; }
                    Context app = a.getApplicationContext();
                    new Thread(() -> {
                        boolean ok = RetroSave.restore(save, backup);
                        new android.os.Handler(app.getMainLooper()).post(() -> dev.peanuts.ui.Toasts.makeText(app,
                                Lang.any(app, ok ? "Save restored" : "The save could not be restored. The one the game had is unchanged."), Toast.LENGTH_LONG).show());
                    }, "retro-restore").start();
                })
                .setNegativeButton(Lang.any(a, "Cancel"), null).show();
    }

    private static void closeFirst(Activity a, OtherGames.Game g) {
        new dev.peanuts.ui.Sheet(a).setTitle(g.name)
                .setMessage(Lang.any(a, "Close the game that is open first: Menu › Close game."))
                .setPositiveButton(Lang.any(a, "OK"), null).show();
    }

    /** Whether the console's game screen is open, playing or paused: its process ends with its game */
    private static boolean playing(Context c, OtherGames.Game g) {
        ActivityManager am = c.getSystemService(ActivityManager.class);
        List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        String want = c.getPackageName() + (OtherGames.N64K.equals(g.console) ? N64.PROCESS : Gba.PROCESS);
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l) if (want.equals(p.processName)) return true;
        return false;
    }

    /** A copy's date and time in the app's language */
    private static String when(Context c, File backup) {
        long ms = RetroSave.time(backup);
        return ms <= 0 ? backup.getName() : Lang.date(c, ms) + ", " + Lang.time(c, ms);
    }
}
