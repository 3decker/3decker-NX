package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;

import dev.nxnative.android.GameAbout;
import dev.peanuts.PeanutsPrefs;

/**
 * 3DECKER-NX: the warning before a game's build, once a game: the version the build takes is not one the profile is made for, or the profile was never run on
 * Android (GameAbout.warning). Build anyway goes on and keeps the answer (PeanutsPrefs.buildWarned), so the same reasons are not asked again; Not now builds nothing.
 * The page's Build (GameSheet.startBuild) asks it; Build all names the games in its own question (Library.buildAllAnswer).
 */
final class BuildWarn {
    private BuildWarn() {}

    /** Whether this game would be warned now: a reason there that was not answered yet. have: the version a build takes, -1 for the version not to be asked about */
    static boolean due(Context c, String titleId, long have) {
        java.util.List<String> done = java.util.Arrays.asList(PeanutsPrefs.buildWarned(c, titleId).split(","));
        for (String k : GameAbout.warningKey(titleId, have).split(",")) if (!k.isEmpty() && !done.contains(k)) return true;
        return false;
    }

    /** The player went on with these reasons (Build anyway, or Build all that named them): kept with the ones answered before */
    static void answered(Context c, String titleId, long have) {
        java.util.LinkedHashSet<String> all = new java.util.LinkedHashSet<>();
        for (String k : PeanutsPrefs.buildWarned(c, titleId).split(",")) if (!k.isEmpty()) all.add(k);
        for (String k : GameAbout.warningKey(titleId, have).split(",")) if (!k.isEmpty()) all.add(k);
        PeanutsPrefs.buildWarned(c, titleId, String.join(",", all));
    }

    /** go at once when there is nothing to warn of, else after the player's Build anyway */
    static void ask(Activity a, String titleId, String name, long have, Runnable go) {
        String m = due(a, titleId, have) ? GameAbout.warning(a, titleId, have) : null;
        if (m == null) { go.run(); return; }
        new Sheet(a).setTitle(name == null || name.isEmpty() ? "Before you build" : name).setMessage(m)
                .setPositiveButton("Prepare anyway", (d, w) -> { answered(a, titleId, have); go.run(); })
                .setNegativeButton("Not now", null).show();
    }
}
