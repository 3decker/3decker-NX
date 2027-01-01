package dev.peanuts.ui;

import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: Settings › GPU driver's "Recommended for this phone": one driver for the phone's GPU, its reason, how sure we are, and a second choice. From the
 * driver research of 2026-12 (Eden's own driver fetcher picks by Adreno model; community tests; this app's runs on an Adreno 750): Turnip on Adreno 6xx and 7xx,
 * StevenMXZ's R4-patched on the Adreno 825, 830 and 840, the phone's own driver first on the other Adreno 8xx with Turnip second, the phone's own driver on Mali, Immortalis, Xclipse (RADV
 * offered to test) and PowerVR. On Mali, Immortalis and PowerVR
 * (Google Pixel: Tensor's Mali in the Pixel 6 to 9, Imagination's PowerVR in the Pixel 10 and 11) the APKs other than Mali also say the Mali APK is the one for the phone. A game's own pick and the
 * per-game recommendations (Recommend) still win: this is the app default. No Android classes: the JVM test runs it.
 * The counts "on 2026-12-28" below: the 2,990 reports of Switch 1 games that name a driver, one for each phone model, game and driver (2,262, the newest wins), working against
 * a crash, a wrong picture or a slow game. Players choose their driver and their games, so they guide and prove nothing. Those marked "to #4031" are a later count, to that report.
 * The least the reports must say to change this table (a phone is a phone model with its memory):
 * - another first choice for a GPU: 5 phones and 10 results, at most half of them one phone's, and better than the present choice by more than chance (one-sided Fisher, p under 0.05),
 *   also without its biggest phone, and with some phone where the same game fails with the present choice and works with the new one;
 * - a second choice named beside it: 5 phones, working on 3 of them and in half of the results (the phone's own driver may always be named: it needs no download);
 * - a choice for one game (GAME_830_GALAXY): it works on 3 phones and no report says otherwise, and on 2 of them another driver did worse in the same app version or a later one, so that
 *   it is not the app that got better.
 * Switch 2 games have no advice here: 60 reports from Adreno phones in all, too few for any GPU.
 */
public final class DriverAdvice {
    private DriverAdvice() {}

    public static final int LOW = 0, MEDIUM = 1, HIGH = 2;
    /** When the advice was last checked against new drivers and reports; the card shows it. Update with the table */
    public static final String REVIEWED = "12/2026";

    public static final class Advice {
        /** Use the phone's own driver (else a Turnip build) */
        public final boolean system;
        /** The driver's name for the card, its reason, and the second choice; English and Spanish */
        public final String en, es, whyEn, whyEs, altEn, altEs;
        public final int confidence;
        /** The one build that is meant, as its driver's name has it; null: any Turnip that fits */
        final String build;
        /** The download source (DriverFetch.REPOS) to open for it, null when nothing is to be downloaded */
        public final String repo;

        Advice(boolean system, String en, String es, String whyEn, String whyEs, String altEn, String altEs, int confidence, String repo) {
            this(system, en, es, whyEn, whyEs, altEn, altEs, confidence, repo, null);
        }

        Advice(boolean system, String en, String es, String whyEn, String whyEs, String altEn, String altEs, int confidence, String repo, String build) {
            this.build = build;
            this.system = system; this.en = en; this.es = es; this.whyEn = whyEn; this.whyEs = whyEs; this.altEn = altEn; this.altEs = altEs;
            this.confidence = confidence; this.repo = repo;
        }
    }

    static final String FRISTONERR = "FristOneRR/FristOneRR-Panvk-Driver", MALI_PANVK = "JimVulkan/mali-panvk", ZENITH = "zenithblue-oss/panvk-kbase-android";
    static final String PURPLE = "MrPurple666/purple-turnip", STEVEN = "StevenMXZ/Adreno-Tools-Drivers", KIMCHI = "K11MCH1/AdrenoToolsDrivers",
            RADV = "JimVulkan/radv-xclipse";
    /** StevenMXZ's two builds that an advice means and no other: "Turnip v27.0.0-R4-patched", "Turnip 27.0.0-R2" */
    private static final String R4_PATCHED = "R4-patch", R2 = "27.0.0-R2";
    /** Super Mario Galaxy, the one game with a driver of its own here (on the Adreno 830) */
    static final String GAME_830_GALAXY = "010099C022B96000";

    private static final Pattern ADRENO = Pattern.compile("(?i)adreno\\D{0,8}?a?(\\d{2,3})l?\\b");   // l: the 642L
    /** Imagination's GPUs: "PowerVR D-Series DXT-48-1536" (Google Pixel 10), "PowerVR Rogue GE8320"; Vulkan vendor ID 0x1010 */
    private static final Pattern POWERVR = Pattern.compile("(?i)powervr|imagination");

    /** Whether a GPU name is Imagination's PowerVR */
    public static boolean powervr(String gpu) { return gpu != null && POWERVR.matcher(gpu).find(); }

    /** Whether a GPU name is Arm's (Mali, Immortalis) */
    public static boolean arm(String gpu) { return gpu != null && Pattern.compile("(?i)mali|immortalis").matcher(gpu).find(); }

    /** Whether the Mali APK is the one made for this GPU (Mali, Immortalis, PowerVR: no Adreno driver runs there); false while the GPU is not known */
    public static boolean maliApkFits(String gpu) { return arm(gpu) || powervr(gpu); }

    /** The Adreno model number in a GPU name ("Adreno (TM) 750" → 750, "Adreno A32" → 32, "Adreno 642L" → 642), else -1 */
    static int adreno(String gpu) {
        if (gpu == null) return -1;
        Matcher m = ADRENO.matcher(gpu);
        return m.find() ? Integer.parseInt(m.group(1)) : -1;
    }

    /**
     * The advice for one game on this GPU: the game's own where the reports are clear enough (the class comment says when), else the GPU's. titleId null: the GPU's. Only said, as the
     * GPU's: the driver the player picked stays
     */
    public static Advice advise(String gpu, int sdk, String flavor, String titleId) {
        // reports to #4031, Adreno 830: R4-patched works in 5 of 5 (3 phones: #1799 #2335 #2460 #3718 #3739). Turnip Gen8 (V37, V39, V41 patched) in 0 of 8 on the same 3
        // phones, #2997 and #3855 with an app as new or newer; T31v2 works on 2 phones and closed the game on another with app 1.5; T30 #362 and the phone's own #49 once each, a wrong picture
        if (GAME_830_GALAXY.equalsIgnoreCase(titleId) && adreno(gpu) == 830) return new Advice(false, "Turnip v27.0.0-R4-patched (StevenMXZ)", "Turnip v27.0.0-R4-patched (StevenMXZ)",
                "Players with an Adreno 830 report that this game runs well with this driver. With Turnip Gen8 they report a wrong picture, a crash or slow play. If your driver runs it well, keep it.",
                "Jugadores con Adreno 830 reportan que este juego va bien con este driver. Con Turnip Gen8 reportan imagen mal, cierres o lentitud. Si con el tuyo va bien, déjalo.",
                "If it still fails, try Mr. Purple T31v2 for this game.", "Si aún falla, prueba Mr. Purple T31v2 para este juego.", LOW, STEVEN, R4_PATCHED);
        return advise(gpu, sdk, flavor);
    }

    /**
     * The advice for a GPU name (GpuGl: "Adreno 750", "Mali-G715", "Samsung Xclipse 940", "PowerVR …"), the Android version (SDK_INT) and the APK
     * (BuildConfig.NX_FLAVOR: "standard", "legacy", "mali"); null when the GPU is not known yet
     */
    public static Advice advise(String gpu, int sdk, String flavor) {
        if (gpu == null || gpu.trim().isEmpty()) return null;
        String g = gpu.toLowerCase(Locale.ROOT);
        boolean legacy = "legacy".equals(flavor);
        int n = adreno(gpu);
        if (n >= 0) {
            if (n < 100) return new Advice(false, "Turnip (KIMCHI, latest)", "Turnip (KIMCHI, el más reciente)",
                    "A Snapdragon G-series handheld GPU: Turnip builds made for it run more games than its own driver.",
                    "GPU de consola portátil Snapdragon serie G: los Turnip hechos para ella corren más juegos que su propio driver.",
                    "If games misbehave: the system driver.", "Si los juegos fallan: el driver del sistema.", LOW, KIMCHI);
            // to #4031: R4-patched works in 87 of 103 (31 phones), Mr. Purple T31v2 in 19 of 33 (11), Gen8 V41 in 15 of 25 (14), the phone's own in 6 of 13 (6). Gen8 V41 patched, named here
            // until then, in 8 of 11, but on 3 phones and 7 of them one's
            if (n == 830) return new Advice(false, "Turnip v27.0.0-R4-patched (StevenMXZ)", "Turnip v27.0.0-R4-patched (StevenMXZ)",
                    "In our players' reports from Adreno 830 phones, this driver gave the best results. No driver wins every game: if yours runs your games well, keep it.",
                    "En los reportes de jugadores con Adreno 830, este driver dio los mejores resultados. Ningún driver gana en todos los juegos: si con el tuyo van bien, déjalo.",
                    "If a game fails, try another one for that game: Mr. Purple T31v2, Turnip Gen8 V41 or the system driver.",
                    "Si un juego falla, prueba otro para ese juego: Mr. Purple T31v2, Turnip Gen8 V41 o el driver del sistema.", MEDIUM, STEVEN, R4_PATCHED);
            // to #4031. 840: R4-patched works in 20 of 24 (16 phones), Gen8 V41 in 16 of 19 (8), T31v2 in 5 of 9 (8), the phone's own in 7 of 15 (9); Gen8 V41 patched, named here until then, in
            // 2 of 6 (5). 825: R4-patched in 13 of 15 (4 phones, 10 of them one's), T31v2 in 14 of 16 (5, 7 of them one's), Gen8 V41 in 13 of 24 (5), the phone's own in 7 of 12 (6), Gen8 V41
            // patched in 3 of 5 (2): too few phones to tell the first two apart, hence low
            if (n == 840 || n == 825) return new Advice(false, "Turnip v27.0.0-R4-patched (StevenMXZ)", "Turnip v27.0.0-R4-patched (StevenMXZ)",
                    "In our players' reports from Adreno " + n + " phones, this driver did better than the phone's own. There are still few reports: if your driver runs your games well, keep it.",
                    "En los reportes de jugadores con Adreno " + n + ", este driver dio mejor resultado que el del teléfono. Todavía hay pocos reportes: si con el tuyo tus juegos van bien, déjalo.",
                    "If a game fails, try another one for that game: Mr. Purple T31v2, Turnip Gen8 V41 or the system driver.",
                    "Si un juego falla, prueba otro para ese juego: Mr. Purple T31v2, Turnip Gen8 V41 o el driver del sistema.", n == 840 ? MEDIUM : LOW, STEVEN, R4_PATCHED);
            // to #4031: the phone's own works in 5 of 12 (6 phones), Gen8 V41 in 9 of 10 (5 phones, 5 of them one's, where the phone's own works too), T31v2 in 2 of 8 (6), R4-patched in 1 of
            // 4 (3). On the two phones that ran one game with both the phone's own and Gen8 V41, both work: enough to name the second, not to change the first
            if (n == 810) return new Advice(true, "System driver", "Driver del sistema",
                    "On Adreno 810 no driver wins every game, and there are still few reports: start with the phone's own driver.",
                    "En Adreno 810 ningún driver gana en todos los juegos, y todavía hay pocos reportes: empieza con el driver del propio teléfono.",
                    "If a game fails, try Turnip Gen8 V41 (StevenMXZ) for that game: it did well in the few reports we have.",
                    "Si un juego falla, prueba Turnip Gen8 V41 (StevenMXZ) para ese juego: le fue bien en los pocos reportes que tenemos.", LOW, STEVEN);
            // on 2026-12-28 the others have 2 of 4 (829) and 5 of 8 (850, one phone) with the phone's own, none on the 812
            if (n >= 800) return new Advice(true, "System driver", "Driver del sistema",
                    "On Adreno " + n + " no driver wins every game: the phone's own driver works with most, and Turnip for Adreno 8xx is still young.",
                    "En Adreno " + n + " ningún driver gana en todos los juegos: el del teléfono funciona con la mayoría, y Turnip para Adreno 8xx todavía es nuevo.",
                    "Second choice, per game: Turnip Gen8 (StevenMXZ) or Mr. Purple T31.",
                    "Segunda opción, por juego: Turnip Gen8 (StevenMXZ) o Mr. Purple T31.",
                    n == 829 ? LOW : MEDIUM, STEVEN);
            if (sdk < 30) return systemOnly("Adreno " + n);   // Mr. Purple's builds need Android 11, and so does the 27.0.0-R2 that Legacy brings (DriverAbi)
            if (n >= 700) {
                // Mesa lists the 735 and, in the same entry, the 732. On 2026-12-28, 735: KIMCHI v26.0.0 R8 works in 18 of 35 (5 phones, 24 of the 35 one phone's), its GMEM build in 5 of 6 (2),
                // T31v2 in 4 of 9 (3), all the others together in 21 of 38, the phone's own in 0 of 3 (1): the one with the most reports, no longer the best
                if (n == 735) return new Advice(false, "Turnip (KIMCHI v26.0.0 R8)", "Turnip (KIMCHI v26.0.0 R8)",
                        "Current Turnip versions support the Adreno 735, but none runs every game. KIMCHI v26.0.0 R8 is the one players sent the most reports about: about half of their games worked.",
                        "Las versiones actuales de Turnip son compatibles con la Adreno 735, pero ninguna corre todos los juegos. De KIMCHI v26.0.0 R8 tenemos más reportes que de las demás: con ella funcionó cerca de la mitad de los juegos.",
                        "If a game fails, try another one for that game: KIMCHI v26.0.0 R8 GMEM or Mr. Purple T31v2.", "Si un juego falla, prueba otro para ese juego: KIMCHI v26.0.0 R8 GMEM o Mr. Purple T31v2.", LOW, KIMCHI);
                // on 2026-12-28: T31v2 works in 13 of 17 (2 phones: 8 of 9 and 5 of 8), T30 in 0 of 2, KIMCHI v26.0.0 R8 in 1 of 2, no report of a GMEM build (the advice until then) or the phone's own
                if (n == 732) return new Advice(false, "Turnip 27.0 (Mr. Purple T31v2)", "Turnip 27.0 (Mr. Purple T31v2)",
                        "Current Turnip versions support the Adreno 732. In the few reports we have, Mr. Purple T31v2 gave the best results.",
                        "Las versiones actuales de Turnip son compatibles con la Adreno 732. En los pocos reportes que tenemos, Mr. Purple T31v2 dio los mejores resultados.",
                        "If games misbehave: the system driver.", "Si los juegos fallan: el driver del sistema.", LOW, PURPLE);
                // on 2026-12-28, 710 and 720 together: T29 works in 5 of 12, T31v2 in 9 of 17, "710 720 & 722 v4.9-sw" (in none of the app's sources) in 8 of 11: nothing clear, so it stays
                if (n <= 720) return new Advice(false, "Turnip (Mr. Purple T29)", "Turnip (Mr. Purple T29)",
                        "Newer Turnip builds (T30 and later) dropped part of the Adreno 710/720 support; T29 keeps it.",
                        "Los Turnip más nuevos (T30 en adelante) dejaron parte del soporte de Adreno 710/720; T29 lo mantiene.",
                        "Also good: KIMCHI v26.0.0 R8 GMEM. If a game misbehaves: the system driver for that game.",
                        "También sirve: KIMCHI v26.0.0 R8 GMEM. Si un juego falla: el driver del sistema para ese juego.", LOW, PURPLE);
                boolean tested = n == 740 || n == 750;
                // to #4031, 740 and 750 together: T31v2 works in 177 of 241 (58 phones), T31 in 22 of 28 (10), T30 in 30 of 35 (11), R4-patched in 18 of 26 (9), the phone's own in 2 of 9 (7): a
                // second Turnip is named before the phone's own, which was the only second choice until then. On 2026-12-28, 730: T31v2 in 16 of 22 (16). Low for the 722 (T31v2 in 1 of 4, all drivers
                // 6 of 13 on 4 phones) and the 725 (8 of 22 with all drivers, on one phone model)
                return new Advice(false, "Turnip (27.0, such as Mr. Purple T31 or StevenMXZ 27.0.0)", "Turnip (27.0, como Mr. Purple T31 o StevenMXZ 27.0.0)",
                        "Turnip runs the most games on Adreno " + n + "; Qualcomm's own 7xx drivers get some dynamic state wrong."
                                + (n == 750 ? " This app is tested on an Adreno 750 with Turnip 27.0.0-R2." : ""),
                        "Turnip corre más juegos en Adreno " + n + "; los drivers propios de Qualcomm para 7xx manejan mal parte del estado dinámico."
                                + (n == 750 ? " Esta app se prueba en una Adreno 750 con Turnip 27.0.0-R2." : ""),
                        tested ? "If a game fails, try another Turnip for that game first: Mr. Purple T30 or Turnip v27.0.0-R4-patched. Then the system driver."
                                : "If one game draws wrong: the system driver for that game.",
                        tested ? "Si un juego falla, prueba primero otro Turnip para ese juego: Mr. Purple T30 o Turnip v27.0.0-R4-patched. Después, el driver del sistema."
                                : "Si un juego se ve mal: el driver del sistema para ese juego.",
                        tested ? HIGH : n == 722 || n == 725 ? LOW : MEDIUM, PURPLE);
            }
            // on 2026-12-28, 640: 27.0.0-R2 works in 3 of 8 (5 phones), T31v2 in 7 of 8 and R4-patched in 7 of 8 (3 each, most from one): too few to change the first choice, so less sure and the two
            // named. 642L: Turnip builds in 7 of 17, none with more than 4 reports, the phone's own in 1 of 5 (until 2026-12-28 its letter left it without this advice). 644: R2 in 6 of 10 (2 phones)
            boolean few = n == 640 || n == 642;
            if (n >= 640) return new Advice(false, legacy ? "Turnip 27.0.0-R2 (included)" : "Turnip 27.0.0-R2 (StevenMXZ)", legacy ? "Turnip 27.0.0-R2 (incluido)" : "Turnip 27.0.0-R2 (StevenMXZ)",
                    "The own drivers of Adreno 640 to 660 phones lack features games need (placed memory maps); Turnip has them."
                            // to #4031, 650: 27.0.0-R2 works in 18 of 27 (13 phones), R4-patched in 13 of 23 (9, on each of them in some game), T31v2 in 10 of 25 (9), T30 in 1 of 9 (9).
                            // So there the advice is R2 itself: another Turnip 27.0 is not taken for it
                            + (n == 650 ? " In our players' reports from Adreno 650 phones, this one gave the best results; newer ones failed more." : ""),
                    "Los drivers propios de las Adreno 640 a 660 no tienen funciones que los juegos necesitan (mapas de memoria fijos); Turnip sí."
                            + (n == 650 ? " En los reportes de jugadores con Adreno 650, este dio los mejores resultados; los más nuevos fallaron más." : ""),
                    n == 640 ? "If a game fails, try another one for that game: Mr. Purple T31v2 or Turnip v27.0.0-R4-patched. Both did well in the few reports we have."
                            : n == 650 ? (legacy ? "If a game fails, try Turnip v27.0.0-R4-patched for that game."
                                    : "If a game fails, try Turnip v27.0.0-R4-patched for that game. Older Android or a phone that cannot start games: the Legacy APK, which brings Turnip.")
                            : legacy ? null : "Older Android or a phone that cannot start games: the Legacy APK, which brings Turnip.",
                    n == 640 ? "Si un juego falla, prueba otro para ese juego: Mr. Purple T31v2 o Turnip v27.0.0-R4-patched. A los dos les fue bien en los pocos reportes que tenemos."
                            : n == 650 ? (legacy ? "Si un juego falla, prueba Turnip v27.0.0-R4-patched para ese juego."
                                    : "Si un juego falla, prueba Turnip v27.0.0-R4-patched para ese juego. Android antiguo o un teléfono que no inicia juegos: la APK Legacy, que trae Turnip.")
                            : legacy ? null : "Android antiguo o un teléfono que no inicia juegos: la APK Legacy, que trae Turnip.", few ? LOW : MEDIUM, STEVEN, n == 650 ? R2 : null);
            // a user report (2026-12, Adreno 610, OPPO CPH2363): Mr. Purple EOL-24.3.4 says Vulkan 1.0 there, with no timeline semaphores, dynamic rendering or
            // texture tables, so every game fails its start-up check; a Turnip 27.0 build gave a picture. On 2026-12-28, 610 to 620: 27.0.0-R2 works in 8 of 21 (14 phones), T31v2 in 6 of 23 (17)
            if (n >= 600) return new Advice(false, legacy ? "Turnip 27.0.0-R2 (included)" : "Turnip 27.0 (such as Mr. Purple T31)", legacy ? "Turnip 27.0.0-R2 (incluido)" : "Turnip 27.0 (como Mr. Purple T31)",
                    "Adreno " + n + " is an entry-level GPU for Switch games: a Turnip 27.0 build is the only way most start, and most run slowly. Older Turnip (24.x, such as EOL-24.3.4) reports only Vulkan 1.0 here and games do not start.",
                    "La Adreno " + n + " es una GPU de gama baja para los juegos de Switch: un Turnip 27.0 es la única forma de que la mayoría inicie, y la mayoría va lenta. Los Turnip anteriores (24.x, como EOL-24.3.4) solo dan Vulkan 1.0 aquí y los juegos no inician.",
                    legacy ? "Also: Mr. Purple T31." : "The Legacy APK brings Turnip 27.0 and lighter memory settings.",
                    legacy ? "También: Mr. Purple T31." : "La APK Legacy trae Turnip 27.0 y ajustes de memoria más ligeros.", MEDIUM, PURPLE);
            return systemOnly("Adreno " + n);
        }
        boolean maliApk = "mali".equals(flavor);
        // 3DECKER-NX: Google Pixel 10 and 11 (PowerVR DXT, CXTP), B-Series phones. On 2026-12-28 the phone's own works in 1 of 6 (5 phones; 4 with a wrong picture); the one is a Pixel 11's
        if (powervr(gpu)) return maliApk
                ? new Advice(true, "System driver", "Driver del sistema",
                    "PowerVR GPUs (Imagination, as in the Google Pixel 10) have only the phone's own driver: no custom driver is made for them. This APK runs games there without placed memory maps, in its copy mode. There are only a few reports from PowerVR phones, and most of them say the picture is wrong: a report with its log helps.",
                    "Las GPU PowerVR (Imagination, como en el Google Pixel 10) solo tienen el driver del propio teléfono: no hay drivers personalizados para ellas. Esta APK corre los juegos ahí sin mapas de memoria fijos, en su modo de copia. Solo hay unos pocos reportes de teléfonos con PowerVR, y la mayoría dice que la imagen se ve mal: un reporte con su registro ayuda.",
                    "Switch 2 games are not available on this GPU.", "Los juegos de Switch 2 no están disponibles en esta GPU.", LOW, null)
                : new Advice(true, "System driver", "Driver del sistema",
                    "PowerVR GPUs (Imagination, as in the Google Pixel 10) have only the phone's own driver: no custom driver is made for them. Use the Mali APK: it is made for GPUs other than Adreno and runs games without placed memory maps.",
                    "Las GPU PowerVR (Imagination, como en el Google Pixel 10) solo tienen el driver del propio teléfono: no hay drivers personalizados para ellas. Usa la APK Mali: está hecha para GPU que no son Adreno y corre los juegos sin mapas de memoria fijos.",
                    "Switch 2 games are not available on this GPU.", "Los juegos de Switch 2 no están disponibles en esta GPU.", LOW, null);
        if (g.contains("mali") || g.contains("immortalis")) {
            // the GPUs where a driver other than the phone's own works in games of 2 phones or more (on 2026-12-28: G57 9 of 42, G615 17 of 70, G68 9 of 28, G715 2 of 3, G720 24 of 47, G925 5 of 12),
            // and the G710 (2 of 3, one phone). The G52 and G610 have 1 of 11 and 1 of 9, the G1 and G77 none. The phone's own: G57 9 of 53, G615 16 of 55, G68 0 of 9, G720 13 of 31, G925 6 of 16
            boolean panvk = Pattern.compile("(?i)g(68|615|710|715|720|925)\\b").matcher(g).find();
            boolean g57 = Pattern.compile("(?i)g57\\b").matcher(g).find();   // FristOneRR's v4.0.1 works there in 5 of 10 (8 phones), faux123's builds in 2 of 18
            boolean ten = sdk < 30;   // FristOneRR's and JimVulkan's builds need Android 11 (DriverAbi)
            return new Advice(true, "System driver", "Driver del sistema",
                    maliApk ? "Mali and Immortalis GPUs: start with the phone's own driver, and keep the phone's system updates current. Switch 2 games need an Adreno GPU."
                            : "Mali and Immortalis GPUs (Google Tensor in the Pixel 6 to 9 too): use the Mali APK, it is made for this GPU, and start with the phone's own driver. Switch 2 games need an Adreno GPU.",
                    maliApk ? "GPU Mali e Immortalis: empieza con el driver del propio teléfono y mantén al día las actualizaciones del sistema. Los juegos de Switch 2 necesitan una GPU Adreno."
                            : "GPU Mali e Immortalis (también Google Tensor en los Pixel 6 a 9): usa la APK Mali, está hecha para esta GPU, y empieza con el driver del propio teléfono. Los juegos de Switch 2 necesitan una GPU Adreno.",
                    ten ? "Many PanVK drivers cannot load on Android 10. You can try zenithblue's Mesa PanVK driver, and go back to the system driver if it goes worse."
                            : panvk ? "If a game does not start or looks wrong: a PanVK driver (faux123's, in the downloads). Players sent reports of games that work with one on Mali-G68, G615, G710, G715, G720 and G925; many other games still fail. If it goes worse, go back to the system driver."
                            : g57 ? "If a game does not start or looks wrong: FristOneRR's PanVK driver, in the downloads. In the few reports we have from Mali-G57 phones it did better than other PanVK drivers; many games still fail. If it goes worse, go back to the system driver."
                            : "Almost no player has told us that a custom driver helps this GPU. You can try a PanVK driver, and go back to the system driver if it goes worse.",
                    ten ? "Muchos drivers PanVK no cargan en Android 10. Puedes probar el driver Mesa PanVK de zenithblue y volver al driver del sistema si va peor."
                            : panvk ? "Si un juego no inicia o se ve mal: un driver PanVK (los de faux123, en las descargas). Hay reportes de jugadores con juegos que funcionan así en Mali-G68, G615, G710, G715, G720 y G925; muchos otros juegos siguen fallando. Si va peor, vuelve al driver del sistema."
                            : g57 ? "Si un juego no inicia o se ve mal: el driver PanVK de FristOneRR, en las descargas. En los pocos reportes que tenemos de Mali-G57 le fue mejor que a otros drivers PanVK; muchos juegos siguen fallando. Si va peor, vuelve al driver del sistema."
                            : "Casi ningún jugador nos ha dicho que un driver personalizado ayude a esta GPU. Puedes probar un driver PanVK y volver al driver del sistema si va peor.", MEDIUM, null);
        }
        // on 2026-12-28: RADV works in 32 of 52 (13 phones), the phone's own in 2 of 14 (11 phones). Its zip asks for Android 14 (minApi 34), and nobody here has run it: offered to test, never the default
        if (g.contains("xclipse")) return new Advice(true, "System driver", "Driver del sistema",
                "Samsung Xclipse: start with the phone's own driver. In our players' reports more games worked with RADV, a community driver, but it can also freeze the game, and this app has not tested it.",
                "Samsung Xclipse: empieza con el driver del propio teléfono. En los reportes de jugadores, más juegos funcionaron con RADV, un driver de la comunidad, pero también puede congelar el juego, y esta app no lo ha probado.",
                sdk >= 34 ? "To test, if a game fails: RADV for Samsung Xclipse, by JimVulkan. If it goes worse, go back to the system driver."
                        : "RADV for Samsung Xclipse needs Android 14 or newer.",
                sdk >= 34 ? "Para probar, si un juego falla: RADV para Samsung Xclipse, de JimVulkan. Si va peor, vuelve al driver del sistema."
                        : "RADV para Samsung Xclipse necesita Android 14 o más nuevo.", LOW, sdk >= 34 ? RADV : null);
        return systemOnly(gpu.trim());
    }

    /**
     * The advice when the phone's own driver lacks what every game needs (ApkFit.forPhone's "panvk-57", "panvk" and "panvk-10"): "start with the phone's own driver" is wrong there, no game
     * opens with it. null for any other answer. Reports read on 2027-01-01, the universal kind: JimVulkan's build works in 10 of 37, zenithblue's (the source named until then) in 1 of 33 (#4427).
     * Those counts are over every GPU, not only the phones that get this advice, and the players chose their games: hence low. On Android 10 zenithblue's is the one of the three whose library loads
     */
    public static Advice needed(String need) {
        boolean g57 = "panvk-57".equals(need), ten = "panvk-10".equals(need);
        if (!g57 && !ten && !"panvk".equals(need)) return null;
        String name = g57 ? "PanVK (FristOneRR)" : ten ? "Mesa PanVK (zenithblue)" : "PanVK for Mali (JimVulkan)";
        return new Advice(false, name, name,
                "This phone's own driver lacks functions that the app needs to draw, so Switch games do not open with it. This driver has them. Some games work with it and many others still fail.",
                "El driver propio de este teléfono no tiene funciones que la app necesita para dibujar, así que los juegos de Switch no abren con él. Este driver sí las tiene. Algunos juegos funcionan con él y muchos otros siguen fallando.",
                "If a game fails, try another PanVK driver for that game.", "Si un juego falla, prueba otro driver PanVK para ese juego.", LOW, g57 ? FRISTONERR : ten ? ZENITH : MALI_PANVK, g57 ? "FristOneRR" : ten ? "Mesa-PanVK" : "PanVK Mali");
    }

    /**
     * The same for "driver" too (an Adreno whose own driver cannot draw): where the table above starts with the phone's own driver and names a second choice to download, that second
     * choice, since the first opens no game here. null where the table names a driver already, or none at all (ApkFit.forPhone's "driver-none")
     */
    public static Advice needed(String need, String gpu, int sdk, String flavor) {
        int n = adreno(gpu);
        if (!"driver".equals(need) || n < 0 || sdk < 30) return needed(need);
        Advice first = advise(gpu, sdk, flavor);
        if (!first.system || first.repo == null) return null;
        String name = n == 810 ? "Turnip Gen8 V41 (StevenMXZ)" : "Turnip Gen8 (StevenMXZ)";
        return new Advice(false, name, name,
                "This phone's own driver lacks functions that the app needs to draw, so Switch games do not open with it. This driver has them. Some games work with it and many others still fail.",
                "El driver propio de este teléfono no tiene funciones que la app necesita para dibujar, así que los juegos de Switch no abren con él. Este driver sí las tiene. Algunos juegos funcionan con él y muchos otros siguen fallando.",
                "If a game fails, try another Turnip for that game.", "Si un juego falla, prueba otro Turnip para ese juego.", LOW, first.repo);
    }

    private static Advice systemOnly(String gpu) {
        return new Advice(true, "System driver", "Driver del sistema",
                "No custom driver is known to help " + gpu + " with this app.", "No se conoce un driver personalizado que ayude a " + gpu + " con esta app.",
                null, null, LOW, null);
    }

    /** Whether one of the drivers a game was played with here (SessionStats' names: "System" for the phone's own) is the advised one */
    public static boolean tried(Advice a, java.util.List<String> names) {
        for (String n : names) if (a.system ? n.startsWith("System") : fits(a, n)) return true;
        return false;
    }

    /** Whether the driver in use (its name, null for the phone's own) is the advised one; true with no advice */
    public static boolean advised(Advice a, String inUse) { return a == null || (a.system ? inUse == null : fits(a, inUse)); }

    /** Whether an installed driver's name fits the advice (a Turnip build for a Turnip advice) */
    public static boolean fits(Advice a, String driverName) {
        if (a == null || a.system || driverName == null) return false;
        if (FRISTONERR.equals(a.repo) || MALI_PANVK.equals(a.repo) || ZENITH.equals(a.repo)) return driverName.toLowerCase(Locale.ROOT).contains(a.build.toLowerCase(Locale.ROOT));   // needed
        if (!driverName.toLowerCase(Locale.ROOT).contains("turnip")) return false;
        if (driverName.toLowerCase(Locale.ROOT).startsWith("3decker-nx")) return false;   // the project's own test build (OwnDriver): never the recommended one by itself
        // the advice is that very build, not any Turnip (T31v2, the one for Switch 2 games)
        if (a.build != null) return Pattern.compile(Pattern.quote(a.build) + "(?!\\d)", Pattern.CASE_INSENSITIVE).matcher(driverName).find();
        // an advice for Turnip 27.0 is not met by an older Mesa (24.x, 25.x: EOL-24.3.4 says Vulkan 1.0 on an Adreno 610)
        return !a.en.contains("27.0") || !Pattern.compile("(?<![\\d.])2[0-5]\\.\\d").matcher(driverName).find();
    }
}
