package dev.nxnative.android;

/**
 * 3DECKER-NX: how many of All consoles' rows are built at once (AllGamesActivity.render): the rows down to the bottom of the screen where the page is
 * scrolled now, and two more; the others a few at a frame after, so a render does not build hundreds of tiles in one go. Plain Java (AllGamesGridJvmTest)
 */
final class AllGamesGrid {
    /** Rows built in each frame after the first ones */
    static final int ROWS_PER_FRAME = 2;

    private AllGamesGrid() { }

    /**
     * The rows built at once: enough to cover the screen (screenPx high) below the scroll position scrolledPx, rows taken at their least height minRowPx
     * (a square tile and its name; more rows than show, never fewer), and two more. Never above rows
     */
    static int firstRows(int rows, int screenPx, int scrolledPx, int minRowPx) {
        if (rows <= 0) return 0;
        if (minRowPx <= 0) return rows;
        long need = ((long) Math.max(0, scrolledPx) + Math.max(0, screenPx)) / minRowPx + 2;
        return (int) Math.min(rows, need);
    }
}
