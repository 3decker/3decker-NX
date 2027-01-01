package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.view.Window;
import android.view.WindowManager;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import java.util.List;

/**
 * 3DECKER-NX: a Switch 2 game's Picture touch-ups (DM_VK_FINISH, live) and Distant textures (DM_VK_ANISO, DM_VK_LOD_BIAS, from the next start), as the app's Switch 1 side has
 * them (its PictureFx: the same keys, steps and numbers; change one, change the other). Per game, off by default; the words are translated by the app (S2Hooks.t).
 */
final class PictureFx {
    private PictureFx() {}

    static final String KEY = "picture_fx", TEX = "distant_tex", NEUTRAL = "0,0,100,0,0,0";
    static final String TITLE = "Picture touch-ups", TEX_TITLE = "Distant textures", ROW = "Touch-ups for this game";
    static final String NOTE = "Sharpness, colors, dark areas, color blindness, smoother edges and color bands. Off by default; each one on uses a little of the graphics chip.";
    static final String TEX_NOTE = "Keeps the ground and walls sharp further away. Uses a little more of the graphics chip, more noticeable on weak phones. From the next start.";

    private static final int[] SHARP = {0, 40, 70, 100}, COLORS = {-35, 0, 35, 70}, DARK = {88, 100, 112, 125};
    private static final String[] SHARP_NAMES = {"Off", "Low", "Medium", "High"}, COLOR_NAMES = {"Softer", "As they are", "Vivid", "Very vivid"},
            DARK_NAMES = {"Darker", "As they are", "Brighter", "Much brighter"}, BLIND_NAMES = {"Off", "Red (protan)", "Green (deutan)", "Blue (tritan)"};
    static final String[] TEX_NAMES = {"As the game has them", "Sharper (4x)", "Much sharper (8x)", "The sharpest (16x)", "The sharpest and crisper (may shimmer)"};
    private static final int[] ANISO = {0, 4, 8, 16, 16};

    static int[] parse(String s) {
        int[] v = {0, 0, 100, 0, 0, 0}, lo = {0, -100, 50, 0, 0, 0}, hi = {100, 100, 200, 3, 1, 1};
        String[] p = s == null ? new String[0] : s.split(",");
        for (int i = 0; i < v.length && i < p.length; i++) {
            try { v[i] = Math.max(lo[i], Math.min(hi[i], Integer.parseInt(p[i].trim()))); } catch (NumberFormatException e) { return new int[] {0, 0, 100, 0, 0, 0}; }
        }
        return v;
    }
    static String text(int[] v) { return v[0] + "," + v[1] + "," + v[2] + "," + v[3] + "," + v[4] + "," + v[5]; }
    static boolean on(String s) { return !NEUTRAL.equals(text(parse(s))); }
    private static int step(int[] steps, int v) {
        int b = 0;
        for (int i = 1; i < steps.length; i++) if (Math.abs(steps[i] - v) < Math.abs(steps[b] - v)) b = i;
        return b;
    }

    static String value(Context c, String titleId) { return text(parse(Prefs.of(c).getString(Prefs.gameKey(KEY, titleId), NEUTRAL))); }
    /** Sent to a running game at once */
    static void set(Context c, String titleId, String v) {
        String k = Prefs.gameKey(KEY, titleId);
        if (on(v)) Prefs.of(c).edit().putString(k, v).commit(); else Prefs.of(c).edit().remove(k).commit();
        push(c, titleId);
    }
    /** The stored value to the running game */
    static void push(Context c, String titleId) {
        String v = value(c, titleId);
        File ext = c.getExternalFilesDir(null);   // GameActivity's DM_CTL: <app files>/ctl.txt (only the running game reads it)
        if (ext == null) return;
        try (FileWriter w = new FileWriter(new File(ext, "ctl.txt"), true)) {
            w.write("env DM_VK_FINISH=" + (on(v) ? v : "") + "\n");
        } catch (IOException e) { Native.note("[RED] picture touch-ups: the setting could not be sent to the game (" + e.getMessage() + "); it applies at the next start"); }
    }
    static String label(Context c, String titleId) { return S2Hooks.t(c, on(value(c, titleId)) ? "On" : "Off"); }

    static int tex(Context c, String titleId) { int v = Prefs.of(c).getInt(Prefs.gameKey(TEX, titleId), 0); return v >= 0 && v < TEX_NAMES.length ? v : 0; }
    static void tex(Context c, String titleId, int v) {
        String k = Prefs.gameKey(TEX, titleId);
        if (v == 0) Prefs.of(c).edit().remove(k).commit(); else Prefs.of(c).edit().putInt(k, v).commit();
    }

