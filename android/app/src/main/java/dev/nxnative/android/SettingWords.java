package dev.nxnative.android;

import java.util.HashMap;
import java.util.Map;

/**
 * 3DECKER-NX: the settings that change how a game runs, each with what it gains and what it costs in plain words, under the row (Ui.Setting's muted note, when the
 * row has no other: a changed recommended row's "Recommended: …" line takes its place). The second screen keeps GameHelp's longer text.
 */
final class SettingWords {
    private SettingWords() {}

    private static final Map<String, String> M = new HashMap<>();
    static {
        M.put("Resolution", "Higher: sharper. Lower: smoother and cooler.");
        M.put("Upscaler", "FSR or SGSR: sharper picture, a little more GPU work.");
        M.put("Frame rate cap", "Lower: cooler, longer battery, steadier. Higher: smoother when the phone keeps up.");
        M.put("Hold 60 fps", "On: no drops to 30. Off: lighter for a phone that cannot hold 60.");
        M.put("Dynamic resolution", "On: steadier frame rate in heavy scenes. Costs: a softer picture in those moments.");
        M.put("Full vegetation", "On: all the grass. Off: faster on entry-level and mid-range GPUs.");
        M.put("Hidden layers off", "On: faster. Off if something is missing from the picture.");
        M.put("Background pipelines", "On: fewer stutters the first time you see something. Costs: a moment of missing pieces instead.");
        M.put("GPU driver", "Another driver can be faster or fix a wrong picture: try Compare drivers on the game's page.");
        M.put("Console mode", "Handheld: lighter and cooler. Docked: sharper, up to 1080p.");
        M.put("Frame generation", "On: smoother motion. Costs: a little input delay.");
    }

    /** Graphics' rows on a game's page: one short line each, so the page is read at a glance */
    private static final Map<String, String> BRIEF = new HashMap<>();
    static {
        BRIEF.put("Resolution scale", "Higher is sharper; lower runs better.");
        BRIEF.put("Frame rate cap", "Higher is smoother; lower heats less.");
        BRIEF.put("GPU driver", "If it looks wrong or runs slow, try another one.");
        BRIEF.put("Console mode", "Docked looks better; Handheld is lighter.");
        BRIEF.put("Upscaler", "Enlarges the picture and keeps it sharper.");
        BRIEF.put("Display", "How the picture fills your screen.");
        BRIEF.put("Picture touch-ups", "Sharpness, colors and edges, as you like them.");
        BRIEF.put("Distant textures", "Clearer ground and walls in the distance.");
        BRIEF.put("CRT filter", "Looks like an old TV.");
        BRIEF.put("Frame generation", "Smoother motion, with a little delay in the controls.");
        BRIEF.put("Frame generation (experimental)", BRIEF.get("Frame generation"));
        BRIEF.put("Battery saver", "Less heat and more battery.");
        BRIEF.put("When the phone gets hot", "What the app does before the phone slows down.");
    }

    static String brief(String title) { return title == null ? null : BRIEF.get(title.trim()); }

    static String of(String title) { return title == null ? null : M.get(title.trim()); }
}
