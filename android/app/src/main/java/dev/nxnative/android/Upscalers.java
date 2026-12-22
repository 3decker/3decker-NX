package dev.nxnative.android;

/**
 * 3DECKER-NX: the Upscaler's choices, once. Each row is one choice in the order the lists show it: its word (a game.tsv recommend row's value, Recommend.UPSCALERS,
 * and adb's set upscaler, dev.peanuts.ctl.Settings.UPSCALERS), its label (GameUpscaler.MODES: Game settings, Settings, the in-game panel) and its DM_VK_NDSR
 * value (GameUpscaler.NDSR: 3 nearest-neighbour blit, 1 bilinear blit, 2 FSR 1, 0 the game's network, 4 Qualcomm's SGSR 1).
 *
 * <p>The stored choice (ndsr_choice2, the main screen's and each game's) is the row's index, so a new choice goes at the end and no row moves. Before this
 * class the same order was written out in GameUpscaler and in ctl's Settings, matched only by position. No Android class here: the JVM tests drive it.
 */
public final class Upscalers {
    private Upscalers() {}

    private static final class Mode {
        final String word, label; final int ndsr;
        Mode(String word, String label, int ndsr) { this.word = word; this.label = label; this.ndsr = ndsr; }
    }

    private static final Mode[] ALL = {
            new Mode("nearest", "Nearest neighbor (fastest, blocky)", 3),
            new Mode("bilinear", "Bilinear (fastest, softest)", 1),
            new Mode("fsr1", "FSR 1 (sharp, fast; too bright on Qualcomm's driver in some games)", 2),
            new Mode("native", "Native (sharpest, slowest)", 0),
            new Mode("sgsr1", "SGSR 1 (sharp, fast, one pass)", 4),
    };

    /** The words, index for index with the stored choice */
    public static final String[] WORDS = new String[ALL.length];
    /** The labels the lists show, index for index with the stored choice */
    static final String[] LABELS = new String[ALL.length];
    /** Each choice's DM_VK_NDSR value */
    static final int[] NDSR = new int[ALL.length];
    static {
        for (int i = 0; i < ALL.length; i++) { WORDS[i] = ALL[i].word; LABELS[i] = ALL[i].label; NDSR[i] = ALL[i].ndsr; }
    }

    /** A word's stored choice, -1 for none */
    public static int index(String word) {
        for (int i = 0; i < WORDS.length; i++) if (WORDS[i].equals(word)) return i;
        return -1;
    }
}
