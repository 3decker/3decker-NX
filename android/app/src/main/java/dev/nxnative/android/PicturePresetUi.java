package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.TextView;

import java.util.HashMap;
import java.util.Map;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;

/** 3DECKER-NX: Improve graphics, the card at the top of a game's Graphics page: one tap picks Crisp, Pretty or Fast, and Off puts back what the game had (PicturePreset) */
public final class PicturePresetUi {
    private PicturePresetUi() {}

    static final String KEY = "picture_preset";   // String, per game: PicturePreset.kept; absent: off
    public static final String TITLE = "Improve graphics";
    static final String[] NAMES = {"Off", "Crisp", "Pretty", "Fast"};
    static final String[] NOTES = {
            "One tap changes how this game looks. Off puts everything back as you had it.",
            "Firmer edges, and clearer ground and walls further away where the game allows it. It adds no detail: a game that draws its picture small still looks soft. Uses a little more of the graphics chip.",
            "Drawn larger where the game allows it, with smoother edges and clearer ground and walls further away. The phone works harder: the game can lose speed, the phone can get hot and the battery lasts less.",
            "Drawn smaller where the game allows it, with a softer picture: less work for the graphics chip, so it can run faster and cooler."};
    /** Pretty in a game whose size does not change (ResScale.unscaled): only the rest of it */
    static final String PRETTY_SIZE = "Smoother edges, and clearer ground and walls further away where the game allows it. Small letters get a little softer. Uses a little more of the graphics chip.";
    /** The in-game panel's line: the size and the touch-ups are live, Distant textures is read at the start */
    static final String LIVE = "Most of it changes now. The ground and walls further away change the next time you open the game.";
    static final String NEXT = "If the game is open, close it and open it again to see it all.";
    static final String TOUCHED = "You changed some of it by hand since: Off leaves that as you set it.";
    static final String NONE = "This game draws with its own engine: these do nothing in it.";

    static String note(int pick, PicturePreset.Now n) { return pick == PicturePreset.PRETTY && !n.scales ? PRETTY_SIZE : NOTES[pick]; }

    private static PicturePreset.Now now(Context c, String id) {
        boolean guest = Pack.guestVulkan(id);   // neither the scale nor the touch-ups reach its picture
        boolean scales = !guest && (!ResScale.unscaled(id, BuildConfig.NX_FLAVOR) || ResScale.trying(c, id));
        return new PicturePreset.Now(ResScale.quarters(c, id), PictureFx.parse(PictureFx.value(c, id)), PictureFx.tex(c, id), scales, !guest);
    }

    private static Map<String, String> own(Context c, String id) {
        Map<String, String> out = new HashMap<>();
        Map<String, ?> all = Prefs.of(c).getAll();
        for (String k : new String[] {PicturePreset.SCALE, PicturePreset.FX, PicturePreset.DISTANT}) { Object v = all.get(Prefs.gameKey(k, id)); if (v != null) out.put(k, v.toString()); }
        return out;
    }

    static int pick(Context c, String id) { return PicturePreset.pick(Prefs.of(c).getString(Prefs.gameKey(KEY, id), null)); }

    /** Off first, whatever was picked: so a second pick starts from the player's own settings and its Off goes back to them too */
    static void pick(Context c, String id, int pick) {
        String k = Prefs.gameKey(KEY, id), before = PictureFx.value(c, id);
        write(c, id, PicturePreset.back(Prefs.of(c).getString(k, null), own(c, id)), null);
        if (pick != PicturePreset.OFF) {
            Map<String, String> v = PicturePreset.values(pick, now(c, id));
            write(c, id, v, PicturePreset.kept(pick, own(c, id), v));
        }
        if (!before.equals(PictureFx.value(c, id))) PictureFx.push(c, id);   // a game left open behind the page: its touch-ups follow at once
    }

    /** The in-game panel's choices (SidePanel, Display): the same picks, the size and the touch-ups at once. firstId: the first button's, in NAMES' order. Nothing in a game they do nothing in */
    static void panel(Activity a, String id, LinearLayout box, int firstId, java.util.function.Consumer<String> head, java.util.function.Consumer<String> line, java.util.function.IntConsumer again) {
        PicturePreset.Now n = now(a, id);
        int on = pick(a, id), count = 0;
        for (int i = 1; i < NAMES.length; i++) if (PicturePreset.works(i, n)) count++;
        if (count == 0) return;
        head.accept(TITLE);
        RadioGroup g = new RadioGroup(a);
        for (int i = 0; i < NAMES.length; i++) {
            if (i != on && !PicturePreset.works(i, n)) continue;
            RadioButton b = new RadioButton(a);
            b.setId(firstId + i);
            b.setText(NAMES[i]);
            g.addView(b);
        }
        g.check(firstId + on);
        g.setOnCheckedChangeListener((x, button) -> {
            int before = ResScale.quarters(a, id);
            pick(a, id, button - firstId);
            if (ResScale.quarters(a, id) != before) ResScale.push(a, id);
            again.accept(button);
        });
        box.addView(g);
        line.accept(note(on, n));
        line.accept(a instanceof GameActivity && ((GameActivity) a).live() ? LIVE : "Applies at the next start.");
        if (PicturePreset.touched(Prefs.of(a).getString(Prefs.gameKey(KEY, id), null), own(a, id))) line.accept(TOUCHED);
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

    /** again: the page drawn again, so its rows show the new values */
    public static View card(Activity a, String id, Runnable again) {
        LinearLayout card = PUi.card(a);
        TextView t = PUi.text(a, Lang.any(a, TITLE), 17, R.color.bn_text, 800);
        t.setAccessibilityHeading(true);
        card.addView(t);
        PicturePreset.Now n = now(a, id);
        int on = pick(a, id), count = 0;
        int[] at = new int[NAMES.length];
        for (int i = 0; i < NAMES.length; i++) if (i == on || PicturePreset.works(i, n)) at[count++] = i;
        if (count < 2) { PUi.add(card, PUi.small(a, Lang.any(a, NONE)), 4); return card; }
        String[] names = new String[count];
        int sel = 0;
        for (int i = 0; i < count; i++) { names[i] = Lang.any(a, NAMES[at[i]]); if (at[i] == on) sel = i; }
        PUi.Segmented bar = PUi.add(card, new PUi.Segmented(a, names, sel, i -> { pick(a, id, at[i]); again.run(); }), 10);
        for (int i = 0; i < bar.getChildCount(); i++) bar.getChildAt(i).setPadding(PUi.dp(a, 2), 0, PUi.dp(a, 2), 0);   // four words across a narrow phone
        String note = Lang.any(a, note(on, n));
        if (on != PicturePreset.OFF) note += " " + Lang.any(a, NEXT);
        if (PicturePreset.touched(Prefs.of(a).getString(Prefs.gameKey(KEY, id), null), own(a, id))) note += " " + Lang.any(a, TOUCHED);
        PUi.add(card, PUi.small(a, note), 8);
        return card;
    }
}
