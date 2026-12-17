package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.Insets;
import android.graphics.Point;
import android.graphics.Rect;
import android.os.Build;
import android.view.Display;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;

/**
 * The platform calls newer than Android 10 (API 29) that the launcher makes in many places, each with its Android 10 form.
 * From Cherry Native (skoghostz), GPL-3.0 (android/app/src/main/java/dev/nxnative/android/Compat.java).
 * 3DECKER-NX: used by the legacy flavor (-PnxFlavor=legacy, minSdk 29). On Android 11 and later every method here is the platform's own call, so the
 * standard build (minSdk 31) behaves exactly as before. 3DECKER-NX additions are marked below.
 * Each method checks Build.VERSION.SDK_INT itself (not through a helper) so lint sees the guard.
 */
public final class Compat {
    private Compat() {}

    /** Set by NxApp in every process: the context allFiles() checks the storage permission against */
    static Context app;

    public static final int REQ_STORAGE = 7301;

    // ---- Storage: All files access (Android 11+); on Android 10 the legacy storage permission (requestLegacyExternalStorage), which reaches /storage the same way ----
    public static boolean allFiles() {
        if (Build.VERSION.SDK_INT >= 30) return android.os.Environment.isExternalStorageManager();
        Context c = app;
        return c != null && c.checkSelfPermission(android.Manifest.permission.READ_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED
                && c.checkSelfPermission(android.Manifest.permission.WRITE_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED;
    }

    /** Android 10: asks the storage permission in place of opening All files access's settings page; false on Android 11+ (the caller opens that page) */
    public static boolean askStorage(Activity a) {
        if (Build.VERSION.SDK_INT >= 30) return false;
        a.requestPermissions(new String[] {android.Manifest.permission.READ_EXTERNAL_STORAGE, android.Manifest.permission.WRITE_EXTERNAL_STORAGE}, REQ_STORAGE);
        return true;
    }

    // ---- Window insets ----
    /** The system bars and the display cutout */
    @SuppressWarnings("deprecation")
    public static Insets barsCutout(WindowInsets in) {
        if (Build.VERSION.SDK_INT >= 30) return in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
        Insets s = in.getStableInsets(), w = in.getSystemWindowInsets();
        Insets c = cutout(in);
        return Insets.max(Insets.max(s, Insets.of(w.left, w.top, w.right, Math.min(w.bottom, s.bottom))), c);
    }

    /** The system bars alone */
    @SuppressWarnings("deprecation")
    public static Insets bars(WindowInsets in) {
        if (Build.VERSION.SDK_INT >= 30) return in.getInsets(WindowInsets.Type.systemBars());
        return in.getStableInsets();
    }

    /** 3DECKER-NX: the status bar and the display cutout (Type.statusBars() | Type.displayCutout()) */
    @SuppressWarnings("deprecation")
    public static Insets statusCutout(WindowInsets in) {
        if (Build.VERSION.SDK_INT >= 30) return in.getInsets(WindowInsets.Type.statusBars() | WindowInsets.Type.displayCutout());
        Insets s = in.getStableInsets();
        return Insets.max(Insets.of(0, s.top, 0, 0), cutout(in));
    }

    /** 3DECKER-NX: the keyboard, the system bars and the display cutout together (Type.ime() | Type.systemBars() | Type.displayCutout()) */
    public static Insets imeBarsCutout(WindowInsets in) {
        if (Build.VERSION.SDK_INT >= 30) return in.getInsets(WindowInsets.Type.ime() | WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
        return Insets.max(barsCutout(in), ime(in));
    }

    /** The keyboard's height (0 when it is hidden) */
    @SuppressWarnings("deprecation")
    public static Insets ime(WindowInsets in) {
        if (Build.VERSION.SDK_INT >= 30) return in.getInsets(WindowInsets.Type.ime());
        int b = in.getSystemWindowInsetBottom() - in.getStableInsetBottom();
        return Insets.of(0, 0, 0, Math.max(0, b));
    }

    private static Insets cutout(WindowInsets in) {
        android.view.DisplayCutout dc = in.getDisplayCutout();
        return dc == null ? Insets.NONE : Insets.of(dc.getSafeInsetLeft(), dc.getSafeInsetTop(), dc.getSafeInsetRight(), dc.getSafeInsetBottom());
    }

    /** Insets used up (WindowInsets.CONSUMED) */
    @SuppressWarnings("deprecation")
    public static WindowInsets consumed(WindowInsets in) {
        if (Build.VERSION.SDK_INT >= 30) return WindowInsets.CONSUMED;
        return in.consumeSystemWindowInsets().consumeStableInsets().consumeDisplayCutout();
    }

    // ---- Edge to edge and immersive ----
    /** Window.setDecorFitsSystemWindows(false) */
    @SuppressWarnings("deprecation")
    public static void edgeToEdge(Window w) {
        if (w == null) return;
        if (Build.VERSION.SDK_INT >= 30) { w.setDecorFitsSystemWindows(false); return; }
        View d = w.getDecorView();
        d.setSystemUiVisibility(d.getSystemUiVisibility() | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    /** 3DECKER-NX: Window.setDecorFitsSystemWindows(true): the window inside the system bars again */
    @SuppressWarnings("deprecation")
    public static void fitBars(Window w) {
        if (w == null) return;
        if (Build.VERSION.SDK_INT >= 30) { w.setDecorFitsSystemWindows(true); return; }
        View d = w.getDecorView();
        d.setSystemUiVisibility(d.getSystemUiVisibility() & ~(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION));
    }

    /** The system bars hidden, shown again for a while by a swipe */
    @SuppressWarnings("deprecation")
    public static void hideBars(Window w) {
        if (w == null) return;
        if (Build.VERSION.SDK_INT >= 30) {
            android.view.WindowInsetsController c = w.getInsetsController();
            if (c != null) { c.setSystemBarsBehavior(android.view.WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE); c.hide(WindowInsets.Type.systemBars()); }
            return;
        }
        View d = w.getDecorView();
        d.setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    /** 3DECKER-NX: the system bars shown again (WindowInsetsController.show(systemBars())) */
    @SuppressWarnings("deprecation")
    public static void showBars(Window w) {
        if (w == null) return;
        if (Build.VERSION.SDK_INT >= 30) {
            android.view.WindowInsetsController c = w.getInsetsController();
            if (c != null) c.show(WindowInsets.Type.systemBars());
            return;
        }
        View d = w.getDecorView();
        d.setSystemUiVisibility(d.getSystemUiVisibility() & ~(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_FULLSCREEN));
    }

    // ---- Displays and window size ----
    @SuppressWarnings("deprecation")
    public static Display display(Activity a) {
        if (a == null) return null;
        if (Build.VERSION.SDK_INT >= 30) return a.getDisplay();
        return a.getWindowManager().getDefaultDisplay();
    }

    /** 3DECKER-NX: Context.getDisplay for any context: an activity's own display, else the default display (Android 10) */
    @SuppressWarnings("deprecation")
    public static Display display(Context c) {
        if (c == null) return null;
        if (c instanceof Activity) return display((Activity) c);
        if (Build.VERSION.SDK_INT >= 30) return c.getDisplay();
        android.view.WindowManager wm = (android.view.WindowManager) c.getSystemService(Context.WINDOW_SERVICE);
        return wm != null ? wm.getDefaultDisplay() : null;
    }

    /** The window's bounds (WindowManager.getCurrentWindowMetrics) */
    @SuppressWarnings("deprecation")
    public static Rect windowBounds(Activity a) {
        if (Build.VERSION.SDK_INT >= 30) return a.getWindowManager().getCurrentWindowMetrics().getBounds();
        return windowBounds(a.getWindowManager(), a.getWindow());
    }

    /** 3DECKER-NX: WindowManager.getCurrentWindowMetrics().getBounds() for a given WindowManager (an overlay's); w may be null */
    @SuppressWarnings("deprecation")
    public static Rect windowBounds(android.view.WindowManager wm, Window w) {
        if (Build.VERSION.SDK_INT >= 30) return wm.getCurrentWindowMetrics().getBounds();
        if (w != null) {
            View d = w.getDecorView();
            if (d.getWidth() > 0 && d.getHeight() > 0) return new Rect(0, 0, d.getWidth(), d.getHeight());
        }
        Point p = new Point(); wm.getDefaultDisplay().getSize(p);
        return new Rect(0, 0, p.x, p.y);
    }

    /** The largest the window can be (WindowManager.getMaximumWindowMetrics) */
    @SuppressWarnings("deprecation")
    public static Rect maxBounds(Activity a) {
        if (Build.VERSION.SDK_INT >= 30) return a.getWindowManager().getMaximumWindowMetrics().getBounds();
        Point p = new Point(); a.getWindowManager().getDefaultDisplay().getRealSize(p);
        return new Rect(0, 0, p.x, p.y);
    }

    // ---- Vibrators ----
    /** The phone's vibrator (VibratorManager on Android 12+) */
    @SuppressWarnings("deprecation")
    public static android.os.Vibrator vibrator(Context c) {
        if (Build.VERSION.SDK_INT >= 31) { android.os.VibratorManager m = c.getSystemService(android.os.VibratorManager.class); return m != null ? m.getDefaultVibrator() : null; }
        return (android.os.Vibrator) c.getSystemService(Context.VIBRATOR_SERVICE);
    }

    /** A controller's own vibrator, null when it has none */
    @SuppressWarnings("deprecation")
    public static android.os.Vibrator padVibrator(android.view.InputDevice d) {
        if (Build.VERSION.SDK_INT >= 31) { android.os.VibratorManager m = d.getVibratorManager(); return m.getVibratorIds().length > 0 ? m.getDefaultVibrator() : null; }
        android.os.Vibrator v = d.getVibrator(); return v != null && v.hasVibrator() ? v : null;
    }

    /** A storage volume's folder (StorageVolume.getDirectory, Android 11+; before it the volume's path) */
    public static java.io.File volumeDir(android.os.storage.StorageVolume v) {
        if (Build.VERSION.SDK_INT >= 30) return v.getDirectory();
        try { Object p = v.getClass().getMethod("getPathFile").invoke(v); return p instanceof java.io.File ? (java.io.File) p : null; } catch (ReflectiveOperationException | RuntimeException e) { return null; }
    }

    /** PowerManager.getThermalHeadroom; NaN (none given) before Android 11 */
    public static float headroom(android.os.PowerManager pm, int seconds) {
        return Build.VERSION.SDK_INT >= 30 && pm != null ? pm.getThermalHeadroom(seconds) : Float.NaN;
    }

    // ---- 3DECKER-NX additions ----
    /** View.setStateDescription (accessibility only); nothing before Android 11 */
    public static void stateDescription(View v, CharSequence s) {
        if (Build.VERSION.SDK_INT >= 30) v.setStateDescription(s);
    }

    /** View.requestUnbufferedDispatch(InputDevice source classes); nothing before Android 11 (events come batched with the frame) */
    public static void unbufferedDispatch(View v, int source) {
        if (Build.VERSION.SDK_INT >= 30) v.requestUnbufferedDispatch(source);
    }

    /** Build.SOC_MANUFACTURER, "" before Android 12 */
    public static String socManufacturer() { return Build.VERSION.SDK_INT >= 31 ? Build.SOC_MANUFACTURER : ""; }

    /** Build.SOC_MODEL, "" before Android 12 */
    public static String socModel() { return Build.VERSION.SDK_INT >= 31 ? Build.SOC_MODEL : ""; }

    /** AlarmManager.canScheduleExactAlarms; always true before Android 12 (exact alarms needed no permission) */
    public static boolean canExactAlarms(android.app.AlarmManager am) {
        return Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms();
    }
}
