package dev.nxnative.android;

import android.content.Context;

import java.io.File;

/** Where a game's cheats are kept in the app's own storage. The files and the checks are Cheats.java's */
final class CheatsUi {
    private CheatsUi() {}

    /** The game's cheats folder in the app's own storage: the merged file a start writes (DM_CHEATS) and imported/ with the player's files */
    static File folder(Context c, String titleId) { return new File(new File(c.getFilesDir(), "cheats"), titleId); }
}
