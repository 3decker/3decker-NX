package dev.peanuts.build;

import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;
import android.os.SystemClock;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;

/**
 * Shaders a game compiles at run time with its own GLSLC (Fire Emblem: Three Houses: nine built-in 2D/text shaders at boot; Turrican) are in no game file, so a
 * pack made from the files alone lacks them: the job finishes (Try anyway) with "shaders_missing" [n, total] and the host skips their draws (black panels, no
 * text). The Mac's NSP script boots the game once with DM_GLSLC_CAPTURE to collect them (dm/host/hle_glslc.c, dm/games/README.md); this does the same on the
 * phone, inside Build, after Prepare:
 * <ol>
 * <li>the non-exported GameActivity starts in internal preparation mode, with an opaque progress screen, isolated save data, no input, sound or companion;</li>
 * <li>its boot is watched until the folder holds the missing count of .glslc files (or the time of its capture_keys passes: RuntimeShaderMap.captureMs), then the ":game" process is ended;</li>
 * <li>&lt;work&gt;/ondevice/env.txt gets the same line for the packer's tools (PackService reads it; shader_split.py reads DM_GLSLC_CAPTURE), the job's split, shaders
 *     and pack steps are set back to pending, and Prepare resumes it: the split finds the captured outputs, the shaders step keeps the library's translated shaders
 *     (DMSH_VK_DELTA_FROM) and translates the new ones, the pack is written again.</li>
 * </ol>
 * The whole step is skipped when nothing is missing, or when the capture folder already holds enough files (a second Build only re-runs the job).
 */
final class RuntimeShaders {
    private static final String TAG = Prepare.TAG;
    private static final String ENV = "DM_GLSLC_CAPTURE";
    private static final long START_MS = 30_000;
    private static final long AWAY_MS = 30 * 60_000, AWAY_QUEUE_MS = 2 * 60_000;   // 3DECKER-NX: waitFront, for the only game and with others behind it
    private static final int LATE_S = 10;   // 3DECKER-NX: for a start that came late to end itself
    private static final int LAST_LINES = 40;   // 3DECKER-NX: lastWords

    private final Context c;

    RuntimeShaders(Context c) { this.c = c.getApplicationContext(); }

    /** 3DECKER-NX: the last capture never got the game open (Android refused it, or nobody had the app on the screen: away): the pack stays as it is, and the build says so */
    private boolean notOpened, away;
    private int tries;   // 3DECKER-NX: starts of this build
    private String token = "";   // 3DECKER-NX: this start's (ShaderCapture.mark)
    boolean notOpened() { return notOpened; }
    boolean away() { return away; }

    /** Whether Android lets the app open a screen now: only with one of its own in front. From the background it drops the start without a word, service or not (Android 10 and later) */
    private boolean inFront() {
        if (BuildPipeline.inFront()) return true;
        ActivityManager.RunningAppProcessInfo me = new ActivityManager.RunningAppProcessInfo();
        try { ActivityManager.getMyMemoryState(me); } catch (RuntimeException e) { return false; }
        return me.importance == ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND;   // a service alone is IMPORTANCE_FOREGROUND_SERVICE
    }
    private boolean othersWait() { return !BuildPipeline.queue(c).waiting().isEmpty(); }

    /** 3DECKER-NX: waits until the player is back in the app; false when nobody came in time or the build was cancelled */
    private boolean waitFront(Prepare.Progress p, java.util.function.BooleanSupplier cancelled) {
        if (inFront()) return true;
        Log.i(TAG, "capture: the app is not on the screen: waiting for the player");
        p.on(0, "Finishing graphics setup: open the app to go on");
        for (long t0 = SystemClock.elapsedRealtime(); !cancelled.getAsBoolean() && SystemClock.elapsedRealtime() - t0 < (othersWait() ? AWAY_QUEUE_MS : AWAY_MS); ) {
            SystemClock.sleep(1000);
            if (inFront()) return true;
        }
        return false;
    }

