// 3DECKER-NX: the game version a companion is for, against the one the player has, and the two questions a companion can ask before it goes in
package dev.peanuts.ui;

import android.content.Context;

import java.util.LinkedHashMap;
import java.util.Map;

import dev.peanuts.CompanionFit;

/** A game as its companion sees it: its build (PN_BUILD_ID, known once the game is prepared) and that build's version in the app's profile */
public final class CompanionGame {
    public final String build;     // null: not known
    public final String version;   // "1.4.3"; null: not known
    private final long code;
    private final Map<Long, String> names = new LinkedHashMap<>();

    private CompanionGame(Context c, String titleId) {
        String b = null, v = null;
        long n = -1;
        try {
            b = CompanionFit.buildId(dev.nxnative.android.Prefs.gameEnv(c, titleId));
            dev.nxnative.android.Profile p = dev.nxnative.android.Profile.of(titleId);
            if (p != null) {
                Map<Long, Map<String, String>> rows = p.buildMap();
                for (Long k : rows.keySet()) names.put(k, p.display(k));
                Long at = CompanionFit.version(rows, b);
                if (at != null) { n = at; v = names.get(at); }
            }
        } catch (RuntimeException e) { android.util.Log.w("peanuts", "companion game " + titleId + ": " + e); }
        build = b; version = v; code = n;
    }

    /** Reads the game's settings and the app's profile; no network */
    public static CompanionGame of(Context c, String titleId) { return new CompanionGame(c, titleId); }

    /** The game versions a release is for, in its own words; "" when it does not say */
    private String words(String notes) {
        String w = CompanionFit.words(CompanionNotes.gameVersion(notes), names);
        return w.matches("(?s).*\\d.*") ? w : "";
    }

    private boolean other(String notes) { return CompanionFit.says(CompanionNotes.gameVersion(notes), version, code) == CompanionFit.Says.NO; }

    /** What a companion's row says of it before it is installed: "For game version 1.4.3", with the player's own when the words name another; null without words */
    public String line(Context c, String notes) {
        String w = words(notes);
        return w.isEmpty() ? null : other(notes) ? Lang.format(c, "For game version {}, yours is {}", w, version) : Lang.format(c, "For game version {}", w);
    }

    /** {@link #line} for a game the player does not have */
    public static String plain(Context c, String notes) {
        String w = CompanionFit.words(CompanionNotes.gameVersion(notes), null);
        return w.matches("(?s).*\\d.*") ? Lang.format(c, "For game version {}", w) : null;
    }

    /** The package does not take the game's build (Installer.OtherGameVersion): says so, and puts it in only when the player wants it anyway */
    public void askOtherVersion(Context c, String notes, Runnable anyway, Runnable no) {
        String w = words(notes);
        String first = !w.isEmpty() && version != null && other(notes) ? Lang.format(c, "This companion is made for game version {}. Yours is {}.", w, version)
                : Lang.any(c, "This companion is not made for your version of the game.");
        Feel.refused(c);
        new Sheet(c).setTitle("Not for your game version").setMessage(first + " " + Lang.any(c, "Its pages may stay empty. The game and its saves work the same."))
                .setPositiveButton("Install anyway", (d, x) -> anyway.run())
                .setNegativeButton("Cancel", (d, x) -> { if (no != null) no.run(); })
                .setOnCancelListener(d -> { if (no != null) no.run(); }).show();
    }

    /** Another companion of the same game is in use: it is never replaced without a word */
    public static void askChange(Context c, String now, String next, Runnable yes, Runnable no) {
        new Sheet(c).setTitle("Change the companion?").setMessage(Lang.format(c, "A game shows one companion at a time. {} takes the place of {}, which stays on this device so you can change back.", next, now))
                .setPositiveButton("Change", (d, x) -> yes.run()).setNegativeButton("Cancel", (d, x) -> { if (no != null) no.run(); })
                .setOnCancelListener(d -> { if (no != null) no.run(); }).show();
    }
}
