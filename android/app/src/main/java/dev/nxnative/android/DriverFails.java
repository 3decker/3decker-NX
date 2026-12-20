package dev.nxnative.android;

/** 3DECKER-NX: DriverGuard's count of a game's crashes in a row with one driver (stored per game as "<driver folder>\t<count>"), and when it offers the System driver.
 *  No Android classes, so the JVM test runs it */
final class DriverFails {
    private DriverFails() {}

    static final int OFFER_AFTER = 2;
    static final String FAILS = "driver_fails", KEPT = "driver_kept";

    /** The stored "<driver folder>\t<count>" after one more crash with this driver: the count goes on with the same driver, else starts at 1 (pure) */
    static String bump(String stored, String driver) {
        int n = 0;
        if (stored != null) {
            int t = stored.lastIndexOf('\t');
            if (t > 0 && stored.substring(0, t).equals(driver)) {
                try { n = Integer.parseInt(stored.substring(t + 1)); } catch (NumberFormatException ignored) { n = 0; }
            }
        }
        return driver + "\t" + (n + 1);
    }

    static int count(String stored) {
        int t = stored == null ? -1 : stored.lastIndexOf('\t');
        try { return t < 0 ? 0 : Integer.parseInt(stored.substring(t + 1)); } catch (NumberFormatException e) { return 0; }
    }

    /** Whether to ask about a game's driver after this crash: the count reached OFFER_AFTER and the player did not keep this driver for the game (pure) */
    static boolean offer(int crashesInARow, String kept, String driver) { return crashesInARow >= OFFER_AFTER && !driver.equals(kept); }
}
