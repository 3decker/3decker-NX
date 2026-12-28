package dev.nxnative.android;

import android.content.Context;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: what the app knows of a game's profile, in the player's words: the game page's "About this game" card and the warning before a build
 * (dev.peanuts.ui.BuildWarn). All of it comes from what build.gradle packs into the APK (BuildConfig.NX_PROFILES, Profile): the profile's builds (game.tsv build
 * rows), its status on Android (readiness.tsv status row), whether its note says it was never run on Android (column 57) and the note's open points (column 58),
 * and the game's recommended settings for this phone (game.tsv recommend rows: the driver).
 * <ul>
 * <li>Made for: the versions the profile is made for ("6.0.0").</li>
 * <li>Your game: the version a build takes (an unbuilt game: the page's chosen update, else the base) or the built game's own (its control data); in red with a
 *     line when the profile is not made for it (Super Nintendo Entertainment System Nintendo Classics on its base game crashed: reports #10, #11).</li>
 * <li>Tested on Android: yes, not yet, or still being brought up.</li>
 * <li>Recommended driver for this phone, and the driver the game starts with.</li>
 * <li>Open points from the profile's note, when it has some.</li>
 * </ul>
 */
public final class GameAbout {
    private GameAbout() {}

    /** The versions the profile is made for, in the player's words ("6.0.0", "update 458752 or the base game"); null without a profile or builds */
    public static String madeFor(String titleId) {
        Profile p = Profile.of(titleId);
        if (p == null || p.buildMap().isEmpty()) return null;
        return p.supportedShort();
    }

    /** Whether the profile's note says the game was never run on Android */
    public static boolean untested(String titleId) {
        Profile p = Profile.of(titleId);
        return p != null && p.androidUntested;
    }

    /** Whether the profile's status on Android is bring-up (it may stop or draw wrongly on any phone) */
    public static boolean bringUp(String titleId) {
        Profile p = Profile.of(titleId);
        return p != null && "bring-up".equals(p.status);
    }

    /** Whether the profile is made for this version (a version number, as the game's files have it); true when that cannot be told (no profile, no builds, -1) */
    public static boolean madeForVersion(String titleId, long version) {
        Profile p = Profile.of(titleId);
        if (p == null || version < 0) return true;
        Map<Long, Map<String, String>> m = p.buildMap();
        return m.isEmpty() || m.containsKey(version);
    }

    /** A version number in the player's words: the profile's display version when it lists it, else "the base game" or "update N" */
    public static String versionWords(String titleId, long version) {
        Profile p = Profile.of(titleId);
        String d = p == null ? null : p.display(version);
        return d != null ? d : Profile.versionName(version);
    }

    /**
     * What a build of this game should be warned of, in the app's language (one paragraph a reason), null for nothing: the version it takes is not one the
     * profile is made for (have: its version number, -1 when not known or already asked about), or the game was never run on Android
     */
    public static String warning(Context c, String titleId, long have) {
        List<String> out = new ArrayList<>();
        String made = madeFor(titleId);
        if (made != null && !madeForVersion(titleId, have)) {
            out.add(dev.peanuts.ui.Lang.any(c, "This game's profile is made for " + made + "."));
            out.add(dev.peanuts.ui.Lang.any(c, "Your game is " + versionWords(titleId, have) + ", so it may not start or may crash. Add the update the profile is made for, then build."));
        }
        if (untested(titleId)) out.add(dev.peanuts.ui.Lang.any(c, "This game has not been tested on Android yet. It may not start, may crash or may draw wrongly."));
        return out.isEmpty() ? null : String.join("\n\n", out);
    }

    /** The reasons warning() gives for these facts, ',' between them ("v0" the version, "u" never run on Android): one answered is not asked again (BuildWarn) */
    public static String warningKey(String titleId, long have) {
        String made = madeFor(titleId);
        List<String> k = new ArrayList<>();
        if (made != null && !madeForVersion(titleId, have)) k.add("v" + have);
        if (untested(titleId)) k.add("u");
        return String.join(",", k);
    }

    /** The open points of the profile's note (English, as written there), at most three */
    static List<String> openNotes(String titleId) {
        List<String> out = new ArrayList<>();
        Profile p = Profile.of(titleId);
        if (p == null || p.openNotes.isEmpty()) return out;
        for (String s : p.openNotes.split(";")) if (!s.trim().isEmpty()) out.add(s.trim());
        return out;
    }

    // ---- The card ----

    /**
     * The game page's "About this game" card (GamePagePort, over the recommended settings); null without a profile. have: the version a build takes (an unbuilt
     * game's page, GameSheet.versionToBuild), -1 to read the built game's own from its control data
     */
    static View card(MainActivity a, Game g, long have) {
        String id = g.titleId;
        Profile p = Profile.of(id);
        if (p == null) return null;
        LinearLayout card = Ui.card(a);
        card.setPadding(Ui.dp(a, 14), Ui.dp(a, 12), Ui.dp(a, 14), Ui.dp(a, 12));
        card.addView(Ui.text(a, "About this game", 15, R.color.bn_text, 700));

        String made = madeFor(id);
        if (made != null) Ui.add(card, line(a, "Made for: " + made.replace(" or ", " " + dev.peanuts.ui.Lang.any(a, "or") + " ")), 8);   // the "or" between versions in the app's language
        TextView yours = Ui.add(card, line(a, ""), 4);
        TextView wrong = Ui.add(card, Ui.small(a, ""), 2);
        yours.setVisibility(View.GONE);
        wrong.setVisibility(View.GONE);
        if (have >= 0) yourVersion(a, yours, wrong, versionWords(id, have), !madeForVersion(id, have));
        else if (g.gameDir != null && !g.gameDir.isEmpty() && made != null) {
            List<String> shown = new ArrayList<>();   // the profile's display versions: a built game's control data says its display version
            boolean all = true;
            for (Long v : p.buildMap().keySet()) { String d = p.display(v); if (d == null) all = false; else shown.add(d); }
            boolean comparable = all && !shown.isEmpty();
            GameMeta.loadControl(new File(g.gameDir), Edition.control(a, g), m -> {
                if (m == null || m.version == null || m.version.isEmpty()) return;
                yourVersion(a, yours, wrong, m.version, comparable && !shown.contains(m.version));
            });
        }

        String tested = p.androidUntested ? "Not yet" : bringUp(id) ? "Still being brought up, it may stop or draw wrongly" : "Yes";
        TextView t = Ui.add(card, line(a, "Tested on Android: " + dev.peanuts.ui.Lang.any(a, tested)), 4);
        if (p.androidUntested) t.setTextColor(Ui.col(a, R.color.bn_danger));

        String rec = Prefs.recommendedDriver(a, id), lacks = RecCard.lackedDriver(a, id), recName = null;
        if (rec != null) recName = rec.equals(GpuDriver.SYSTEM) ? "System driver" : installedLabel(a, rec);
        else if (lacks != null) recName = Recommend.qualcommVersion(lacks) != null ? dev.peanuts.ui.Lang.any(a, "Qualcomm {} or later, not installed").replace("{}", Recommend.qualcommVersion(lacks)) : ("18".equals(lacks) ? "Turnip" : "Another driver") + ", not installed";
        if (recName != null) Ui.add(card, line(a, "Recommended driver: " + dev.peanuts.ui.Lang.any(a, recName)), 4);
        Ui.add(card, line(a, "Starts with: " + GameSettings.driverShort(a, id)), 4);
        Ui.add(card, line(a, SaveStates.pageLine(a, id, g.packDir)), 4);   // 3DECKER-NX

        List<String> open = openNotes(id);
        if (!open.isEmpty()) {
            Ui.add(card, Ui.text(a, "Known open points", 14, R.color.bn_text, 700), 10);
            for (String s : open) Ui.add(card, Ui.small(a, "\u2022 " + s), 4);
            Ui.add(card, Ui.small(a, "From the profile's notes, in English."), 4);
        }
        return card;
    }

    private static void yourVersion(MainActivity a, TextView yours, TextView wrong, String words, boolean differs) {
        yours.setText(dev.peanuts.ui.Lang.any(a, "Your game: " + words));
        yours.setVisibility(View.VISIBLE);
        if (!differs) return;
        yours.setTextColor(Ui.col(a, R.color.bn_danger));
        wrong.setText(dev.peanuts.ui.Lang.any(a, "Not the version this profile is made for: the game may not start or may crash. Add the update it is made for."));
        wrong.setVisibility(View.VISIBLE);
    }

    private static TextView line(MainActivity a, String s) {
        TextView t = Ui.body(a, dev.peanuts.ui.Lang.any(a, s));
        t.setTextSize(14);
        return t;
    }

    private static String installedLabel(Context c, String folder) {
        for (GpuDriver.Info i : GpuDriver.installed(c)) if (i.dir.getName().equals(folder)) return i.label();
        return folder;
    }
}
