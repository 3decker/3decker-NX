package dev.nxnative.android;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Map;

/** 3DECKER-NX: GcPadMap, run by dm/tools/tests/test_android_usability.py */
public final class GcPadMapJvmTest {
    private static void eq(Object want, Object got) { if (!java.util.Objects.equals(want, got)) throw new AssertionError("want " + want + ", got " + got); }
    private static Map<String, String> pad(String device, Integer... axes) { return GcPadMap.lines(device, new HashSet<>(Arrays.asList(axes))); }

    // what Dolphin saves on Android before anybody maps a button
    private static final String FRESH = "[GCPad1]\nDevice = Android/0/Virtual\nTriforce/Coin = pulse(`Android/0/Device Sensors:Accel Down` > 15, 0.1)\n"
            + "Rumble/Motor = `Android/0/Device Sensors:Motor 0`\n[GCPad2]\nDevice = Android/0/Virtual\nButtons/A = `X`\n";

    public static void main(String[] a) {
        Map<String, String> ds = pad("Android/1/DualSense Wireless Controller", 0, 1, 11, 14, 15, 16, 17, 18);
        String one = GcPadMap.apply(FRESH, "", ds);
        Map<String, String> m = GcPadMap.read(one);
        eq("Android/1/DualSense Wireless Controller", m.get("Device"));
        eq("`Button A`", m.get("Buttons/A"));
        eq("`Axis 1-`", m.get("Main Stick/Up"));
        eq("`Axis 14+`", m.get("C-Stick/Down"));
        eq("`Axis 15-`", m.get("D-Pad/Left"));
        eq("`Axis 17+`", m.get("Triggers/L-Analog"));
        eq("`Select` | pulse(`Android/0/Device Sensors:Accel Down` > 15, 0.1)", m.get("Triforce/Coin"));
        eq("`Android/0/Device Sensors:Motor 0`", m.get("Rumble/Motor"));
        eq(true, one.endsWith("[GCPad2]\nDevice = Android/0/Virtual\nButtons/A = `X`\n"));   // the other ports as they were
        // a first start with no file at all
        eq("`Button B`", GcPadMap.read(GcPadMap.apply("", "", ds)).get("Buttons/B"));
        // the same controller again: nothing to write
        String last = GcPadMap.text(ds);
        eq(null, GcPadMap.apply(one, last, ds));
        // another controller, the port still as written here: it follows, and the coin's button is not added twice
        Map<String, String> old = pad("Android/1/Old pad", 0, 1, 12, 13, 22, 23);
        Map<String, String> n = GcPadMap.read(GcPadMap.apply(one, last, old));
        eq("Android/1/Old pad", n.get("Device"));
        eq("`Axis 12+`", n.get("C-Stick/Right"));
        eq("`Axis 23+`", n.get("Triggers/L-Analog"));
        eq("`Up`", n.get("D-Pad/Up"));   // no hat: its D-pad sends keys
        eq(m.get("Triforce/Coin"), n.get("Triforce/Coin"));
        // the player's own buttons stay, before and after this wrote some; so does a port the player cleared
        eq(null, GcPadMap.apply("[GCPad1]\nDevice = Android/1/Old pad\nButtons/A = `Button B`\n", "", ds));
        eq(null, GcPadMap.apply(one.replace("Buttons/A = `Button A`", "Buttons/A = `Button B`"), last, old));
        eq(null, GcPadMap.apply("[GCPad1]\nDevice = Android/1/DualSense Wireless Controller\n", last, ds));
        // a stick's tuning is no mapping; digital triggers only, no right stick
        Map<String, String> snes = pad("Android/1/SNES pad", 0, 1);
        Map<String, String> s = GcPadMap.read(GcPadMap.apply("[GCPad1]\r\nMain Stick/Calibration = 90.00\r\n", "", snes));
        eq("`Button L2`", s.get("Triggers/L"));
        eq(null, s.get("C-Stick/Up"));
        System.out.println("ok");
    }
}
