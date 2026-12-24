// 3DECKER-NX: MissingUpdate on the JVM (peanuts/tests/test_missing_update.py); prints "ok <n>" or throws
package dev.peanuts.ui;

import java.util.Set;

public final class MissingUpdateJvmTest {
    private static int n;

    private static void yes(boolean b, String what) { n++; if (!b) throw new AssertionError(what); }

    public static void main(String[] a) {
        String outlast = "01008D4007A1E000";
        yes(MissingUpdate.version(outlast, 0) == 65536 && MissingUpdate.version(outlast.toLowerCase(java.util.Locale.ROOT), 0) == 65536, "its v0 row is the update's");
        yes(MissingUpdate.version(outlast, 131072) == 131072 && MissingUpdate.version("0100000000010000", 0) == 0 && MissingUpdate.version(null, 0) == 0, "any other row is its own");
        // the card
        yes(MissingUpdate.missing(Set.of(65536L), 0, -1, 65536), "a base game that needs its update");
        yes(MissingUpdate.missing(Set.of(131072L), 0, 65536, 131072), "an older update");
        yes(!MissingUpdate.missing(Set.of(65536L), 0, 65536, 65536), "the update is there");
        yes(!MissingUpdate.missing(Set.of(0L, 65536L), 0, -1, 65536), "a base game the app knows");
        yes(!MissingUpdate.missing(Set.of(65536L), 0, 131072, 65536), "a newer update than the app knows is not a missing one");
        yes(!MissingUpdate.missing(Set.of(0L), 0, 65536, 0) && !MissingUpdate.missing(Set.of(), 0, -1, -1) && !MissingUpdate.missing(Set.of(65536L), -1, -1, 65536), "nothing to say");
        // what the build read
        String m = "This app supports version 1.0.1 of the game. Add that version.\nThese game files hold Outlast 2: Bundle 1.0.0, a version this app has not been tested with. It is tested with 1.0.1.";
        yes("1.0.0".equals(MissingUpdate.read(m)), "the version in the files");
        yes(MissingUpdate.read("These game files hold a version of Outlast this app has not been tested with.") == null && MissingUpdate.read(null) == null, "not read: not named");
        // the picked file
        yes(MissingUpdate.one(1, outlast, 65536, outlast) == MissingUpdate.Picked.UPDATE, "the update");
        yes(MissingUpdate.one(0, outlast, 0, outlast) == MissingUpdate.Picked.BASE, "the base game is no update v0");
        yes(MissingUpdate.one(1, outlast, 0, outlast) == MissingUpdate.Picked.UNREAD, "an update whose version was not read");
        yes(MissingUpdate.one(2, outlast, 0, outlast) == MissingUpdate.Picked.DLC && MissingUpdate.one(1, "0100000000010000", 65536, outlast) == MissingUpdate.Picked.OTHER_GAME, "a DLC, another game");
        yes(MissingUpdate.best(MissingUpdate.Picked.BASE, MissingUpdate.Picked.UPDATE) == MissingUpdate.Picked.UPDATE
                && MissingUpdate.best(null, MissingUpdate.Picked.DLC) == MissingUpdate.Picked.DLC, "a file with the game and its update is the update's");
        System.out.println("ok " + n);
    }
}
