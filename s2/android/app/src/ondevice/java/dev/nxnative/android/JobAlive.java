package dev.nxnative.android;

import android.content.Context;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/**
 * 3DECKER-NX: whether a job is being worked on, for a screen that is not bound to the service (Play's message, a game's Details, Import pack…). job.json says "running"
 * also after the packer was killed, and a process number does not tell either: Android gives a dead packer's number to a later process, and the packer's process also builds
 * shaders for a game (LayerService) or another game's job. So the service holds a file lock of the job while it works on it (PackService.work): Linux drops the lock when
 * the process ends, however it ends. Any doubt says "stopped", which offers Resume.
 */
final class JobAlive {
    private JobAlive() {}

    /** One file for each job, in the app's own storage and never deleted: a lock in the job's folder would be lost with "Delete working files" */
    static File file(File root, File jobDir) {
        String path;
        try { path = jobDir.getCanonicalPath(); } catch (IOException e) { path = jobDir.getAbsolutePath(); }
        return new File(root, java.util.UUID.nameUUIDFromBytes(path.getBytes(StandardCharsets.UTF_8)).toString());
    }

    private static File file(Context c, File jobDir) { return file(new File(c.getNoBackupFilesDir(), "prepare-work"), jobDir); }

    /** The packer works on the job from now until this is closed; null when the lock cannot be had (the work goes on, and the other screens offer Resume) */
    static SaveStore.Lock hold(Context c, File jobDir) {
        try {
            for (int i = 0; i < 40; i++) {   // a screen that asks at this moment holds it for an instant
                SaveStore.Lock l = SaveStore.tryLock(file(c, jobDir));
                if (l != null) return l;
                Thread.sleep(50);
            }
        } catch (IOException e) {
            android.util.Log.w("nxpack", "job lock", e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return null;
    }

    static boolean running(Context c, File jobDir) {
        try (SaveStore.Lock l = SaveStore.tryLock(file(c, jobDir))) {
            return l == null;
        } catch (IOException e) {
            return false;
        }
    }
}
