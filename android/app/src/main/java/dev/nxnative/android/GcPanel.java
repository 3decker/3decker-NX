package dev.nxnative.android;

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.view.SurfaceView;
import android.view.View;
import android.widget.Toast;

import java.util.WeakHashMap;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Toasts;

/**
 * 3DECKER-NX: the second screen's buttons, guide and magnifier (SecondWindow) for GameCube and Wii games, from the app's side in Dolphin's own process, so its AAR stays as it is.
 * Its classes are looked up by name, as in EmuMenus: a missing one only means that button does nothing. The player turns it on in Dolphin's in-game menu; off by default.
 * <p>
 * Save and load are Dolphin's own quick save and quick load (the same slot as its menu's), and as there they need its save states setting. Loading asks for a second tap: it
 * throws away what was played since. Fast forward is its emulation speed, for this run of the game only.
 */
final class GcPanel {
    private static final String TAG = "GcPanel", PACKAGE = "org.dolphinemu.dolphinemu.";
    private static final String GAME = PACKAGE + "activities.EmulationActivity", MODEL = PACKAGE + "features.settings.model.";
    private static final int QUICK_SLOT = 9;         // EmulationActivity.handleMenuAction: MENU_ACTION_QUICK_SAVE
    private static final int THIS_RUN = 4;           // NativeConfig.LAYER_CURRENT: never written to a file
    private static final float FAST = 2;
    private static final long SURE_MS = 3000;

    private static final WeakHashMap<Activity, GcPanel> PANELS = new WeakHashMap<>();

    /** In Dolphin's process only (EmuScreens) */
    static void install(Application app) {
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityCreated(Activity a, Bundle b) { if (GAME.equals(a.getClass().getName())) PANELS.put(a, new GcPanel(a)); }
            @Override public void onActivityStarted(Activity a) { GcPanel p = of(a); if (p != null) { p.started = true; p.look(); } }
            @Override public void onActivityResumed(Activity a) {}
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) { GcPanel p = of(a); if (p != null) { p.started = false; p.close(); } }
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) { GcPanel p = PANELS.remove(a); if (p != null && a.isFinishing()) p.speed(false); }
        });
    }

    static GcPanel of(Activity a) { return PANELS.get(a); }

    private final Activity a;
    private SecondWindow shown;
    private boolean on, started, fast;
    private long loadAsked;

    private GcPanel(Activity a) {
        this.a = a;
        on = prefs().getBoolean("panel", false);
    }

    /** A file of this process: the app's own is written by the others */
    private SharedPreferences prefs() { return a.getSharedPreferences(dev.peanuts.PrefsFiles.GC_SECOND, Context.MODE_PRIVATE); }

    /** The in-game menu's line; null on a device with one screen */
    String menuWords() {
        return shown == null && EmuScreens.second(a) == null ? null : Lang.any(a, on ? "Hide the buttons on the second screen" : "Buttons on the second screen");
    }

    void toggle() {
        on = !on;
        prefs().edit().putBoolean("panel", on).apply();
        look();
        if (on && shown == null) say("The second screen could not be used.");
    }

    private void say(String words) { Toasts.makeText(a, Lang.any(a, words), Toast.LENGTH_SHORT).show(); }

    private void look() {
        if (!on || !started || a.isFinishing()) { close(); return; }
        if (shown == null) shown = SecondWindow.open(a, game, () -> shown = null);
    }

    private void close() {
        SecondWindow w = shown;
        shown = null;
        if (w != null) w.close();
    }

    // ---- Dolphin, by name

    private static Object call(String type, String method, Class<?>[] takes, Object... with) {
        try { return Class.forName(PACKAGE + type).getMethod(method, takes).invoke(null, with); }
        catch (ReflectiveOperationException | LinkageError e) { Log.w(TAG, method + ": " + e + (e.getCause() == null ? "" : ", " + e.getCause())); return null; }
    }

    private static boolean running() { return Boolean.TRUE.equals(call("NativeLibrary", "IsRunning", new Class<?>[0])); }

    @SuppressWarnings({"unchecked", "rawtypes"})
    private static Object setting(String type, String name) throws ClassNotFoundException { return Enum.valueOf((Class) Class.forName(MODEL + type), name); }

    /** Dolphin's own switch for save states, off until the player turns it on; its menu hides them without it */
    private static boolean states() {
        try {
            Object s = setting("BooleanSetting", "MAIN_ENABLE_SAVESTATES");
            return Boolean.TRUE.equals(s.getClass().getMethod("getBoolean").invoke(s));
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { Log.w(TAG, "save states: " + e); return false; }
    }

    private void state(boolean save) {
        if (!states()) { say("Save states are off: turn them on in this emulator's settings."); return; }
        if (!save) {
            Object when = call("NativeLibrary", "GetUnixTimeOfStateSlot", new Class<?>[] {int.class}, QUICK_SLOT);
            if (!(when instanceof Long) || (Long) when == 0) { say("There is no quick save yet."); return; }
            if (!sure()) { loadAsked = SystemClock.elapsedRealtime(); return; }
            loadAsked = 0;
        }
        call("NativeLibrary", save ? "SaveState" : "LoadState", new Class<?>[] {int.class}, QUICK_SLOT);   // Dolphin says on the picture whether it worked
    }

    /** Load was tapped a moment ago: the next tap is the yes */
    private boolean sure() { return loadAsked != 0 && SystemClock.elapsedRealtime() - loadAsked < SURE_MS; }

    private void speed(boolean faster) {
        if (faster == fast) return;
        try {
            if (faster) {
                Object s = setting("FloatSetting", "MAIN_EMULATION_SPEED");
                s.getClass().getMethod("setFloat", int.class, float.class).invoke(s, THIS_RUN, FAST);
            } else Class.forName(MODEL + "NativeConfig").getMethod("deleteKey", int.class, String.class, String.class, String.class)
                    .invoke(null, THIS_RUN, "Dolphin", "Core", "EmulationSpeed");   // back to the player's own speed
            fast = faster;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { Log.w(TAG, "speed: " + e + (e.getCause() == null ? "" : ", " + e.getCause())); }
    }

    private View view(String name) {
        int id = a.getResources().getIdentifier(name, "id", a.getPackageName());
        return id == 0 ? null : a.findViewById(id);
    }

    private final SecondWindow.Game game = new SecondWindow.Game() {
        @Override boolean playing() { return started && view("layout_options") == null && running(); }   // layout_options: the in-game menu's list
        @Override SurfaceView picture() { View v = view("surface_emulation"); return v instanceof SurfaceView ? (SurfaceView) v : null; }

        @Override String key() {
            String[] files = a.getIntent() == null ? null : a.getIntent().getStringArrayExtra("SelectedGames");
            return files == null || files.length == 0 || files[0] == null ? "game" : files[0];
        }

        @Override int buttons() { return 4; }

        @Override String words(int button) {
            return button == 0 ? Lang.any(a, "Quick save") : button == 1 ? Lang.any(a, sure() ? "Tap again to load" : "Quick load")
                    : button == 2 ? fast ? Lang.any(a, "Normal speed") : Lang.format(a, "Fast forward ({}x)", (int) FAST) : Lang.any(a, "Menu");
        }

        @Override void press(int button) {
            if (button < 2) state(button == 0);
            else if (button == 2) speed(!fast);
            else a.onBackPressed();   // what opens Dolphin's menu
        }
    };
}
