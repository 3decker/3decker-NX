package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.util.DisplayMetrics;
import android.util.Log;

import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

/**
 * 3DECKER-NX: GcButtons' sets on the phone, in Dolphin's own process. Dolphin keeps its touch buttons' places in the app's default preferences file and reads them as its game
 * screen is made; a fold makes that screen anew. So before each one (EmuMenus), the places in the file are changed for those of the screen in use, the others kept in a file of ours.
 */
final class GcButtonPlaces {
    private GcButtonPlaces() {}

    private static final String MARK = "tdx_overlay_screen";   // in Dolphin's file, written with the places: a stop in between never mixes two screens' sets

    private static SharedPreferences dolphin(Context c) { return c.getApplicationContext().getSharedPreferences(c.getPackageName() + "_preferences", Context.MODE_PRIVATE); }
    private static SharedPreferences kept(Context c) { return c.getSharedPreferences(dev.peanuts.PrefsFiles.GC_BUTTONS, Context.MODE_PRIVATE); }

    @SuppressWarnings("deprecation")   // as Dolphin measures the window for its own places
    static void beforeGame(Activity a) {
        try {
            DisplayMetrics d = new DisplayMetrics();
            a.getWindowManager().getDefaultDisplay().getMetrics(d);
            if (d.widthPixels <= 0 || d.heightPixels <= 0) return;
            GcButtons.Screen here = new GcButtons.Screen(d.widthPixels, d.heightPixels);
            SharedPreferences p = dolphin(a), k = kept(a);
            Map<String, Map<String, Float>> sets = new HashMap<>();
            for (Map.Entry<String, ?> e : k.getAll().entrySet())
                if (e.getValue() instanceof String && GcButtons.Screen.of(e.getKey()) != null) sets.put(e.getKey(), GcButtons.parse((String) e.getValue()));
            GcButtons.Step s = GcButtons.open(places(p), GcButtons.Screen.of(p.getString(MARK, null)), here, sets);
            if (!s.changed) return;
            SharedPreferences.Editor keep = k.edit();
            for (Map.Entry<String, Map<String, Float>> e : s.kept.entrySet()) keep.putString(e.getKey(), GcButtons.text(e.getValue()));
            if (!keep.commit()) return;   // the other screen's set is safe first
            SharedPreferences.Editor put = p.edit();
            for (Map.Entry<String, Float> e : s.put.entrySet()) put.putFloat(e.getKey(), e.getValue());
            // Dolphin's own first places are not needed any more: made after these, they would write over the sideways Wii Remote's
            put.putBoolean("OverlayInitV2", true).putBoolean("OverlayInitV3", true).putString(MARK, here.toString()).commit();
            Log.i("3decker-nx", "touch buttons for the screen " + here);
        } catch (RuntimeException e) { Log.w("3decker-nx", "touch buttons' places: " + e); }   // the game opens with the places it has
    }

    private static Map<String, Float> places(SharedPreferences p) {
        Map<String, Float> m = new TreeMap<>();
        for (Map.Entry<String, ?> e : p.getAll().entrySet()) if (e.getValue() instanceof Float && GcButtons.group(e.getKey()) >= 0) m.put(e.getKey(), (Float) e.getValue());
        return m;
    }

    // Reset in Dolphin's menu writes its own places and reads them back at once, on the main thread; this hears each write before that. Held here: the file holds it weakly
    private static final SharedPreferences.OnSharedPreferenceChangeListener RESET = (p, key) -> {
        int group = key == null ? -1 : GcButtons.group(key);
        if (group < 0) return;
        Map<String, Float> ours = GcButtons.afterReset(group, places(p));
        if (ours == null) return;
        SharedPreferences.Editor put = p.edit();
        for (Map.Entry<String, Float> e : ours.entrySet()) put.putFloat(e.getKey(), e.getValue());
        put.apply();
    };

    /** While the game's screen is in front */
    static void watch(Context c, boolean on) {
        SharedPreferences p = dolphin(c);
        p.unregisterOnSharedPreferenceChangeListener(RESET);
        if (on) p.registerOnSharedPreferenceChangeListener(RESET);
    }
}
