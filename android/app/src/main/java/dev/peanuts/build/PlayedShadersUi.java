package dev.peanuts.build;

import android.app.Activity;
import android.widget.Toast;

import java.io.File;
import java.util.ArrayList;
import java.util.List;

import dev.peanuts.mods.ModShaders;
import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Sheet;
import dev.peanuts.ui.Toasts;

/** 3DECKER-NX: back on Home after a game: "N new graphics were found. Add them?" (PlayedShaders), and the packer's run with its progress (ModShadersUi.ask) */
public final class PlayedShadersUi {
    private PlayedShadersUi() {}

    /** A game on Home: its pack, and the player's choice of saving (Prefs) */
    public static final class Of {
        final String id, name, pack;
        final Runnable never;
        public Of(String id, String name, String pack, Runnable never) { this.id = id; this.name = name; this.pack = pack; this.never = never; }
    }

    /** True when it asked. games: those whose saving is on. Never while a game runs: the packer's work would take its time */
    public static boolean offer(Activity a, List<Of> games) {
        if (games.isEmpty() || ModShadersUi.running() || ReuseCheck.gameRunning(a)) return false;
        String chain = dev.nxnative.android.BuildConfig.NX_DMSH_VK_CHAIN;
        for (Of g : games) {
            File saved = PlayedShaders.saved(a.getNoBackupFilesDir(), a.getExternalFilesDir(null), g.id), lib = PlayedShaders.lib(a.getNoBackupFilesDir(), g.id);
            if (!PlayedShaders.current(g.pack, chain) || !saved.isDirectory()) continue;
            if (RuntimeShaderMap.PLAY.contains(g.id) && !RuntimeShaderMap.newerSaved(saved, new File(g.pack, "shaders/v-" + chain + "/dmsh_vk.lib"))) continue;   // the last Prepare took them
            int n = PlayedShaders.offer(saved, lib, chain);
            if (n == 0) continue;
            new Sheet(a).setTitle(g.name)
                    .setMessage(n == 1 ? Lang.any(a, "1 new graphic was found while you played. Add it? The game does not need to be prepared again.")
                            : Lang.format(a, "{} new graphics were found while you played. Add them? The game does not need to be prepared again.", n))
                    .setPositiveButton("Add", (d, w) -> add(a, g, saved, lib, chain, n))
                    .setNegativeButton("Not now", (d, w) -> PlayedShaders.asked(lib, n))
                    .setNeutralButton("Don't ask again", (d, w) -> { PlayedShaders.asked(lib, n); g.never.run(); })
                    .setOnCancelListener(d -> PlayedShaders.asked(lib, n))
                    .show();
            return true;
        }
        return false;
    }

    private static void add(Activity a, Of g, File saved, File lib, String chain, int n) {
        int before = PlayedShaders.added(lib, chain);
        ArrayList<String> out = new ArrayList<>();
        out.add(lib.getPath());
        boolean asked = ModShadersUi.ask(a, g.id, new File(g.pack), out, saved.getPath(), "Adding graphics", "The game stays as it is if this is stopped.", "Stop", t -> {
            long[] p = ShaderUpgrade.progress(t);
            return p == null || p[1] <= 0 ? Lang.any(a, "Getting ready.") : Lang.format(a, "Graphics: {} of {}", p[0], p[1]);
        }, (code, line) -> {
            int more = PlayedShaders.added(lib, chain) - before;
            if (code == ModShaders.BUSY) say(a, Lang.any(a, "The app is preparing something else. The graphics stay saved."));   // asked again the next time
            else if (code == ModShaders.STOPPED) PlayedShaders.asked(lib, n);
            else if (code == ModShaders.DONE && more > 0) { PlayedShaders.asked(lib, 0); say(a, more == 1 ? Lang.any(a, "1 graphic was added. It shows from the next start.") : Lang.format(a, "{} graphics were added. They show from the next start.", more)); }
            else { PlayedShaders.asked(lib, code == ModShaders.DONE ? 0 : n); say(a, Lang.any(a, "They could not be added. The game stays as it was.")); }
        });
        if (!asked) say(a, Lang.any(a, "The app is preparing something else. The graphics stay saved."));
    }

    private static void say(Activity a, String s) { Toasts.makeText(a.getApplicationContext(), s, Toast.LENGTH_LONG).show(); }
}
