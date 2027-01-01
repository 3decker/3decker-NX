package dev.nxnative.android;

import android.content.Context;

import java.io.File;
import java.io.IOException;

/** 3DECKER-NX: the job being prepared for the app's own Home (its PrepareStrip, by reflection): the numbers PackService's notification shows, from the same Job */
public final class PrepareState {
    private PrepareState() {}

    /**
     * {name, state, reason, percent, seconds left (-1 unknown), games waiting after it, when it changed}. file and json: the job as PackService told it (MSG_STATE); both null: the
     * last one, read from its file (off the main thread). Null when there is none, or when this app version cannot prepare it
     */
    public static String[] of(Context c, String file, String json) {
        Job j;
        if (json != null) j = Job.of(new File(file == null ? "" : file), json);
        else {
            File f = Job.remembered(c);
            if (f == null || !f.isFile()) return null;
            try { j = Job.read(f); } catch (IOException e) { return null; }
        }
        if (j == null || Profile.missing(j.titleId(), j.name()) != null) return null;
        return new String[] {j.name(), j.state(), j.reason(), String.valueOf(Math.round(j.overall() * 100)), String.valueOf(j.shadersEta()),
                String.valueOf(PackService.queued(c).size()), String.valueOf(j.updated())};
    }
}
