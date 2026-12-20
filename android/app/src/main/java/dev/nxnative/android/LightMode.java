package dev.nxnative.android;
// 3DECKER-NX: new file. Light mode for older phones (Settings › Graphics › Light mode). On a phone whose GPU or memory is below what most Switch games ask, the
// defaults every game starts with are lighter: the resolution scale (0.75x, 0.5x on the weakest GPUs), RAM saver on 6 GB phones, and the Heat guard. Only defaults
// change: a game's own choice, a profile's recommendation and a default the player set in Settings still win, so nothing a player picked is overridden.
// From the reports of 2026-12: New Super Mario Bros. U Deluxe on an Adreno 610 ran 16-24 fps at 1x and 45.8 fps at 0.5x (#18, #21); Wonder 24.6 fps (#23).
// The frame rate cap is not touched: a 30 fps cap on a game made for 60 can slow the whole game down. classify has no Android classes (the JVM test runs it).

import android.app.ActivityManager;
import android.content.Context;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class LightMode {
    private LightMode() {}

    static final String KEY = "light_mode";   // int: 0 Automatic (by the phone), 1 always on, 2 off
    static final int AUTO = 0, ON = 1, OFF = 2;
    static final String[] NAMES = {"Automatic (by this phone)", "On", "Off"};
    static final String NOTE = "For entry-level phones: games start at a lower resolution scale, with RAM saver and the Heat guard on. Only the defaults change: what you pick for a game still wins.";

    /** How light a phone needs games to be: NONE, LIGHT (0.75x), LIGHTER (0.5x) */
    static final int NONE = 0, LIGHT = 1, LIGHTER = 2;

    private static final Pattern ADRENO = Pattern.compile("(?i)adreno\\D{0,8}?a?(\\d{3})\\b");
    private static final Pattern MALI = Pattern.compile("(?i)mali[- ]?([gt])(\\d{2,3})(?:\\s*mc(\\d+))?");
    // PowerVR's older lines only: Rogue (GE8320, GM9446, GX6250 …), SGX, and the B-Series BXM / BXE of budget MediaTek chips. The C- and D-Series (CXT, DXT:
    // the Pixel 10's DXT-48-1536) are current GPUs and get no lighter default from their name
    private static final Pattern POWERVR_OLD = Pattern.compile("(?i)powervr.*?(rogue|sgx|\\bbx[em]\\b|\\bg[a-z]?\\d{4}\\b)");

    /** The tier of a GPU (its GL renderer or Vulkan name) and the phone's memory in bytes (0 when unknown) */
    static int classify(String gpu, long ramBytes) {
        int t = NONE;
        String g = gpu == null ? "" : gpu;
        Matcher a = ADRENO.matcher(g);
        if (a.find()) {
            int n = Integer.parseInt(a.group(1));
            if (n < 620) t = LIGHTER;          // Adreno 5xx and 610-619 (Snapdragon 662, 680, 685)
            else if (n < 640) t = LIGHT;       // Adreno 620-630 (Snapdragon 7xx, 845)
        } else {
            Matcher m = MALI.matcher(g);
            if (m.find()) {
                int n = Integer.parseInt(m.group(2)), cores = m.group(3) == null ? 0 : Integer.parseInt(m.group(3));
                boolean midgard = m.group(1).equalsIgnoreCase("t");
                if (midgard || n == 31 || n == 51 || n == 52 || (n == 57 && cores > 0 && cores <= 3)) t = LIGHTER;   // Mali-G52, G57 MC2 (Helio G99, Dimensity 6xxx)
                else if (n == 57 || n == 71 || n == 72 || n == 76) t = LIGHT;
            } else if (POWERVR_OLD.matcher(g).find()) t = LIGHTER;
        }
        double gib = ramBytes / (1024.0 * 1024 * 1024);
        if (ramBytes > 0 && gib < 4.5 && t < LIGHTER) t = t == NONE ? LIGHT : LIGHTER;   // a 4 GB phone: one step lighter
        return t;
    }

    /** A 6 GB phone or smaller (Android reports a little less than the box says) */
    static boolean smallRam(long ramBytes) { return ramBytes > 0 && ramBytes / (1024.0 * 1024 * 1024) < 6.6; }

    static int mode(Context c) { int v = Prefs.of(c).getInt(KEY, AUTO); return v < AUTO || v > OFF ? AUTO : v; }
    static void mode(Context c, int v) { Prefs.of(c).edit().putInt(KEY, v).commit(); ResScale.lightModePicked(c); }

    private static long ram = -1;
    static long ram(Context c) {
        if (ram < 0) {
            ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
            ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
            if (am != null) am.getMemoryInfo(mi);
            ram = mi.totalMem;
        }
        return ram;
    }

    /** This phone's tier, from its GPU and memory */
    static final String GPU_KEY = "light_gpu";   // the GPU's name as GpuGl last read it (the game's process never asks GLES)
    static int phoneTier(Context c) { String g = GpuGl.name(); return classify(g != null ? g : Prefs.of(c).getString(GPU_KEY, ""), ram(c)); }

    /** The tier the defaults follow now: the phone's (Automatic), LIGHT at least (On), NONE (Off) */
    static int tier(Context c) {
        int m = mode(c);
        if (m == OFF) return NONE;
        int t = phoneTier(c);
        return m == ON ? Math.max(t, LIGHT) : t;
    }

    static boolean active(Context c) { return tier(c) != NONE; }

    /** The resolution scale default in quarters (ResScale), or 0 for none */
    static int scaleQuarters(Context c) { int t = tier(c); return t == LIGHTER ? 2 : t == LIGHT ? 3 : 0; }

    /** RAM saver's default for every game */
    static boolean ramSaver(Context c) { return active(c) && smallRam(ram(c)); }

    /** Settings' row value: the choice and what it does on this phone (whole lines, which the language tables translate) */
    static String value(Context c) {
        int m = mode(c), t = tier(c);
        if (m == OFF) return "Off";
        String scale = t == LIGHTER ? "0.5x" : "0.75x";
        if (m == ON) return "On: " + scale;
        return t == NONE ? "Automatic: off for this phone" : "Automatic: " + scale + " on this phone";
    }
}
