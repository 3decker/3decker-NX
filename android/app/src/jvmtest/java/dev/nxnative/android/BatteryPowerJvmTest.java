package dev.nxnative.android;

import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;

/** The battery's two lines of a report: units, sign, charger, missing and absurd readings, and the text (BatteryPower, Feedback.report) */
public final class BatteryPowerJvmTest {
    private static int n;
    private static void eq(Object got, Object want, String what) { n++; if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError(what + ": " + got + ", not " + want); }

    private static BatteryPower.Sums sums(int times, long raw, long mv, boolean charging, int t10) {
        BatteryPower.Sums s = new BatteryPower.Sums();
        for (int i = 0; i < times; i++) s.add(raw, mv, charging, t10);
        return s;
    }

    private static Map<String, String> facts(BatteryPower.Sums s) { Map<String, String> m = new LinkedHashMap<>(); s.put(m); return BatteryPower.facts(m); }
    private static String power(BatteryPower.Sums s) { return facts(s).get("battery_power"); }
    private static String temp(BatteryPower.Sums s) { return facts(s).get("battery_temp"); }

    public static void main(String[] args) {
        String w = "4.2 W average, 4.2 W highest", no = "not available";
        // the same draw in each unit and sign a phone gives
        for (long raw : new long[] {-1_085_000, 1_085_000, -1085, 1085}) for (long v : new long[] {3860, 3_860_000}) eq(power(sums(6, raw, v, false, 350)), w, raw + " at " + v);
        eq(power(sums(6, -1_085_000, 4, false, 350)), "4.3 W average, 4.3 W highest", "a voltage in V");
        eq(power(sums(6, -600_000, 7720, false, 350)), "4.6 W average, 4.6 W highest", "two cells in series");
        // no reading, or one that makes no sense
        for (long raw : new long[] {0, Integer.MIN_VALUE, Long.MIN_VALUE, -15_000, -1_085_000_000L, 5, -40}) eq(power(sums(6, raw, 3860, false, 350)), no, "current " + raw);
        for (long v : new long[] {-1, 0, 50, 386, 38_600, 386_000}) eq(power(sums(6, -1085, v, false, 350)), no, "voltage " + v);
        eq(power(sums(2, -1085, 3860, false, 350)), no, "two readings are not a mean");
        for (int t : new int[] {Integer.MIN_VALUE, 0, -10, 3, 35, 3500, 35_000}) eq(temp(sums(6, -1085, 3860, false, t)), no, "temperature " + t);
        BatteryPower.Sums none = new BatteryPower.Sums();
        none.none();
        eq(facts(none), "{battery_power=not available, battery_temp=not available}", "a phone with no battery");
        // average, highest; start, end, highest
        BatteryPower.Sums s = new BatteryPower.Sums();
        s.add(-800_000, 4000, false, 312); s.add(-1_700_000, 4000, false, 390); s.add(-1_100_000, 4000, false, 384);
        eq(facts(s), "{battery_power=4.8 W average, 6.8 W highest, battery_temp=31.2 C at the start, 38.4 C at the end, 39.0 C highest}", "a session");
        // a phone that gives uA and now and then a few mA (15000 uA): left out, before or after the first large one
        for (boolean first : new boolean[] {true, false}) {
            BatteryPower.Sums u = new BatteryPower.Sums();
            if (first) u.add(-5000, 4000, false, 350);
            for (int i = 0; i < 3; i++) u.add(-1_000_000, 4000, false, 350);
            if (!first) u.add(-5000, 4000, false, 350);
            eq(power(u), "4.0 W average, 4.0 W highest", "5000 uA is not 5 A");
        }
        // the charger: no watts with it; and the first reading after it is pulled is still its own
        eq(power(sums(6, 1_500_000, 4200, true, 350)), "charging", "charging");
        eq(temp(sums(6, 1_500_000, 4200, true, 350)), "35.0 C at the start, 35.0 C at the end, 35.0 C highest", "the temperature goes with the charger too");
        BatteryPower.Sums part = sums(4, 1_500_000, 4200, true, 350);
        part.add(3_000_000, 4200, false, 350);
        for (int i = 0; i < 3; i++) part.add(-1_000_000, 4000, false, 350);
        eq(power(part), "4.0 W average, 4.0 W highest (only the time without the charger)", "part of it");
        BatteryPower.Sums late = sums(6, 1_500_000, 4200, true, 350);
        late.add(-1_000_000, 4000, false, 350);
        eq(power(late), no, "the charger pulled at the end: too little without it");
        // the last reading, for Automatic tuning: none yet, its age, the charger, the first one after it, a few mA on a phone that gives uA, none
        BatteryPower.Live l = new BatteryPower.Live();
        eq(l.take(1_000), Double.NaN, "no reading yet");
        l.add(-1_000_000, 4000, false, 10_000);
        eq(l.take(16_000) + " " + l.take(16_000), "4.0 NaN", "a reading, once");
        l.add(-1_000_000, 4000, false, 10_000);
        eq(l.take(16_001), Double.NaN, "an old reading");
        l.add(1_500_000, 4200, true, 15_000); eq(l.take(15_000), Double.NaN, "the charger");
        l.add(1_500_000, 4200, false, 20_000); eq(l.take(20_000), Double.NaN, "just unplugged");
        l.add(-1_250_000, 4000, false, 25_000); eq(l.take(25_000), 5.0, "a reading later");
        l.add(-5_000, 4000, false, 30_000); eq(l.take(30_000), Double.NaN, "5000 uA is not 5 A");
        l.add(-1_250_000, 4000, false, 35_000); l.none(); eq(l.take(35_000), Double.NaN, "the phone stopped saying it");
        for (long raw : new long[] {0, Integer.MIN_VALUE, -40}) { BatteryPower.Live m = new BatteryPower.Live(); m.add(raw, 4000, false, 5_000); eq(m.take(5_000), Double.NaN, "live " + raw); }
        // a session written by a version before these lines, and none
        eq(BatteryPower.facts(new LinkedHashMap<>(Map.of("watts", "4.20", "wh10", "0.70", "batt_c", "38.5"))), "{}", "an older session");
        eq(BatteryPower.facts(null), "{}", "no session");
        eq(BatteryPower.facts(Map.of("batt_charger", "no", "watts", "x", "watts_max", "NaN", "batt_c", "Infinity", "batt_start", "", "batt_end", "1")),
                "{battery_power=not available, battery_temp=not available}", "a damaged file");
        // the report: both lines whole, and there when the log is left out; the rest as in a report without them
        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", "A game (0100000000010000)"); f.put("fps_avg", "59.9");
        String before = Feedback.report(Feedback.Kind.PERFORMANCE, 3, f);
        f.putAll(facts(s));
        String after = Feedback.report(Feedback.Kind.PERFORMANCE, 3, f);
        String want = "battery_power: 4.8 W average, 6.8 W highest\nbattery_temp: 31.2 C at the start, 38.4 C at the end, 39.0 C highest";
        eq(after.contains("\n" + want), true, "the report: " + after);
        eq(after.replace("\n" + want, "").trim(), before.trim(), "nothing else changed");
        eq(Feedback.withoutLog(after).contains(want), true, "without the log");
        eq(Feedback.shown("[x] y", after, "", 0).contains(want), true, "See everything that is sent");
        for (String k : Arrays.asList("battery_power: charging", "battery_power: not available")) {
            f.put("battery_power", k.substring(15));
            eq(Feedback.report(Feedback.Kind.PERFORMANCE, 3, f).contains("\n" + k + "\n"), true, k);
        }
        if (args.length > 0 && args[0].equals("print")) { System.out.println(after); return; }
        System.out.println("ok " + n);
    }
}
