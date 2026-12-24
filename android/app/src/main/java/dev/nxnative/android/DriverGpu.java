package dev.nxnative.android;

import java.util.Locale;

/**
 * 3DECKER-NX: which maker's GPU an installed driver can run on, against this phone's. A Turnip or Qualcomm build is for Adreno only and a PanVK or Arm build for
 * Mali only: picked on the other one, no game starts (report #352: a Turnip on a Mali phone, the readiness check failed and "Try anyway" crashed). Says nothing
 * when the driver's names or the phone's GPU are not clear. DriverMatch is the finer check on downloads (Adreno 6xx, 7xx, 8xx). No Android classes (JVM test).
 */
final class DriverGpu {
    private DriverGpu() {}

    static final String ADRENO = "Adreno", MALI = "Mali", OTHER = "other";

    /** The GPU maker a driver is for, by its library first (what is loaded), then its name, then vendor and description; null when none says it */
    static String madeFor(String name, String description, String vendor, String library) {
        String lib = low(library);
        if (lib.contains("freedreno") || lib.contains("adreno") || lib.startsWith("vulkan.ad")) return ADRENO;
        if (lib.contains("panfrost") || lib.contains("panvk") || lib.contains("mali")) return MALI;
        String n = said(low(name));
        return n != null ? n : said(low(vendor) + " " + low(description));
    }

    /** One maker's words in a text; null for none, or for both ("not for Mali" in a Turnip's notes) */
    private static String said(String s) {
        boolean adreno = s.contains("turnip") || s.contains("freedreno") || s.contains("purplevk") || s.contains("adreno") || s.contains("qualcomm");
        boolean mali = s.contains("panvk") || s.contains("panfrost") || s.contains("mali") || s.contains("immortalis");
        return adreno == mali ? null : adreno ? ADRENO : MALI;
    }

    /** This phone's GPU maker, by GLES's short name ("Adreno 740", "Mali-G715", "Xclipse 940"); null while unknown */
    static String maker(String gpu) {
        String g = low(gpu);
        if (g.contains("adreno")) return ADRENO;
        if (g.contains("mali") || g.contains("immortalis")) return MALI;
        return g.contains("xclipse") || g.contains("powervr") ? OTHER : null;
    }

    /** The maker the driver is for when that is not this phone's; null = it fits, or nobody knows */
    static String wrong(String madeFor, String gpu) {
        String mine = maker(gpu);
        return madeFor == null || mine == null || madeFor.equals(mine) ? null : madeFor;
    }

    static final String NOTICE_TITLE = "This driver is not for your GPU";

    /** The driver lists' line */
    static String line(String madeFor, String gpu) { return "Made for " + madeFor + " GPUs, this phone has " + gpu + ": games do not start with it."; }

    /** The question when it is picked, or when a game starts with it */
    static String notice(String driver, String madeFor, String gpu) {
        return driver + " is made for " + madeFor + " GPUs and this phone has " + gpu + ". Games do not start with it. The phone's own driver is the safe choice.";
    }

    /** After an install that was not picked for this reason */
    static String notPicked(String driver, String madeFor) { return "Installed " + driver + ", but not picked: it is made for " + madeFor + " GPUs."; }

    /** The driver lists' line for one whose name says another Adreno family (report #539: an "Adreno 740 a7xx" Turnip on an Adreno 619): it may still run, so it is only
     *  said, never refused. Null when it fits, names no family, or the phone's is unknown */
    static String familyLine(String name, String version, String gpu) {
        java.util.TreeSet<String> f = dev.peanuts.ui.DriverMatch.families(name + " " + version);
        if (!ADRENO.equals(maker(gpu)) || !dev.peanuts.ui.DriverMatch.otherGpu(f, dev.peanuts.ui.DriverMatch.family(gpu)) || f.contains(dev.peanuts.ui.DriverMatch.MALI)) return null;
        return "Made for " + "Adreno " + String.join("/", f) + ", this phone has " + gpu + ": it can crash or look wrong. Pick one for your GPU.";
    }

    private static String low(String s) { return s == null ? "" : s.toLowerCase(Locale.ROOT); }
}
