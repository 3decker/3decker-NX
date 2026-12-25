package dev.nxnative.android;

/**
 * 3DECKER-NX: the in-game notice for a save not written, as Switch 1's SaveNotice (upstream ad8502790; pure Java). When a save commit is refused or a save mounts read-only
 * (hle_fs.c front_save_failed: a full storage, a folder the app may not write), the host tells the launcher once a run with the errno (front_android.c, nxlaunch.c)
 * and GameActivity shows this text. The last committed save is unchanged in every case.
 */
final class SaveNotice {
    private SaveNotice() {}

    /** The notice for errno err, in the app's language (Words) */
    static String text(int err) {
        switch (err) {
            case 28: case 122:   // ENOSPC, EDQUOT
                return Words.s("game_save_failed_full", "Could not save: the phone's storage is full. Free some storage space; your last save is kept.");
            case 1: case 13:     // EPERM, EACCES
                return Words.s("game_save_failed_denied", "Could not save: the app is not allowed to write to the save folder. Your last save is kept.");
            case 30:             // EROFS
                return Words.s("game_save_failed_read_only", "Could not save: the storage is read-only. Your last save is kept.");
            default:
                return Words.s("game_save_failed_other", "Could not save: a storage error (errno %1$d). Your last save is kept.", err);
        }
    }
}
