package dev.nxnative.android;

/**
 * 3DECKER-NX: when the app speaks of 3decker-NX PC, the Windows program that prepares a game on a PC and sends it to the phone (tools/pc-app), and the page of its guide
 * (docs/pc, the site's /pc/). Pure Java: PcGuideJvmTest runs it; the window and the browser are PcTip's.
 * <p>
 * {@link #ANNOUNCED} is the one switch: while it is false nothing of it shows anywhere. Turn it on in the version whose release brings the program, once the program was tried
 * with a real game and a phone and the page is on the site.
 */
public final class PcGuide {
    private PcGuide() {}

    public static final boolean ANNOUNCED = false;

    /** The address as a player types it on the PC */
    static final String ADDRESS = "3decker.github.io/3decker-NX/pc";

    public static final String LINE = "Slow on this phone? Prepare it on your PC";
    public static final String WHY = "Opens in the browser the guide of 3decker-NX PC, a program for Windows. To read it on the PC: " + ADDRESS;

    /** The one-time window on Home: only for someone who prepares Switch games (keys are set), after the tutorial's window, and once */
    static boolean window(boolean announced, boolean setupDone, boolean hasKeys, boolean tutorialSeen, boolean seen) {
        return announced && setupDone && hasKeys && tutorialSeen && !seen;
    }

    /** The line where a game is prepared: while it still has to be, or is being, prepared; not on a game that is ready */
    public static boolean line(boolean announced, boolean ready, boolean building) { return announced && (building || !ready); }

    /** The guide is in Spanish and English; any other language opens the English one */
    static String url(String lang) { return "https://" + ADDRESS + "/?lang=" + ("es".equals(lang) ? "es" : "en"); }
}