    /** The host's switches for a run: none for what is off */
    static void env(Context c, String titleId, List<String> env) {
        String v = value(c, titleId);
        if (on(v)) env.add("DM_VK_FINISH=" + v);
        int t = tex(c, titleId);
        if (t > 0) env.add("DM_VK_ANISO=" + ANISO[t]);
        if (t == TEX_NAMES.length - 1) env.add("DM_VK_LOD_BIAS=-0.5");
    }

    /** The dialog; over a running game its picture changes behind it */
    static void show(Activity a, String titleId, Runnable done) {
        int[] v = parse(value(a, titleId));
        Runnable save = () -> set(a, titleId, text(v));
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        int p = Math.round(20 * a.getResources().getDisplayMetrics().density);
        box.setPadding(p, p / 2, p, p / 2);
        slider(box, "Sharpness", SHARP_NAMES, step(SHARP, v[0]), i -> { v[0] = SHARP[i]; save.run(); });
        slider(box, "Colors", COLOR_NAMES, step(COLORS, v[1]), i -> { v[1] = COLORS[i]; save.run(); });
        slider(box, "Dark areas", DARK_NAMES, step(DARK, v[2]), i -> { v[2] = DARK[i]; save.run(); });
        slider(box, "Help for color blindness", BLIND_NAMES, v[3], i -> { v[3] = i; save.run(); });
        words(box, "Changes the colors you cannot tell apart into ones you can. Try the three and keep the one that works for you.");
        check(box, "Smooth jagged edges", v[5], x -> { v[5] = x; save.run(); });
        check(box, "Smooth color bands", v[4], x -> { v[4] = x; save.run(); });
        words(box, "Smooth jagged edges softens stair steps, and small letters a little. Smooth color bands hides the stripes in skies and fog.");
        words(box, "All off costs nothing. If a game loses speed, turn off the smoothing first. Screenshots keep the game's own picture.");
        ScrollView sc = new ScrollView(a);
        sc.addView(box);
        AlertDialog d = new PadFocus.Builder(a).setTitle(S2Hooks.t(a, TITLE)).setView(sc)
                .setPositiveButton(S2Hooks.t(a, "Done"), null)
                .setNeutralButton(S2Hooks.t(a, "Reset"), (x, w) -> set(a, titleId, NEUTRAL))
                .setOnDismissListener(x -> done.run()).show();
        Window w = d.getWindow();
        if (w != null && a instanceof GameActivity) w.clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
    }

    private static void slider(LinearLayout box, String label, String[] names, int at, java.util.function.IntConsumer set) {
        Context c = box.getContext();
        TextView t = words(box, label);
        String[] n = new String[names.length];
        for (int i = 0; i < n.length; i++) n[i] = S2Hooks.t(c, names[i]);
        box.addView(StepSlider.view(c, S2Hooks.t(c, label), n, at, null, null, t::setText, set));
    }
    private static TextView words(LinearLayout box, String en) {
        TextView t = new TextView(box.getContext());
        t.setText(S2Hooks.t(box.getContext(), en));
        t.setPadding(0, 16, 0, 4);
        box.addView(t);
        return t;
    }
    private static void check(LinearLayout box, String en, int on, java.util.function.IntConsumer set) {
        CheckBox b = new CheckBox(box.getContext());
        b.setText(S2Hooks.t(box.getContext(), en));
        b.setChecked(on != 0);
        b.setOnCheckedChangeListener((v, x) -> set.accept(x ? 1 : 0));
        box.addView(b);
    }

    /** The game's rows in Picture */
    static Ui.Setting row(MainActivity a, String id, Runnable done) {
        return new Ui.Setting(a, "🎨", S2Hooks.t(a, TITLE), v -> show(a, id, done)).value(label(a, id)).note(S2Hooks.t(a, NOTE)).chevron(a);
    }
    static Ui.Setting texRow(MainActivity a, String id, Runnable done) {
        String[] n = new String[TEX_NAMES.length];
        for (int i = 0; i < n.length; i++) n[i] = S2Hooks.t(a, TEX_NAMES[i]);
        return new Ui.Setting(a, "🏔️", S2Hooks.t(a, TEX_TITLE), v -> new PadFocus.Builder(a).setTitle(S2Hooks.t(a, TEX_TITLE)).setSingleChoiceItems(n, tex(a, id), (x, w) -> {
            tex(a, id, w);
            x.dismiss();
            done.run();
        }).setNegativeButton(Tx.s(R.string.common_cancel), null).show()).value(n[tex(a, id)]).note(S2Hooks.t(a, TEX_NOTE)).chevron(a);
    }
}
