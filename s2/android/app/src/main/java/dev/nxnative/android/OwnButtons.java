package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/**
 * 3DECKER-NX: the buttons the player adds to the on-screen controls (TouchControls): one that presses several Switch buttons at once, or a macro, whose steps one tap
 * plays once. Kept for each screen shape in a setting of their own ("own@" and the shape), so a layout saved before them reads and writes as it always did. The same
 * document, clock and words as the app's Switch 1 games: ControlsDoc, ControlsJson and TimedButtons are its dev.peanuts.touch classes, copied (this module cannot reach
 * the app's; test_android_own_buttons.py keeps them equal). Pure Java: checked on the JVM (OwnButtonsJvmTest).
 */
final class OwnButtons {
    private OwnButtons() {}

    /** The controls of the layout itself: they always count, hidden or not, so showing one again never finds the host full */
    static final int BUILT_IN = 15;
    /** The most buttons of the player's own on a screen: macros that press the same buttons share their room in the host, so the room alone does not end them */
    static final int MAX = 12;
    private static final String ID = "extra";

    /** A stored value's buttons for a screen shape; none for nothing stored, another version's or a damaged text. What the host has no room for is left out, the last first */
    static List<ControlsDoc.Control> parse(String stored, String shape) {
        List<ControlsDoc.Control> out = new ArrayList<>();
        if (stored == null || stored.isEmpty()) return out;
        List<ControlsDoc.Control> cs;
        try { cs = ControlsDoc.read(stored).screens.get(shape); } catch (IllegalArgumentException e) { return out; }
        if (cs != null) for (ControlsDoc.Control c : cs) if (ControlsDoc.BUTTON.equals(c.kind) && c.id.startsWith(ID)) out.add(c);
        while (!fits(out)) out.remove(out.size() - 1);
        return out;
    }

    /** What is stored: null when there are none (the setting goes) */
    static String encode(List<ControlsDoc.Control> own, String shape) {
        if (own.isEmpty()) return null;
        ControlsDoc d = new ControlsDoc();
        d.screens.put(shape, own);
        return d.write();
    }

    /** The Switch buttons the macros press at some time: each needs a control of its own in the host */
    static long timedBits(List<ControlsDoc.Control> own) {
        long b = 0;
        for (ControlsDoc.Control c : own) if (c.timed()) b |= c.allBits();
        return b;
    }

    static boolean fits(List<ControlsDoc.Control> own) {
        int plain = 0;
        for (ControlsDoc.Control c : own) if (!c.timed()) plain++;
        return own.size() <= MAX && BUILT_IN + plain + Long.bitCount(timedBits(own)) <= ControlsDoc.HOST_MAX;
    }

    /** A new button that presses presses, in the middle of the screen or beside one that is there already; false (and nothing added) when there is no room */
    static boolean add(List<ControlsDoc.Control> own, List<String> presses) {
        int k = 1;
        for (int i = 0; i < own.size(); i++) if (own.get(i).id.equals(ID + k)) { k++; i = -1; }
        float x = 0.5f;
        for (int i = 0; i < MAX; i++) {
            x = 0.5f + (i % 2 == 1 ? 1 : -1) * ((i + 1) / 2) * 0.07f;
            boolean free = true;
            for (ControlsDoc.Control c : own) free &= Math.abs(c.x - x) > 0.05f || Math.abs(c.y - 0.5f) > 0.1f;
            if (free) break;
        }
        ControlsDoc.Control c = ControlsDoc.control(ID + k, x, 0.5f);
        c.presses = new ArrayList<>(presses);
        own.add(c);
        if (fits(own)) return true;
        own.remove(own.size() - 1);
        return false;
    }

    /** Button k as a macro (null: pressed while it is held); false (and nothing changed) when there is no room */
    static boolean setMacro(List<ControlsDoc.Control> own, int k, List<ControlsDoc.Step> steps) {
        ControlsDoc.Control c = own.get(k);
        List<ControlsDoc.Step> was = c.macro;
        c.macro = ControlsDoc.steps(steps);
        if (fits(own)) return true;
        c.macro = was;
        return false;
    }

    /** The control a touch is on as the host would pick it (input_map.c: the nearest for its size; a stick reaches 1.4 radii, the D-pad 1.3), when that is one the
     *  launcher runs itself (from nHost on); else -1, and the touch is the host's */
    static int hit(int n, int nHost, int[] kind, float[] cx, float[] cy, float[] r, float x, float y) {
        int best = -1; double bd = 0;
        for (int i = 0; i < n; i++) {
            double d = Math.hypot(x - cx[i], y - cy[i]) / r[i];
            if (d <= (kind[i] == 1 ? 1.4 : kind[i] == 2 ? 1.3 : 1) && (best < 0 || d < bd)) { best = i; bd = d; }
        }
        return best >= nHost ? best : -1;
    }
}
