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

    /** 3decker-NX's test app, and the second one beside it (.test.<name>). This side is built as a play app in both, so only the package tells them apart */
    private static final String TEST_ID = "dev.threedecker.nx.test";

    /** Whether this is a test app: play is BuildConfig.NX_PLAY, appId BuildConfig.APPLICATION_ID */
    static boolean testApp(boolean play, String appId) {
        return !play || appId != null && (appId.equals(TEST_ID) || appId.startsWith(TEST_ID + "."));
    }

    /** Outside the test app, removes every DM_TEST_CRASH line from the player's lines; returns whether one was there */
    static boolean dropOutsideTest(boolean testApp, List<String> userLines) {
        return !testApp && userLines.removeIf(kv -> kv.startsWith(ENV + "="));
    }
}
