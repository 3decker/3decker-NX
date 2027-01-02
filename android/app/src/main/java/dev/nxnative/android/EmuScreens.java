package dev.nxnative.android;

import android.app.Activity;
import android.app.Application;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Display;
import android.view.Window;
import android.view.WindowManager;

import dev.peanuts.Screens;

/**
 * 3DECKER-NX: the device's second screen (dev.peanuts.Screens: never a TV) for the emulators that come as libraries, from the app's side, so their AARs stay as they are. In their
 * own processes only. Their classes are looked up by name, as in EmuMenus: a missing one only means the emulator does as it did.
 * <p>
 * 3DS: Azahar shows its touch screen there by itself. It picks the display by its name, which two built-in screens may share, so it is told which one, and is asked again
 * while Android refuses its window (N3dsSecond); the main screen's layout follows N3dsLayout. Wii U: WiiUPad. GameCube and Wii: GcPanel.
 */
final class EmuScreens {
    private EmuScreens() {}

    private static final String TAG = "EmuScreens";
    private static final String AZAHAR = "org.citra.citra_emu.activities.EmulationActivity", MODEL = "org.citra.citra_emu.features.settings.model.";
    private static final String CEMU = "info.cemu.cemu.emulation.EmulationActivity";

    static void install(Application app) {
        String p = Application.getProcessName();
        if (p != null && p.endsWith(":gc")) { GcPanel.install(app); GcRotation.install(app); return; }
        if (p == null || !(p.endsWith(":n3ds") || p.endsWith(":wiiu_emu"))) return;
        java.util.WeakHashMap<Activity, WiiUPad> pads = new java.util.WeakHashMap<>();
        java.util.WeakHashMap<Activity, N3dsTouch> touches = new java.util.WeakHashMap<>();
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            /** After Azahar's onCreate: its settings are read and its second display is made, the game is not started yet */
            @Override public void onActivityPostCreated(Activity a, Bundle b) {
                if (!AZAHAR.equals(a.getClass().getName()) || a.isFinishing()) return;
                N3dsTouch t = new N3dsTouch(a);
                touches.put(a, t);
                t.created();
            }
            @Override public void onActivityCreated(Activity a, Bundle b) {
                if (CEMU.equals(a.getClass().getName()) && dev.peanuts.PeanutsPrefs.wiiuPad(a)) pads.put(a, new WiiUPad(a));
            }
            @Override public void onActivityStarted(Activity a) { WiiUPad p = pads.get(a); if (p != null) p.start(); N3dsTouch t = touches.get(a); if (t != null) t.start(); }
            @Override public void onActivityResumed(Activity a) {}
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) { WiiUPad p = pads.get(a); if (p != null) p.stop(); N3dsTouch t = touches.get(a); if (t != null) t.stop(); }
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) { pads.remove(a); N3dsTouch t = touches.remove(a); if (t != null) t.stop(); }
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

    /** One 3DS game's screen: its layout before the game starts, then its window on the second screen, asked for again while Android refuses it. One line in the log each way */
    private static final class N3dsTouch {
        private final Activity a;
        private final Handler ui = new Handler(Looper.getMainLooper());
        private final N3dsSecond turns = new N3dsSecond();
        private final Runnable look = this::look;
        private Object settings;      // Azahar's active settings
        private boolean opens;        // Azahar is to have a window on the second screen
        private String main = "";

        N3dsTouch(Activity a) { this.a = a; }

        void created() {
            try {
                Object companion = Class.forName(MODEL + "CitraSettings").getField("Companion").get(null);
                settings = companion.getClass().getMethod("getActiveSettings").invoke(companion);
                Display second = second(a);
                boolean on = Boolean.TRUE.equals(get(setting("BooleanSetting", "ENABLE_SECONDARY_DISPLAY")));
                int shows = (Integer) get(setting("IntSetting", "SECONDARY_DISPLAY_LAYOUT"));
                opens = N3dsSecond.opens(second != null, on, shows);
                layout(N3dsSecond.wanted(second != null, on, shows));
                String quiet = N3dsSecond.quiet(second != null, on, shows);
                if (quiet != null) Log.i(TAG, quiet + "; " + main);
            } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { failed(e); }
        }

        void start() { if (!opens) return; turns.begin(); ui.removeCallbacks(look); look(); }

        void stop() { ui.removeCallbacks(look); }

        private void look() {
            if (a.isFinishing() || a.isDestroyed()) return;
            try {
                Display d = second(a);
                boolean there = d != null && shown(d) || d != null && ask(d);
                switch (turns.looked(there)) {
                    case N3dsSecond.SHOWN:
                        Log.i(TAG, "3DS: the touch screen's window is on display " + d.getDisplayId() + (turns.asked() == 0 ? "" : ", after " + turns.asked() + " refused") + "; " + main);
                        break;
                    case N3dsSecond.GAVE_UP:
                        opens = false;
                        layout(false);   // the touch screen would be nowhere
                        Log.w(TAG, "3DS: display " + (d == null ? "gone" : d.getDisplayId() + " refused the touch screen's window (flags 0x" + Integer.toHexString(d.getFlags()) + ", state " + d.getState() + ")") + "; " + main);
                        break;
                    default:
                        ui.postDelayed(look, N3dsSecond.EVERY_MS);
                }
            } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { failed(e); }
        }

        private void failed(Throwable e) { opens = false; Log.w(TAG, "3DS second screen: " + e + (e.getCause() == null ? "" : ", " + e.getCause())); }

        private Object manager() throws ReflectiveOperationException { return a.getClass().getMethod("getSecondaryDisplayManager").invoke(a); }

        /** Azahar's window is up on that display. Its currentDisplayId alone does not say so: it is set before the window is shown */
        private boolean shown(Display d) throws ReflectiveOperationException {
            Object m = manager();
            java.lang.reflect.Field f = m.getClass().getDeclaredField("pres");
            f.setAccessible(true);
            Object p = f.get(m);
            return p instanceof android.app.Presentation && ((android.app.Presentation) p).isShowing() && ((android.app.Presentation) p).getDisplay().getDisplayId() == d.getDisplayId();
        }

        /** Azahar told which display, and to look again: onDisplayChanged takes a display it was refused on off its list, then opens its window */
        private boolean ask(Display d) throws ReflectiveOperationException {
            Object m = manager();
            m.getClass().getMethod("setPreferredDisplayId", int.class).invoke(m, d.getDisplayId());
            m.getClass().getMethod("onDisplayChanged", int.class).invoke(m, d.getDisplayId());
            return shown(d);
        }

        private Object get(Object setting) throws ReflectiveOperationException { return settings.getClass().getMethod("get", Class.forName(MODEL + "AbstractSetting")).invoke(settings, setting); }

        /** The main screen's layout, as N3dsLayout says. touch: the second screen has the 3DS touch screen, or is about to */
        private void layout(boolean touch) throws ReflectiveOperationException {
            if (Screens.tvConnected(a)) { main = "a TV is connected, the layout is left alone"; return; }   // a dock for an evening is no reason to change it
            Class<?> type = settings.getClass(), any = Class.forName(MODEL + "AbstractSetting");
            Object layout = setting("IntSetting", "SCREEN_LAYOUT");
            SharedPreferences kept = dev.peanuts.SafePrefs.open(a, "tdx_3ds_screens");   // a file of this process: the app's own is written by the others
            int state = kept.getInt("layout", N3dsLayout.NEVER);
            N3dsLayout to = N3dsLayout.of(state, (Integer) type.getMethod("getGlobalOrNull", any).invoke(settings, layout),
                    (Boolean) type.getMethod("hasOverride", any).invoke(settings, layout), touch);
            main = N3dsSecond.main(to);
            if (to.act != N3dsLayout.KEEP) {
                type.getMethod("setGlobal", any, Object.class).invoke(settings, layout, to.act == N3dsLayout.SINGLE ? Integer.valueOf(N3dsLayout.SINGLE_SCREEN) : null);
                // Only the layout's line of config.ini, as Azahar's own menu writes it; its native side reads the file, and a game that runs takes the new layout
                Class<?> file = Class.forName("org.citra.citra_emu.features.settings.utils.SettingsFile");
                file.getMethod("saveSetting", any, type).invoke(file.getField("INSTANCE").get(null), layout, settings);
                Class<?> nat = Class.forName("org.citra.citra_emu.NativeLibrary");
                Object lib = nat.getField("INSTANCE").get(null);
                nat.getMethod("reloadSettings").invoke(lib);
                nat.getMethod("updateFramebuffer", boolean.class).invoke(lib, a.getResources().getConfiguration().orientation == android.content.res.Configuration.ORIENTATION_PORTRAIT);
            }
            if (to.state != state) kept.edit().putInt("layout", to.state).apply();
        }
    }
}
