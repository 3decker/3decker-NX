package dev.peanuts.ui;

import android.content.Context;
import android.content.res.Configuration;
import android.os.Build;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;

/**
 * 3DECKER-NX: the on-screen keyboard for the text fields of a dialog. Every sheet with a field goes through here (Sheet.create), so all the forms do the same (Send a
 * report, Ask the developer, the opinion, a report from another emulator), and the full-screen search dialogs too.
 * <p>
 * Android asks for the keyboard once, as the finger lifts. On a device with two screens and its own controller (AYN Thor) that one request can be lost: Android
 * refuses it while the dialog's window does not have the focus yet, as after a touch on the other screen. So a tap here asks again shortly after, until the keyboard
 * shows. A device that says a physical keyboard is connected hides the on-screen one for every app, and no app can change that: a sheet then opens Android's own setting
 */
public final class FieldKeyboard {
    private FieldKeyboard() {}

    private static final int[] AGAIN_MS = {150, 300, 600};   // after the tap, then each after the one before
    private static boolean said;   // the sheet about the physical keyboard, once a run

    /** The fields under root, in this window */
    public static void attach(Window w, View root) {
        if (w == null || root == null || !fields(root)) return;
        w.clearFlags(WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM | WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);   // either one keeps the keyboard away
    }

    /** Whether root has a field; each one gets the tap */
    private static boolean fields(View v) {
        if (v instanceof EditText) { tap((EditText) v); return true; }
        boolean any = false;
        if (v instanceof ViewGroup) for (int i = 0; i < ((ViewGroup) v).getChildCount(); i++) any |= fields(((ViewGroup) v).getChildAt(i));
        return any;
    }

    @SuppressWarnings("ClickableViewAccessibility")   // it only watches: the field handles the touch, and TalkBack's click, as before
    private static void tap(EditText e) {
        float[] at = new float[2];
        int slop = ViewConfiguration.get(e.getContext()).getScaledTouchSlop();
        e.setOnTouchListener((v, ev) -> {
            if (ev.getActionMasked() == MotionEvent.ACTION_DOWN) { at[0] = ev.getX(); at[1] = ev.getY(); }
            else if (ev.getActionMasked() == MotionEvent.ACTION_UP && Math.abs(ev.getX() - at[0]) <= slop && Math.abs(ev.getY() - at[1]) <= slop
                    && ev.getEventTime() - ev.getDownTime() < ViewConfiguration.getLongPressTimeout()) {
                int had = e.length();
                e.postDelayed(() -> again(e, 0, had), AGAIN_MS[0]);
            }
            return false;
        });
    }

    /** The keyboard is not there yet: asked for once more, and looked at again a little later */
    private static void again(EditText e, int n, int had) {
        if (!e.isAttachedToWindow() || !e.isShown() || !e.isEnabled() || shows(e)) return;
        View has = e.getRootView().findFocus();
        if (has != e && has instanceof EditText) return;   // the player went on to another field
        if (has != e) e.requestFocus();
        InputMethodManager m = e.getContext().getSystemService(InputMethodManager.class);
        if (m != null) m.showSoftInput(e, 0);
        if (n + 1 < AGAIN_MS.length) { e.postDelayed(() -> again(e, n + 1, had), AGAIN_MS[n + 1]); return; }
        e.postDelayed(() -> { if (e.isAttachedToWindow() && e.isFocused() && e.length() == had && !shows(e)) missing(e); }, 600);
    }

    /** Whether the keyboard shows over this window (Android 10 does not say: taken as not, asking again changes nothing then) */
    private static boolean shows(View v) {
        WindowInsets in = v.getRootWindowInsets();
        return Build.VERSION.SDK_INT >= 30 && in != null && in.isVisible(WindowInsets.Type.ime());
    }

    private static void missing(EditText e) {
        Context c = e.getContext();
        Configuration k = c.getResources().getConfiguration();
        boolean physical = k.keyboard != Configuration.KEYBOARD_NOKEYS && k.hardKeyboardHidden != Configuration.HARDKEYBOARDHIDDEN_YES;
        android.util.Log.w(dev.peanuts.LogTags.APP, "keyboard: asked for and not shown; physical keyboard " + physical + " (" + k.keyboard + ", " + k.hardKeyboardHidden + "), window focus "
                + e.hasWindowFocus() + ", display " + (e.getDisplay() == null ? -1 : e.getDisplay().getDisplayId()));
        if (!physical || said || Build.VERSION.SDK_INT < 30) return;
        said = true;
        new Sheet(c).setTitle("The keyboard is hidden")
                .setMessage("Android hides the on-screen keyboard because this device says a physical keyboard is connected. Turn on the on-screen keyboard in Android's settings to type here.")
                .setPositiveButton("Open Android's settings", (d, w) -> {
                    try { c.startActivity(new android.content.Intent(android.provider.Settings.ACTION_HARD_KEYBOARD_SETTINGS)); }
                    catch (android.content.ActivityNotFoundException x) { Toasts.makeText(c, "Android's keyboard settings did not open", android.widget.Toast.LENGTH_SHORT).show(); }
                }).setNegativeButton("Close", null).show();
    }
}
