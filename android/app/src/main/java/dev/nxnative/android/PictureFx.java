package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.view.Window;
import android.view.WindowManager;

import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import java.util.List;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Sheet;

/**
 * 3DECKER-NX: Picture touch-ups (sharpness, colors, dark areas, help for color blindness, smooth color bands and jagged edges), one pass the present makes over the finished
 * picture (DM_VK_FINISH, dm/gfx/vk_android/vka_present_finish.inc), live; and Distant textures (DM_VK_ANISO and DM_VK_LOD_BIAS, vka_sampboost.h), from the next start. Both are
 * off by default, with a default for every game (Settings › Graphics › Picture) and each game's own. A game with a Vulkan renderer of its own (Pack.guestVulkan) takes neither.
 */
final class PictureFx {
    private PictureFx() {}

    static final String KEY = "picture_fx";      // String: DM_VK_FINISH's value; absent: the default (the game's own key: Prefs.gameKey)
    static final String TEX = "distant_tex";     // int: the index in TEX_NAMES
    static final String NEUTRAL = "0,0,100,0,0,0";
    static final String NOTE = "Sharpness, colors, dark areas, color blindness, smoother edges and color bands. Off by default; each one on uses a little of the graphics chip.";
    static final String TEX_NOTE = "Keeps the ground and walls sharp further away. Uses a little more of the graphics chip, more noticeable on weak phones. From the next start.";
    static final String GUEST = "This game draws with its own engine: this does nothing in it.";

    // The steps of each slider and the numbers they send; the neutral one is where the slider starts
    private static final int[] SHARP = {0, 40, 70, 100}, COLORS = {-35, 0, 35, 70}, DARK = {88, 100, 112, 125};
    private static final String[] SHARP_NAMES = {"Off", "Low", "Medium", "High"}, COLOR_NAMES = {"Softer", "As they are", "Vivid", "Very vivid"},
            DARK_NAMES = {"Darker", "As they are", "Brighter", "Much brighter"}, BLIND_NAMES = {"Off", "Red (protan)", "Green (deutan)", "Blue (tritan)"};
    static final String[] TEX_NAMES = {"As the game has them", "Sharper (4x)", "Much sharper (8x)", "The sharpest (16x)", "The sharpest and crisper (may shimmer)"};
    private static final int[] ANISO = {0, 4, 8, 16, 16};

    /** The six numbers of a stored value, each within its limits; anything else is the neutral value (vka_finish.h reads them the same way) */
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
    /** The step nearest a number */
    static int step(int[] steps, int v) {
        int b = 0;
        for (int i = 1; i < steps.length; i++) if (Math.abs(steps[i] - v) < Math.abs(steps[b] - v)) b = i;
        return b;
    }

    /** titleId null: the default for every game */
    static String value(Context c, String titleId) {
        SharedPreferences p = Prefs.of(c);
        String d = p.getString(KEY, NEUTRAL);
        return text(parse(titleId == null ? d : p.getString(Prefs.gameKey(KEY, titleId), d)));
    }
    static boolean own(Context c, String titleId) { return Prefs.of(c).contains(Prefs.gameKey(KEY, titleId)); }
    /** v null: the game follows the default again. Sent to a running game at once */
    static void set(Context c, String titleId, String v) {
        String k = titleId == null ? KEY : Prefs.gameKey(KEY, titleId);
        if (v == null || (titleId == null && !on(v))) Prefs.of(c).edit().remove(k).commit(); else Prefs.of(c).edit().putString(k, v).commit();
        if (titleId != null) push(c, titleId);
    }
    static String label(Context c, String titleId) { return on(value(c, titleId)) ? "On" : "Off"; }

    static int tex(Context c, String titleId) {
        SharedPreferences p = Prefs.of(c);
        int d = p.getInt(TEX, 0), v = titleId == null ? d : p.getInt(Prefs.gameKey(TEX, titleId), d);
        return v >= 0 && v < TEX_NAMES.length ? v : 0;
    }
    static boolean ownTex(Context c, String titleId) { return Prefs.of(c).contains(Prefs.gameKey(TEX, titleId)); }
    static void tex(Context c, String titleId, Integer v) {
        String k = titleId == null ? TEX : Prefs.gameKey(TEX, titleId);
        if (v == null || (titleId == null && v == 0)) Prefs.of(c).edit().remove(k).commit(); else Prefs.of(c).edit().putInt(k, v).commit();
    }

    /** The host's switches for a run: none for what is off (env.txt lines come after them and win) */
    static void env(Context c, String titleId, List<String> env) {
        String v = value(c, titleId);
        if (on(v)) env.add("DM_VK_FINISH=" + v);
        int t = tex(c, titleId);
        if (t > 0) env.add("DM_VK_ANISO=" + ANISO[t]);
        if (t == TEX_NAMES.length - 1) env.add("DM_VK_LOD_BIAS=-0.5");
    }

    static void push(Context c, String titleId) {
        File ext = c.getExternalFilesDir(null);   // GameActivity's DM_CTL: <app files>/ctl.txt (only the running game reads it)
        if (ext == null) return;
        String v = value(c, titleId);
        try (FileWriter w = new FileWriter(new File(ext, "ctl.txt"), true)) {
            w.write("env DM_VK_FINISH=" + (on(v) ? v : "") + "\n");
        } catch (IOException e) { Native.note("[RED] Picture touch-ups: the setting could not be sent to the game (" + e.getMessage() + "); it applies at the next start"); }
    }