    /** The missing count from the job file, 0 when the job lacks the line or nothing is missing */
    static int missing(File jobFile) {
        try {
            JSONObject o = new JSONObject(new String(Files.readAllBytes(jobFile.toPath()), StandardCharsets.UTF_8));
            JSONArray a = o.optJSONArray("shaders_missing");
            return a == null || a.length() < 1 ? 0 : a.optInt(0);
        } catch (IOException | JSONException e) {
            return 0;
        }
    }

    /**
     * {shaders that did not translate or validate, total shaders} from the job file ("shaders_failed", written by the shaders step), {0, 0} when the job lacks the
     * line or every shader was built. With Try anyway (pressed for the player, AutoRelax) the library is written without them and the build still ends as ready
     */
    static long[] failed(File jobFile) {
        try {
            JSONObject o = new JSONObject(new String(Files.readAllBytes(jobFile.toPath()), StandardCharsets.UTF_8));
            JSONArray a = o.optJSONArray("shaders_failed");
            return a == null || a.length() < 2 ? new long[] {0, 0} : new long[] {a.optLong(0), a.optLong(1)};
        } catch (IOException | JSONException e) {
            return new long[] {0, 0};
        }
    }

    /**
     * Whether the title compiles shaders at run time at all: its profile's shader_map.tsv (in the APK's tools.zip, or its build kit: Kits.tables) names GLSLC run-time
     * sources (/glslc_capture/ paths, dm/games/README.md). A pack can miss shaders for other reasons (a game version the map was not made from: Mario Kart 8 Deluxe's 135),
     * and those no game run can capture
     */
    static boolean compilesAtRunTime(Context c, String titleId) throws IOException {
        // PackEngine has no repo() method; PackNative.repo() also starts CPython and belongs in :pack only.
        return RuntimeShaderMap.compilesAtRunTime(Kits.tables(c, titleId), titleId);
    }

    static int missingInPack(Context c, String titleId, File pack) throws IOException {
        File library = new File(pack, "shaders/v-" + dev.nxnative.android.BuildConfig.NX_DMSH_VK_CHAIN + "/dmsh_vk.lib");
        return RuntimeShaderMap.missing(Kits.tables(c, titleId), titleId, library);
    }

    /** 3DECKER-NX: the shaders in the pack's library */
    static int inPack(File pack) { return RuntimeShaderMap.libraryCount(new File(pack, "shaders/v-" + dev.nxnative.android.BuildConfig.NX_DMSH_VK_CHAIN + "/dmsh_vk.lib")); }

    /** The buttons the title's capture boot presses (RuntimeShaderMap.captureKeys), "" for none or an APK without the profile */
    static String captureKeys(Context c, String titleId) {
        try { return RuntimeShaderMap.captureKeys(Kits.tables(c, titleId), titleId); }
        catch (IOException e) { Log.w(TAG, "capture: no capture keys for " + titleId + " (" + e.getMessage() + ")"); return ""; }
    }

    /** 3DECKER-NX: the profile's glslc_outputs (RuntimeShaderMap.glslcOutputs), 0 for none or an APK without the profile */
    static int outputs(Context c, String titleId) {
        try { return RuntimeShaderMap.glslcOutputs(Kits.tables(c, titleId), titleId); }
        catch (IOException e) { Log.w(TAG, "capture: no glslc_outputs for " + titleId + " (" + e.getMessage() + ")"); return 0; }
    }

    /** 3DECKER-NX: RuntimeShaderMap.glslcWhole, false for an APK without the profile */
    static boolean whole(Context c, String titleId) {
        try { return RuntimeShaderMap.glslcWhole(Kits.tables(c, titleId), titleId); }
        catch (IOException e) { Log.w(TAG, "capture start: the word of glslc_outputs not read"); return false; }
    }

    /** 3DECKER-NX: whether the job's split reads the saved outputs (rerun's line) and there are some: nothing is left to capture */
    static boolean fed(File work, File jobFile) {
        File env = new File(jobFile.getParentFile(), "env.txt");
        if (!env.isFile() || captured(captureDir(work)) == 0) return false;
        try { return new String(Files.readAllBytes(env.toPath()), StandardCharsets.UTF_8).contains(ENV + "=" + captureDir(work).getPath() + "\n"); }
        catch (IOException e) { return false; }
    }

