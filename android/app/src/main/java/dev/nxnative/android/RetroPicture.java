package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.util.Log;
import android.view.Window;
import android.view.WindowManager;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Sheet;

/**
 * 3DECKER-NX: the Picture settings of Game Boy, Nintendo DS and Nintendo 64 (RetroLook), in Home's Consoles sheet and in the game's pause menu. A small file a
 * console, read each time: both the app's process and the game's write it, and one process's preferences do not see the other's changes.
 */
final class RetroPicture {
    private RetroPicture() {}

    private static File file(Context c, String console) { return new File(c.getFilesDir(), "retro_picture_" + console + ".txt"); }

    static RetroLook look(Context c, String console) {
        File f = file(c, console);
        if (!f.isFile()) return RetroLook.usual();
        try {
            RetroLook l = RetroLook.parse(new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8));
            // Smooth is not one of the Game Boy's filters (sheet)
            return l.filter == RetroLook.SMOOTH && OtherGames.GBA.equals(console) ? new RetroLook(l.screen, RetroLook.PLAIN, l.scale, l.colors) : l;
        }
        catch (IOException e) { Log.w(dev.peanuts.LogTags.APP, "picture settings not read: " + e); return RetroLook.usual(); }
    }

    private static void keep(Context c, String console, RetroLook l) {
        if (!RetroSave.writeAtomic(file(c, console), l.text().getBytes(StandardCharsets.UTF_8))) Log.w(dev.peanuts.LogTags.APP, "picture settings not saved");
    }

    /** From Home: no game behind it */
    static void open(Activity a, String console) { sheet(a, console, null, null); }

    /** changed: after each choice (the game behind shows it); closed: the game goes on. Both null outside a game */
    static void sheet(Activity a, String console, Runnable changed, Runnable closed) {
        RetroLook was = look(a, console);
        int[] v = {was.screen, was.filter, was.scale, was.colors};
        Runnable save = () -> {
            keep(a, console, new RetroLook(v[0], v[1], v[2], v[3]));
            if (changed != null) changed.run();
        };
        boolean ds = OtherGames.NDS.equals(console), n64 = OtherGames.N64K.equals(console);
        Sheet.Body box = new Sheet.Body(a);
        box.group(Sheet.heading(a, Lang.any(a, "Screen")));
        // the DS's touch screen is part of its picture: nothing of it is cut off
        String[] screens = ds ? words(a, "Original", "Stretch") : words(a, "Original", "Stretch", "Fill");
        box.under(Sheet.tabs(a, screens, Math.min(v[0], screens.length - 1), i -> { v[0] = i; save.run(); }));
        box.note(Lang.any(a, ds ? "Stretch uses the whole screen and changes the picture's shape." : "Stretch uses the whole screen and changes the picture's shape. Fill keeps the shape and cuts off the edges."));
        box.group(Sheet.heading(a, Lang.any(a, "Filter")));
        boolean gb = !ds && !n64;   // Smooth doubles the edges of a Game Boy picture's large pixels (seen on a phone)
        String[] filters = gb ? words(a, "Normal", "Sharp", "LCD", "CRT") : words(a, "Normal", "Sharp", "LCD", "CRT", "Smooth");
        box.under(Sheet.tabs(a, filters, v[1] < filters.length ? v[1] : 0, i -> { v[1] = i; save.run(); }));
        box.note(Lang.any(a, gb ? "Sharp shows clean pixels. LCD draws a handheld's grid and CRT an old TV's lines." : "Sharp shows clean pixels. LCD draws a handheld's grid and CRT an old TV's lines. Smooth rounds the edges."));
        if (n64) {
            box.group(Sheet.heading(a, Lang.any(a, "Resolution")));
            box.under(Sheet.tabs(a, RetroLook.SCALES, v[2], i -> { v[2] = i; save.run(); }));
            box.note(Lang.any(a, "Higher looks sharper and needs a faster phone. It changes the next time you open a game."));
        } else if (!ds) {
            box.group(Sheet.slider(a, Lang.any(a, "Colors of black and white games"), words(a, "Gray", "Classic green", "Game Boy Pocket", "Game Boy Light", "Brown", "Blue", "Green", "Red"), v[3], null, null,
                    i -> { v[3] = i; save.run(); }));
            box.note(Lang.any(a, "Only for the first Game Boy's games. It changes the next time you open a game."));
        }
        box.note(Lang.any(a, "For every game of this console."));
        AlertDialog d = new Sheet(a).setTitle(Lang.any(a, "Picture")).setView(box)
                .setPositiveButton(Lang.any(a, "Done"), null)
                .setNeutralButton(Lang.any(a, "Reset"), (x, w) -> { keep(a, console, RetroLook.usual()); if (changed != null) changed.run(); })
                .setOnDismissListener(x -> { if (closed != null) closed.run(); }).show();
        Window w = d.getWindow();
        if (w != null && changed != null) w.clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);   // the picture is seen as it changes
    }

    private static String[] words(Context c, String... en) {
        String[] out = new String[en.length];
        for (int i = 0; i < en.length; i++) out[i] = Lang.any(c, en[i]);
        return out;
    }
}
