package dev.nxnative.android;

/**
 * The in-game notice for a save not written (upstream ad8502790; pure Java). When a save commit is refused or a save mounts read-only (hle_fs.c front_save_failed:
 * a full storage, a folder the app may not write), the host tells the launcher once a run with the errno (front_android.c, nxlaunch.c) and GameActivity shows this
 * text. The last committed save is unchanged in every case.
 */
final class SaveNotice {
    private SaveNotice() {}

    /** The notice for errno err, in Spanish when es */
    static String text(int err, boolean es) {
        switch (err) {
            case 28: case 122:   // ENOSPC, EDQUOT
                return es ? "No se pudo guardar: el almacenamiento del teléfono está lleno. Libera espacio; tu último guardado se conserva."
                          : "Could not save: the phone's storage is full. Free some storage space; your last save is kept.";
            case 1: case 13:     // EPERM, EACCES
                return es ? "No se pudo guardar: la app no puede escribir en la carpeta de guardado. Tu último guardado se conserva."
                          : "Could not save: the app is not allowed to write to the save folder. Your last save is kept.";
            case 30:             // EROFS
                return es ? "No se pudo guardar: el almacenamiento es de solo lectura. Tu último guardado se conserva."
                          : "Could not save: the storage is read-only. Your last save is kept.";
            default:
                return es ? "No se pudo guardar: error de almacenamiento (errno " + err + "). Tu último guardado se conserva."
                          : "Could not save: a storage error (errno " + err + "). Your last save is kept.";
        }
    }
}
