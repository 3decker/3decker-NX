package dev.nxnative.android;
// 3DECKER-NX: new file. The battery's draw and temperature of a play session (SessionStats, BatteryWatch), free of Android (BatteryPowerJvmTest): BatteryManager's current, which
// most phones give in uA as documented and some, Samsung's among them, in mA (the same rule as vka_pace.h vkpace_battery: a size above 20000 is uA), and ACTION_BATTERY_CHANGED's
// voltage and temperature. A reading that makes no sense is no reading: a report says "not available", never a guess.

import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

final class BatteryPower {
    private BatteryPower() {}

    /** Under this a phone with a game on its screen cannot be (a unit mistake); over the other no phone's battery gives it (GameStats.MAX_WATTS) */
    static final double MIN_W = 0.3, MAX_W = 30;
    private static final int MICRO = 20000, ENOUGH = 3;   // readings of the draw a mean needs: half a minute of play
    /** The phone is asked about every 5 s at most, whoever wants it (two of AutoAdjust's steps of 2.5 s, which may come a few ms early), and Live's reading is good for FRESH_MS */
    static final long READ_MS = 4_900, FRESH_MS = 6_000;
    /** The seconds of play a report's figures need, as the frame rate's */
    static final int MIN_S = 60;

    /** The current in mA: a size above 20000 is in uA, else in mA (Samsung); NaN for 0 and Integer.MIN_VALUE (BatteryManager: not supported) */
    static double milliamps(long raw) {
        if (raw == 0 || raw == Integer.MIN_VALUE || raw == Long.MIN_VALUE) return Double.NaN;   // (0: a gauge that gives nothing; a phone that plays always draws)
        return Math.abs(raw) > MICRO ? raw / 1000.0 : (double) raw;
    }

    /** The draw in W from the raw current, whatever its sign (phones differ), and the voltage in mV (also read in uV or V); NaN when either is missing or implausible */
    static double watts(long rawCurrent, long voltage) {
        double ma = milliamps(rawCurrent), mv = voltage >= 1_000_000 ? voltage / 1000.0 : voltage > 0 && voltage < 100 ? voltage * 1000.0 : voltage;
        if (Double.isNaN(ma) || mv < 2500 || mv > 10000) return Double.NaN;   // one cell or two in series
        double w = Math.abs(ma) * mv / 1e6;
        return w > MAX_W ? Double.NaN : w;
    }

    /** ACTION_BATTERY_CHANGED's temperature (tenths of a degree) in C; NaN for none, 0 (no sensor) and what no battery in play has */
    static double celsius(int tenths) { return tenths >= 50 && tenths <= 800 ? tenths / 10.0 : Double.NaN; }

    /** A session's readings. Written by the reading thread, read by the one that writes the session */
    static final class Sums {
        private int n, plugged, unplugged;
        private boolean was, micro;   // the last reading was with the charger in; a reading in uA was seen
        private double bigSum, bigMax, smallSum, smallMax;
        private int bigN, smallN;
        private double first = Double.NaN, last = Double.NaN, max = Double.NaN;

        /** A reading the phone did not give */
        synchronized void none() { n++; }

        synchronized void add(long rawCurrent, long voltage, boolean charging, int tenths) {
            n++;
            double c = celsius(tenths);
            if (!Double.isNaN(c)) { if (Double.isNaN(first)) first = c; last = c; if (Double.isNaN(max) || c > max) max = c; }
            if (charging) { plugged++; was = true; return; }   // with the charger in, the current is the charger's balance, not the game's draw
            unplugged++;
            if (was) { was = false; return; }   // just unplugged: many gauges still give the charger's current
            boolean big = rawCurrent != Integer.MIN_VALUE && rawCurrent != Long.MIN_VALUE && Math.abs(rawCurrent) > MICRO;
            micro |= big;
            double w = watts(rawCurrent, voltage);
            if (Double.isNaN(w)) return;
            if (big) { bigSum += w; bigN++; bigMax = Math.max(bigMax, w); } else { smallSum += w; smallN++; smallMax = Math.max(smallMax, w); }
        }

