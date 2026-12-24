package dev.nxnative.android;

import android.app.Application;
import android.content.Context;
import android.util.Log;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;

/**
 * 3DECKER-NX: the GameCube / Triforce game settings this app adds to Dolphin's (android/gclib/assets/Sys/GameSettings), put in Dolphin's copied Sys folder. Dolphin copies
 * Sys out of the APK only when its own version changes, so a player who updates the app would never get a new one. Before the first copy there is no folder and nothing to
 * do: the APK's assets already hold ours. The player's own settings are elsewhere (the external dolphin/GameSettings) and win over these
 */
final class GcGameFixes {
    private GcGameFixes() {}

    private static final String[] FILES = {"GKPJ6E.ini", "GNLE82.ini"};

    static void atStart(Context c) {
        String p = Application.getProcessName();
        if (p == null || !p.endsWith(":gc")) return;
        File dir = new File(c.getFilesDir(), "dolphin/Sys/GameSettings");
        if (!dir.isDirectory()) return;
        for (String n : FILES) {
            File tmp = new File(dir, n + ".tmp");
            try (InputStream in = c.getAssets().open("Sys/GameSettings/" + n)) {
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                for (int k; (k = in.read(buf)) > 0; ) b.write(buf, 0, k);
                byte[] ours = b.toByteArray();
                File f = new File(dir, n);
                if (f.isFile() && f.length() == ours.length && Arrays.equals(Files.readAllBytes(f.toPath()), ours)) continue;
                Files.write(tmp.toPath(), ours);
                Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING);
            } catch (Exception e) {
                tmp.delete();
                Log.w("3decker-nx", "game settings " + n + ": " + e);   // the game still opens, with Dolphin's own settings
            }
        }
    }
}
