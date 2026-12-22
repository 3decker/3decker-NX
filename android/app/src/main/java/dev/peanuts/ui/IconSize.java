package dev.peanuts.ui;

/** The numbers of the icon cache (IconCache): how far a picture is scaled down when it is decoded, and how much memory the cache keeps. Plain Java (IconSizeJvmTest) */
public final class IconSize {
    private IconSize() { }

    /**
     * The decoder's inSampleSize for a w × h picture shown at most max px: the largest power of two that still leaves its short side at least max px, so a
     * picture is never decoded smaller than it shows (a game's own 256 px icon, a 512 px cover picked in Game options: 1, decoded whole)
     */
    public static int sample(int w, int h, int max) {
        int s = 1;
        if (w <= 0 || h <= 0 || max <= 0) return s;
        int side = Math.min(w, h);
        while (side / (s * 2) >= max) s *= 2;
        return s;
    }

    /** The cache's size in KB for a heap of maxMemory bytes: an eighth, never below 16 MB nor above 96 MB (a 256 px icon is 256 KB: 64 to 384 icons) */
    public static int budgetKb(long maxMemory) {
        long kb = maxMemory / 1024 / 8;
        return (int) Math.max(16 * 1024, Math.min(96 * 1024, kb));
    }
}
