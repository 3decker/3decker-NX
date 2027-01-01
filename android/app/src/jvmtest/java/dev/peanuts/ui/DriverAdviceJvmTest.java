// 3DECKER-NX: DriverAdvice on the JVM (peanuts/tests/test_driver_page.py); prints "ok <n>" or throws
package dev.peanuts.ui;

public final class DriverAdviceJvmTest {
    private static int n;
    private static final String R4 = "Turnip v27.0.0-R4-patched (StevenMXZ)", STEVEN = "StevenMXZ/Adreno-Tools-Drivers";

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    private static DriverAdvice.Advice of(String gpu) { return DriverAdvice.advise(gpu, 36, "standard"); }

    public static void main(String[] a) {
        // Adreno 825, 830 and 840: StevenMXZ's R4-patched, by the players' reports; how sure differs
        for (String gpu : new String[] {"Adreno 825", "Adreno (TM) 830", "Adreno 840"}) {
            DriverAdvice.Advice d = of(gpu);
            eq(false, d.system); eq(R4, d.en); eq(R4, d.es); eq(STEVEN, d.repo);
            String model = gpu.replaceAll("\\D", "");
            eq(true, d.whyEn.contains("Adreno " + model + " phones") && d.whyEs.contains("Adreno " + model));
            eq(true, d.altEn.contains("system driver") && d.altEs.contains("driver del sistema"));
            // that very build, not any Turnip
            eq(true, DriverAdvice.fits(d, "Turnip v27.0.0-R4-patched"));
            eq(false, DriverAdvice.fits(d, "Turnip Adreno Driver T31v2 (@Mr_Purple_666)"));
            eq(false, DriverAdvice.fits(d, "Turnip v27.0.0-R4"));
            eq(false, DriverAdvice.fits(d, null));
        }
        eq(DriverAdvice.LOW, of("Adreno 825").confidence);
        eq(DriverAdvice.MEDIUM, of("Adreno 840").confidence);
        // the other 8xx as before: the phone's own first
        for (String gpu : new String[] {"Adreno 810", "Adreno 829"}) { eq(true, of(gpu).system); eq(DriverAdvice.LOW, of(gpu).confidence); eq(STEVEN, of(gpu).repo); }
        // and the tested ones keep theirs
        eq("Turnip 27.0.0-R2 (StevenMXZ)", of("Adreno 650").en);
        eq("Turnip (27.0, such as Mr. Purple T31 or StevenMXZ 27.0.0)", of("Adreno 740").en);
        eq(of("Adreno 740").en, of("Adreno 750").en);
        eq(DriverAdvice.HIGH, of("Adreno 750").confidence);

        // the letter of the 642L: its own advice, not "no custom driver is known to help"
        for (String gpu : new String[] {"Adreno 642L", "Adreno (TM) 642L"}) {
            DriverAdvice.Advice d = of(gpu);
            eq(false, d.system); eq("Turnip 27.0.0-R2 (StevenMXZ)", d.en); eq(DriverAdvice.LOW, d.confidence);
        }
        eq(32, DriverAdvice.adreno("Adreno A32")); eq(642, DriverAdvice.adreno("Adreno 642L")); eq(-1, DriverAdvice.adreno("Mali-G57 MC2"));
        // the 732 is in Mesa: a current Turnip, by the reports
        DriverAdvice.Advice g732 = of("Adreno 732");
        eq(false, g732.system); eq("Turnip 27.0 (Mr. Purple T31v2)", g732.en); eq("MrPurple666/purple-turnip", g732.repo); eq(DriverAdvice.LOW, g732.confidence);
        eq(false, g732.whyEn.contains("Mesa") || g732.whyEs.contains("Mesa"));
        eq(true, DriverAdvice.fits(g732, "Turnip Adreno Driver T31v2 (@Mr_Purple_666)"));
        // the 735 keeps its build, which is no longer said to be the best
        eq("Turnip (KIMCHI v26.0.0 R8)", of("Adreno 735").en);
        eq(false, of("Adreno 735").whyEn.contains("best") || of("Adreno 735").whyEs.contains("mejores"));
        eq(true, of("Adreno 735").altEn.contains("GMEM"));
        // the 640: less sure than the 650, and the newer builds are named in every APK
        for (String flavor : new String[] {"standard", "legacy"}) {
            DriverAdvice.Advice d = DriverAdvice.advise("Adreno 640", 33, flavor);
            eq(true, d.en.startsWith("Turnip 27.0.0-R2")); eq(DriverAdvice.LOW, d.confidence);
            eq(true, d.altEn.contains("T31v2") && d.altEs.contains("T31v2"));
        }
        eq(DriverAdvice.MEDIUM, of("Adreno 650").confidence);
        eq(DriverAdvice.LOW, of("Adreno 722").confidence); eq(DriverAdvice.LOW, of("Adreno 725").confidence); eq(DriverAdvice.MEDIUM, of("Adreno 730").confidence);
        eq(true, of("Adreno 810").altEn.contains("Turnip Gen8 V41") && of("Adreno 810").altEs.contains("Turnip Gen8 V41"));

        // the 650's advice is 27.0.0-R2 itself: another Turnip 27.0 (T30, T31v2, R4) is neither "in use" nor "tried" for it, in every APK
        for (String flavor : new String[] {"standard", "legacy"}) {
            DriverAdvice.Advice d = DriverAdvice.advise("Adreno 650", 33, flavor);
            eq(true, DriverAdvice.fits(d, "Turnip 27.0.0-R2")); eq(true, DriverAdvice.fits(d, "Turnip 27.0.0-R2 (Vulkan 1.4.367)"));
            for (String other : new String[] {"Turnip Adreno Driver T30 (@Mr_Purple_666)", "Turnip Adreno Driver T31v2 (@Mr_Purple_666) (27.0.0-T31v2-1.4.367)", "Turnip v27.0.0-R4-patched", "Turnip 27.0.0-R20"}) {
                eq(false, DriverAdvice.fits(d, other));
                eq(false, DriverAdvice.tried(d, java.util.Arrays.asList("System", other)));
            }
            eq(true, d.altEn.contains("R4-patched") && d.altEs.contains("R4-patched"));
            eq("standard".equals(flavor), d.altEn.contains("Legacy APK") && d.altEs.contains("APK Legacy"));
        }
        // and only there: with fewer reports, any Turnip 27.0 still does on the 640 and the 660
        for (String gpu : new String[] {"Adreno 640", "Adreno 660"}) eq(true, DriverAdvice.fits(of(gpu), "Turnip Adreno Driver T31v2 (@Mr_Purple_666)"));

        // second choices: Gen8 V41, not its patched build; on the 740 and 750 another Turnip before the phone's own, on the 730 as before
        for (String gpu : new String[] {"Adreno 825", "Adreno 830", "Adreno 840"}) for (String alt : new String[] {of(gpu).altEn, of(gpu).altEs}) {
            eq(true, alt.contains("Turnip Gen8 V41") && alt.contains("T31v2")); eq(false, alt.contains("patched"));
        }
        for (String gpu : new String[] {"Adreno 740", "Adreno 750"}) for (String alt : new String[] {of(gpu).altEn, of(gpu).altEs})
            eq(true, alt.contains("T30") && alt.indexOf("T30") < alt.indexOf(alt.equals(of(gpu).altEn) ? "system driver" : "driver del sistema"));
        eq("If one game draws wrong: the system driver for that game.", of("Adreno 730").altEn);

        // one game's own: Super Mario Galaxy on the Adreno 830, and no other game or GPU
        DriverAdvice.Advice galaxy = DriverAdvice.advise("Adreno (TM) 830", 36, "standard", "010099C022B96000");
        eq(R4, galaxy.en); eq(STEVEN, galaxy.repo); eq(DriverAdvice.LOW, galaxy.confidence);
        eq(true, galaxy.whyEn.contains("this game") && galaxy.whyEn.contains("report") && galaxy.whyEs.contains("este juego") && galaxy.whyEs.contains("reportan"));
        eq(false, galaxy.altEn.contains("Gen8") || galaxy.altEs.contains("Gen8"));
        eq(true, DriverAdvice.fits(galaxy, "Turnip v27.0.0-R4-patched")); eq(false, DriverAdvice.fits(galaxy, "Turnip Gen8 V41"));
        eq(of("Adreno 830").whyEn, DriverAdvice.advise("Adreno 830", 36, "standard", "0100000000010000").whyEn);
        eq(of("Adreno 830").whyEn, DriverAdvice.advise("Adreno 830", 36, "standard", null).whyEn);
        eq(of("Adreno 840").whyEn, DriverAdvice.advise("Adreno 840", 36, "standard", "010099C022B96000").whyEn);
        eq(null, DriverAdvice.advise(null, 36, "standard", "010099C022B96000"));

        // the setup's driver step: whether the driver in use is the advised one, or only another Turnip
        eq(true, DriverAdvice.advised(of("Adreno 650"), "Turnip 27.0.0-R2")); eq(false, DriverAdvice.advised(of("Adreno 650"), "Turnip Adreno Driver T30 (@Mr_Purple_666)"));
        eq(false, DriverAdvice.advised(of("Adreno 650"), null)); eq(true, DriverAdvice.advised(of("Adreno 810"), null)); eq(false, DriverAdvice.advised(of("Adreno 810"), "Turnip Gen8 V41"));
        eq(true, DriverAdvice.advised(null, null));

        // never the app's own test driver
        for (String gpu : new String[] {"Adreno 610", "Adreno 640", "Adreno 650", "Adreno 660", "Adreno 710", "Adreno 730", "Adreno 732", "Adreno 735", "Adreno 740", "Adreno 750", "Adreno 810", "Adreno 825",
                "Adreno 829", "Adreno 830", "Adreno 840", "Adreno 850"}) {
            DriverAdvice.Advice d = DriverAdvice.advise(gpu, 36, "standard", "010099C022B96000");
            eq(false, (d.en + d.es + d.whyEn + d.whyEs + d.altEn + d.altEs).toLowerCase(java.util.Locale.ROOT).contains("3decker"));
        }

        // Mali: the phone's own first; a PanVK build to try, named where players' games work with one
        for (String gpu : new String[] {"Mali-G68", "Mali-G615 MC6", "Mali-G710 MC10", "Mali-G715", "Mali-G720-Immortalis MC12", "Mali-G925-Immortalis MC11"}) {
            eq(true, of(gpu).system); eq(true, of(gpu).altEn.contains("faux123"));
        }
        // a phone whose own driver opens no game: never "start with the phone's own driver", and the source is one of the Mali APK's
        DriverAdvice.Advice first = DriverAdvice.needed("panvk-57"), all = DriverAdvice.needed("panvk");
        eq(false, first.system || all.system); eq(DriverAdvice.FRISTONERR, first.repo); eq(DriverAdvice.MALI_PANVK, all.repo);
        eq(true, DriverAdvice.fits(first, "FristOneRR v4.0.1 (Mesa 27.0.0)")); eq(false, DriverAdvice.fits(first, "PanVK faux123 universal v2.0.0")); eq(false, DriverAdvice.fits(first, null));
        eq(true, DriverAdvice.fits(all, "PanVK Mali Bifrost and Valhall (kbase)")); eq(false, DriverAdvice.fits(all, "Mesa-PanVK-27.0.0-devel-521d5e60aa")); eq(false, DriverAdvice.fits(all, "Turnip 27.0.0-R2"));
        for (String need : new String[] {"no-start", "driver", "mali-gpu", "no-driver", null}) eq(null, DriverAdvice.needed(need));
        // Android 10: the one whose library loads there, and the Mali page names no other. An Adreno whose own driver cannot draw: the page's own second choice, or nothing
        DriverAdvice.Advice ten = DriverAdvice.needed("panvk-10");
        eq(DriverAdvice.ZENITH, ten.repo); eq(DriverAdvice.LOW, ten.confidence); eq(true, DriverAdvice.fits(ten, "Mesa-PanVK-27.0.0-devel-521d5e60aa")); eq(false, DriverAdvice.fits(ten, "FristOneRR v4.0.1 (Mesa 27.0.0)"));
        eq("Turnip Gen8 V41 (StevenMXZ)", DriverAdvice.needed("driver", "Adreno 810", 35, "standard").en); eq(true, DriverAdvice.fits(DriverAdvice.needed("driver", "Adreno 850", 35, "standard"), "Turnip Gen8 V41"));
        for (String gpu : new String[] {"Adreno 540", "Adreno 830", "Mali-G57"}) eq(null, DriverAdvice.needed("driver", gpu, 35, "standard"));
        eq(null, DriverAdvice.needed("driver", "Adreno 810", 29, "legacy")); eq(true, DriverAdvice.advise("Adreno 650", 29, "legacy").system);
        eq(true, of("Mali-G57 MC2").system); eq(true, of("Mali-G57 MC2").altEn.contains("FristOneRR") && of("Mali-G57").altEs.contains("FristOneRR"));
        for (String gpu : new String[] {"Mali-G52 MC2", "Mali-G77 MC9", "Mali-G1-Ultra MC12", "Mali-G610 MC6"}) eq(true, of(gpu).altEn.startsWith("Almost no player"));
        eq(false, DriverAdvice.advise("PowerVR B-Series BXM-8-256", 34, "mali").whyEn.contains("not been tested"));

        // whether a game was already tried with the advised driver (a report's notice names it if not)
        eq(true, DriverAdvice.tried(of("Adreno 830"), java.util.Arrays.asList("System", "Turnip v27.0.0-R4-patched (Vulkan 1.4.370)")));
        eq(false, DriverAdvice.tried(of("Adreno 830"), java.util.Arrays.asList("System", "Turnip Adreno Driver T31v2 (@Mr_Purple_666)")));
        eq(true, DriverAdvice.tried(of("Mali-G57"), java.util.Arrays.asList("PanVK faux123 v1.1.9", "System")));
        eq(false, DriverAdvice.tried(of("Mali-G57"), java.util.Collections.singletonList("PanVK faux123 v1.1.9")));
        eq(false, DriverAdvice.tried(of("Mali-G57"), java.util.Collections.<String>emptyList()));

        // Samsung Xclipse: the phone's own stays the advice; RADV is only offered to test, where its zip can load (Android 14, its minApi 34), in every APK
        for (String flavor : new String[] {"standard", "legacy", "mali"}) {
            DriverAdvice.Advice x = DriverAdvice.advise("ANGLE ((Samsung Xclipse 940) on Vulkan 1.3.304)", 34, flavor);
            eq(true, x.system); eq("System driver", x.en); eq(DriverAdvice.LOW, x.confidence); eq("JimVulkan/radv-xclipse", x.repo);
            eq(true, x.altEn.startsWith("To test") && x.altEs.startsWith("Para probar"));
            eq(false, DriverAdvice.fits(x, "RADV Xclipse (Mesa 27.0.0-devel-1fb017b)"));
            DriverAdvice.Advice old = DriverAdvice.advise("Samsung Xclipse 920", 33, flavor);
            eq(true, old.system); eq(null, old.repo); eq(true, old.altEn.contains("Android 14") && old.altEs.contains("Android 14"));
        }
        eq(null, of("PowerVR D-Series DXT-48-1536").repo);
        eq(null, of(null)); eq(null, of(" "));
        // the project's own test build is never the advised one, on any GPU, nor counts as having tried it
        for (String gpu : new String[] {"Adreno 610", "Adreno 650", "Adreno 732", "Adreno 740", "Adreno 750", "Adreno 830", "Adreno 850"}) {
            eq(false, DriverAdvice.fits(of(gpu), "3decker-NX Turnip 2026.12.28"));
            eq(false, DriverAdvice.tried(of(gpu), java.util.Collections.singletonList("3decker-NX Turnip 2026.12.28")));
        }
        eq(true, DriverAdvice.fits(of("Adreno 750"), "Turnip v27.0.0-R2"));
        System.out.println("ok " + n);
    }
}
