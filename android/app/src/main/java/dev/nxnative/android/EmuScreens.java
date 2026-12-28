package dev.nxnative.android;

import android.app.Activity;
import android.app.Application;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.os.Bundle;
import android.util.Log;
import android.view.Display;
import android.view.Window;
import android.view.WindowManager;

import dev.peanuts.Screens;

/**
 * 3DECKER-NX: the device's second screen (dev.peanuts.Screens: never a TV) for the emulators that come as libraries, from the app's side, so their AARs stay as they are. In their
 * own processes only. Their classes are looked up by name, as in EmuMenus: a missing one only means the emulator does as it did.
 * <p>
 * 3DS: Azahar shows its touch screen there by itself. It picks the display by its name, which two built-in screens may share, so it is told which one; and the main
 * screen's layout follows N3dsLayout. Wii U: WiiUPad.
 */
final class EmuScreens {
    private EmuScreens() {}

    private static final String TAG = "EmuScreens";
    private static final String AZAHAR = "org.citra.citra_emu.activities.EmulationActivity", MODEL = "org.citra.citra_emu.features.settings.model.";
    private static final String CEMU = "info.cemu.cemu.emulation.EmulationActivity";

    static void install(Application app) {
        String p = Application.getProcessName();
        if (p == null || !(p.endsWith(":n3ds") || p.endsWith(":wiiu_emu"))) return;
        java.util.WeakHashMap<Activity, WiiUPad> pads = new java.util.WeakHashMap<>();
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            /** After Azahar's onCreate: its settings are read and its second display is made, the game is not started yet */
            @Override public void onActivityPostCreated(Activity a, Bundle b) {
                if (!AZAHAR.equals(a.getClass().getName()) || a.isFinishing()) return;
                try { n3ds(a); } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { Log.w(TAG, "3DS second screen: " + e + (e.getCause() == null ? "" : ", " + e.getCause())); }
            }
            @Override public void onActivityCreated(Activity a, Bundle b) {
                if (CEMU.equals(a.getClass().getName()) && dev.peanuts.PeanutsPrefs.wiiuPad(a) && second(a) != null) pads.put(a, new WiiUPad(a));
            }
            @Override public void onActivityStarted(Activity a) { WiiUPad p = pads.get(a); if (p != null) p.start(); }
            @Override public void onActivityResumed(Activity a) {}
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) { WiiUPad p = pads.get(a); if (p != null) p.stop(); }
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) { pads.remove(a); }
        });
    }

    /** The device's second screen for a game on the main one; null: none, or a TV is connected too (the emulator chooses, as before) */
    static Display second(Activity a) {
        Display own = Compat.display(a);
        if (own == null || own.getDisplayId() != Display.DEFAULT_DISPLAY || Screens.tvConnected(a)) return null;
        return Screens.second(a);
    }

    /** An emulator's window on the second screen: whole, black behind, never the focus (the controller stays with the game), and the screen stays on */
    static void window(Window w) {
        w.addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM | WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
                | WindowManager.LayoutParams.FLAG_FULLSCREEN | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS);
        w.getAttributes().layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        w.setBackgroundDrawable(new ColorDrawable(Color.BLACK));
    }

    @SuppressWarnings({"unchecked", "rawtypes"})
    private static Object setting(String type, String name) throws ClassNotFoundException { return Enum.valueOf((Class) Class.forName(MODEL + type), name); }

    private static void n3ds(Activity a) throws ReflectiveOperationException {
        Display second = second(a);
        Class<?> settings = Class.forName(MODEL + "CitraSettings"), any = Class.forName(MODEL + "AbstractSetting");
        Object companion = settings.getField("Companion").get(null);
        Object active = companion.getClass().getMethod("getActiveSettings").invoke(companion);
        boolean touch = false;
        if (second != null) {
            Object there = a.getClass().getMethod("getSecondaryDisplayManager").invoke(a);
            there.getClass().getMethod("setPreferredDisplayId", int.class).invoke(there, second.getDisplayId());
            there.getClass().getMethod("updateDisplay").invoke(there);
            Object id = there.getClass().getMethod("getCurrentDisplayId").invoke(there);   // -1: its setting is off
            Object shows = settings.getMethod("get", any).invoke(active, setting("IntSetting", "SECONDARY_DISPLAY_LAYOUT"));
            touch = Integer.valueOf(second.getDisplayId()).equals(id) && (Integer.valueOf(N3dsLayout.OPPOSITE).equals(shows) || Integer.valueOf(N3dsLayout.BOTTOM).equals(shows));
        }
        if (Screens.tvConnected(a)) return;   // a dock for an evening is no reason to change the layout
        Object layout = setting("IntSetting", "SCREEN_LAYOUT");
        SharedPreferences kept = a.getSharedPreferences("tdx_3ds_screens", 0);   // a file of this process: the app's own is written by the others
        int state = kept.getInt("layout", N3dsLayout.NEVER);
        N3dsLayout to = N3dsLayout.of(state, (Integer) settings.getMethod("getGlobalOrNull", any).invoke(active, layout),
                (Boolean) settings.getMethod("hasOverride", any).invoke(active, layout), touch);
        if (to.act != N3dsLayout.KEEP) {
            settings.getMethod("setGlobal", any, Object.class).invoke(active, layout, to.act == N3dsLayout.SINGLE ? Integer.valueOf(N3dsLayout.SINGLE_SCREEN) : null);
            // Only the layout's line of config.ini, as Azahar's own menu writes it; its native side reads the file
            Class<?> file = Class.forName("org.citra.citra_emu.features.settings.utils.SettingsFile");
            file.getMethod("saveSetting", any, settings).invoke(file.getField("INSTANCE").get(null), layout, active);
            Class<?> nat = Class.forName("org.citra.citra_emu.NativeLibrary");
            nat.getMethod("reloadSettings").invoke(nat.getField("INSTANCE").get(null));
            Log.i(TAG, to.act == N3dsLayout.SINGLE ? "3DS: the touch screen is on the second screen, the main one shows the top screen alone" : "3DS: no second screen: both screens on the main one again");
        }
        if (to.state != state) kept.edit().putInt("layout", to.state).apply();
    }
}
