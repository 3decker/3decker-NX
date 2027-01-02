package dev.peanuts.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.widget.ProgressBar;

import java.io.File;
import java.io.IOException;

import dev.peanuts.PeanutsPrefs;
import dev.peanuts.build.BuildPipeline;
import dev.peanuts.build.DirectCheck;
import dev.peanuts.build.NspDirect;
import dev.peanuts.build.Reimport;

/**
 * 3DECKER-NX: Check data on a direct NSP/XCI game's Base card (DirectCheck): asks, reads with a Stop, and says what it found. The answer stays on the phone. The check
 * ends with the game's page; a turned or folded phone is the same page
 */
public final class DirectCheckUi {
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static Check now;   // null: none runs. The main thread's

    private DirectCheckUi() {}

    /** What is known of the data: of a direct game, or (m null) of the file a direct build would read */
    static int known(Activity a, NspDirect.Manifest m, File f) {
        if (m != null) return DirectCheck.known(m, PeanutsPrefs.directChecked(a, m.dir), x -> PeanutsPrefs.importFailed(a, x));
        return DirectCheck.mark(f).equals(PeanutsPrefs.importFailed(a, f)) ? DirectCheck.CHANGED : DirectCheck.NOT_YET;
    }

    /** The card's line for it */
    static String line(int s) {
        return s == DirectCheck.GOOD ? "Data checked" : s == DirectCheck.CHANGED ? "Its data does not match its checksums" : s == DirectCheck.NO_SUMS ? "Data that cannot be checked" : "Data not checked";
    }

    static void ask(Activity a, File dir, String titleId, String name) {
        NspDirect.Manifest m;
        try { m = NspDirect.read(dir); } catch (IOException e) { return; }
        if (now != null || BuildPipeline.busy()) {
            new Sheet(a).setTitle("Check data").setMessage("The app is reading game files now. Check this game when it has finished.").setPositiveButton("OK", null).show();
            return;
        }
        new Sheet(a).setTitle("Check data")
                .setMessage(Lang.format(a, "The app plays these files without checking their data first. This check reads the whole game once ({}) and compares it with the checksums inside it.",
                        Reimport.size(m.referencedBytes())) + " " + Lang.any(a, "It can take several minutes. It changes nothing, and you can stop it."))
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Check", (d, w) -> start(a, m, titleId, name)).show();
    }

    private static void start(Activity a, NspDirect.Manifest m, String titleId, String name) {
        if (now != null) return;
        try { DirectCheck.stop(false); } catch (LinkageError e) { return; }   // an app without the importer makes no direct game
        Check c = now = new Check(titleId, name);
        c.show(a);
        Context app = a.getApplicationContext();
        new Thread(() -> {
            int[] last = {-1};
            DirectCheck.Result r = DirectCheck.run(m, PeanutsPrefs.keysFile(app), k -> {
                if (k == last[0]) return;
                last[0] = k;
                UI.post(() -> c.at(k));
            });
            String keep = DirectCheck.keep(m, r);
            if (keep != null) PeanutsPrefs.directChecked(app, m.dir, keep);
            if (r.state == DirectCheck.GOOD) for (File f : DirectCheck.files(m)) PeanutsPrefs.importFailed(app, f, null);   // an import's bad end no longer counts
            UI.post(() -> {
                now = null;
                Activity on = c.a;
                c.hide();
                if (c.stopped || r.state == DirectCheck.STOPPED || on == null || on.isFinishing() || on.isDestroyed()) return;
                GameSheet.closeIfOpen(titleId);   // the page as it is now: a turn of the phone made it anew
                PUi.explain(on, "Check data", words(on, r, name), r.why).setPositiveButton("OK", null).show();
            });
        }, "peanuts-direct-check").start();
    }

    /** MainActivity drew a page: the game's whose page it is, null for any other. Another page than the checked game's ends the check; the same one in an activity made anew
     *  (a fold, a new theme) gets the sheet with its Stop back */
    public static void page(Activity a, String titleId) {
        Check c = now;
        if (c == null || c.stopped) return;
        if (!c.titleId.equalsIgnoreCase(titleId)) c.stop();
        else if (c.a != a) c.show(a);
    }

    /** MainActivity goes: for good, and the check with it, or to be made anew at once, and page() takes the check over */
    public static void gone(Activity a, boolean again) {
        Check c = now;
        if (c == null || c.a != a) return;
        if (!again) c.stop();
        c.hide();
    }

    /** The check that runs, and its sheet. The main thread's */
    private static final class Check {
        final String titleId, name;
        Activity a;
        private AlertDialog wait;
        private ProgressBar bar;
        private int percent;
        boolean stopped;

        Check(String titleId, String name) { this.titleId = titleId; this.name = name; }

        void show(Activity on) {
            hide();
            a = on;
            Sheet.Body box = new Sheet.Body(on);
            box.text(Lang.format(on, "Checking {}…", name));
            bar = PUi.progress(on);
            bar.setMax(100);
            bar.setProgress(percent);
            box.group(bar);
            wait = PUi.sheet(on, "Check data", box).setCancelable(false).setNegativeButton("Stop", (d, w) -> stop()).create();
            wait.show();
        }

        void at(int k) { percent = k; if (bar != null) bar.setProgress(k); }

        void stop() { stopped = true; DirectCheck.stop(true); hide(); }

        void hide() {
            AlertDialog d = wait;
            wait = null; bar = null; a = null;
            if (d != null) try { d.dismiss(); } catch (RuntimeException e) { /* its activity is gone */ }
        }
    }

    private static String words(Activity a, DirectCheck.Result r, String name) {
        switch (r.state) {
            case DirectCheck.GOOD: return Lang.format(a, "The data of {} matches the checksums inside its files.", name);
            case DirectCheck.NO_SUMS: return Lang.any(a, "Part of this game has no checksums the app knows, so it could not be checked. The rest matches.");
            case DirectCheck.CHANGED:
                return Lang.format(a, "{} does not match the checksums inside it.", r.file.isEmpty() ? name : r.file)
                        + " " + Lang.any(a, "It may have changed when it was copied or downloaded, or it may already have been like that.")
                        + " " + Lang.any(a, "Copy the file again, then check it again.")
                        + " " + Lang.any(a, "If it still does not match, the file itself is the problem: dump it again from your console.");
            default: return Lang.any(a, "The app could not read all of the game's data, so it does not know whether it is whole.")
                        + " " + Lang.any(a, "Check that the files are where they were, and your keys in Settings › Console.");
        }
    }
}
