package dev.nxnative.android;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * PEANUTS: GPU driver builds known to draw broken on a GPU (android/README.md "Custom GPU drivers", peanuts-docs/players/faq/gpu-drivers.md). Nothing is blocked: the driver pickers
 * mark such a driver (GpuDriver.problemText: Settings › GPU driver, a game's GPU driver page, the main screen's dialog), a start with it on a matching GPU asks once
 * (MainActivity.start: Play anyway / Change driver) and the game's log gets one [RED] line from the start-up check (GameActivity.readinessDecide).
 *
 * A build is matched by what the driver says about itself, never by the folder the player installed it in: its Mesa git hash in the Vulkan driverInfo the readiness
 * check reads ("Mesa 27.0.0-devel (git-c5ef4bdfab)"), and, before any check has run on the driver, in its meta.json (name, description, driverVersion; the R3 zip's
 * description is "Mesa c5ef4bdfabf2e1a76d5e41ab8e5d75ddbc121275"). Where the driver's own driverInfo is known it alone decides. The GPU is a Recommend match on
 * gpu.vendor / gpu.device (the driver's facts, else the phone's own driver's); a GPU not reported yet counts as matching unless its vendor is known not to be
 * Qualcomm's (these are Adreno drivers). No Android classes: the JVM test runs it.
 *
 * 3DECKER-NX: another build of the same Mesa commit can be fine: the app's own Switch 2 driver (s2/android/tools/thor-turnip/universal) is made from R3's commit without
 * R3's two Adreno 740 UBWC patches, and reports the same hash. A row's "except" lists the marks of such builds, looked for in the driverInfo and in the meta.json.
 *
 * 3DECKER-NX: a row with "only" is one named driver, not every build of its commit: the driver's meta.json name has to carry that name and version, and where a check has read
 * its driverInfo, that has to carry the hash too. Such a row is for a driver that stops (crashes), its texts say so, and it names no driver instead: the notice takes the one advised
 * for the phone (DriverAdvice).
 *
 * A new bad build is one more row in BAD.
 */
final class KnownDrivers {
    private KnownDrivers() {}

    static final class Bad {
        /** A Mesa git hash (its first 10 or more hex digits, lower case) the driver's identity carries */
        final String build;
        /** Where it draws broken: a Recommend match on gpu.vendor / gpu.device */
        final String gpu;
        /** Its name for the texts, and the GPU family for the log */
        final String name, where;
        /** What works instead, for the start notice */
        final String instead;
        /** 3DECKER-NX: marks (lower case) of other builds of the same commit, which are not this bad build */
        final List<String> except;
        Bad(String build, String gpu, String name, String where, String instead, String... except) {
            this.build = build.toLowerCase(Locale.ROOT); this.gpu = gpu; this.name = name; this.where = where; this.instead = instead;
            this.except = Collections.unmodifiableList(Arrays.asList(except)); this.only = null;
        }
        /** 3DECKER-NX: the driver's own name and version (lower case) in its meta.json, for a row that is that driver alone and stops; null for the rows above */
        final String only;
        private Bad(String build, String gpu, String name, String where, String only) {
            this.build = build; this.gpu = gpu; this.name = name; this.where = where; this.instead = null; this.except = Collections.emptyList(); this.only = only;
        }
        static Bad stops(String build, String gpu, String name, String where, String only) { return new Bad(build, gpu, name, where, only); }
    }

    /** gpu.device's top byte on Adreno 7xx (Turnip's chip ID, Qualcomm's device ID: 0x43050a01 on the Adreno 740) */
    static final String ADRENO_7XX = "gpu.vendor=0x5143,gpu.device&0xff000000=0x43000000";

    static final List<Bad> BAD = Collections.unmodifiableList(Arrays.asList(
            // StevenMXZ Turnip v27.0.0-R3 (Mesa 27.0.0-devel git-c5ef4bdfab, Vulkan 1.4.368) on the AYN Thor's Adreno 740, 2026-11-24/25: the game's picture striped with
            // tile patterns, the second screen's stats page blinking, the in-game panel's radio buttons broken. Turnip 27.0.0-R2 (git-2648b2059f) is clean there
            // 3DECKER-NX: not the app's own build of that commit: driverVersion "27.0.0-devel-c5ef4bd-universal-aw" in its meta.json, and on the GPUs with its query wait
            // skipping "Mesa 27.0.0-devel (git-c5ef4bdfab) [tu-oq-wfi]" as its driverInfo (read on an Adreno 750, 2026-12)
            new Bad("c5ef4bdfab", ADRENO_7XX, "Turnip v27.0.0-R3", "Adreno 7xx", "Turnip 27.0.0-R2", "c5ef4bd-universal-aw", "[tu-oq-wfi]"),
            // 3DECKER-NX: an early test of Turnip for the Adreno 735 (Mesa 24.3.0-devel git-a211a51a4a, Vulkan 1.3.291): on an Adreno 735 Yoshi and the Mysterious Book closed inside it while
            // it compiled a shader (#7841), and with it the GPU preparation process of the same game ended at every try (#7808). Not seen on another GPU
            Bad.stops("a211a51a4a", ADRENO_7XX, "MTd v24.2.0", "Adreno 7xx", "mtd v24.2.0 - a735 partial support test")));

    /**
     * The known bad build a driver is on this GPU, null for none. driver: the driver's facts (driver.info and gpu.* from a readiness check on it; may be empty or null);
     * phone: the phone's own driver's facts, for the GPU when the driver's do not say it (may be null); meta: the driver's meta.json texts, read for the build
     * only when driver has no driver.info, and always for a row's exceptions
     */
    static Bad find(Map<String, String> driver, Map<String, String> phone, String... meta) {
        String info = driver == null ? "" : driver.getOrDefault("driver.info", "").trim();
        for (Bad b : BAD) if ((b.only != null ? metaHas(meta, b.only) && (info.isEmpty() || has(info, b.build)) : info.isEmpty() ? metaHas(meta, b.build) : has(info, b.build)) && !excepted(b, info, meta) && gpuMatches(b, driver, phone)) return b;
        return null;
    }

    private static boolean excepted(Bad b, String info, String[] meta) {
        for (String mark : b.except) if (has(info, mark) || metaHas(meta, mark)) return true;
        return false;
    }

    private static boolean has(String s, String build) { return s != null && s.toLowerCase(Locale.ROOT).contains(build); }

    private static boolean metaHas(String[] meta, String build) {
        if (meta != null) for (String m : meta) if (has(m, build)) return true;
        return false;
    }

    static boolean gpuMatches(Bad b, Map<String, String> driver, Map<String, String> phone) {
        for (Map<String, String> f : Arrays.asList(driver, phone)) if (f != null && f.containsKey("gpu.device") && Recommend.known(f)) return Recommend.matches(b.gpu, f);
        return Readiness.customDriversFit(driver != null && driver.containsKey("gpu.vendor") ? driver : phone);
    }

    /** The pickers' line for it */
    static String pickerText(Bad b) {
        if (b.only != null) return b.name + ": an old test driver. A game closed inside it on an Adreno 735. Better use another driver.";   // 3DECKER-NX
        return b.name + ": draws broken on this phone (striped picture, broken menus). Use another driver.";
    }

    static final String NOTICE_TITLE = "GPU driver problem";

    /** The notice when a game starts with it. advised: the driver advised for this phone (null: none known), for a row that names none */
    static String notice(Bad b, String advised) {
        if (b.only != null)   // 3DECKER-NX
            return advised == null
                    ? "This is an old test driver: on an Adreno 735 a game closed inside it, and preparing the graphics did not finish. A newer driver from the list should do better."
                    : "This is an old test driver: on an Adreno 735 a game closed inside it, and preparing the graphics did not finish. For this phone the app suggests " + advised + ".";
        return "This GPU driver draws broken on this phone: the picture and the app's own screens can be striped or blink. " + b.instead + " or another driver works.";
    }

    /** The game's log line (label: the driver as the launcher names it, null when another driver than the launcher's pick was checked) */
    static String logLine(Bad b, String label) {
        if (b.only != null)   // 3DECKER-NX
            return "[RED] GPU driver: " + (label != null ? label + " is " : "") + "an old test driver, " + b.name + " (Mesa git-" + b.build + "), on " + b.where
                    + ": a game closed inside it on an Adreno 735; a newer driver should do better";
        return "[RED] GPU driver: " + (label != null ? label + " is " : "") + "a known broken build, " + b.name + " (Mesa git-" + b.build + ") on " + b.where
                + ": the picture and the app's own screens can be striped or blink; " + b.instead + " or another driver works";
    }
}
