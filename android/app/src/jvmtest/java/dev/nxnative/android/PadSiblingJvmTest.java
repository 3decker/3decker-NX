package dev.nxnative.android;

import java.util.Arrays;

/** PadSibling on the JVM (dm/tools/tests/test_android_padorder.py). Prints "ok" or throws */
public final class PadSiblingJvmTest {
    private static void is(int want, String pad, String... names) {
        int got = PadSibling.of(pad, Arrays.asList(names));
        if (got != want) throw new AssertionError(pad + " among " + Arrays.toString(names) + ": " + got + ", not " + want);
    }

    public static void main(String[] args) {
        String ds = "DualSense Wireless Controller";
        is(2, ds, "gpio-keys", ds + " Touchpad", ds + " Motion Sensors");   // the AYN Thor of issue #1516
        is(-1, "Odin Gamepad", ds, ds + " Motion Sensors");   // the handheld's own buttons keep the handheld's motion
        is(-1, ds, ds + " Motion Sensors", ds + " Motion Sensors");   // two of the same: whose is not clear
        is(-1, ds, ds, ds + " Touchpad");
        is(-1, "", " Motion Sensors");
        is(-1, null, "x Motion Sensors");
        System.out.println("ok");
    }
}
