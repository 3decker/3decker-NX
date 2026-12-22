package dev.peanuts;

/**
 * The app's logcat tags, one per part. The strings stay as they are: players' shared logs, the build log bundle (BuildLogShare.TAGS keeps the lines of
 * PEANUTS) and the test pages' logcat filters (peanuts-docs/development/android/TESTING.md: {@code nxnative:V}, CONTROL.md, PACK-UPGRADE.md) look for them.
 * A class with lines of its own may use a narrower tag of its part (peanuts.build, peanuts-online, nxupdate, nxpack, ...); a new class takes its part's
 * tag from here instead of spelling it.
 */
public final class LogTags {
    private LogTags() {}

    /** Upstream's launcher and the game's process (dev.nxnative.android); the native launcher's lines too (nxlaunch.c TAG) */
    public static final String NXNATIVE = "nxnative";
    /** The fork's layer (dev.peanuts): the library, settings, the in-game menus, builds, mods; the host's peanuts lines too (dm/peanuts) */
    public static final String PEANUTS = "peanuts";
    /** The parts 3decker-NX added in dev.nxnative.android: the other consoles (Switch 2, Dolphin, Azahar), automatic backups, history, heat */
    public static final String APP = "3decker-NX";
}
