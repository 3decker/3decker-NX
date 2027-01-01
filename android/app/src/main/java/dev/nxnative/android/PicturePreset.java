package dev.nxnative.android;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 3DECKER-NX: Improve graphics, a game's one-tap picks (Crisp, Pretty, Fast) over settings the game already has: Resolution scale, Picture touch-ups and Distant textures.
 * A pick writes only what it changes and remembers what each was before ("-": the game had none of its own and followed Settings), so Off puts back exactly that. A
 * setting the player changed by hand after the pick is theirs and stays. Pure, for the JVM test (dm/tools/tests/test_android_picture_preset.py).
 */
final class PicturePreset {
    private PicturePreset() {}

    static final int OFF = 0, CRISP = 1, PRETTY = 2, FAST = 3;
    /** ResScale.KEY, PictureFx.KEY and PictureFx.TEX (the test compares them) */
    static final String SCALE = "res_scale", FX = "picture_fx", DISTANT = "distant_tex";
    static final String[] WORDS = {"off", "crisp", "pretty", "fast"};

    /** What a game starts with now (its own or the default's), and whether each does anything in it */
    static final class Now {
        final int scale;        // quarters (ResScale)
        final int[] fx;         // PictureFx's six numbers
        final int distant;      // PictureFx.TEX_NAMES' index
        final boolean scales, touches;
        Now(int scale, int[] fx, int distant, boolean scales, boolean touches) { this.scale = scale; this.fx = fx; this.distant = distant; this.scales = scales; this.touches = touches; }
    }

    /** Whether the pick changes anything at all in such a game: Fast only draws smaller, the other two need the touch-ups' engine or the scale */
    static boolean works(int pick, Now n) { return pick == OFF || (pick == FAST ? n.scales : pick == CRISP ? n.touches : n.touches || n.scales); }

    /** The settings the pick changes, by key, in words (the scale and the distance as whole numbers). One already at least that good is left alone */
    static Map<String, String> values(int pick, Now n) {
        Map<String, String> out = new LinkedHashMap<>();
        int scale = n.scale, distant = n.distant;
        int[] fx = n.fx.clone();   // colors, dark areas and the help for color blindness are the player's: kept in every pick
        if (pick == CRISP) { fx[0] = Math.max(fx[0], 70); distant = Math.max(distant, 1); }
        if (pick == PRETTY) { scale = Math.max(scale, 5); fx[5] = 1; distant = Math.max(distant, 2); }
        if (pick == FAST) { scale = scale > 3 ? 3 : 2; fx[0] = fx[4] = fx[5] = 0; distant = 0; }
        if (n.scales && scale != n.scale) out.put(SCALE, String.valueOf(scale));
        if (n.touches && !java.util.Arrays.equals(fx, n.fx)) out.put(FX, java.util.Arrays.toString(fx).replaceAll("[\\[\\] ]", ""));
        if (n.touches && distant != n.distant) out.put(DISTANT, String.valueOf(distant));
        return out;
    }

    // ---- What is kept: the pick's word, then "key before after" for each setting it changed, one a line ----

    /** own: the game's own values now, by key; a key missing: it follows Settings */
    static String kept(int pick, Map<String, String> own, Map<String, String> values) {
        StringBuilder b = new StringBuilder(WORDS[pick]);
        for (Map.Entry<String, String> e : values.entrySet()) b.append('\n').append(e.getKey()).append(' ').append(own.getOrDefault(e.getKey(), "-")).append(' ').append(e.getValue());
        return b.toString();
    }

    static int pick(String kept) {
        if (kept != null) for (int i = 1; i < WORDS.length; i++) if (WORDS[i].equals(kept.split("\n", 2)[0])) return i;
        return OFF;
    }

    /** What Off writes: each setting still at the pick's value, to what it was before (null: none of its own) */
    static Map<String, String> back(String kept, Map<String, String> own) {
        Map<String, String> out = new LinkedHashMap<>();
        for (String[] r : rows(kept)) if (r[2].equals(own.get(r[0]))) out.put(r[0], r[1].equals("-") ? null : r[1]);
        return out;
    }

    /** Whether the player changed one of the pick's settings by hand since */
    static boolean touched(String kept, Map<String, String> own) { return back(kept, own).size() < rows(kept).size(); }

    private static java.util.List<String[]> rows(String kept) {
        java.util.List<String[]> out = new java.util.ArrayList<>();
        if (pick(kept) == OFF) return out;
        String[] lines = kept.split("\n");
        for (int i = 1; i < lines.length; i++) { String[] r = lines[i].split(" "); if (r.length == 3) out.add(r); }
        return out;
    }
}