    /** 3DECKER-NX: RuntimeShaderMap.keepAll, -1 for an APK without the profile */
    static int keepAll(Context c, String titleId) {
        try { return RuntimeShaderMap.keepAll(Kits.tables(c, titleId), titleId); }
        catch (IOException e) { Log.w(TAG, "capture start: glslc_keep_all not read"); return -1; }
    }

    /** 3DECKER-NX: the shaders of the game files that the pack lacks because the job's split did not find them, by this app's list; 0 when it cannot be told. Without the split's list
     *  those that were found and could not be made (failed) are taken off by their number, which can be too many */
    static int missingFromFiles(Context c, String titleId, File pack, File jobFile) {
        File split = new File(jobFile.getParentFile(), "split/shader_map.tsv");
        File library = new File(pack, "shaders/v-" + dev.nxnative.android.BuildConfig.NX_DMSH_VK_CHAIN + "/dmsh_vk.lib");
        try {
            int n = RuntimeShaderMap.missingStatic(Kits.tables(c, titleId), titleId, library, RuntimeShaderMap.playDir(c.getExternalFilesDir(null), titleId), split.isFile() ? split : null);
            return split.isFile() ? n : (int) Math.max(0, n - failed(jobFile)[0]);
        } catch (IOException e) { Log.w(TAG, "capture start: the shaders of the game files cannot be counted"); return 0; }
    }

    /** 3DECKER-NX: RuntimeShaderMap.Start's file */
    static File startFile(File work) { return new File(work, "capture-start.tsv"); }

    /** 3DECKER-NX: the job has made the pack with every file there is now */
    static void made(File work, File pack) {
        RuntimeShaderMap.Start s = RuntimeShaderMap.Start.read(startFile(work));
        s.used = captured(captureDir(work)); s.pack = inPack(pack);
        try { s.write(startFile(work)); } catch (IOException e) { Log.w(TAG, "capture start: what the pack was made with is not written"); }   // the next build runs the job once more
    }

    static File captureDir(File work) { return new File(work, "glslc_capture"); }

    static int captured(File dir) {
        String[] l = dir.list((d, n) -> n.endsWith(".glslc"));
        return l == null ? 0 : l.length;
    }

    /**
     * Captures the game's run-time shaders when the capture folder holds fewer than {@code need}; returns true when the folder has enough afterwards.
     * {@code game} and {@code pack} are the prepared input and pack; {@code cancelled} ends the wait early.
     */
    boolean capture(String titleId, File work, File game, File pack, int need, Prepare.Progress p, java.util.function.BooleanSupplier cancelled) throws IOException {
        return capture(titleId, work, game, pack, need, false, p, cancelled);
    }

    /** 3DECKER-NX: need for a game whose every program is kept (glslc_keep_all): nothing but its time ends the start. No list says how many there are, and a
     *  pause says nothing either: one that ended in it would count as complete */
    static final int ALL = Integer.MAX_VALUE;

    /** app: the app's version when the game ended by itself, else null. A full disk leaves no file: how the start before this one ended must not stand for this one */
    private static void ends(File work, String how, String app) {
        RuntimeShaderMap.Start s = RuntimeShaderMap.Start.read(startFile(work));
        s.end = how;
        if (app != null) s.closes(captured(captureDir(work)), app);
        else if (!how.equals(RuntimeShaderMap.CUT)) s.closed = 0;
        try { s.write(startFile(work)); } catch (IOException e) {
            startFile(work).delete(); new File(startFile(work).getPath() + ".tmp").delete();
            Log.w(TAG, "capture start: its end is not written");
        }
    }