        /** The mean draw in W without the charger; NaN without enough readings that make sense. A small number on a phone that gives uA is a few mA: left out, not read as mA */
        synchronized double meanW() {
            int k = micro ? bigN : smallN;
            double m = k < ENOUGH ? Double.NaN : (micro ? bigSum : smallSum) / k;
            return m >= MIN_W ? m : Double.NaN;
        }

        /** The highest reading in W; NaN without a mean */
        synchronized double maxW() { return Double.isNaN(meanW()) ? Double.NaN : micro ? bigMax : smallMax; }

        synchronized double maxC() { return max; }

        /** The session's lines in files/perf: watts, wh10 and batt_c as from 1.9.8 (the game's page), the rest for the report (facts) */
        synchronized void put(Map<String, String> m) {
            double w = meanW();
            if (!Double.isNaN(w)) { m.put("watts", f(w, 2)); m.put("wh10", f(w * 10 / 60, 2)); m.put("watts_max", f(maxW(), 2)); }
            if (!Double.isNaN(max)) { m.put("batt_c", f(max, 1)); m.put("batt_start", f(first, 1)); m.put("batt_end", f(last, 1)); }
            if (n > 0) m.put("batt_charger", plugged == 0 ? "no" : unplugged == 0 ? "yes" : "part");
        }

        private static String f(double v, int digits) { return String.format(Locale.ROOT, "%." + digits + "f", v); }
    }

    /**
     * The draw of the last reading, for Automatic tuning (AutoAdjust). NaN with the charger in, at the first reading after it, for one that makes no sense, and once it is older than
     * FRESH_MS, so it is from well after a change (AdjustPlan.SETTLE_MS). Each reading is given once: the same one in two windows would look like less noise than there is
     */
    static final class Live {
        private double w = Double.NaN;
        private long at;
        private boolean was, micro;

        synchronized void none() { w = Double.NaN; }

        synchronized void add(long rawCurrent, long voltage, boolean charging, long now) {
            boolean skip = charging || was;
            was = charging;
            boolean big = rawCurrent != Integer.MIN_VALUE && rawCurrent != Long.MIN_VALUE && Math.abs(rawCurrent) > MICRO;
            micro |= big && !charging;
            double v = skip || micro && !big ? Double.NaN : BatteryPower.watts(rawCurrent, voltage);
            w = v >= MIN_W ? v : Double.NaN;
            at = now;
        }

        synchronized double take(long now) { double v = now - at <= FRESH_MS ? w : Double.NaN; w = Double.NaN; return v; }
    }

    /**
     * A report's two lines from a session as written (Sums.put): the draw, and the temperature. None for a session of a version before them (it has no batt_charger).
     * They hold nothing else of the battery: no level, no times, no serial number or health
     */
    static Map<String, String> facts(Map<String, String> m) {
        Map<String, String> o = new LinkedHashMap<>();
        String charger = m == null ? null : m.get("batt_charger");
        if (charger == null) return o;
        String mean = one(m.get("watts")), top = one(m.get("watts_max"));
        o.put("battery_power", "yes".equals(charger) ? "charging" : mean == null || top == null ? "not available"
                : mean + " W average, " + top + ("part".equals(charger) ? " W highest (only the time without the charger)" : " W highest"));
        String a = one(m.get("batt_start")), b = one(m.get("batt_end")), c = one(m.get("batt_c"));
        o.put("battery_temp", a == null || b == null || c == null ? "not available" : a + " C at the start, " + b + " C at the end, " + c + " C highest");
        return o;
    }

    private static String one(String v) {
        try { double d = v == null ? Double.NaN : Double.parseDouble(v); return Double.isNaN(d) || Double.isInfinite(d) ? null : String.format(Locale.ROOT, "%.1f", d); }
        catch (NumberFormatException e) { return null; }
    }
}
