package dev.nxnative.android;

import android.app.Activity;
import android.app.Application;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Display;

import java.util.WeakHashMap;

import dev.peanuts.display.RotationWatch;

/**
 * 3DECKER-NX: Settings › Screen rotation for GameCube and Wii games, from the app's side in Dolphin's own process, so its AAR stays as it is. Dolphin asks Android for its own
 * setting (Screen Orientation During Emulation) whenever its game screen comes to the front and when the game's title is known, and that is one fixed landscape side until the
 * player picks another: the picture never turned with the phone. While the game screen is in front, the app's choice (GameOrientation.landscape) is put in Dolphin's settings for
 * this run only, which it never writes to a file; it is taken out when the screen goes behind, so Dolphin's settings page shows and keeps the player's own. One the player picked
 * there, whichever, always wins.
 * <p>
 * Dolphin reads the display's side for the phone's motion only when its screen comes to the front: a half turn while playing left it inverted, so it is told (RotationWatch).
 * Its classes are looked up by name, as in GcPanel: a missing one only means Dolphin does as it did.
 */
final class GcRotation {
    private static final String TAG = "GcRotation", PACKAGE = "org.dolphinemu.dolphinemu.", GAME = PACKAGE + "activities.EmulationActivity";
    private static final String FILE = "Dolphin", SECTION = "Android", KEY = "EmulationOrientation";   // IntSetting.MAIN_EMULATION_ORIENTATION
    private static final int PLAYERS = 1, THIS_RUN = 4;   // NativeConfig.LAYER_BASE (Dolphin.ini), LAYER_CURRENT
    private static final int TRIES = 20;
    private static final long TRY_MS = 500;

    private static final WeakHashMap<Activity, GcRotation> SCREENS = new WeakHashMap<>();

    /** In Dolphin's process only (EmuScreens) */
    static void install(Application app) {
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityCreated(Activity a, Bundle b) { if (GAME.equals(a.getClass().getName())) SCREENS.put(a, new GcRotation(a)); }
            @Override public void onActivityStarted(Activity a) {}
            @Override public void onActivityResumed(Activity a) { GcRotation r = SCREENS.get(a); if (r != null) r.resume(); }   // inside its super.onResume(): Dolphin reads the setting after it
            @Override public void onActivityPaused(Activity a) { GcRotation r = SCREENS.get(a); if (r != null) r.pause(); }
            @Override public void onActivityStopped(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) { SCREENS.remove(a); }
        });
    }

    private final Activity a;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final RotationWatch motion;
    private int tries;
    private boolean set;

    private GcRotation(Activity a) {
        this.a = a;
        motion = new RotationWatch(a, ui, GcRotation::side);
    }

    private void resume() {
        motion.resume();
        GcButtonPlaces.watch(a, true);
        tries = 0;
        apply();
    }

    private void pause() {
        motion.pause();
        GcButtonPlaces.watch(a, false);
        ui.removeCallbacksAndMessages(null);
        if (!set) return;
        set = false;
        try { config("deleteKey", new Class<?>[] {int.class, String.class, String.class, String.class}, THIS_RUN, FILE, SECTION, KEY); }
        catch (ReflectiveOperationException | RuntimeException | LinkageError e) { warn("not taken out", e); }
    }

    private void apply() {
        Display d = Compat.display(a);
        if (d != null && d.getDisplayId() != Display.DEFAULT_DISPLAY) return;   // a TV or another screen: as Dolphin does
        try {
            // Its settings are read when its folders are ready; asked before that, its native side has none and the process would end
            if (!Boolean.TRUE.equals(Class.forName(PACKAGE + "utils.DirectoryInitialization").getMethod("areDolphinDirectoriesReady").invoke(null))) {
                if (++tries < TRIES) ui.postDelayed(this::apply, TRY_MS);
                return;
            }
            if (Boolean.TRUE.equals(config("exists", new Class<?>[] {int.class, String.class, String.class, String.class}, PLAYERS, FILE, SECTION, KEY))) return;   // the player's own
            int want = GameOrientation.landscape(Prefs.rotation(a));
            config("setInt", new Class<?>[] {int.class, String.class, String.class, String.class, int.class}, THIS_RUN, FILE, SECTION, KEY, want);
            set = true;
            if (a.getRequestedOrientation() != want) a.setRequestedOrientation(want);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { warn("not set", e); }
    }

    private static Object config(String method, Class<?>[] takes, Object... with) throws ReflectiveOperationException {
        return Class.forName(PACKAGE + "features.settings.model.NativeConfig").getMethod(method, takes).invoke(null, with);
    }

    /** The display's side now, for the phone's motion */
    private static void side(int rotation) {
        try {
            Object c = Class.forName(PACKAGE + "features.input.model.DolphinSensorEventListener").getField("Companion").get(null);
            c.getClass().getMethod("setDeviceRotation", int.class).invoke(c, rotation);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { warn("motion", e); }
    }

    private static void warn(String what, Throwable e) { Log.w(TAG, what + ": " + e + (e.getCause() == null ? "" : ", " + e.getCause())); }
}
