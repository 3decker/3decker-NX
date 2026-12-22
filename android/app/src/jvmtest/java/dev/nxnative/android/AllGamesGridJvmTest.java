package dev.nxnative.android;

/** AllGamesGrid: All consoles builds the rows that show (and where the page is scrolled) at once, the others a few at a frame */
public final class AllGamesGridJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] a) {
        check(AllGamesGrid.firstRows(0, 2000, 0, 400) == 0, "no games: no rows");
        check(AllGamesGrid.firstRows(100, 2000, 0, 400) == 7, "top of the page: the screen's 5 rows and two more");
        check(AllGamesGrid.firstRows(3, 2000, 0, 400) == 3, "never more than there are");
        check(AllGamesGrid.firstRows(100, 2000, 8000, 400) == 27, "scrolled down: down to the bottom of the screen there");
        check(AllGamesGrid.firstRows(100, 2000, -50, 400) == 7, "overscroll counts as the top");
        check(AllGamesGrid.firstRows(100, 2000, 0, 0) == 100, "unknown row height: all");
        check(AllGamesGrid.ROWS_PER_FRAME >= 1, "rows per frame");
        System.out.println("ok");
    }
}