    /** The sheet, for a game (its running picture changes behind it) or, titleId null, for every game */
    static AlertDialog sheet(Activity a, String titleId, String name, Runnable done) {
        int[] v = parse(value(a, titleId));
        Runnable save = () -> set(a, titleId, text(v));
        Sheet.Body box = new Sheet.Body(a);
        if (titleId != null && Pack.guestVulkan(titleId)) box.note(Lang.any(a, GUEST));
        box.group(Sheet.slider(a, Lang.any(a, "Sharpness"), words(a, SHARP_NAMES), step(SHARP, v[0]), null, null, i -> { v[0] = SHARP[i]; save.run(); }));
        box.note(Lang.any(a, "Makes a soft picture crisper, with any upscaler."));
        box.group(Sheet.slider(a, Lang.any(a, "Colors"), words(a, COLOR_NAMES), step(COLORS, v[1]), null, null, i -> { v[1] = COLORS[i]; save.run(); }));
        box.group(Sheet.slider(a, Lang.any(a, "Dark areas"), words(a, DARK_NAMES), step(DARK, v[2]), null, null, i -> { v[2] = DARK[i]; save.run(); }));
        box.group(Sheet.slider(a, Lang.any(a, "Help for color blindness"), words(a, BLIND_NAMES), v[3], null, null, i -> { v[3] = i; save.run(); }));
        box.note(Lang.any(a, "Changes the colors you cannot tell apart into ones you can. Try the three and keep the one that works for you."));
        box.group(check(a, "Smooth jagged edges", v[5], on -> { v[5] = on; save.run(); }));
        box.under(check(a, "Smooth color bands", v[4], on -> { v[4] = on; save.run(); }));
        box.note(Lang.any(a, "Smooth jagged edges softens stair steps, and small letters a little. Smooth color bands hides the stripes in skies and fog."));
        box.note(Lang.any(a, "All off costs nothing. If a game loses speed, turn off the smoothing first. Screenshots keep the game's own picture."));
        boolean game = titleId != null;
        AlertDialog d = new Sheet(a).setTitle(game && name != null ? Lang.any(a, "Picture touch-ups") + " · " + name : Lang.any(a, "Picture touch-ups")).setView(box)
                .setPositiveButton(Lang.any(a, "Done"), null)
                .setNeutralButton(Lang.any(a, game ? "Default" : "Reset"), (x, w) -> set(a, titleId, null))
                .setOnDismissListener(x -> done.run()).show();
        Window w = d.getWindow();
        if (w != null && a instanceof GameActivity) w.clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);   // the picture is seen as it changes
        return d;
    }

    private static android.widget.CheckBox check(Context c, String en, int on, java.util.function.IntConsumer set) {
        android.widget.CheckBox b = new android.widget.CheckBox(c);
        b.setText(Lang.any(c, en));
        b.setChecked(on != 0);
        b.setOnCheckedChangeListener((v, x) -> set.accept(x ? 1 : 0));
        return b;
    }

    private static String[] words(Context c, String[] en) {
        String[] out = new String[en.length];
        for (int i = 0; i < en.length; i++) out[i] = Lang.any(c, en[i]);
        return out;
    }

    /** The game's rows in Picture */
    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        return new Ui.Setting(a, "🎨", "Picture touch-ups", v -> sheet(a, g.titleId, g.name, done)).value(label(a, g.titleId) + (own(a, g.titleId) ? "" : " (default)")).chevron(a)
                .note(Pack.guestVulkan(g.titleId) ? GUEST : NOTE);
    }
    static Ui.Setting texRow(MainActivity a, Game g, Runnable done) {
        String id = g.titleId;
        String[] labels = new String[TEX_NAMES.length + 1];
        labels[0] = "Default (Settings: " + TEX_NAMES[tex(a, null)] + ")";
        System.arraycopy(TEX_NAMES, 0, labels, 1, TEX_NAMES.length);
        return new Ui.Setting(a, "🏔️", "Distant textures", v -> new Sheet(a).setTitle("Distant textures").setMessage(Pack.guestVulkan(id) ? GUEST : TEX_NOTE).setSingleChoiceItems(labels, ownTex(a, id) ? tex(a, id) + 1 : 0, (x, w) -> {
            tex(a, id, w == 0 ? null : w - 1);
            x.dismiss();
            done.run();
        }).setNegativeButton("Cancel", null).show()).value(TEX_NAMES[tex(a, id)]).chevron(a).note(Pack.guestVulkan(id) ? GUEST : TEX_NOTE);
    }

    /** Settings › Graphics › Picture: the defaults for every game */
    static Ui.Setting defaultRow(MainActivity a) {
        Ui.Setting[] s = new Ui.Setting[1];
        s[0] = new Ui.Setting(a, "🎨", "Picture touch-ups", v -> sheet(a, null, null, () -> s[0].value(label(a, null)))).chevron(a);
        return s[0].value(label(a, null)).note(NOTE);
    }
    static Ui.Setting defaultTexRow(MainActivity a) {
        Ui.Setting[] s = new Ui.Setting[1];
        s[0] = new Ui.Setting(a, "🏔️", "Distant textures", v -> new Sheet(a).setTitle("Distant textures").setSingleChoiceItems(TEX_NAMES, tex(a, null), (d, w) -> {
            tex(a, null, w);
            s[0].value(TEX_NAMES[w]);
            d.dismiss();
        }).setNegativeButton("Cancel", null).show()).chevron(a);
        return s[0].value(TEX_NAMES[tex(a, null)]).note(TEX_NOTE);
    }
}
