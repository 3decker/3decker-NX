package dev.nxnative.android;

/**
 * 3DECKER-NX: whether what a look of Home finds (TvFocus, twice a second) means that a game ended. Android makes a game's process only after Home has asked for the game,
 * so a look in between finds none while the game is on its way; taken for an end, that put Home over the game (seen on an AYN Thor, 9 ms after the start: no picture came).
 * A game Home started counts from when its own run is on record (ExitWatch), or when a game that runs already took the start. A start that leaves no process for NONE looks in a
 * row came to nothing (it ended before its record, or the record cannot be used: the phone's clock was moved, no room to write it): that is an end too.
 * Plain Java, so the rule is tested on the JVM (GameEndJvmTest).
 */
final class GameEnd {
    static final int NONE = 20;   // looks, about 10 s: Android makes a game's process well before that

    private boolean ran;        // a game ran at the last look
    private long asked = -1;    // when Home started a game whose run is not on record yet (System.currentTimeMillis), -1: none
    private int none;           // the looks in a row since then that found no process

    void starting(long now) { ran = false; asked = now; none = 0; }

    /** Home started a game whose run is not on record yet: the next look needs the record */
    boolean waiting() { return asked >= 0; }

    void forget() { ran = false; asked = -1; }

    /**
     * One look; true once for each game that ended.
     * @param runs  a game's process is there
     * @param began when the last recorded run began, -1 without a record. Read the record before runs: the other way round, a game that starts between the two reads ended
     * @param state that run's state in the record, null without one
     */
    boolean look(boolean runs, long began, String state) {
        if (asked >= 0) {
            // The run before is on record still. Its process counts while the record says it goes on: GameActivity is singleTask, so the running game took this start.
            // One that stopped (Stop, Restart, a collection's next program) is only on its way out
            if (began < asked && (!runs || state != null && !state.equals("running"))) {
                none = runs ? 0 : none + 1;
                if (none < NONE) return false;
            }
            asked = -1;
            ran = true;
        }
        boolean ended = ran && !runs;
        ran = runs;
        return ended;
    }
}
