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

    static String of(String title) { return title == null ? null : M.get(title.trim()); }
}
