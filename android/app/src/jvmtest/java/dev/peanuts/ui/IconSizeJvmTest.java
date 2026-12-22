package dev.peanuts.ui;

/** IconSize: the covers' decode scale and the cache's budget (IconCache) */
public final class IconSizeJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] a) {
        check(IconSize.sample(256, 256, 512) == 1, "a game's own icon: whole");
        check(IconSize.sample(512, 512, 512) == 1, "a picked cover: whole");
        check(IconSize.sample(1023, 1023, 512) == 1, "under twice: whole");
        check(IconSize.sample(1024, 1024, 512) == 2, "twice: half");
        check(IconSize.sample(4000, 3000, 512) == 4, "a photo: short side 750 at the least");
        check(IconSize.sample(3000, 600, 512) == 1, "a banner: short side decides");
        check(IconSize.sample(0, 0, 512) == 1 && IconSize.sample(100, 100, 0) == 1, "unknown: whole");
        check(IconSize.budgetKb(64L << 20) == 16 * 1024, "small heap: 16 MB");
        check(IconSize.budgetKb(512L << 20) == 64 * 1024, "large heap: an eighth");
        check(IconSize.budgetKb(4096L << 20) == 96 * 1024, "huge heap: 96 MB");
        System.out.println("ok");
    }
}
