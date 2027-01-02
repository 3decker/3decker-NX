package dev.nxnative.android;

import java.util.Arrays;

/**
 * 3DECKER-NX: the decisions of Run at 30 fps (Fps30), with no Android in them: what 30 fps is in a game, when the setting for every game acts, and what to do when the
 * phone does not reach it. A limit holds a game's frames back; a game that steps by the time that passed keeps its speed, one that counts frames goes into slow motion.
 */
final class Fps30Plan {
    /** Frame rate cap offers 30 and the profile says the speed is right there: that cap does the work */
    static final int CAP = 1;
    /** Frame rate cap offers 30, whose speed nobody has checked */
    static final int CAP_OPEN = 2;
    /** No 30 in the list; the game is known to keep its speed: the host's limiter */
    static final int KEEPS = 3;
    /** The same, not known: only when the player turns it on in the game's page */
    static final int UNKNOWN = 4;
    /** The same, known to count frames: slow motion at 30 */
    static final int SLOW = 5;
    /** Frame rate cap offers 30, known to be slow motion: the player's own pick in that list, nothing here */
    static final int CAP_SLOW = 6;

    /** The setting for every game: OFF (the default), KNOWN (games known to keep their speed), EVERY (also those whose speed is not known; never the known slow ones) */
    static final int OFF = 0, KNOWN = 1, EVERY = 2;

    private Fps30Plan() {}

    /** offers30: whether the game's Frame rate cap list has 30 on this phone; fullSpeed: Full game speed is on (fps_decouple) */
    static int kind(Profile p, boolean offers30, boolean fullSpeed) {
        String known = p == null ? "" : p.speed30;
        if (!offers30) return known.equals("keeps") ? KEEPS : known.equals("slow") ? SLOW : UNKNOWN;
        return known.equals("slow") ? CAP_SLOW : p != null && capKeeps(p, fullSpeed) ? CAP : CAP_OPEN;
    }

    private static boolean capKeeps(Profile p, boolean fullSpeed) {
        if (p.speed30.equals("keeps")) return true;
        if (!FrameRateCaps.limited(p)) return p.fpsTarget > 0 || p.steps || p.fpsLocks.contains(",nrs_");   // the game's own engine is told the rate (its step goes with it), or its own 30 fps form (Mortal Kombat)
        if (p.presentOnly) return false;   // fps_limit_present: paced only, its speed per cap not measured
        if (p.decoupled) return fullSpeed;
        return p.steps || p.elapsedFrameStep || p.fpsLimit == 30 || p.fpsLimitMin == 30 || Arrays.asList(p.fpsModes.split(",")).contains("30");   // the profile names 30
    }

    /** The speed at 30 is known to be right */
    static boolean sure(int kind) { return kind == CAP || kind == KEEPS; }
    /** Nobody has checked the speed at 30: the first time says how to turn it off */
    static boolean unknown(int kind) { return kind == CAP_OPEN || kind == UNKNOWN; }
    /** Whether the setting for every game acts on a game with no choice of its own */
    static boolean acts(int kind, int every) { return every >= KNOWN && sure(kind) || every == EVERY && unknown(kind); }
    /** The stored pair (fps30, fps30_all) as the setting: fps30 alone is what it meant when it was the only one, games known to keep their speed */
    static int every(boolean fps30, boolean all) { return !fps30 ? OFF : all ? EVERY : KNOWN; }
    /** The setting for every game in a start for online or local play: slow motion there spoils it for the others too, so All games acts only where the speed is known */
    static int together(int every, boolean others) { return others && every == EVERY ? KNOWN : every; }
    /** Whether a start is for online or local play. coop: its last DM_COOP line (an armed Local start, Link Play, the player's own; null: none); ready: that line only lets
     *  the game's own local play find rooms (LocalStart.ready), so it counts once the game is in one; online: it goes online (PlayMode) */
    static boolean others(String coop, boolean ready, boolean online) {
        return online || coop != null && !coop.isEmpty() && !coop.equals("off") && !(ready && coop.startsWith("auto"));
    }
    /** Whether the game's page has its own switch: where Frame rate cap has no 30 (one place for 30 fps in every game) */
    static boolean row(int kind) { return kind == KEEPS || kind == UNKNOWN || kind == SLOW; }
    /** Whether the host's limiter holds this run at 30: the game's own choice (null: none), else the setting for every game where the player picked no cap */
    static boolean limiter(int kind, Boolean own, int every, boolean ownCap) { return row(kind) && (own != null ? own : acts(kind, every) && !ownCap); }
    /** Whether the game's cap starts at 30: by the setting for every game, or by the game's own switch, turned on before its first run told that its list has 30; a cap the player picked wins */
    static boolean cap(int kind, Boolean own, int every, boolean ownCap) { return !row(kind) && !ownCap && (own != null ? own : acts(kind, every)); }

