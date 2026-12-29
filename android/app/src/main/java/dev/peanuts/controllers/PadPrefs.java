package dev.peanuts.controllers;

import android.content.Context;
import android.content.SharedPreferences;
import android.view.InputDevice;

/**
 * Where each controller model's PadSetup is kept: the shared preferences "controllers", read again in the game's process when the file changed
 * (MODE_MULTI_PROCESS, as the launcher's own prefs), so a change on the Controllers page reaches a running game when it comes back to the screen.
 */
public final class PadPrefs {
    private PadPrefs() {}

    private static SharedPreferences of(Context c) {
        @SuppressWarnings("deprecation") int mode = Context.MODE_MULTI_PROCESS;
        return c.getSharedPreferences("controllers", mode);
    }

    /** The model's key (PadSetup.key: vendor, product and name; a pad AYN's mapping service re-sends, its name) */
    public static String key(InputDevice d) { return PadSetup.key(d.getVendorId(), d.getProductId(), d.getName()); }

    /** What is kept for the device's model (what: "setup:", "parts:" or "n64:"; PadSetup.kept) */
    private static String read(Context c, String what, InputDevice d) {
        SharedPreferences p = of(c);
        return PadSetup.kept(k -> p.getString(k, null), what, d.getVendorId(), d.getProductId(), d.getName());
    }

    /** Kept for the model (PadSetup.keep) */
    private static void write(Context c, String what, InputDevice d, String v) {
        SharedPreferences p = of(c);
        SharedPreferences.Editor e = p.edit();
        PadSetup.keep(k -> p.getString(k, null), what, d.getVendorId(), d.getProductId(), d.getName(), v).forEach(e::putString);
        e.commit();
    }

    /** The controller's own name, without the kernel's part names (PadText.name) */
    public static String name(InputDevice d) { return PadText.name(d.getName()); }

    public static PadKind kind(InputDevice d) { return PadKind.of(d.getVendorId(), d.getProductId(), d.getName(), d.isExternal()); }

    /** The model's setup, or the defaults for its kind */
    public static PadSetup get(Context c, InputDevice d) {
        String s = read(c, "setup:", d);
        return s == null ? fresh(d) : PadSetup.decode(s);
    }

    /**
     * The defaults for its kind: its layout (an AYN handheld's own controls Nintendo's, outside AYN's Xbox Controller style) and, for those controls, their
     * face buttons by letter (PadSetup.freshMap), nothing else changed
     */
    public static PadSetup fresh(InputDevice d) {
        PadSetup p = new PadSetup();
        String drawing = PadView.kind(kind(d));
        boolean byLetter = PadView.aynByLetter();
        p.layout = PadSetup.layoutOf(kind(d), drawing.equals("thor") && byLetter);
        p.map = PadSetup.freshMap(drawing, byLetter);
        return p;
    }

    public static void put(Context c, InputDevice d, PadSetup p) { write(c, "setup:", d, p.encode()); }

    /** Back to the defaults for its kind: kept as such, so neither the copy for AYN's service nor an old key's setup comes back */
    public static void reset(Context c, InputDevice d) { put(c, d, fresh(d)); }

    /** The parts the set-up found (keycode name to part), "" for the drawing's own (PadSetup.parts) */
    public static String parts(Context c, InputDevice d) { String s = read(c, "parts:", d); return s == null ? "" : s; }
    public static void parts(Context c, InputDevice d, String s) { write(c, "parts:", d, s); }

    /** 3DECKER-NX: the model's own Nintendo 64 buttons (dev.nxnative.android.N64PadMap), "" for the usual ones */
    public static String n64(Context c, InputDevice d) { String s = read(c, "n64:", d); return s == null ? "" : s; }
    public static void n64(Context c, InputDevice d, String s) { write(c, "n64:", d, s); }

    /**
     * When the Controllers page last went to the background without being closed (SystemClock.elapsedRealtime): the game, in its own process, then pauses on
     * its return as after any trip to the background (GameActivity.controllersOpened)
     */
    public static void pageLeft(Context c) { of(c).edit().putLong("page_left", android.os.SystemClock.elapsedRealtime()).commit(); }
    public static long pageLeftAt(Context c) { return of(c).getLong("page_left", 0); }

    /** Whether a device is a controller: gamepad buttons, or a joystick with a stick */
    public static boolean gamepad(InputDevice d) {
        if (d == null || d.isVirtual()) return false;
        int s = d.getSources();
        return (s & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD || (s & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK;
    }
}
