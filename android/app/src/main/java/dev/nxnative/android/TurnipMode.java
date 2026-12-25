package dev.nxnative.android;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX: Game settings › Turnip render mode, a per-game TU_DEBUG preset (Eden's Freedreno page has the same presets). Shown only when the game starts with a
 * Turnip build (isTurnip); the value goes into the game's environment from GameActivity.settingsEnv, which the readiness check also reads: Turnip reads TU_DEBUG once,
 * when the process makes its first Vulkan device, so a setenv in the host would come too late. Merged with the TU_DEBUG=flushall a game option may add; a TU_DEBUG
 * line of env.txt or the game's own lines comes later and wins. No Android classes, so the JVM test runs it.
 */
final class TurnipMode {
    private TurnipMode() {}

    /** The presets, by TU_DEBUG flag (all but PROFILED). Each one only changes how Turnip draws (no flag that dumps files, logs every call or turns off a check) */
    static final String[] MODES = {"sysmem", "gmem", "nobin", "noubwc", "nolrz", "profiled"};

    /** The preset that is no TU_DEBUG flag: TU_AUTOTUNE_ALGO=profiled has Turnip time each render pass both ways (tile memory, straight to memory) and keep the faster
     *  one (Mesa: docs/drivers/freedreno.rst, tu_autotune.cc; without it Turnip estimates from the bandwidth). A Turnip too old for the name says so and keeps its own */
    private static final String PROFILED = "profiled";

    /** The picker's lines, English; index k + 1 is MODES[k], 0 is the driver's own choice */
    static final String[] LABELS = {
        "Driver default",
        "Draw straight to memory (sysmem): fixes some black or garbled pictures, slower",
        "Always use the GPU's tile memory (gmem): faster in some games, may draw wrong",
        "Skip the sorting pass (nobin): fixes some flicker, slower in busy scenes",
        "No image compression (noubwc): fixes blocky or striped textures, uses more memory",
        "No early depth test (nolrz): fixes missing or flickering objects, slower",
        "Measure and pick the faster way (profiled): may help heavy games, the frame rate can jump while it measures. Not tested yet",
    };
    /** 3DECKER-NX: the row's short value for each of MODES, in plain words with the flag in brackets (players search for it) */
    private static final String[] SHORT = {"Straight to memory (sysmem)", "Tile memory (gmem)", "No sorting pass (nobin)", "No compression (noubwc)", "No early depth test (nolrz)", "Measured (profiled)"};

    /** The row's short value */
    static String label(String mode) {
        if (mode == null) return "Driver default";
        for (int i = 0; i < MODES.length; i++) if (MODES[i].equals(mode)) return SHORT[i];
        return mode;
    }

    /** A preset the app knows, else null (an old or hand-written value) */
    static String known(String mode) {
        if (mode == null) return null;
        for (String m : MODES) if (m.equals(mode)) return m;
        return null;
    }

    /** Whether an installed driver is a Turnip (Mesa freedreno) build, by its meta.json: name, description, vendor and library. PanVK (Mesa for Mali) is not */
    static boolean isTurnip(String name, String description, String vendor, String library) {
        String all = (name + " " + description + " " + vendor + " " + library).toLowerCase(Locale.ROOT);
        if (all.contains("panvk") || all.contains("mali")) return false;
        return all.contains("turnip") || all.contains("freedreno") || all.contains("purplevk");
    }

    /** The environment with the preset added to TU_DEBUG: the last TU_DEBUG line (flushall or sysmem from a game option) and the preset become one line, at the end.
     *  The player's render mode wins over the other one a game option asked for: gmem drops an option's sysmem, sysmem drops gmem (Turnip would take only one), and
     *  profiled drops both (Turnip measures nothing with either forced) */
    static void merge(List<String> env, String mode) {
        mode = known(mode);
        if (mode == null) return;
        LinkedHashSet<String> flags = new LinkedHashSet<>();
        for (int k = env.size() - 1; k >= 0; k--) {
            String l = env.get(k);
            if (!l.startsWith("TU_DEBUG=")) continue;
            if (flags.isEmpty()) for (String f : l.substring("TU_DEBUG=".length()).split(",")) if (!f.trim().isEmpty()) flags.add(f.trim());
            env.remove(k);
        }
        boolean profiled = mode.equals(PROFILED);
        if (profiled || mode.equals("gmem")) flags.remove("sysmem");
        if (profiled || mode.equals("sysmem")) flags.remove("gmem");
        if (profiled) env.add("TU_AUTOTUNE_ALGO=profiled");
        else flags.add(mode);
        if (!flags.isEmpty()) env.add("TU_DEBUG=" + String.join(",", new ArrayList<>(flags)));
    }
}
