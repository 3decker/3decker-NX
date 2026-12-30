package dev.nxnative.android;

import android.app.ActivityManager;
import android.content.Context;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * 3DECKER-NX: whether a job is being worked on, for a screen that is not bound to the service (Play's message, a game's Details, Import pack…). job.json says "running"
 * also after the packer was killed; the service writes the process that works on the job beside it ("pack-process": when it started and its pid, PackService), so the
 * job runs while that process does. The packer's process alone does not tell: it also builds shaders for a game (LayerService) or another game's job.
 */
final class JobAlive {
    private JobAlive() {}

    static boolean running(Context c, File jobDir) {
        ActivityManager am = c.getSystemService(ActivityManager.class);
        java.util.List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l == null) return false;
        String record = record(jobDir);
        for (ActivityManager.RunningAppProcessInfo p : l) if (wrote(record, p.pid, p.processName)) return true;
        return false;
    }

    static String record(File jobDir) {
        try {
            return new String(Files.readAllBytes(new File(jobDir, "pack-process").toPath()), StandardCharsets.US_ASCII);
        } catch (IOException e) {
            return "";   // never started by this app version, or its folder is gone
        }
    }

    /** Whether the process with this pid and name is the packer that wrote the record (inside 3decker-NX its name ends with _s2) */
    static boolean wrote(String record, int pid, String process) {
        return pid > 0 && process != null && (process.endsWith(":pack") || process.endsWith(":pack_s2")) && record.trim().endsWith(" " + pid);
    }
}
