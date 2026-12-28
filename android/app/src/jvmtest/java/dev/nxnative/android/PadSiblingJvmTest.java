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
        is(0, "Pro Controller", "Pro Controller IMU");   // a Nintendo controller's (hid-nintendo)
        is(-1, "Pro Controller", "Pro Controller IMU", "Pro Controller Motion Sensors");
        if (!PadSibling.sensors(ds + " Motion Sensors") || !PadSibling.sensors("Pro Controller IMU") || PadSibling.sensors(ds) || PadSibling.sensors(null)) throw new AssertionError("sensors");
        System.out.println("ok");
    }
}
