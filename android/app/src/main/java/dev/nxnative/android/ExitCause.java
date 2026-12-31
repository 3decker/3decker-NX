package dev.nxnative.android;

/**
 * 3DECKER-NX: why a game closed, by who or what failed, for the notice (ExitWatch). Each one needs a definite sign: the crash's own address (LogDigest's fact line), a
 * line the host or the game wrote right before the end, or Android's exit reason. Without one it is UNKNOWN, and the notice says so. An end whose own sentence already
 * says why (a mod, missing files, an untested version…) is OTHER: no line. No Android classes (JVM test).
 */
enum ExitCause {
    DRIVER("Why: the GPU driver failed."),
    GAME("Why: an error in the game's own code."),
    PHONE_MEMORY("Why: the phone ran out of memory (RAM)."),
    APP_LIMIT("Why: the app went over the memory Android allows one app."),
    SPACE_32("Why: there is not enough 32-bit memory for this game on this phone."),
    GAME_MEMORY("Why: the memory the game has for itself is full."),
    APP_MEMORY("Why: the app could not get more memory."),
    APP("Why: an error in this app."),
    UNKNOWN("Why: we don't know. The log does not say enough."),
    OTHER("");

    /** 3DECKER-NX: the player chose Try anyway on a failed readiness check (the record's unfit=1) and the game ended for memory while on screen */
    boolean tooLittleMemory(java.util.Map<String, String> rec, boolean background) {
        return !background && "1".equals(rec.get("unfit")) && (this == PHONE_MEMORY || this == APP_LIMIT || this == APP_MEMORY);
    }

    final String line;
    ExitCause(String line) { this.line = line; }

    static final String GAME_MEMORY_TEXT = "The game asked for more memory and there was none left in the part it has for itself.";

    /** v, d: the log's verdict and digest (null without a log); st: the exit record's state; reason, desc: Android's (ExitNotice.NONE without one) */
    static ExitCause of(LogDigest.Verdict v, LogDigest d, String st, int reason, String desc) {
        boolean limit = ExitNotice.memoryLimiter(reason, desc), killed = ExitNotice.memoryKill(reason, desc);
        if (v == null || d == null) return "java".equals(st) || reason == ExitNotice.CRASH ? APP : limit ? APP_LIMIT : killed ? PHONE_MEMORY : UNKNOWN;
        switch (v.kind) {
            case "driver_lost": return DRIVER;
            case "java_crash": return APP;
            case "out_of_memory": return d.gameMemoryFull() ? GAME_MEMORY : limit ? APP_LIMIT : killed || "lmk-kill".equals(v.rule) ? PHONE_MEMORY : APP_MEMORY;
            case "crashed": case "host_fatal": case "host_error": break;
            default: return UNKNOWN;
        }
        if (d.gameMemoryFull()) return GAME_MEMORY;
        String id = v.error == null ? "" : v.error.id;
        if (id.equals("crash-try-anyway") || id.equals("crash")) return v.error.fact.matches("crash .* (?:pc=|pc=system\\S* lr=)driver:.*") ? DRIVER : UNKNOWN;
        switch (id) {
            case "crash-driver": case "crash-driver-left-out": case "vulkan-start": return DRIVER;
            case "crash-a32-heap-short": return SPACE_32;
            case "crash-game": case "crash-game-null": case "crash-game-unmapped": case "game-abort": case "game-break": return GAME;
            case "crash-host": case "crash-host-guest": return APP;
            case "not-supported": return v.kind.equals("host_fatal") ? APP : UNKNOWN;
            case "address-space": return APP_MEMORY;
            case "": case "crash-abort": case "crash-system": case "crash-game-jump": return UNKNOWN;
            default: return OTHER;
        }
    }

    /** The same from Android's tombstone (ExitWatch.nativeWhere: "thread …, fault …; lib+0x… lib+0x…"), for a crash without a CRASH line in the log: its first frame */
    static ExitCause tombstone(String where) {
        int at = where == null ? -1 : where.indexOf("; ");
        if (at < 0) return UNKNOWN;
        String frame = where.substring(at + 2).trim().split("\\s+")[0];
        return LogDigest.HOST_LIB.matcher(frame).find() ? APP : LogDigest.DRIVER_LIB.matcher(frame).find() ? DRIVER : UNKNOWN;
    }

    /** What the notice's button can open: none, the game's GPU driver, or its Memory setting */
    enum Fix { NONE, DRIVER, MEMORY }

    /**
     * The setting worth changing after this end, NONE when none can plausibly help. choice: the phone can use another driver than the one that ran; otherFamily: the
     * game's driver is made for another GPU family; level: the game's MemLevel; aligned: the log says the game takes its blocks where ROOM changes something;
     * maybeMemory: Android killed it without a reason, often for memory
     */
    Fix fix(boolean choice, boolean otherFamily, int level, boolean roomFits, boolean aligned, boolean maybeMemory) {
        switch (this) {
            case DRIVER: return choice ? Fix.DRIVER : Fix.NONE;
            case GAME: case UNKNOWN: if (otherFamily) return Fix.DRIVER; return this == UNKNOWN && maybeMemory && level != MemLevel.MOST ? Fix.MEMORY : Fix.NONE;
            case PHONE_MEMORY: case APP_LIMIT: case APP_MEMORY: return level != MemLevel.MOST ? Fix.MEMORY : Fix.NONE;
            case GAME_MEMORY: return aligned && roomFits && level != MemLevel.ROOM ? Fix.MEMORY : Fix.NONE;
            default: return Fix.NONE;
        }
    }
}
