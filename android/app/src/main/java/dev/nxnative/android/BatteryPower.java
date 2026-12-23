package dev.nxnative.android;
// 3DECKER-NX: new file. The battery's draw for SessionStats, free of Android (BatteryPowerJvmTest via AutoTuneJvmTest): BatteryManager's current, which most phones give
// in uA as documented and Samsung in mA (the same rule as vka_pace.h vkpace_battery: a size above 20000 is uA), and the voltage in mV of ACTION_BATTERY_CHANGED.

final class BatteryPower {
    private BatteryPower() {}

    /** The current in mA: a size above 20000 is in uA, else in mA (Samsung); NaN for 0 and Integer.MIN_VALUE (BatteryManager: not supported) */
    static double milliamps(long raw) {
        if (raw == 0 || raw == Integer.MIN_VALUE || raw == Long.MIN_VALUE) return Double.NaN;   // (0: a gauge that gives nothing; a phone that plays always draws)
        return Math.abs(raw) > 20000 ? raw / 1000.0 : (double) raw;
    }

    /** The draw in W from the raw current and the voltage in mV (a value above 100000 read as uV); NaN when either is missing or implausible (over 40 W) */
    static double watts(long rawCurrent, long voltage) {
        double ma = milliamps(rawCurrent);
        if (Double.isNaN(ma) || voltage <= 0) return Double.NaN;
        double v = voltage > 100000 ? voltage / 1e6 : voltage / 1e3;
        if (v < 1 || v > 30) return Double.NaN;
        double w = Math.abs(ma) * v / 1000.0;
        return w > 40 ? Double.NaN : w;
    }

    /** A session's sums: mean W over the discharging samples, Wh per 10 minutes at that mean, the hottest battery temperature (C) */
    static final class Sums {
        double wSum; int wN; double maxC = Double.NaN;
        void add(double w, double c) {
            if (!Double.isNaN(w)) { wSum += w; wN++; }
            if (!Double.isNaN(c) && (Double.isNaN(maxC) || c > maxC)) maxC = c;
        }
        double meanW() { return wN == 0 ? Double.NaN : wSum / wN; }
        double whPer10Min() { double m = meanW(); return Double.isNaN(m) ? Double.NaN : m * 10.0 / 60.0; }
    }
}
