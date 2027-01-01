package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;

import java.util.HashMap;
import java.util.Map;

/**
 * 3DECKER-NX: Improve graphics for a Switch 2 game: the same picks and the same Off as the app's Switch 1 side (its PicturePresetUi; PicturePreset is one file in both), over
 * what this engine has for every game: Picture touch-ups (live) and Distant textures (from the next start). It has no resolution scale for every game, only some games' own
 * sizes (Profile.renderCfg), which change with a TV and stay the player's: so Pretty does not draw larger here and Fast, which only draws smaller, is not offered.
 */
final class PicturePresetUi {
    private PicturePresetUi() {}

    static final String KEY = "picture_preset";   // String, per game: PicturePreset.kept; absent: off
    static final String TITLE = "Improve graphics";
    static final String[] NAMES = {"Off", "Crisp", "Pretty"};   // PicturePreset's order
    static final String[] NOTES = {
            "One tap changes how this game looks. Off puts everything back as you had it.",
            "Firmer edges, and clearer ground and walls further away where the game allows it. It adds no detail: a game that draws its picture small still looks soft. Uses a little more of the graphics chip.",
            "Smoother edges, and clearer ground and walls further away where the game allows it. Small letters get a little softer. Uses a little more of the graphics chip."};
    static final String NEXT = "If the game is open, close it and open it again to see it all.";
    static final String TOUCHED = "You changed some of it by hand since: Off leaves that as you set it.";
    static final String LIVE = "Most of it changes now. The ground and walls further away change the next time you open the game.";

    private static PicturePreset.Now now(Context c, String id) { return new PicturePreset.Now(4, PictureFx.parse(PictureFx.value(c, id)), PictureFx.tex(c, id), false, true); }

    private static Map<String, String> own(Context c, String id) {
        Map<String, String> out = new HashMap<>();
        Map<String, ?> all = Prefs.of(c).getAll();
        for (String k : new String[] {PicturePreset.FX, PicturePreset.DISTANT}) { Object v = all.get(Prefs.gameKey(k, id)); if (v != null) out.put(k, v.toString()); }
        return out;
    }

    private static String kept(Context c, String id) { return Prefs.of(c).getString(Prefs.gameKey(KEY, id), null); }
    static int pick(Context c, String id) { return Math.min(PicturePreset.pick(kept(c, id)), NAMES.length - 1); }

    /** Off first, whatever was picked: so a second pick starts from the player's own settings and its Off goes back to them too */
    static void pick(Context c, String id, int pick) {
        String before = PictureFx.value(c, id);
        write(c, id, PicturePreset.back(kept(c, id), own(c, id)), null);
        if (pick != PicturePreset.OFF) {
            Map<String, String> v = PicturePreset.values(pick, now(c, id));
            write(c, id, v, PicturePreset.kept(pick, own(c, id), v));
        }
        if (!before.equals(PictureFx.value(c, id))) PictureFx.push(c, id);
    }

    private static void write(Context c, String id, Map<String, String> values, String kept) {
        SharedPreferences.Editor e = Prefs.of(c).edit();
        for (Map.Entry<String, String> v : values.entrySet()) {
            String k = Prefs.gameKey(v.getKey(), id);
            if (v.getValue() == null) e.remove(k);
            else if (v.getKey().equals(PicturePreset.FX)) e.putString(k, v.getValue());
            else e.putInt(k, Integer.parseInt(v.getValue()));
        }
        if (kept == null) e.remove(Prefs.gameKey(KEY, id)); else e.putString(Prefs.gameKey(KEY, id), kept);
        e.commit();
    }

    private static String note(Context c, String id, String when) {
        String s = S2Hooks.t(c, NOTES[pick(c, id)]);
        if (when != null) s += " " + S2Hooks.t(c, when);
        return PicturePreset.touched(kept(c, id), own(c, id)) ? s + " " + S2Hooks.t(c, TOUCHED) : s;
    }

    /** The card at the top of the game's Performance tab. again: the page drawn again, so its rows show the new values */
    static View card(Activity a, String id, Runnable again) {
        LinearLayout card = Ui.card(a);
        card.addView(Ui.text(a, S2Hooks.t(a, TITLE), 15, R.color.bn_text, 700));
        String[] names = new String[NAMES.length];
        for (int i = 0; i < names.length; i++) names[i] = S2Hooks.t(a, NAMES[i]);
        Ui.add(card, new Ui.Segmented(a, names, pick(a, id), i -> { pick(a, id, i); again.run(); }), 10);
        Ui.add(card, Ui.small(a, note(a, id, pick(a, id) == PicturePreset.OFF ? null : NEXT)), 8);
        return card;
    }

    /** The in-game panel's choices: the touch-ups change at once. firstId: the first button's, in NAMES' order */
    static RadioGroup choices(Activity a, String id, int firstId, java.util.function.IntConsumer again) {
        RadioGroup g = new RadioGroup(a);
        for (int i = 0; i < NAMES.length; i++) {
            RadioButton b = new RadioButton(a);
            b.setId(firstId + i);
            b.setText(S2Hooks.t(a, NAMES[i]));
            g.addView(b);
        }
        g.check(firstId + pick(a, id));
        g.setOnCheckedChangeListener((x, button) -> { pick(a, id, button - firstId); again.accept(button); });
        return g;
    }
    static String panelNote(Activity a, String id) { return note(a, id, a instanceof GameActivity && ((GameActivity) a).live() ? LIVE : "Applies at the next start."); }
}