    /** 3DECKER-NX: settle: need is the author's number, not a count of a map's rows: the start also ends once no output came for a while (RuntimeShaderMap.settled) */
    boolean capture(String titleId, File work, File game, File pack, int need, boolean settle, Prepare.Progress p, java.util.function.BooleanSupplier cancelled) throws IOException {
        File dir = captureDir(work);
        notOpened = away = false;
        if (captured(dir) >= need) return true;
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Finishing graphics setup could not make its folder. " + Prepare.RETRY_SHARE + "\n" + dir);
        // 3DECKER-NX: on the second try it may be the first one's start, late: it ends by itself (ShaderCapture.begin). One that stays is the player's, and the pack is kept
        boolean again = tries++ > 0;
        for (int i = 0; again && i < LATE_S && !cancelled.getAsBoolean() && gameAlive(); i++) SystemClock.sleep(1000);
        if (again && gameAlive()) return busy();
        // A game already running (the player's, perhaps another title): this start could not open
        if (gameAlive()) throw new IOException("Finishing graphics setup needs the game to start, and a game is running. Close it, then tap Retry.");
        File save = new File(work, "shader-capture-save");
        String end = RuntimeShaderMap.CUT;   // 3DECKER-NX: until the start is over by itself; written before it too, for an app that Android ends meanwhile
        boolean whole = need == ALL;
        ends(work, end, null);
        boolean closed = false;   // 3DECKER-NX: the game ended by itself
        Files.deleteIfExists(ShaderCapture.error(dir).toPath());
        if (!waitFront(p, cancelled)) { notOpened = away = true; return false; }
        if (gameAlive()) return busy();   // 3DECKER-NX: the player opened one during the wait
        try {
            p.on(0, "Finishing graphics setup");
            String keys = captureKeys(c, titleId);
            long limit = RuntimeShaderMap.captureMs(keys);
            token = java.util.UUID.randomUUID().toString();
            ShaderCapture.write(ShaderCapture.wanted(c), token);
            Intent i = ShaderCapture.intent(c, titleId, game, pack, dir, save, keys, token);
            long began = System.currentTimeMillis();
            try {
                c.startActivity(i);
            } catch (RuntimeException e) {
                Log.w(TAG, "capture: Android did not open the game: " + e);
                notOpened = true;
                return false;
            }
            long t0 = SystemClock.elapsedRealtime();
            boolean seen = false;
            int last = captured(dir);   // 3DECKER-NX: settle
            long lastAt = t0;
            while (!cancelled.getAsBoolean()) {
                SystemClock.sleep(1000);
                int have = captured(dir);
                boolean alive = mine() != 0;   // 3DECKER-NX: not any game: one of the player's is not this start
                seen |= alive;
                if (have != last) { last = have; lastAt = SystemClock.elapsedRealtime(); }
                long still = SystemClock.elapsedRealtime() - lastAt;
                if (!whole && (settle ? RuntimeShaderMap.settled(have, need, still) : have >= need)) {
                    end = have >= need ? RuntimeShaderMap.ENOUGH : RuntimeShaderMap.QUIET;
                    p.on(100, "Finishing graphics setup"); break;
                }
                // 3DECKER-NX: the game's side said why it cannot start, or its process was over before this look: neither is a start that is still to come, and waiting
                // 30 s for one lost the reason ("could not start the game"). Peanuts Native #3697 (thehobbit85, GPL-3.0)
                if (ShaderCapture.error(dir).isFile()) break;   // not counted as closed: the player can mend the reason it gives (another driver), and is told it each time
                if (!seen) seen = ended(began);
                long t = SystemClock.elapsedRealtime() - t0;
                if (seen && !alive) { closed = true; if (whole) Log.w(TAG, "capture start: the game ended with " + have); else Log.w(TAG, "capture: the game ended with " + have + " of " + need); break; }
                // 3DECKER-NX: this ended the whole preparation, for two shaders of a pack that was done (Luigi's Mansion 2 HD, report #7938): the caller tries again and keeps it
                if (!seen && t > START_MS) { Log.w(TAG, "capture: the game did not open in " + START_MS / 1000 + " s"); notOpened = true; break; }
                if (t > limit) { end = RuntimeShaderMap.LIMIT; if (whole) Log.w(TAG, "capture start: " + have + " in all its time"); else Log.w(TAG, "capture: " + have + " of " + need + " after " + t / 1000 + " s"); break; }
                if (whole) p.on((int) Math.min(95, 5 + t * 90 / limit), String.format(java.util.Locale.ROOT, "Finishing graphics setup: %,d", have));
                else p.on((int) Math.min(95, 5 + have * 90L / Math.max(1, need)), String.format(java.util.Locale.ROOT, "Finishing graphics setup: %,d of %,d", have, need));
            }
        } finally {
            endGame();   // also on cancellation, a start failure or timeout
        }
        File error = ShaderCapture.error(dir);
        ends(work, error.isFile() ? RuntimeShaderMap.CUT : end, closed && !error.isFile() ? dev.nxnative.android.BuildConfig.VERSION_NAME : null);
        if (error.isFile()) throw new IOException(ShaderCapture.failed(new String(Files.readAllBytes(error.toPath()), StandardCharsets.UTF_8)));
        return whole ? !end.equals(RuntimeShaderMap.CUT) && captured(dir) > 0 : captured(dir) >= need;
    }

