package dev.nxnative.android;

import java.io.File;
import java.util.List;
import java.util.Locale;

/**
 * Recorded routes for the smoke test (peanuts-docs/development/android/ROUTES.md, tools/smoke/smoke.py --routes): the test app (BuildConfig.NX_TEST) passes
 * DM_PAD_ROUTE=&lt;files&gt;/routes/&lt;title ID&gt;.route to the host when that file is there, and the host plays its steps into player 1's pad (dm/host/pad_route.h).
 * The released app never reads a route: it passes none, and a DM_PAD_ROUTE line of the player's (env.txt, Advanced) is dropped.
 * No Android types: android/app/src/jvmtest's SmokeRouteJvmTest runs it on the JVM (dm/tools/tests/test_android_smoke_route.py).
 */
final class SmokeRoute {
    private SmokeRoute() {}

    static final String ENV = "DM_PAD_ROUTE";

    /** The route line for this start, or null: only in the test app, only when files/routes/&lt;title ID&gt;.route (upper case, or as given) is a file */
    static String line(boolean testApp, File files, String titleId) {
        if (!testApp || files == null || titleId == null || titleId.isEmpty()) return null;
        for (String n : new String[] {titleId.toUpperCase(Locale.ROOT), titleId}) {
            File f = new File(new File(files, "routes"), n + ".route");
            if (f.isFile()) return ENV + "=" + f.getPath();
        }
        return null;
    }

    /** Outside the test app, removes every DM_PAD_ROUTE line from the player's lines; returns whether one was there */
    static boolean dropOutsideTest(boolean testApp, List<String> userLines) {
        return !testApp && userLines.removeIf(kv -> kv.startsWith(ENV + "="));
    }
}
