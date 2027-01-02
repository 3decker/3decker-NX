package dev.peanuts.build;

import android.app.ActivityManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.ServiceConnection;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Message;
import android.os.Messenger;
import android.os.RemoteException;
import android.os.SystemClock;
import android.system.Os;
import android.system.OsConstants;
import android.util.Log;

import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * The Prepare step without MainActivity's Ondevice panel: what Ondevice.Panel.picked → checked → go/adopt does, done directly against upstream's classes
 * (reflection, {@link Upstream}) and its PackService (the ":pack" process):
 * <ol>
 * <li>DumpCheck.check on the .nup / dump folder (the title id, the work folder &lt;dump&gt;/../&lt;title ID&gt;-work, whether this app can prepare it);</li>
 * <li>a job.json already in the work folder for this dump (running, paused, failed, pending) is resumed; a pack beside the dump that fits (PackCheck) is adopted
 *     as it is, one that fits in part has only the rest redone (Job.adopt); else a whole job (Job.create into the app's packs/&lt;title ID&gt;);</li>
 * <li>the job is saved and remembered (Job.remember: the panel's card shows it too when Home is open), and PackService is started with ACTION_START + the job file,
 *     exactly as the panel's startService does. The build service is a foreground service, so startForegroundService from here is allowed while it runs; the
 *     service is also bound (BIND_AUTO_CREATE) so the ":pack" process is held and its MSG_STATE messages carry progress between job.json writes;</li>
 * <li>progress is read from &lt;work&gt;/ondevice/job.json (format 2: "state", "step", "steps".&lt;step&gt;.done/total/stage) once a second until the job is done,
 *     failed, or paused for a reason that stops the service (user, timeout, refused); heat and battery pauses are waited out, as the service does;</li>
 * <li>a done job's game goes into the launcher's list with its pack (Upstream.addGame = Ondevice.Panel.addGame), unless the pack is the fake engine's placeholder.</li>
 * </ol>
 * Two things a pack folder's own note says ({@link PackNote}) change this: a pack whose game file was imported again since (stale) is never "Already prepared"
 * and never adopted as it is; its job is left and its shaders and pack are made again from the new file. And a job that failed because the game's add-on
 * content was not imported is not tried anyway for the player ({@link AutoRelax}): the build stops with {@link BuildListener#ADDON_MISSING}, and the card's Try
 * anyway comes back here as consent.
 */
final class Prepare {
    interface Progress { void on(int percent, String detail); }

    static final String TAG = "peanuts.build";
    private static final String[] STEPS = {"identify", "rewrite", "split", "shaders", "pack"};
    private static final String[] STEP_TEXT = {"Checking the game files", "Converting the game's code", "Finding the shaders", "Making shaders for this phone", "Finishing up"};
    /** What to do after a stop with no known cause (PrepareText.RETRY_SHARE's words) */
    static final String RETRY_SHARE = "Tap Retry. If it stops again, share the build log with a bug report.";
    /** Where a build with mods is started again (it has no card of its own) */
    private static final String MODS_AGAIN = "Try again from the game's Mods section: hold the cover, then open the Game tab.";
    /** A game version none of the app's list for the game names: the card's first line (the checker's own words go to Details) */
    private static final String UNTESTED = "This game version is untested. To try it anyway, open the game page and tap Build anyway.";
    /** The packer crashed at the same step in run after run ({@link BuildLog#crashesInARow}) */
    static final String CRASHES_AGAIN = "The build crashed %d times in a row at the same step (%s), so it will most likely crash there again. What it made so far is kept. Check for an app"
            + " update in Settings, or share the build log with a bug report so it can be fixed. Resume tries once more.";
    /** The pause reasons the watchdog keeps a job with (BuildWatch): it hung and its processes were ended; its process ended, or it stalled, and nothing runs it */
    static final String HUNG = "hung", ENDED = "ended";
    /** Where the packer's processes are looked up (BuildWatch.pids, cpuTicks), and the clock ticks of their CPU times */
    private static final File PROC = new File("/proc");
    private static final long TICKS = ticks();
    /** How long Try anyway's restart waits for the failed run's end in the packer (its worker's last save and its end's message come moments after the failure) */
    private static final long RUN_END_MS = 30_000;

    private final Context c;
    private final Handler main = new Handler(Looper.getMainLooper());
    private volatile boolean cancelled;
    private volatile String fromService;   // the newest job JSON the service sent over the Messenger, of this run's job only
    private volatile long fromServiceAt;
    // The build queue (issue #348) runs games back to back: the packer may still run the job of the game before (stopping after its Stop, or upstream's own
    // Prepare), and it drops a start that comes while it does. ownFile: this run's job.json; otherRuns: the service's last message was of another job it runs
    private volatile File ownFile;
    private volatile boolean heard, otherRuns;
    private volatile String otherName = "";
    // the other job the packer runs (waitForPacker): its file, state and the last time it changed (uptime), so one that hangs does not hold this build for good
    private volatile File otherFile;
    private volatile String otherJson, otherState = "";
    private volatile long otherChangedAt;
    /** This run started the packer on its job (so a Stop may pause the packer: before, the packer runs another game's job) */
    private volatile boolean jobStarted;

    boolean jobStarted() { return jobStarted; }
    /** The build's percent by time (BuildPercent): the build service's for the whole build, else (a build with mods) Prepare's steps alone */
    private volatile BuildPercent percent = BuildPercent.prepareOnly();
    private volatile Link link;   // set on the main thread (bind, unbind), read by the build's thread (the stall rule, runEnded)
    private JobKeeper keeper;   // this run's job while its file cannot be read, on the build's thread
    private volatile String logId;   // the game whose build log (BuildLog) this run's lines go to

    Prepare(Context c) { this.c = c.getApplicationContext(); }

    /** The build's percent this run reports its steps into (the build service's, which also has the import and the companion) */
    Prepare weigh(BuildPercent b) { percent = b; return this; }

    /** One line in logcat and in the game's build log (Share build log) */
    private void log(String s) {
        Log.i(TAG, s);
        BuildLogShare.line(c, logId, s);
    }

    void cancel() { cancelled = true; }

    /**
     * Runs the whole step; returns the pack folder of the ready game. Throws with a user-readable message when it cannot. consent: the player's explicit
     * "Build anyway" on the sheet's Version row for THIS build (P1) — without it, a dump whose version is not one of the profile's
     * builds stops and asks instead of being retried untested on its own (the old behaviour: see the otherBuild branch in run0)
     */
    File run(File dump, String titleId, File destination, boolean consent, Progress p) throws IOException {
        logId = titleId;
        try {
            return run0(dump, titleId, destination, consent, p);
        } catch (ReflectiveOperationException e) {
            Log.w(TAG, "prepare: upstream reflection", e);
            BuildLogShare.line(c, logId, "prepare: upstream reflection: " + e);
            throw new IOException("The build could not start because of a problem in the app. " + RETRY_SHARE);
        } finally {
            BuildPipeline.heatPaused(null);   // #803
            unbind();
        }
    }

    private File run0(File dump, String titleId, File destination, boolean consent, Progress p) throws IOException, ReflectiveOperationException {
        p.on(percent.hold(SystemClock.elapsedRealtime()), STEP_TEXT[0]);
        // 1. a job already there for this dump?
        String id = titleId;
        // A game of a collection (Upstream.collectionProgram): its own program is the job's game, as PackService builds program n after program 0. The .nup's
        // own title is the menu's, which has no profile: checked as the game, it stopped every build of the collection
        int program = Upstream.collectionProgram(dump, titleId);
        if (program > 0) id = titleId.toUpperCase(java.util.Locale.ROOT);   // as DumpCheck.checkProgram names its work folder
        else try { id = Upstream.titleIdOf(dump); } catch (ReflectiveOperationException | RuntimeException e) { /* DumpCheck says what is wrong */ }
        if (id == null || id.isEmpty()) id = titleId;
        File jf = Upstream.jobFileOf(Upstream.workOf(dump, id));
        JobKeeper.bringBack(jf, jobCopies(), this::log);   // a job file that was lost while its build ran: this build goes on from there
        boolean anyBuild = false;
        Object existing = null;
        if (jf.isFile()) {
            try {
                existing = Upstream.jobRead(jf);
                anyBuild = Upstream.jobTryAnyway(existing);
            } catch (ReflectiveOperationException | RuntimeException e) {
                existing = null;   // another format or damaged: a new job replaces it
            }
        }
        File otherPack = existing == null ? null : Upstream.jobPack(existing);
        if (otherPack != null && OtherApp.foreign(otherPack.getPath(), c.getPackageName())) {   // another app's unfinished build beside the game files
            log("prepare: the unfinished build beside the game files is " + OtherApp.owner(otherPack.getPath()) + "'s (pack " + otherPack
                    + "): this app cannot write its pack, so it starts its own build");
            existing = null;
            anyBuild = false;   // its Try anyway was that app's player's choice
        }
        long firstRead = existing == null ? -1 : updatedOf(existing);   // job.json's "updated" as this run first read it: a job the packer still holds from then is not this run's
        // The game file was imported again since the job's pack was made (BuildService's import marked it: PackNote). The old job says nothing about the new
        // file: it is left below, and its Try anyway with it, unless the version itself needed that (had). Without this a job that finished without the DLC's
        // shaders answered "Already prepared" for a .nup that now has the DLC
        boolean fresh = existing == null, reimported = false, had = anyBuild;
        if (existing != null) {
            try { reimported = PackNote.stale(Upstream.jobPack(existing)); } catch (RuntimeException e) { /* no pack named: not stale */ }
            if (reimported) { anyBuild = false; log("prepare: " + dump.getName() + " was imported again since its pack was made: the shaders and the pack are made again"); }
        }
        // 2. the dump. A version this app's profile does not list (otherBuild) used to be retried silently here ("Try anyway" done for the player without asking:
        // found in review, the DQ3 HD-2D case — ~10 minutes lost on a build the sheet never warned about). Now it only goes on when the sheet's own
        // Version row got the player's explicit "Build anyway" for this request (consent); a resumed job that was already marked tryAnyway (anyBuild from the
        // existing job.json) still resumes as it was, since that choice was already made once
        Object r = program > 0 ? Upstream.dumpCheckProgram(dump, program, fresh) : Upstream.dumpCheck(dump, fresh, anyBuild);
        // 3DECKER-NX: an update or DLC in a file of its own beside the game goes in when the player prepares the game; not in the quick update an app update asks for,
        // nor in a build that had begun without it, nor when the player chose another version (or no update, or left the DLC out)
        java.util.TreeSet<String> without = new java.util.TreeSet<>();
        boolean asked = UpdateFound.asked.remove(id);
        if (program == 0 && dev.nxnative.android.DumpLayout.hasBeside(dump)) {
            without.addAll(dev.peanuts.PeanutsPrefs.skipDlc(c, id));
            Object quick = asked ? null : quickPack(destination, dump, id);
            if (quick != null) without.addAll(Upstream.addonsBeside(quick, dump));
            r = besideOrNot(r, dump, id, reimported ? null : existing, quick, fresh, anyBuild);
        }
        String error = Upstream.resultError(r);
        if (error != null && !anyBuild && Upstream.resultOtherBuild(r)) {
            if (!consent && !had) {
                String detail = Upstream.resultDetail(r);
                String sup = Upstream.supportedVersions(id);   // 3DECKER-NX: the version to add comes first
                throw new BuildListener.Failure((sup.isEmpty() ? UNTESTED : dev.nxnative.android.Profile.supportsSentence(sup)
                        + (sup.equals("the base game") ? " Your files hold another version." : " Add that version.") + " To try this one anyway, open the game page and tap Build anyway.") + "\n" + error + (detail.isEmpty() ? "" : "\n" + detail)
                        + "\nBuild anyway may make a game that does not start or crashes, and its first build looks at every shader.",
                        BuildListener.WRONG_VERSION);
            }
            log("prepare: untested version (" + error + "), building anyway (the player chose Build anyway)");
            Object again = Upstream.dumpCheck(dump, fresh, true);
            if (Upstream.resultError(again) == null) { r = again; error = null; anyBuild = true; p.on(percent.percent(), "Untested game version, building it anyway"); }
        }
        if (error != null) {
            // not a version mismatch (that already returned above): an incomplete/corrupt dump, no RomFS, the wrong title ID, a bad file name, … — a bad dump,
            // not a missing one (found in review; this used to say FILE_MISSING and offer "pick the file again", which does not fix a bad dump)
            boolean other = Upstream.resultOtherBuild(r);
            String detail = Upstream.resultDetail(r);
            String flat = other ? null : VersionFolder.why(dump);   // one version's folder: where its files go, not "pick the folder above it" (GitHub issue #370)
            // the card's first line in the player's words; the checker's own sentence (file names, folders, title IDs) goes to Details. A version's folder
            // (VersionFolder) is the exception: its sentence is the fix, so it is the first line
            String head = flat != null ? flat : other ? "This game version is untested." : "Checking the game files stopped. The app cannot use these game files as they are.";
            throw new BuildListener.Failure(head + (flat != null ? "" : "\n" + error) + (detail.isEmpty() ? "" : "\n" + detail),
                    other ? BuildListener.WRONG_VERSION : BuildListener.INVALID_DUMP);
        }
        String rid = Upstream.resultTitleId(r);
        if (!rid.isEmpty()) id = rid;
        File dumpR = Upstream.resultDump(r);
        long version = Upstream.resultVersion(r);
        Object job = null;
        if (reimported) existing = null;   // the job of the old game file: step 3 takes its pack over with the shaders to make again
        if (existing != null) {
            String s = Upstream.jobState(existing);
            boolean same = Upstream.jobDump(existing).getPath().equals(dumpR.getPath()) && Upstream.jobVersion(existing) == version;
            if (destination != null && !destination.equals(Upstream.jobPack(existing))) {
                if (same && !s.equals("done") && !s.isEmpty())
                    throw new BuildListener.Failure("This game has an unfinished build in another folder. To go on with it, pick that folder as the game's "
                            + "Build destination, then tap Build.\n" + Upstream.jobPack(existing), BuildListener.OTHER);
                same = false;
            }
            if (same && (s.equals("running") || s.equals("paused") || s.equals("failed") || s.equals("pending"))) job = existing;   // resumed where it stopped
            else if (same && s.equals("done") && Upstream.jobPack(existing).isDirectory() && Upstream.packRead(Upstream.jobPack(existing)) != null
                    && current(Upstream.jobPack(existing), dumpR, id) && !noOrig(Upstream.jobPack(existing)) && !addonsUnread(c, Upstream.jobPack(existing), id) && !failedElsewhere(Upstream.jobPack(existing))
                    && without.containsAll(Upstream.addonsBeside(Upstream.packRead(Upstream.jobPack(existing)), dumpR))) {   // (a pack an app update left behind is redone below: step 3; so is one without main.orig.bin)
                // already prepared by an earlier run: the game only needs listing
                p.on(percent.prepared(SystemClock.elapsedRealtime()), "Already built");
                Upstream.addGame(c, existing);
                if (program == 0) startProgramDue(r, dumpR);   // a collection's game starts no other game's build: each card builds its own (PackService.nextProgram)
                return Upstream.jobPack(existing);
            }
            else if (!s.equals("done") && !s.isEmpty() && !s.equals("running") && obsolete(Upstream.jobDump(existing), Upstream.jobVersion(existing), dumpR, version)) {
                // #343: a stopped build of a game file that is no longer there (the same file name now holds another version, or the file is gone) can never
                // finish. A new build replaces it. Import again does not mark it (PackNote marks only a folder with a pack, and that build never made one), so
                // every Retry and Import again stopped here and the player had to find and delete the working files by hand
                log("prepare: the unfinished build of version " + Upstream.jobVersion(existing) + " (" + s + ") is of a game file that is no longer there: a new build replaces it");
                existing = null;
            }
            else if (!s.equals("done") && !s.isEmpty()) throw new BuildListener.Failure("These game files already have an unfinished build of another version. Let that build "
                    + "finish, or delete its working files, then tap Retry.\n" + Upstream.jobPack(existing), BuildListener.OTHER);
        }
        // 3. a pack beside the dump that fits (PackCheck): adopted, or only the rest redone
        if (job == null) {
            File packDir = destination;
            if (packDir == null) {
                try { packDir = Upstream.packFor(c, dumpR, id); } catch (RuntimeException e) { /* no pack: the whole job */ }
            }
            Object pack = packDir == null ? null : Upstream.packRead(packDir);
            if (pack != null && !Upstream.packSimulated(pack) && id.equals(Upstream.packTitleId(pack))) {
                String blocking = Upstream.packRemake(c, pack, dumpR);   // 3DECKER-NX: as current asks: not for a version the app was not tested with
                String shaders = Upstream.packShaders(packDir, id);
                // The code is redone when it cannot be started (blocking) and also when it is another rewriter's: an app update with a changed rewriter or
                // profile patch (PackCheck.code, the check Home's own Prepare makes: Metroid Dread's 60 fps patch never reached a pack built before it, 2026-11-14)
                // ...and when main was rewritten before the rewriter kept the file's own bytes of what it changed (main.orig.bin, which a companion package's
                // module reads: dm/peanuts/peanuts.c rt_orig). Such a pack still counts as up to date, so nothing rebuilds on its own; a build the user starts
                // gives it the file (Octopath Traveler 0, 2026-11-14: Build again left its code as it was)
                // ...and the shaders are made again when the game file was imported again since the pack was made (PackNote: the old job's pack, or this one),
                // though the library in the pack is this APK's: it was made from the shaders the old file had
                boolean stale = reimported || PackNote.stale(packDir);
                // ...and the step a newer build kit changed (Kits.fix: its code's key, its shader inputs, or both when either cannot be told): the job places
                // the new kit, and the step keeps what did not change (rewrite_reuse, shader_reuse); a kit that changes neither is only kept with the pack
                String fix = Kits.fix(c, id, packDir);
                boolean kitFix = Kits.asks(fix), kitCode = Kits.FIX_BUILD.equals(fix) || Kits.FIX_CODE.equals(fix), kitShaders = Kits.FIX_BUILD.equals(fix) || Kits.FIX_SHADERS.equals(fix);
                boolean code = blocking != null || noOrig(packDir) || Boolean.FALSE.equals(Upstream.packCode(c, pack, dumpR)) || kitCode, sh = shaders != null || stale || needsShaderRepair(packDir, id) || kitShaders || remakeDue(c, packDir, id);   // 3DECKER-NX: remakeDue
                if (!code && !sh) sh = addonsUnread(c, packDir, id) || failedElsewhere(packDir);   // 3DECKER-NX: not beside a code update: its cover said how short it is (BuildEstimate)
                if (program == 0 && Upstream.packMoves(pack, dumpR, version)) code = sh = true;   // 3DECKER-NX: to an update beside the game, or back from it: another version, made whole
                if (program == 0 && !without.containsAll(Upstream.addonsBeside(pack, dumpR))) sh = true;   // 3DECKER-NX: a DLC beside the game goes in, with its shaders
                job = Upstream.jobAdopt(r, packDir, code, sh);
                Upstream.jobWithout(job, without);
                if (program > 0) Upstream.jobProgram(job, program);
                Upstream.jobSave(job);
                Upstream.jobRemember(c, Upstream.jobFile(job));
                if (!code && !sh) {
                    p.on(percent.prepared(SystemClock.elapsedRealtime()), "The game's build is up to date, nothing to do");
                    Upstream.addGame(c, job);
                    if (program == 0) startProgramDue(r, dumpR);   // (a collection's game: none, as above)
                    return packDir;
                }
                log("prepare: redoing " + (code ? "code " : "") + (sh ? "shaders " : "") + "of " + packDir + (blocking != null ? " (" + blocking + ")" : "") + (shaders != null ? " (" + shaders + ")" : "")
                        + (stale ? " (the game file was imported again)" : "") + (kitFix ? " (a newer build kit: " + fix + ")" : ""));
            }
        }
        if (job == null) {
            job = Upstream.jobCreate(r, destination != null ? destination : Upstream.appPack(c, id));
            Upstream.jobWithout(job, without);
            if (program > 0) Upstream.jobProgram(job, program);
            Upstream.jobSave(job);
            Upstream.jobRemember(c, Upstream.jobFile(job));
        }
        if (anyBuild && !Upstream.jobTryAnyway(job)) { Upstream.jobTryAnyway(job, true); Upstream.jobSave(job); }
        // The card's Try anyway for a job that stopped and asked (AutoRelax.asks: add-on content not imported): the player's own choice, made on the build card
        // or by the control interface, arrives as this run's consent. Only a failed job whose failure offers it is relaxed
        if (consent && job == existing && Upstream.jobState(job).equals("failed") && AutoRelax.FIX_ANYWAY.equals(Upstream.jobFix(job)) && !Upstream.jobTryAnyway(job)) {
            log("prepare: going on with the checks relaxed (the player chose Try anyway)");
            Upstream.jobTryAnyway(job, true);
            Upstream.jobSave(job);
        }
        File file = Upstream.jobFile(job);
        Upstream.again(c, job);   // 3DECKER-NX: its game was removed from the list since: its end adds it again
        log("prepare: job " + file + " (" + (job == existing ? "resumed, it was " + Upstream.jobState(job) : "new") + "), pack " + Upstream.jobPack(job));
        BuildLogShare.remember(c, id, file.getParentFile() == null ? null : file.getParentFile().getParentFile());
        percent.before(stepStates(job));   // a resumed or adopted job's steps done before count with their time (BuildPercent)
        boolean relaxed = false;   // one restart with the checks relaxed when the job fails for something Try anyway skips
        // The translator calls at once (4 on a phone with 14 GB or more, 2 on an 8 GB one) are set by PackService from the phone's memory (BuildMemory), not by a line here:
        // a fixed 4 in env.txt ran an 8 GB phone out of memory (Fire Emblem Engage on a Thor Base, issue #10). A line env.txt has still applies, up to that count
        // 4. the service, as the panel starts it (once it runs no other job)
        // the states from before this run, by their "updated" (issue #120): the job's as this run last read or wrote it (its state until the packer saves it
        // again is the job's from before) and job.json's as this run first read it (a done or failed job of an earlier run of this game the packer still
        // held, which it sends a client that binds: a game's builds share one job.json). A job the packer finished while the build got ready has neither
        Set<Long> earlier = earlier(updatedOf(job), firstRead);
        ownFile = file;   // the service's messages of this job only (Link.onMessage)
        bind();
        waitForPacker(p);
        long startedAt = System.currentTimeMillis();   // a pause job.json says was written before this start is the last run's (a Resume of a paused job)
        final long hangMs = BuildService.hangMs(c);
        try {
            c.startForegroundService(Upstream.packStart(c, file));
            jobStarted = true;
        } catch (RuntimeException e) {   // ForegroundServiceStartNotAllowedException (Android 12+): the app counts as background now
            log("PackService start refused: " + e);
            throw new BuildListener.Failure("Android did not let the build start in the background. Nothing is lost. Open " + appName() + " and tap Resume on the game's card.", BuildListener.CANCELLED);
        }
        p.on(percent.hold(SystemClock.elapsedRealtime()), STEP_TEXT[0]);
        // 5. progress from job.json (and the service's messages while bound) until the job ends
        long lastChange = SystemClock.elapsedRealtime();
        BuildWatch.Watch w = new BuildWatch.Watch(SystemClock.uptimeMillis(), hangMs);   // the watchdog (watch below)
        keeper = new JobKeeper(file, jobCopies(), Upstream.jobJson(job).toString(), SystemClock.elapsedRealtime(), this::log);
        String lastJson = null;
        while (!cancelled) {
            SystemClock.sleep(1000);
            String fs = fromService;
            // the file, the packer's newer message, or the last good text while the file cannot be read (JobKeeper): the watchdog below looks at the packer meanwhile
            String json = keeper.poll(fs != null && fromServiceAt > lastChange ? fs : null, SystemClock.elapsedRealtime(), packerHolds());
            if (!json.equals(lastJson)) { lastJson = json; lastChange = SystemClock.elapsedRealtime(); w.changed(SystemClock.uptimeMillis()); }
            JSONObject o;
            try { o = new JSONObject(json); } catch (org.json.JSONException e) { continue; }
            String state = o.optString("state"), reason = o.optString("reason"), step = o.optString("step");
            // a paused or failed job resumed (while the full check holds the packer, or its worker is slow to start), or one the packer still held from an
            // earlier run: its state is not this run's until the packer saves it. A message counts as the file does: a state whose write failed (a full
            // disk) reaches the build by it alone
            if (earlier.contains(o.optLong("updated", -1))) state = "";
            int si = Math.max(0, java.util.Arrays.asList(STEPS).indexOf(step));
            JSONObject st = o.optJSONObject("steps") != null ? o.optJSONObject("steps").optJSONObject(STEPS[si]) : null;
            long done = st == null ? 0 : st.optLong("done"), total = st == null ? 0 : st.optLong("total");
            String stage = st == null ? "" : st.optString("stage");
            if (state.equals("done")) {
                log("prepare: the job is done");
                p.on(percent.prepared(SystemClock.elapsedRealtime()), "Build finished");
                keeper.restore();   // "done" by the packer's message alone: the file is read next
                Object j = Upstream.jobRead(file);
                note(Upstream.jobPack(j), o);
                Upstream.addGame(c, j);
                keeper.done();
                return Upstream.jobPack(j);
            }
            if (state.equals("failed")) {
                String err = o.optString("error");
                log("prepare: the job failed at " + step + ": " + err + (o.optString("error_detail").isEmpty() ? "" : " (" + o.optString("error_detail").replace('\n', ' ') + ")"));
                String fix = o.optString("fix"), cause = o.optString("cause");
                // a game file the split found damaged (issue #561): the same file stops the same way again, so the card offers the game's sheet, not Retry
                if (dev.nxnative.android.PrepareText.CAUSE_DAMAGED.equals(cause)) throw new BuildListener.Failure(err, BuildListener.FILE_DAMAGED);
                // PEANUTS: a guest Vulkan game's other version (#2184): every try stops the same way, so the card offers the game's sheet (add the update it names), not Retry
                if (dev.nxnative.android.PrepareText.CAUSE_GUEST_VULKAN.equals(cause)) throw new BuildListener.Failure(err, BuildListener.VERSION_UNPLAYABLE);
                // Not pressed for the player when the cause is theirs to mend (add-on content that was not imported): the build stops with the card's words,
                // and the card offers Import again with the DLC, and Try anyway as a choice
                if (AutoRelax.asks(fix, cause, o.optBoolean("try_anyway"))) {
                    String detail = o.optString("error_detail");
                    throw new BuildListener.Failure(err + (detail.isEmpty() ? "" : "\n" + detail), BuildListener.ADDON_MISSING);
                }
                if (AutoRelax.auto(fix, cause, o.optBoolean("try_anyway"), relaxed)) {   // the panel's "Try anyway…" button, pressed for the player: once
                    relaxed = true;
                    // the failed run's end first (issue #120 review): read from job.json, its "failed" can come before the packer's worker has ended. Its last
                    // save then wrote the job over this Try anyway (the restart failed the same way), a start beside a worker that runs is dropped (the build
                    // waited with nothing running), and the end's message ("failed") came after the restart and ended the build
                    boolean ended = runEnded();
                    if (cancelled) break;   // the build is cancelled (below the loop), and nothing restarts: also when the run's end came in the same moment
                    if (!ended) {
                        log("prepare: the packer still ran the failed job " + RUN_END_MS / 1000 + " s after it failed: not trying anyway now");
                        throw new BuildListener.Failure(dev.nxnative.android.PrepareText.failureSummary(STEP_TEXT[si], err, o.optString("error_detail")), BuildListener.TOOL_STOPPED);
                    }
                    log("prepare: failed with the Try anyway fix (" + err + "): going on with the checks relaxed");
                    Object j = Upstream.jobRead(file);   // as the packer left it
                    add(earlier, o.optLong("updated", -1));   // the failed state as this run saw it, and as the packer left the file: not the new run's
                    add(earlier, updatedOf(j));
                    Upstream.jobTryAnyway(j, true);
                    Upstream.jobSave(j);
                    add(earlier, updatedOf(j));   // the failed run's state is not the new run's
                    fromService = null;
                    lastJson = null;
                    lastChange = SystemClock.elapsedRealtime();
                    w.changed(SystemClock.uptimeMillis());
                    p.on(percent.hold(SystemClock.elapsedRealtime()), "Trying anyway: " + STEP_TEXT[si]);
                    try { c.startForegroundService(Upstream.packStart(c, file)); } catch (RuntimeException e) { throw new BuildListener.Failure("Android did not let the build start again. Nothing is lost. Open " + appName() + " and tap Resume on the game's card.", BuildListener.CANCELLED); }
                    continue;
                }
                String detail = o.optString("error_detail");
                throw new BuildListener.Failure(dev.nxnative.android.PrepareText.failureSummary(STEP_TEXT[si], err, detail),
                        BuildWatch.full(err, detail) ? BuildListener.OUT_OF_SPACE : BuildListener.TOOL_STOPPED);   // a full disk: the card's Free up space, then Retry
            }
            BuildPipeline.prepareStage(si, done, total);   // the Builds page's steps, and their times for BuildHistory
            int pct = weigh(o, si, state);   // the build's percent by time (BuildPercent); a state from before this run holds it
            tellPacker(file, pct);
            BuildPipeline.heatPaused(goOn(state, reason, o) ? logId : null);   // the card's Go on anyway (#803)
            if (state.equals("paused")) {
                // the pause of the run before (its "updated" older than this start): the packer has not taken the job yet. A queue would take it for a pause
                // of this run and hold all its games; after 30 s it counts, as before
                boolean before = o.optLong("updated") < startedAt && System.currentTimeMillis() - startedAt < 30_000;
                if (before) { p.on(pct, STEP_TEXT[si]); continue; }
                if (stops(reason)) {
                    log("prepare: the job paused at " + step + " (" + reason + ")");
                    throw new BuildListener.Failure(pausedText(reason) + " Tap Resume on the game's card to go on.", BuildListener.CANCELLED);
                }
                p.on(pct, pausedLine(reason, o) + " " + stepText(si, done, total, stage, st == null ? "" : st.optString("note")));   // a heat pause's words by how often it paused (#803)
                // a heat or battery pause is not a stall while the packer holds the job; one whose packer went, or runs nothing, ends as a packer that ended
                // (BuildWatch.Watch.paused): the card says to start again instead of "goes on when it has cooled down" for good
                if (packerHolds()) lastChange = SystemClock.elapsedRealtime();
                w.paused(SystemClock.uptimeMillis(), packerHolds());
                watch(w, file, step, stage, startedAt, false);
                continue;
            }
            p.on(pct, stepText(si, done, total, stage, st == null ? "" : st.optString("note")));
            watch(w, file, step, stage, startedAt, false);
        }
        throw new BuildListener.Failure("Build cancelled. What it made so far is kept. Tap Resume on the game's card to go on.", BuildListener.CANCELLED);
    }

    /**
     * A modded variant build (DESIGN-MODS.md "Code injection"/"ExeFS binary patch", ModdedBuild/ModBuild): the same dump/update as the normal
     * build (no re-import), but its own work folder (workDir) and pack folder (packDir, never the normal build's own — AppStorage.pack(c,
     * variantId) or a build-folder sibling), the rewrite step's extra argv (modArgs, {@code dev.peanuts.build.ModdedBuild.rewriteArgvJoined}),
     * and the normal pack's shader library reused as-is (normalPackShaders, never re-translated — code mods never change shaders). Unlike
     * {@link #run0}, this never adopts or resumes the *normal* job: workDir/packDir are the variant's own, so there is nothing of the normal
     * build's to adopt, and a resume only ever means "this exact variant's own job is still going".
     */
    File runModded(File dump, String titleId, File workDir, File packDir, String modArgs, File normalPackShaders, Progress p) throws IOException {
        logId = titleId;
        try {
            return runModded0(dump, titleId, workDir, packDir, modArgs, normalPackShaders, p);
        } catch (ReflectiveOperationException e) {
            Log.w(TAG, "modded prepare: upstream reflection", e);
            BuildLogShare.line(c, logId, "modded prepare: upstream reflection: " + e);
            throw new IOException("The build with mods could not start because of a problem in the app. " + MODS_AGAIN);
        } finally {
            BuildPipeline.heatPaused(null);   // #803
            unbind();
        }
    }

    /**
     * A finished job's pack gets its note (PackNote): it is of the game file that is there now, and when the job went on by Try anyway after its shaders were
     * found to come from add-on content that was not imported (job.json's "addon_missing": the count and the total, kept from that failure), how many it lacks
     */
    private static void note(File pack, JSONObject job) {
        org.json.JSONArray a = job.optBoolean("try_anyway") ? job.optJSONArray("addon_missing") : null, f = job.optJSONArray("shaders_failed"), m = job.optJSONArray("shaders_missing");
        try {
            PackNote.built(pack, a == null ? 0 : a.optLong(0), a == null ? 0 : a.optLong(1));
            if (f != null) PackNote.failed(pack, f.optLong(0), f.optLong(1));   // only a job whose shaders step ran says it: a code-only redo keeps the row
            if (m != null) PackNote.absent(pack, m.optLong(0), m.optLong(1));   // 3DECKER-NX: the same for those that are not in the game files
        }
        catch (IOException e) { Log.w(TAG, "prepare: the pack's note: " + e.getMessage()); }
    }

    /**
     * Whether a built game's pack fits this app as it is, as a build of it would find (Build all that need it, issue #348): not of a game file imported again
     * since, main.orig.bin there, its code and shaders this app's ({@link #current}). A pack that cannot be judged counts as fitting: it is not offered
     */
    boolean upToDate(File packDir, File dump, String titleId) {
        try { return packDir == null || !packDir.isDirectory() || !PackNote.stale(packDir) && !noOrig(packDir) && current(packDir, dump, titleId); }
        catch (IOException | RuntimeException e) { return true; }
    }

    /** #343: the job is of a game file that is no longer there: its file is gone, or the same path now holds another version (an import of another version over it) */
    static boolean obsolete(File oldDump, long oldVersion, File dump, long version) {
        if (oldDump == null || !oldDump.exists()) return true;
        return oldDump.getPath().equals(dump.getPath()) && oldVersion != version;
    }

    /** 3DECKER-NX: the game's pack when it fits the game and an app update left it behind: the build now brings it up to date and changes nothing else ({@link #addonsUnread}); else null */
    private Object quickPack(File destination, File dump, String id) {
        try {
            File dir = destination != null ? destination : Upstream.packFor(c, dump, id);
            Object pack = dir == null ? null : Upstream.packRead(dir);
            if (pack == null || Upstream.packSimulated(pack) || !id.equals(Upstream.packTitleId(pack)) || Upstream.packBlocking(c, pack, dump) != null) return null;
            return upToDate(dir, dump, id) ? null : pack;
        } catch (RuntimeException e) { return null; }
    }

    /** 3DECKER-NX: the dump's check for the version this build takes, when the newest one is a file of its own beside the game */
    private Object besideOrNot(Object newest, File dump, String id, Object job, Object quick, boolean fresh, boolean anyBuild) {
        long only = -1, chosen = dev.peanuts.PeanutsPrefs.takeUpdate(c, id);
        String s = job == null ? "done" : Upstream.jobState(job);
        if (!s.equals("done") && !s.isEmpty() && Upstream.jobDump(job).getPath().equals(dump.getPath())) only = Upstream.jobVersion(job);
        else if (chosen != FileChoice.ANY) only = chosen;
        else if (quick != null) only = Upstream.packPlays(quick, dump);
        if (only < 0 || Upstream.resultError(newest) == null && (only == Upstream.resultVersion(newest) || !Upstream.versionBeside(dump, Upstream.resultVersion(newest)))) return newest;
        Object own = Upstream.dumpCheck(dump, fresh, anyBuild, only);
        if (Upstream.resultError(own) != null || Upstream.resultVersion(own) != only) return newest;
        log("prepare: the update beside the game is not taken in this time: version " + only + " goes on");
        return own;
    }

    /** Whether the pack fits this APK as it is: startable code of this rewriter (PackCheck.blocking / code) and this APK's shader library (PackCheck.shaders) */
    /** A pack whose main was rewritten before the rewriter kept the file's own bytes of what it changed (main.orig.bin) */
    private static boolean noOrig(File packDir) { return new File(packDir, "main.changed.tsv").isFile() && !new File(packDir, "main.orig.bin").isFile(); }

    /**
     * 3DECKER-NX: whether the pack has add-ons whose shaders no split looked for: the profile's tables do not know them, and the pack is of an app from before
     * ShaderLibs.addonsUnlisted. As with noOrig, only a build the player starts makes its shaders again: the add-ons may hold none, and {@link #upToDate} would
     * offer a build to every game with an add-on. A build that an app update asks for redoes what the update changed and nothing more, so a Quick update stays
     * quick on every game with an add-on; Prepare again on a build that is up to date reads them
     */
    static boolean addonsUnread(Context c, File packDir, String id) {
        try {
            return Upstream.packHasAddons(packDir) && !PackNote.addonsRead(packDir) && !Upstream.packFromDumpTables(packDir, id) && RuntimeShaderMap.addonsUnlisted(Kits.tables(c, id), id);
        } catch (IOException | RuntimeException e) { return false; }   // no kit or pack to read: the build's own checks say it
    }

    /** 3DECKER-NX: PackNote.failedElsewhere for this app. As addonsUnread: only for a build the player starts, never a reason to offer one */
    static boolean failedElsewhere(File packDir) { return PackNote.failedElsewhere(packDir, dev.nxnative.android.BuildConfig.VERSION_NAME); }

    /**
     * 3DECKER-NX: whether the profile says that packs made before some app version need their shaders made again (game.tsv remake_before) and this pack is one. The
     * library's version cannot say it: World War Z's 40 shaders were refused before 2.1.3, so the version stayed and its packs went on fitting; A.O.T. 2's 7 come from
     * a start of the game its older Build never made. "2.1.7+1": only a pack with the add-on of index 1 (DRAGON QUEST X's own lacks nothing without it). "2.1.7@655360": only a pack of that version of the game (EA SPORTS FC 27). Such a pack still plays: the cover and Build all offer the update, as for one an app update left behind
     */
    public static boolean remakeDue(Context c, File packDir, String id) {
        try {
            dev.nxnative.android.Profile p = dev.nxnative.android.Profile.of(id);
            if (p == null || p.remakeBefore.isEmpty() || ModdedBuild.isVariantPack(packDir)) return false;
            Object pack = Upstream.packRead(packDir);
            String[] only = p.remakeBefore.split("@"), since = only[0].split("\\+");
            if (only.length > 1 && (pack == null || !p.madeOf(Long.parseLong(only[1]), Upstream.packBuilds(pack)))) return false;
            if (since.length > 1 && !Upstream.packHasAddon(packDir, Integer.parseInt(since[1]))) return false;
            return pack != null && PackNote.shadersBefore(packDir, since[0], Upstream.packMadeBy(pack), PackNote.failed(packDir) != null || RuntimeShaders.missingInPack(c, id, packDir) > 0);
        } catch (IOException | RuntimeException e) { return false; }   // no pack or kit to read: the build's own checks say it
    }

    private boolean current(File packDir, File dump, String id) throws IOException {
        try {
            Object pack = Upstream.packRead(packDir);
            return pack != null && Upstream.packRemake(c, pack, dump) == null && !Boolean.FALSE.equals(Upstream.packCode(c, pack, dump)) && Upstream.packShaders(packDir, id) == null && !needsShaderRepair(packDir, id) && !remakeDue(c, packDir, id)
                    && !GenericProfile.madeForAnotherApp(c, id, packDir)
                    && !Kits.asks(Kits.fix(c, id, packDir));   // a newer build kit that changes a step: not current
        } catch (RuntimeException e) { return true; }   // cannot judge: as before
    }

    /**
     * The game's own build fits and nothing runs for it, but another program of its .nup that this app has a profile for has no build yet (a 0.2.0 build whose
     * program 1 found no build kit, #2666, #2603): that program's job starts now in the packer, as the on-device panel does (Ondevice.programDue). Program n is
     * otherwise built only after a packer run of the game's own (PackService.nextProgram), which "Already built" never starts. A start the packer drops (it runs
     * another job) is tried again at the next Build: the job is made again while the program has no build
     */
    private void startProgramDue(Object dumpResult, File dump) {
        try {
            File jf = Upstream.programDue(c, dumpResult);
            if (jf == null) return;
            Upstream.jobRemember(c, jf);
            c.startForegroundService(Upstream.packStart(c, jf));
            log("prepare: another program of " + dump.getName() + " has no build yet: its build starts now (" + jf + ")");
        } catch (RuntimeException e) {
            log("prepare: another program of " + dump.getName() + " has no build, and its build could not start: " + e);
        }
    }

    /** A valid version header alone accepted old packs whose decoder silently omitted a whole shader group (issue #78). */
    private boolean needsShaderRepair(File pack, String titleId) throws IOException {
        if (PackNote.damaged(new File(pack, "shaders/v-" + dev.nxnative.android.BuildConfig.NX_DMSH_VK_CHAIN + "/dmsh_vk.lib"))) {   // 3DECKER-NX: before the question of add-on content: a file that no longer reads is made again in a build without it too
            log("prepare: a shader of " + titleId + " did not unpack in its last run: rebuilding shaders");
            return true;
        }
        if (PackNote.without(pack) != null) return false;   // the player's explicit choice to build without add-on content
        File library = new File(pack, "shaders/v-" + dev.nxnative.android.BuildConfig.NX_DMSH_VK_CHAIN + "/dmsh_vk.lib");
        if (!library.isFile()) return false;   // the normal version check already rebuilds it
        if (Upstream.packFromDumpTables(pack, titleId)) return false;   // 3DECKER-NX: made from its own dump's shader tables, not the app's: nothing to compare it with
        try {
            Object p = Upstream.packRead(pack);
            java.util.List<String> builds = Upstream.packBuilds(p);
            if (!RuntimeShaderMap.matchesBuild(Kits.tables(c, titleId), titleId, builds)) return false;
        } catch (RuntimeException e) { return false; }   // cannot establish that this map describes the pack
        int missing;
        try { missing = RuntimeShaderMap.missingStatic(Kits.tables(c, titleId), titleId, library, RuntimeShaderMap.playDir(c.getExternalFilesDir(null), titleId)); }
        catch (IOException e) {   // a library that cannot be read, is another game's or has a cut entry table is what this repair is for: its shaders are made again
            log("prepare: the shader library of " + titleId + " cannot be checked (" + e.getMessage() + "): rebuilding shaders");
            return true;
        }
        // the shaders this app's translator could not make (Try anyway wrote the library without them) fail again in every build: not a library to repair (#1818)
        // shortcut: a count, not the keys (the job keeps only counts); a cut library missing as many other shaders would pass, upgrade if one is ever seen
        // 3DECKER-NX: nor those that were not in the game files (its log: "29 of its 739 shaders are missing"): the next build reads the same files
        long left = PackNote.leftOut(pack);
        if (missing > 0 && missing <= left) {
            log("prepare: " + missing + " required static shaders are absent from " + titleId + ", the ones its last build could not make or find: kept as it is");
            return false;
        }
        if (missing > 0) log("prepare: " + missing + " required static shaders are absent from " + titleId + ": rebuilding shaders");
        return missing > 0;
    }

    private File runModded0(File dump, String titleId, File workDir, File packDir, String modArgs, File normalPackShaders, Progress p)
            throws IOException, ReflectiveOperationException {
        p.on(percent.hold(SystemClock.elapsedRealtime()), STEP_TEXT[0]);
        String id = titleId;
        try { id = Upstream.titleIdOf(dump); } catch (ReflectiveOperationException | RuntimeException e) { /* DumpCheck says what is wrong */ }
        if (id == null || id.isEmpty()) id = titleId;
        Object normal = null;   // 3DECKER-NX: the version the normal build has, not an update beside the game it was not made with
        if (dev.nxnative.android.DumpLayout.hasBeside(dump)) try { normal = Upstream.packRead(Upstream.packFor(c, dump, id)); } catch (RuntimeException e) { /* no pack: the newest */ }
        Object r = Upstream.dumpCheck(dump, true, true, normal == null ? -1 : Upstream.packPlays(normal, dump));   // true/true: the normal build already checked the version; a modded rebuild of the same dump never asks again
        String error = Upstream.resultError(r);
        if (error != null) throw new BuildListener.Failure("The app cannot use these game files for a build with mods.\n" + error, BuildListener.INVALID_DUMP);
        String rid = Upstream.resultTitleId(r);
        if (!rid.isEmpty()) id = rid;
        // The variant's own work folder, not DumpCheck's fixed <dump>/../<id>-work convention (Job.create reads r.work directly)
        Upstream.resultWork(r, workDir);
        File jf = Upstream.jobFileOf(workDir);
        JobKeeper.bringBack(jf, jobCopies(), this::log);   // as in run0
        Object job = null;
        long firstRead = -1;   // job.json's "updated" as this run first read it (as in run0)
        if (jf.isFile()) {
            try {
                Object existing = Upstream.jobRead(jf);
                firstRead = updatedOf(existing);
                String s = Upstream.jobState(existing);
                // resume this exact variant's own job where it stopped. A finished one is not the answer to Build / Rebuild with mods: the mod's files or the
                // app's tools may have changed since (the variant's id is only the mods' names, versions and order), so a new job runs, and its rewrite step
                // keeps every module whose key still fits (pack_android.py rewrite: "unchanged, kept") and redoes the others. Returning the finished pack here
                // left a pack an earlier app built wrong as it was, whatever was tapped.
                // Nor is a stopped one whose extra arguments are not this build's (the mod's patch folders changed, or an update of the app writes them
                // another way): resumed, it went on with the folders and the module list it was created with
                String had = Upstream.jobModArgs(existing);
                if (!s.equals("done") && had.equals(modArgs == null ? "" : modArgs)) job = existing;
            } catch (ReflectiveOperationException | RuntimeException e) { /* damaged: a fresh job replaces it */ }
        }
        boolean resumedMod = job != null;
        if (job == null) {
            job = Upstream.jobCreate(r, packDir);
            if (normal != null) Upstream.jobWithout(job, Upstream.addonsBeside(normal, dump));
            Upstream.jobModArgs(job, modArgs == null ? "" : modArgs);
            Upstream.jobReuseShaders(job, normalPackShaders);
            Upstream.jobSave(job);
            // Not Job.remember: Home's on-device panel follows the remembered job and puts a finished one's pack into the game list by title ID
            // (Ondevice.Panel.addGame), so a remembered variant took over the game's own card (Pokémon Brilliant Diamond's Play pointed at the modded
            // pack, 2026-11-13). This loop polls the job file itself and PackService gets it in the intent
        }
        File file = Upstream.jobFile(job);
        log("modded prepare: job " + file + " (" + (resumedMod ? "resumed, it was " + Upstream.jobState(job) : "new") + "), pack " + packDir);
        BuildLogShare.remember(c, id, workDir);
        percent.before(stepStates(job));
        // the states from before this run, by their "updated" (issue #120): the job's as this run last read or wrote it (its state until the packer saves it
        // again is the job's from before) and job.json's as this run first read it (a done or failed job of an earlier run of this game the packer still
        // held, which it sends a client that binds: a game's builds share one job.json). A job the packer finished while the build got ready has neither
        Set<Long> earlier = earlier(updatedOf(job), firstRead);
        ownFile = file;   // the service's messages of this job only (Link.onMessage)
        bind();
        waitForPacker(p);
        long startedAt = System.currentTimeMillis();   // Android's record of the packer's end is looked up from here (watch)
        final long hangMs = BuildService.hangMs(c);
        try {
            c.startForegroundService(Upstream.packStart(c, file));
            jobStarted = true;
        } catch (RuntimeException e) {
            log("PackService start refused (modded): " + e);
            throw new BuildListener.Failure("Android did not let the build with mods start in the background. Nothing is lost. " + MODS_AGAIN, BuildListener.CANCELLED);
        }
        p.on(percent.hold(SystemClock.elapsedRealtime()), STEP_TEXT[0]);
        long lastChange = SystemClock.elapsedRealtime();
        // the same watchdog as a build's (watch): a build with mods that hangs held the queue for good, since the queue waits while one runs (issue #348 review)
        BuildWatch.Watch w = new BuildWatch.Watch(SystemClock.uptimeMillis(), hangMs);
        keeper = new JobKeeper(file, jobCopies(), Upstream.jobJson(job).toString(), SystemClock.elapsedRealtime(), this::log);
        String lastJson = null;
        while (!cancelled) {
            SystemClock.sleep(1000);
            String fs = fromService;
            // the file, the packer's newer message, or the last good text while the file cannot be read (JobKeeper): the watchdog below looks at the packer meanwhile
            String json = keeper.poll(fs != null && fromServiceAt > lastChange ? fs : null, SystemClock.elapsedRealtime(), packerHolds());
            if (!json.equals(lastJson)) { lastJson = json; lastChange = SystemClock.elapsedRealtime(); w.changed(SystemClock.uptimeMillis()); }
            JSONObject o;
            try { o = new JSONObject(json); } catch (org.json.JSONException e) { continue; }
            String state = o.optString("state"), reason = o.optString("reason"), step = o.optString("step");
            // a paused or failed job resumed (while the full check holds the packer, or its worker is slow to start), or one the packer still held from an
            // earlier run: its state is not this run's until the packer saves it. A message counts as the file does: a state whose write failed (a full
            // disk) reaches the build by it alone
            if (earlier.contains(o.optLong("updated", -1))) state = "";
            int si = Math.max(0, java.util.Arrays.asList(STEPS).indexOf(step));
            JSONObject st = o.optJSONObject("steps") != null ? o.optJSONObject("steps").optJSONObject(STEPS[si]) : null;
            long done = st == null ? 0 : st.optLong("done"), total = st == null ? 0 : st.optLong("total");
            String stage = st == null ? "" : st.optString("stage");
            if (state.equals("done")) {
                p.on(percent.prepared(SystemClock.elapsedRealtime()), "Build with mods finished");
                keeper.done();
                return Upstream.jobPack(job);
            }
            if (state.equals("failed")) {
                String err = o.optString("error"), detail = o.optString("error_detail");
                throw new BuildListener.Failure(dev.nxnative.android.PrepareText.failureSummary(STEP_TEXT[si], err, detail) + "\n" + MODS_AGAIN,
                        BuildWatch.full(err, detail) ? BuildListener.OUT_OF_SPACE : BuildListener.TOOL_STOPPED);   // a full disk, as a build's
            }
            BuildPipeline.prepareStage(si, done, total);   // the Builds page's steps, and their times for BuildHistory
            int pct = weigh(o, si, state);   // the build's percent by time (BuildPercent); a state from before this run holds it
            tellPacker(file, pct);
            BuildPipeline.heatPaused(goOn(state, reason, o) ? logId : null);   // the card's Go on anyway (#803)
            if (state.equals("paused")) {
                if (stops(reason)) throw new BuildListener.Failure(pausedText(reason) + " " + MODS_AGAIN, BuildListener.CANCELLED);
                p.on(pct, pausedLine(reason, o) + " " + stepText(si, done, total, stage, st == null ? "" : st.optString("note")));   // #803
                if (packerHolds()) lastChange = SystemClock.elapsedRealtime();
                w.paused(SystemClock.uptimeMillis(), packerHolds());   // as a build's: a pause with no packer holding it ends the build
                watch(w, file, step, stage, startedAt, true);
                continue;
            }
            p.on(pct, stepText(si, done, total, stage, st == null ? "" : st.optString("note")));
            watch(w, file, step, stage, startedAt, true);
        }
        throw new BuildListener.Failure("Build cancelled.", BuildListener.CANCELLED);
    }

    /**
     * The build's percent from job.json's steps (BuildPercent, by the time each takes): each step's state, count and total, the shaders step's stage and its
     * time left from the packer's rate ("eta", Job.shadersEta). Only a running job's time counts; a state from before this run ("") or a pause holds the bar
     */
    private int weigh(JSONObject o, int si, String state) {
        long now = SystemClock.elapsedRealtime();
        if (state.isEmpty()) return percent.hold(now);
        JSONObject steps = o.optJSONObject("steps");
        String[] st = new String[STEPS.length];
        long[] done = new long[STEPS.length], total = new long[STEPS.length];
        for (int i = 0; i < STEPS.length; i++) {
            JSONObject s = steps == null ? null : steps.optJSONObject(STEPS[i]);
            st[i] = s == null ? "" : s.optString("state");
            done[i] = s == null ? 0 : s.optLong("done");
            total[i] = s == null ? 0 : s.optLong("total");
        }
        JSONObject sh = steps == null ? null : steps.optJSONObject("shaders");
        return percent.job(si, st, done, total, sh == null ? "" : sh.optString("stage"), sh == null ? -1 : sh.optLong("eta", -1), state.equals("running"), now);
    }

    /** The states of a job's steps (Job's JSON, as this run took it over), "" where it has none */
    private static String[] stepStates(Object job) {
        String[] st = new String[STEPS.length];
        java.util.Arrays.fill(st, "");
        try {
            JSONObject steps = Upstream.jobJson(job).optJSONObject("steps");
            for (int i = 0; i < STEPS.length; i++) { JSONObject s = steps == null ? null : steps.optJSONObject(STEPS[i]); if (s != null) st[i] = s.optString("state"); }
        } catch (RuntimeException e) { /* unknown: no step counts as done before */ }
        return st;
    }

    /** The split's note while no file has ended for a minute or more (shader_split.py Slow), shown after the count: "still reading slow files (5 min)" */
    static final String SLOW = "still reading slow files (";

    private static String stepText(int si, long done, long total, String stage, String note) {
        if (si == 3) {
            if (stage.equals("library") || stage.equals("done")) return "Saving the shaders";
            if (stage.equals("check")) return "Checking the saved shaders";
        }
        if (stage.equals("code") && total > 0) return String.format(Locale.getDefault(), "%s (%d %%)", STEP_TEXT[si], Math.min(100, done * 100 / total));
        if (total > 0) return String.format(Locale.getDefault(), "%s: %,d of %,d%s", STEP_TEXT[si], done, total, si == 2 ? " files" + (note.startsWith(SLOW) ? ", " + note : "") : "");
        return STEP_TEXT[si];
    }

    /**
     * Whether a pause ends the build (the rest are heat and battery pauses the packer waits out): the player's, Android's (the daily limit, a start it
     * refused), an app update's, and the watchdog's, whose job nothing runs. The one list for a build and a build with mods: a reason missing here is waited
     * for for good
     */
    private static boolean stops(String reason) {
        switch (reason) {
            case "user":
            case "timeout":
            case "refused":
            case "apk":
            case HUNG:
            case ENDED: return true;
            default: return false;
        }
    }

    /** A build with mods that Android's daily limit stopped (ModBuildService.onTimeout), as when the packer's own limit does */
    static String modsTimedOut() { return pausedText("timeout") + " " + MODS_AGAIN; }

    /** A pause that ends the build, as the card's first sentence: "You paused the build.", "Paused: the app was updated, so the shaders are made again." */
    private static String pausedText(String r) {
        return r.equals("user") ? "You paused the build." : "Paused: " + reasonText(r) + ".";
    }

    /** From this many heat pauses in one run of the job (job.json "heat_pauses", PackService) the card puts Go on anyway first: PackPolicy.HOT_AGAIN_AT (#803) */
    static final int HOT_AGAIN_AT = 2;
    /** The card's words then, as the packer's (PackPolicy.HOT_AGAIN) */
    static final String HOT_AGAIN = "The phone keeps getting hot; building on a charger heats it more. Go on anyway builds without pausing.";

    /** Whether job.json says the packer waits in a heat pause that Go on anyway lifts (PackPolicy.canOverride: not at CRITICAL or worse) */
    static boolean goOn(String state, String reason, JSONObject o) { return state.equals("paused") && reason.equals("thermal") && o.optBoolean("go_on"); }

    /** A pause the build waits out, as the card's first sentence(s): a heat pause offers Go on anyway (the card's button), and says why once it keeps coming back */
    static String pausedLine(String reason, JSONObject o) {
        String s = "Paused: " + reasonText(reason) + ".";
        if (!goOn("paused", reason, o)) return s;
        return s + (o.optInt("heat_pauses") >= HOT_AGAIN_AT ? " " + HOT_AGAIN : " If the phone does not feel hot, tap Go on anyway.");
    }

    private static String reasonText(String r) {
        switch (r) {
            case HUNG: return "it made no progress, so it was stopped";
            case ENDED: return "its process ended and was not started again";
            case "user": return "you paused the build";
            case "battery": return "the battery is below 20 %. Plug in the charger to go on";
            case "thermal": return "the phone is too hot. It goes on from where it stopped when it has cooled down";   // the rest by pausedLine (#803)
            case "timeout": return "Android allows only so much background work a day";
            case "refused": return "Android did not let it start in the background";
            case "apk": return "the app was updated, so the shaders are made again";
            default: return r.isEmpty() ? "stopped" : r;
        }
    }

    private String appName() {
        try { return c.getString(c.getApplicationInfo().labelRes); } catch (RuntimeException e) { return "the app"; }
    }

    /**
     * The job's "updated" as this run last read or wrote it (Job.save writes it at every save), -1 when unknown. Not job.json read again at the start: a job the
     * packer finished while the build got ready (one it ran on after a build was cancelled) would be taken for the state from before, and the packer writes
     * nothing more for a done job
     */
    private static long updatedOf(Object job) {
        try { return Upstream.jobJson(job).optLong("updated", -1); } catch (RuntimeException e) { return -1; }
    }

    /** The "updated" of states from before a run, the unknown ones (-1) left out: a state without one counts */
    private static Set<Long> earlier(long... updated) {
        Set<Long> s = new HashSet<>();
        for (long u : updated) if (u > 0) s.add(u);
        return s;
    }

    private static void add(Set<Long> earlier, long updated) { if (updated > 0) earlier.add(updated); }

    /**
     * Waits until the packer has ended the job's run, at most RUN_END_MS: its worker gone (the last message of this build's job says so; PackService.finished
     * sends one), or no packer to wait for (not bound, or its process ended). False when it still runs then, or the build was cancelled meanwhile
     */
    private boolean runEnded() {
        long until = SystemClock.elapsedRealtime() + RUN_END_MS;
        while (true) {
            Link l = link;
            if (l == null || l.service == null || l.heard && !l.alive) return true;
            if (cancelled || SystemClock.elapsedRealtime() > until) return false;
            SystemClock.sleep(100);
        }
    }

    /** How the packer's process ended in this run: Android's newest record of it (reason 0 when there is none), and how many of its ends were crashes */
    private static final class PackerEnd {
        int reason, crashes, status;
        String desc = "";
        android.app.ApplicationExitInfo info;

        /** For the build log: the reason, Android's own words, and for a native crash where it was and what it said (its tombstone, kept from Android 12 on) */
        String text(String abort) {
            if (reason == 0) return "Android has no record of why";
            StringBuilder b = new StringBuilder(BuildLogBundle.reason(reason)).append(", status ").append(status);
            if (!desc.isEmpty()) b.append(", ").append(desc);
            if (crashes > 1) b.append(", ").append(crashes).append(" crashes in this run");
            if (reason != BuildWatch.CRASH_NATIVE) return b.toString();
            String where = null;
            try { where = BuildWatch.crashWhere(trace(), 32 << 20); } catch (IOException | RuntimeException e) { /* no tombstone */ }
            if (where != null) b.append("; ").append(where);
            if (abort != null) b.append("; abort message: ").append(abort);
            return b.toString().replace('\n', ' ');
        }

        private java.io.InputStream trace() throws IOException { return android.os.Build.VERSION.SDK_INT < 30 || info == null ? null : info.getTraceInputStream(); }

        String abort() {
            if (reason != BuildWatch.CRASH_NATIVE) return null;
            try { return BuildWatch.abortMessage(trace(), 32 << 20); } catch (IOException | RuntimeException e) { return null; }
        }
    }

    private PackerEnd lastEnd;   // the record read last, for the build's thread (watch): again every 5 s while the packer is gone
    private long lastEndAt;

    /** Android's record of the packer's process ending after `from` (wall clock, ms) */
    private PackerEnd packerEnd(long from) {
        PackerEnd end = new PackerEnd();
        if (android.os.Build.VERSION.SDK_INT < 30) return end;   // 3DECKER-NX: Android 10 keeps no exit info
        try {

            ActivityManager am = c.getSystemService(ActivityManager.class);
            String want = c.getPackageName() + ":pack";
            if (am != null) for (android.app.ApplicationExitInfo e : am.getHistoricalProcessExitReasons(c.getPackageName(), 0, 16)) {
                if (e.getTimestamp() < from) break;   // Android returns the newest end first
                if (!want.equals(e.getProcessName())) continue;
                int r = e.getReason();
                if (r == BuildWatch.CRASH || r == BuildWatch.CRASH_NATIVE) end.crashes++;
                if (end.reason != 0) continue;
                end.reason = r;
                end.status = e.getStatus();
                end.desc = BuildLogBundle.oneLine(e.getDescription());
                end.info = e;
            }
        } catch (RuntimeException e) { Log.w(TAG, "prepare: Android's record of the packer's end: " + e); }
        return end;
    }

    /**
     * The watchdog's look once a second while the packer has this run's job, the same for a build and a build with mods (BuildWatch.Watch, issue #348): a
     * packer that ended and was not started again, one that hangs (no change of the job and no CPU time used for the hang time, or no change for the busy
     * hang time), and one that does not run the job and has not changed it for STALL_MS. Each keeps the job as paused, so a packer Android starts later runs
     * nothing behind the next game's back, and stops the build with what to do
     */
    private void watch(BuildWatch.Watch w, File file, String step, String stage, long startedAt, boolean mods) throws BuildListener.Failure {
        if (mend(w, file, startedAt, mods)) return;
        long now = SystemClock.uptimeMillis();
        Link l = link;
        if (w.cpuDue(now)) w.cpu(now, BuildWatch.cpuTicks(PROC, packName()), TICKS);
        boolean alive = l != null && l.alive;
        long gone = l == null ? 0 : l.gone, back = w.backMs;
        if (gone > 0 && !alive) {   // a crash is not waited for as long as an end Android may still mend (reports #423, #424: 5 minutes at every try)
            if (lastEnd == null || now - lastEndAt > 5000) { lastEnd = packerEnd(startedAt); lastEndAt = now; }
            back = Math.min(back, BuildWatch.backMs(lastEnd.reason, lastEnd.crashes));
        }
        int v = w.verdict(now, alive, gone, back);
        if (v == BuildWatch.NONE) return;
        String what = mods ? "The build with mods" : "The build", goOn = mods ? MODS_AGAIN : "Tap Resume on the game's card to go on.";
        String at = step + (stage.isEmpty() ? "" : " (" + stage + ")");
        if (v == BuildWatch.GONE) {
            PackerEnd end = packerEnd(startedAt);
            String abort = end.abort();
            log("prepare: the packer's process ended at " + at + " and the job has not changed for " + BuildService.minutes(back) + " since (" + end.text(abort) + "): the job is kept as paused");
            endPacker(file, ENDED, null, false);
            // Resume starts from a paused job, which PackService does not look an end up for (only a running one): without this it ran out of memory the same way
            if (dev.nxnative.android.ExitWatch.packMemoryEnd(end.reason, end.status, abort, end.desc)) fewerWorkers(file);
            int same = end.crashes == 0 || mods ? 0 : BuildLog.crashesInARow(BuildLog.tail(BuildLog.file(BuildLogShare.dir(c), logId), 512 << 10), step);
            if (same > 1)   // Resume alone went round for good: the player is told that it will not help, and what does
                throw new BuildListener.Failure(String.format(Locale.ROOT, CRASHES_AGAIN, same, STEP_TEXT[Math.max(0, java.util.Arrays.asList(STEPS).indexOf(step))]), BuildListener.STALLED);
            String words = BuildWatch.endWords(end.reason, end.desc);
            throw new BuildListener.Failure(what + " stopped because its process ended" + (words.isEmpty() ? "" : " (" + words + ")") + " and Android did not start it again. "
                    + "What it made so far is kept. " + goOn, BuildListener.STALLED);
        }
        if (v == BuildWatch.HANG) {
            String quiet = BuildService.minutes(w.quietMs(now));
            log("prepare: no change of the job for " + quiet + (w.busy(now) ? " while the packer used CPU time" : " and no CPU time used by the packer") + ": it hangs at " + at
                    + "; its processes are ended and the job is kept as paused");
            endPacker(file, HUNG, "no progress for " + quiet, true);
            throw new BuildListener.Failure(what + " made no progress for " + quiet + ", so it was stopped. What it made so far is kept. " + goOn, BuildListener.STALLED);
        }
        log("prepare: no change of the job for " + BuildService.minutes(w.stallMs) + " and the packer does not run it: stalled at " + at + "; the job is kept as paused");
        endPacker(file, ENDED, null, false);
        throw new BuildListener.Failure(what + " stopped making progress. " + goOn, BuildListener.STALLED);
    }

    /** The app's copies of the jobs (JobKeeper), in its own storage */
    private File jobCopies() { return new File(c.getNoBackupFilesDir(), "build-jobs"); }

    /**
     * 3DECKER-NX: a job.json that is, or was, out of reach while no packer runs the job (JobKeeper, report 651): written again from the app's copy, and the packer
     * started again once, as a sticky restart would have (the job still says running, so PackService looks up how its process ended and takes fewer workers
     * after an end for memory). A deleted folder, or a storage that stays away, ends the build with its own words. Whether it did something
     */
    private boolean mend(BuildWatch.Watch w, File file, long startedAt, boolean mods) throws BuildListener.Failure {
        int todo = keeper.next(SystemClock.elapsedRealtime(), packerHolds());
        if (todo == JobKeeper.NONE) return false;
        if (todo == JobKeeper.RESTORE) return keeper.restore();
        if (todo == JobKeeper.RESUME) {
            log("prepare: the packer does not run the job since its file was out of reach (its last end: " + packerEnd(startedAt).text(null) + "): starting it again");
            try { c.startForegroundService(Upstream.packStart(c, file)); }
            catch (RuntimeException e) { log("PackService start refused: " + e); return false; }   // the watchdog ends the build with Resume
            w.changed(SystemClock.uptimeMillis());
            return true;
        }
        String again = mods ? MODS_AGAIN : "Tap Retry.";
        log("prepare: the job file stays out of reach: " + keeper.why() + "; the packer's last end: " + packerEnd(startedAt).text(null));
        if (todo == JobKeeper.FOLDER_GONE) throw new BuildListener.Failure("The folder with this build's working files was deleted during the build. " + again, BuildListener.OTHER);
        throw new BuildListener.Failure("The app could not reach the storage with the game files for 2 minutes. Check that it is connected. " + again, BuildListener.OTHER);
    }

    /**
     * Stops the packer's job for the watchdog (BuildWatch.end): kept as paused with reason (as its own Pause keeps it, so Resume goes on from there, and a
     * packer Android starts again runs only a job that is still running) and, with kill, the packer's processes ended, since its tool does not answer the
     * packer's own stop: the forked ones and the workers below them too (BuildWatch.running), the named ones first so none starts a worker again, then
     * paused again once they are gone
     */
    private void endPacker(File jobFile, String reason, String detail, boolean kill) {
        Map<Integer, Long> ended = new LinkedHashMap<>();
        BuildWatch.end(new BuildWatch.Packer() {
            @Override public void pause() { keepPaused(jobFile, reason, detail); }
            @Override public void kill() {
                ended.putAll(BuildWatch.running(PROC, packName()));
                if (!ended.isEmpty()) log("prepare: ending the packer's processes " + ended.keySet());
                for (int pid : ended.keySet()) android.os.Process.killProcess(pid);
            }
            @Override public boolean gone() { return !BuildWatch.anyLeft(PROC, ended); }
        }, kill, SystemClock::uptimeMillis, 5000, () -> SystemClock.sleep(50));
    }

    /** Whether the packer says its worker holds this run's job (Link.alive): a heat or battery pause it waits out */
    private boolean packerHolds() { Link l = link; return l != null && l.alive; }

    /**
     * A job.json that says running, or paused for heat or battery (a pause no packer holds any more: it would never go on), as paused for the watchdog's reason.
     * Any other state is left: a job that ended meanwhile keeps its end, a pause that ends the build keeps its reason
     */
    private void keepPaused(File jobFile, String reason, String detail) {
        if (jobFile == null) return;
        JobKeeper k = keeper;
        if (k != null && jobFile.equals(k.file)) k.restore();   // a lost file first, so Resume has a job to go on with
        try {
            Object j = Upstream.jobRead(jobFile);
            String st = Upstream.jobState(j);
            String why = "paused".equals(st) ? Upstream.jobReason(j) : "";
            boolean waited = why.equals("thermal") || why.equals("battery");
            if (!"running".equals(st) && !waited) return;
            Upstream.jobState(j, "paused", reason, detail);
            Upstream.jobSave(j);
        } catch (ReflectiveOperationException | RuntimeException e) {
            log("prepare: the job could not be kept as paused: " + e);
        }
    }

    /** The job goes on with fewer workers the next time (Job.memLevel), as after an end for memory that Android's restart finds itself */
    private void fewerWorkers(File jobFile) {
        try {
            Object j = Upstream.jobRead(jobFile);
            Upstream.jobMemLevelUp(j);
            Upstream.jobSave(j);
            log("prepare: it ended for memory: Resume uses fewer workers");
        } catch (ReflectiveOperationException | RuntimeException e) {
            log("prepare: fewer workers could not be kept in the job: " + e);
        }
    }

    /** The packer's process name (the manifest's ":pack"), which its forked processes keep */
    private String packName() { return c.getPackageName() + ":pack"; }

    private static long ticks() {
        try { return Os.sysconf(OsConstants._SC_CLK_TCK); } catch (RuntimeException e) { return 100; }   // Linux's USER_HZ on every Android
    }

    // ---- The Messenger link to PackService (Ondevice.Panel's protocol: MSG_REGISTER with replyTo → MSG_STATE with "job" JSON and "alive") ----

    private void bind() {
        main.post(() -> {
            if (link != null) return;
            link = new Link();
            try {
                if (!c.bindService(Upstream.packBind(c), link, Context.BIND_AUTO_CREATE)) { Log.w(TAG, "PackService: bind refused"); link = null; }
            } catch (RuntimeException e) {
                Log.w(TAG, "PackService: bind " + e);
                link = null;
            }
        });
    }

    private void unbind() {
        main.post(() -> {
            if (link == null) return;
            Link l = link;
            link = null;
            if (l.service != null) {
                try { Message m = Message.obtain(null, Upstream.MSG_UNREGISTER); m.replyTo = l.client; l.service.send(m); } catch (RemoteException e) { /* gone */ }
            }
            try { c.unbindService(l); } catch (RuntimeException e) { /* not bound */ }
        });
    }

    private int toldPercent = -1;
    private long toldAt;

    /** 3DECKER-NX: the packer's notification says this build's percent too, not one of its own (PackService.MSG_PERCENT): when it changes, and every 5 s so it knows a build follows the job */
    private void tellPacker(File job, int pct) {
        Link l = link;
        Messenger to = l == null ? null : l.service;
        long now = SystemClock.elapsedRealtime();
        if (to == null || job == null || pct == toldPercent && now - toldAt < 5000) return;
        Message m = Message.obtain(null, Upstream.MSG_PERCENT, pct, 0);
        Bundle d = new Bundle();
        d.putString("file", job.getPath());
        m.setData(d);
        try { to.send(m); toldPercent = pct; toldAt = now; } catch (RemoteException e) { /* gone: told again when it is back */ }
    }

    private final class Link implements ServiceConnection {
        final Messenger client = new Messenger(new Handler(Looper.getMainLooper(), this::onMessage));
        volatile Messenger service;   // read by the build's thread too (runEnded)
        volatile boolean alive;
        volatile boolean heard;   // a message of this build's job came: alive is then the packer's word (runEnded)

        // when the packer's process last went (uptime), 0 until it does: the watchdog's (BuildWatch.Watch.verdict). Kept when Android binds a new one, which
        // runs no job: a job that goes on changes, and that is what the rule looks at
        volatile long gone;

        @Override public void onServiceConnected(ComponentName n, IBinder b) {
            service = new Messenger(b);
            Message m = Message.obtain(null, Upstream.MSG_REGISTER);
            m.replyTo = client;
            try { service.send(m); } catch (RemoteException e) { service = null; }
        }

        @Override public void onServiceDisconnected(ComponentName n) { service = null; alive = false; otherRuns = false; gone = SystemClock.uptimeMillis(); }

        boolean onMessage(Message m) {
            if (m.what != Upstream.MSG_STATE) return false;
            Bundle d = m.getData();
            String j = d.getString("job"), f = d.getString("file");
            boolean on = d.getBoolean("alive");
            Prepare.this.heard = true;   // any job's message: the packer is bound and has said what it runs (waitForPacker); Link.heard is this build's job's only (runEnded)
            // the service tells every client of the job it runs: another game's (the queue's game before this one) is no state of this run's job
            File own = ownFile;
            if (f != null && own != null && !new File(f).getAbsolutePath().equals(own.getAbsolutePath())) {
                otherRuns = on;
                String n = "", st = "";
                try { if (j != null) { JSONObject oj = new JSONObject(j); n = oj.optString("name"); st = oj.optString("state"); } } catch (org.json.JSONException e) { /* no name: said without one */ }
                otherName = n;
                otherState = st;
                otherFile = new File(f);
                if (j == null || !j.equals(otherJson)) { otherJson = j; otherChangedAt = SystemClock.uptimeMillis(); }
                return true;
            }
            otherRuns = false;
            if (j != null) { fromService = j; fromServiceAt = SystemClock.elapsedRealtime(); }
            alive = on;
            heard = true;
            return true;
        }
    }

    /**
     * The packer runs one job, and a start that comes while it runs another is dropped (this build would then wait for a job that never starts). After the
     * bind its first message says what it runs: while that is another job (the queue's game before, which stops within seconds of its Stop, or upstream's own
     * Prepare), this waits, with the card saying so. No message within 3 s: it runs none
     */
    private void waitForPacker(Progress p) throws IOException {
        long until = SystemClock.elapsedRealtime() + 3000;
        while (!heard && !cancelled && SystemClock.elapsedRealtime() < until) SystemClock.sleep(100);
        boolean said = false;
        BuildWatch.Watch ow = new BuildWatch.Watch(SystemClock.uptimeMillis(), BuildService.hangMs(c));   // the other job's watch, as this run's own (watch)
        while (otherRuns && !cancelled && link != null) {
            if (!said) { log("prepare: the packer still runs another job (" + otherName + "): this one starts when it has ended"); said = true; }
            p.on(percent.hold(SystemClock.elapsedRealtime()), otherName.isEmpty() ? "Waiting for another game's build to finish" : "Waiting for " + otherName + " to finish building");
            long now = SystemClock.uptimeMillis();
            if (!"running".equals(otherState)) ow.changed(now);   // its heat or battery pause is no hang
            else ow.changed(otherChangedAt);   // its last change, as its messages said
            if (ow.cpuDue(now)) ow.cpu(now, BuildWatch.cpuTicks(PROC, packName()), TICKS);
            if (ow.verdict(now, true, 0) == BuildWatch.HANG) {   // the other job hangs (the watchdog, BuildWatch): its processes ended, and it is kept as paused
                log("prepare: the packer's other job (" + otherName + ") has not changed for " + BuildService.minutes(ow.quietMs(now)) + (ow.busy(now) ? "" : " and the packer used no CPU time")
                        + ": it hangs; its processes are ended and it is kept as paused");
                endPacker(otherFile, HUNG, "no progress for " + BuildService.minutes(ow.quietMs(now)), true);
                long by = now + 10_000;
                while (otherRuns && SystemClock.uptimeMillis() < by) SystemClock.sleep(100);   // the process's end clears it (Link.onServiceDisconnected)
                otherRuns = false;
                break;
            }
            SystemClock.sleep(1000);
        }
        if (cancelled) throw new BuildListener.Failure("Build cancelled.", BuildListener.CANCELLED);
        if (said) log("prepare: the packer is free");
    }
}