    // ---- a game's memory (fps30_state@<title ID>) ----
    /** TRYING: turned on, no run of RAN_MS with it yet; RAN: one was; TOLD: the slow motion line was shown; OUT: it closed in its first
     *  RAN_MS with 30, so 30 stays off in it until the player turns it on there; TOLD_OTHERS: the line for online and local play was shown. Not the player's own choice (fps30@), which is never written for them */
    static final int TRYING = 1, RAN = 2, TOLD = 4, OUT = 8, TOLD_OTHERS = 16;
    /** Play with the limit after which the game counts as running with it */
    static final long RAN_MS = 90_000;
    /** A run starts (or 30 is turned on) with 30 on */
    static int starts(int s) { return (s & RAN) != 0 ? s : s | TRYING; }
    static int ran(int s) { return (s | RAN) & ~TRYING; }
    /** The player stopped it: not a game that closed */
    static int stopped(int s) { return s & ~TRYING; }
    /** At a new start: the last run with it ended before RAN_MS, and by a fault of the game (ExitNotice.fault), not by the player or for memory; so this one starts without */
    static boolean closed(int s, boolean fault) { return fault && (s & TRYING) != 0; }
    static int out(int s) { return (s | OUT) & ~TRYING; }
    static boolean isOut(int s) { return (s & OUT) != 0; }
    /** The player turned it on in the game */
    static int again(int s) { return s & ~(TRYING | OUT); }

    /** The limit the host would hold in a run that starts without Run at 30 fps: the last DM_FPS_LIMIT of its start lines, else the profile's own (0: none) */
    static int startLimit(java.util.List<String> env, int profileLimit) {
        int v = profileLimit;
        for (String l : env) if (l.startsWith("DM_FPS_LIMIT=")) v = Integer.parseInt(l.substring("DM_FPS_LIMIT=".length()));
        return v;
    }

    /**
     * Whether the phone reaches the 30 it was given. A limit can make a phone slower: with less to do its processor clock drops, and Mario Kart World on a hot phone
     * went from 30 and more to 23 (seven runs, 2.1.0). So a median under 95 % of 30 for a minute takes the limit off for a moment, puts it back, and compares: faster
     * without it and under again with it, twice the same answer, and it stays off for this run. Not faster without it: the phone is too slow for 30 here; the limit
     * stays and the player is told once. One reading a second, only while the game plays.
     */
    static final class Watch {
        static final int NONE = 0, OFF = 1, ON = 2, STAY_OFF = 3, TOO_SLOW = 4;
        static final int WARM = 20, WINDOW = 60, SETTLE = 5, SHORT = 15;
        static final double ENOUGH = 30 * 0.95;
        private static final int HOLD = 0, FREE = 1, AGAIN = 2, DONE = 3;
        private final int[] got = new int[WINDOW];
        private int state = HOLD, skip = WARM, n, held, free;

        boolean lifted() { return state == FREE; }

        private double median(int count) {
            int[] a = Arrays.copyOf(got, count);
            Arrays.sort(a);
            return count % 2 == 1 ? a[count / 2] : (a[count / 2 - 1] + a[count / 2]) / 2.0;
        }
        private void go(int s, int wait) { state = s; skip = wait; n = 0; }

        /** fps: the game's frames in the last second (0: none yet, a start or a load). Returns what to do now */
        int tick(int fps) {
            if (state == DONE) return NONE;
            if (fps <= 0) { if (state == HOLD) n = 0; return NONE; }
            if (skip > 0) { skip--; return NONE; }
            got[n++] = fps;
            if (n < (state == HOLD ? WINDOW : SHORT)) return NONE;
            double m = median(n);
            if (state == HOLD) {
                n = 0;
                if (m >= ENOUGH) return NONE;
                held = (int) Math.round(m);
                go(FREE, SETTLE);
                return OFF;
            }
            if (state == FREE) { free = (int) Math.round(m); go(AGAIN, SETTLE); return ON; }
            if (m >= ENOUGH) { go(HOLD, 0); return NONE; }   // a load or a heavy scene that is over
            state = DONE;
            return free >= Math.max(held, (int) Math.round(m)) + 3 ? STAY_OFF : TOO_SLOW;
        }
        String said() { return held + " fps with the limit, " + free + " without"; }
    }
}
