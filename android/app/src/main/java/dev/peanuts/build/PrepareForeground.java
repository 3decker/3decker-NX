package dev.peanuts.build;

/**
 * 3DECKER-NX: the foreground service type a preparation runs under. Android 15 and later stop a dataSync service after 6 hours a day, whatever it does, and a large game's preparation on a
 * slow phone takes longer: it stayed paused until the player opened the app. specialUse (Android 14 and later, with its own permission and a declared reason) has no such limit. After klark231's
 * c1c84d9e (GPL-3.0). No Android class here, so the JVM test runs it.
 */
public final class PrepareForeground {
    private PrepareForeground() {}

    /** ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC and FOREGROUND_SERVICE_TYPE_SPECIAL_USE (API 34) */
    public static final int DATA_SYNC = 1, SPECIAL_USE = 1 << 30;

    public interface Start { void with(int type); }

    /** The type asked for first. Android 13 and older know no specialUse and have no daily limit */
    public static int type(int sdk) { return sdk >= 34 ? SPECIAL_USE : DATA_SYNC; }

    /**
     * Starts the foreground with that type; where Android refuses it, with dataSync, as before. Returns null, or why specialUse was refused (for the log). Both refused (a start from the
     * background): throws, and the caller pauses the job as it did
     */
    public static RuntimeException start(int sdk, Start s) {
        int t = type(sdk);
        if (t == DATA_SYNC) { s.with(t); return null; }
        try { s.with(t); return null; }
        catch (RuntimeException refused) {
            try { s.with(DATA_SYNC); }
            catch (RuntimeException e) { e.addSuppressed(refused); throw e; }
            return refused;
        }
    }
}