    /** Points the packer's tools at the capture folder and sets the job back to its split step, so Prepare resumes it from there */
    static void rerun(File work, File jobFile) throws IOException { rerun(work, jobFile, false); }

    /** 3DECKER-NX: anyway: the finished pack of this job lacks shaders of the game files already (the player, or the app for them, went on without). The job goes on as if Try anyway was
     *  pressed: without it the split with the saved programs is refused for those same shaders (a job whose "try_anyway" is gone: adoptSplitTables), and a game that was ready is not any more */
    static void rerun(File work, File jobFile, boolean anyway) throws IOException {
        File od = jobFile.getParentFile();
        File env = new File(od, "env.txt");
        String text = env.isFile() ? new String(Files.readAllBytes(env.toPath()), StandardCharsets.UTF_8) : "";
        replace(env, withLine(text, ENV + "=" + captureDir(work).getPath()));
        try {
            JSONObject o = new JSONObject(new String(Files.readAllBytes(jobFile.toPath()), StandardCharsets.UTF_8));
            JSONObject steps = o.optJSONObject("steps");
            if (steps == null) throw new IOException("Finishing graphics setup could not go on with the build. " + Prepare.RETRY_SHARE + "\njob.json has no steps: " + jobFile);
            for (String s : new String[] {"split", "shaders", "pack"}) {
                JSONObject st = steps.optJSONObject(s);
                if (st == null) { st = new JSONObject(); steps.put(s, st); }
                st.put("state", "pending").put("done", 0).put("total", 0).put("stage", "");
            }
            o.put("state", "pending").put("step", "split").put("reason", "").put("error", "");
            if (anyway) o.put("try_anyway", true);   // 3DECKER-NX
            o.remove("shaders_missing");
            o.remove("shaders_failed");
            o.remove("shader_cache");
            replace(jobFile, o.toString(1));
        } catch (JSONException e) {
            throw new IOException("Finishing graphics setup could not go on with the build. " + Prepare.RETRY_SHARE + "\njob.json cannot be reset: " + e.getMessage());
        }
    }

    /** The file's new text whole or its old one, as Job.save: a full disk or a stop while it was written over left the build without its job.json, and Prepare began again from nothing */
    private static void replace(File f, String text) throws IOException {
        File tmp = new File(f.getPath() + ".tmp");
        try (FileOutputStream out = new FileOutputStream(tmp)) {
            out.write(text.getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        }
        Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }

    /** 3DECKER-NX: whether a ":game" process has ended since the wall-clock time from, by Android's own records; its end goes to the log */
    private boolean ended(long from) {
        try {
            ActivityManager am = c.getSystemService(ActivityManager.class);
            if (am != null) for (android.app.ApplicationExitInfo e : am.getHistoricalProcessExitReasons(c.getPackageName(), 0, 16)) {
                if (e.getTimestamp() < from) break;   // Android returns the newest end first
                if (!(c.getPackageName() + ":game").equals(e.getProcessName())) continue;
                Log.w(TAG, "capture: the game's process ended at once (reason " + e.getReason() + ", status " + e.getStatus() + ")");
                return true;
            }
        } catch (RuntimeException | LinkageError e) { Log.w(TAG, "capture: Android's record of the game's end: " + e); }
        return false;
    }

    /** 3DECKER-NX: a game of the player's runs: this start does not open, and nothing is ended */
    private boolean busy() {
        Log.w(TAG, "capture: a game of the player's is running: not opened");
        notOpened = true;
        return false;
    }

    /** 3DECKER-NX: the ":game" process that this start made (ShaderCapture.ours), 0 for none */
    private int mine() { return ShaderCapture.ours(ShaderCapture.read(ShaderCapture.mark(c)), token, games()); }

    private boolean gameAlive() { return !games().isEmpty(); }

    /** 3DECKER-NX: the ":game" processes that run, each with when it started */
    private java.util.Map<Integer, String> games() {
        java.util.Map<Integer, String> out = new java.util.HashMap<>();
        ActivityManager am = c.getSystemService(ActivityManager.class);
        List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l) if (p.processName != null && p.processName.equals(c.getPackageName() + ":game")) out.put(p.pid, ShaderCapture.startOf(p.pid));
        return out;
    }

