package dev.nxnative.android;

import java.util.List;

/**
 * DM_TEST_CRASH (a test crash on purpose, ExitWatch and nxlaunch.c) is the test app's alone: everywhere else the player's line is dropped before the game starts.
 * No Android types: dm/tools/tests/test_android_test_crash.py runs it on the JVM.
 */
final class TestCrash {
    private TestCrash() {}

    static final String ENV = "DM_TEST_CRASH";
    /** What the log says of a line that was dropped */
    static final String NOTE = "[nxlaunch] " + ENV + " not taken: the test app only";

    /** Outside the test app, removes every DM_TEST_CRASH line from the player's lines; returns whether one was there */
    static boolean dropOutsideTest(boolean testApp, List<String> userLines) {
        return !testApp && userLines.removeIf(kv -> kv.startsWith(ENV + "="));
    }
}