    /** Ends the ":game" process of this start (the game and its activity: GameActivity runs in it), as the system does when a game is swiped away. 3DECKER-NX: only that
     *  one, by its own identity; a start that is still on its way finds that nobody waits, and ends itself */
    private void endGame() {
        ShaderCapture.wanted(c).delete();
        int pid = mine();
        if (pid == 0) return;
        // The run's exit record (ExitWatch: <files>/last-exit.txt, "state=running" while the game runs) gets the player's own "stopped" line first, so the launcher
        // does not tell the player that the game ended unexpectedly: this end is the build's
        File rec = new File(c.getFilesDir(), "last-exit.txt");
        if (rec.isFile()) {
            try { Files.write(rec.toPath(), "state=stopped\n".getBytes(StandardCharsets.UTF_8), java.nio.file.StandardOpenOption.APPEND); } catch (IOException e) { Log.w(TAG, "capture: exit record " + e); }
        }
        if (mine() == pid) android.os.Process.killProcess(pid);
        SystemClock.sleep(1500);
    }

    /** 3DECKER-NX: the last lines of the newest log of the game, its preparation start's: why it ended, for the build log. Empty without a log */
    static List<String> lastWords(Context c, String titleId) {
        List<String> out = new ArrayList<>();
        File ext = c.getExternalFilesDir(null), best = null;
        File[] l = ext == null ? null : new File(ext, "logs").listFiles((d, n) -> n.endsWith(".log") && n.toUpperCase(java.util.Locale.ROOT).startsWith(titleId.toUpperCase(java.util.Locale.ROOT) + "-"));
        if (l != null) for (File f : l) if (best == null || f.lastModified() > best.lastModified()) best = f;
        if (best == null || System.currentTimeMillis() - best.lastModified() > 10 * 60_000L) return out;
        try (java.io.RandomAccessFile f = new java.io.RandomAccessFile(best, "r")) {
            byte[] b = new byte[(int) Math.min(f.length(), 16 << 10)];
            f.seek(f.length() - b.length);
            f.readFully(b);
            String[] lines = new String(b, StandardCharsets.UTF_8).split("\n");
            for (int i = Math.max(b.length < f.length() ? 1 : 0, lines.length - LAST_LINES); i < lines.length; i++) if (!lines[i].trim().isEmpty()) out.add(lines[i].length() > 400 ? lines[i].substring(0, 400) : lines[i]);
        } catch (IOException e) { Log.w(TAG, "capture: the game's log " + e); }
        return out;
    }

    static String withLine(String text, String line) {
        String key = line.substring(0, line.indexOf('=') + 1);
        List<String> out = new ArrayList<>();
        for (String l : (text == null ? "" : text).split("\n")) if (!l.trim().isEmpty() && !l.trim().startsWith(key)) out.add(l);
        out.add(line);
        return String.join("\n", out) + "\n";   // every line ended: an append to the file (another tool's line) never runs into the last one (Engage's env.txt read "DMSH_VK_XLATE_J=4DMSH_VK_XLATE_J=4")
    }

}
