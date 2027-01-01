package dev.peanuts.build;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.view.Gravity;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.List;

/** Internal preparation mode of the non-exported GameActivity; never a normal play session. */
public final class ShaderCapture {
    private static final String DIR = "pn_capture_dir", SAVE = "pn_capture_save", KEYS = "pn_capture_keys", TOKEN = "pn_capture_token";
    private ShaderCapture() {}

    static Intent intent(android.content.Context c, String title, File game, File pack, File dir, File save, String keys, String token) {
        return new Intent().setClassName(c.getPackageName(), "dev.nxnative.android.GameActivity")
                .putExtra("title_id", title).putExtra("name", game.getName()).putExtra("game", game.getPath())
                .putExtra("pack", pack.getPath()).putExtra(DIR, dir.getPath()).putExtra(SAVE, save.getPath()).putExtra(KEYS, keys == null ? "" : keys).putExtra(TOKEN, token)
                .putExtra("no_pause", true).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_NO_ANIMATION);
    }

    public static boolean active(Activity a) { return a.getIntent().hasExtra(DIR); }

    // 3DECKER-NX begin: whose the ":game" process is. The build may end only the process that its own start made, never a game of the player's: each start has a
    // token, the process writes the token with its own identity (mark) before anything else, and the build ends the process that matches all of it
    /** The token of the start the build waits for now; gone when it waits no more */
    static File wanted(android.content.Context c) { return new File(c.getFilesDir(), "capture-wanted.txt"); }
    /** The ":game" process that a start of the build made: "token pid start" (start: startOf) */
    static File mark(android.content.Context c) { return new File(c.getFilesDir(), "capture-game.txt"); }

    static String read(File f) {
        try { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).trim(); } catch (IOException e) { return ""; }
    }

    static void write(File f, String text) throws IOException {
        File tmp = new File(f.getPath() + ".tmp");
        Files.write(tmp.toPath(), text.getBytes(StandardCharsets.UTF_8));
        Files.move(tmp.toPath(), f.toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
    }

    /** When a process started, in the kernel's ticks since boot (/proc/PID/stat, field 22): a number given to another process later does not pass for it. "" when it is gone */
    static String startOf(int pid) { return startIn(read(new File("/proc/" + pid + "/stat"))); }
    static String startIn(String stat) {
        String[] f = stat.substring(stat.lastIndexOf(')') + 1).trim().split(" ");   // the name before it may have spaces
        return f.length > 19 ? f[19] : "";
    }

    /** The process of the start with this token, 0 when none of the running ones (number: start) is it */
    static int ours(String mark, String token, java.util.Map<Integer, String> games) {
        String[] m = mark.split(" ");
        if (token.isEmpty() || m.length != 3 || !m[0].equals(token) || m[2].isEmpty()) return 0;
        try { int pid = Integer.parseInt(m[1]); return m[2].equals(games.get(pid)) ? pid : 0; } catch (NumberFormatException e) { return 0; }
    }

    /**
     * GameActivity.onCreate, first; running: this process has a game already. A play of the player's takes the mark away, so its process is never the build's. A start
     * of the build writes it, and then looks whether the build still waits: one that came too late ends itself here (false), before it opens anything. In this order
     * either the build sees the mark or the start sees that nobody waits
     */
    public static boolean begin(Activity a, boolean running) {
        if (!active(a)) { mark(a).delete(); return true; }
        if (running) return true;
        String token = String.valueOf(a.getIntent().getStringExtra(TOKEN));
        int pid = android.os.Process.myPid();
        try {
            write(mark(a), token + " " + pid + " " + startOf(pid));
            if (token.equals(read(wanted(a)))) return true;
        } catch (IOException e) { android.util.Log.w("peanuts.build", "capture mark: " + e); }
        mark(a).delete();
        a.finishAndRemoveTask();
        android.os.Process.killProcess(pid);
        return false;
    }
    // 3DECKER-NX end

    public static File save(Activity a) throws IOException {
        if (!active(a)) return null;
        File save = new File(a.getIntent().getStringExtra(SAVE));
        if (!save.isDirectory() && !save.mkdirs()) throw new IOException("Finishing graphics setup could not make its folder.");
        return save;
    }

    public static void environment(Activity a, List<String> env) {
        if (!active(a)) return;
        // A preparation boot gets no player's save (nor a shared one, which it would push back over the player's), companion or sound, and no scripted input but the profile's own capture_keys.
        // PEANUTS: use the host's single default account; a multi-user selector would wait for input during Build.
        env.removeIf(s -> s.startsWith("DM_KEYS=") || s.startsWith("DM_SAVE=") || s.startsWith("DM_SAVE_SYNC=") || s.startsWith("DM_GLSLC_CAPTURE=")
                || s.startsWith("DM_AUDIO=") || s.startsWith("PN_COMPANION=")
                || s.startsWith("DM_USERS=") || s.startsWith("DM_USER="));
        env.add("DM_SAVE=" + a.getIntent().getStringExtra(SAVE));
        env.add("DM_GLSLC_CAPTURE=" + a.getIntent().getStringExtra(DIR));
        env.add("DM_AUDIO=0");
        env.add("PN_COMPANION=off");
        // The empty save can leave a game on a first-run screen that waits for a button (issue #111): the profile's presses get it past
        String keys = a.getIntent().getStringExtra(KEYS);
        if (keys != null && !keys.isEmpty()) env.add("DM_KEYS=" + keys);
    }

    /** Keep the rendering surface alive underneath an opaque preparation screen. */
    public static void cover(Activity a, FrameLayout root) {
        if (!active(a)) return;
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setBackgroundColor(0xff101714);
        box.setClickable(true);
        box.addView(new ProgressBar(a));
        TextView text = new TextView(a);
        text.setText("Finishing graphics setup\n\nThis step finishes automatically.");
        text.setGravity(Gravity.CENTER);
        text.setTextColor(Color.WHITE);
        text.setTextSize(20);
        int pad = Math.round(24 * a.getResources().getDisplayMetrics().density);
        text.setPadding(pad, pad, pad, pad);
        box.addView(text);
        Button cancel = new Button(a);
        cancel.setText("Cancel");
        cancel.setOnClickListener(v -> cancel(a));
        box.addView(cancel, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        root.addView(box, new FrameLayout.LayoutParams(-1, -1));
    }

    public static void cancel(Activity a) {
        a.startService(new Intent(a, BuildService.class).setAction(BuildService.ACTION_CANCEL).putExtra("from", "the graphics setup screen"));
    }

    public static void failure(Activity a, String why) {
        try { Files.write(error(new File(a.getIntent().getStringExtra(DIR))).toPath(), why.getBytes(StandardCharsets.UTF_8)); }
        catch (IOException e) { android.util.Log.w("peanuts.build", "capture error: " + e); }
    }

    /** 3DECKER-NX: the ready message's line for a pack kept because the game could not be opened for this step (RuntimeShaders.notOpened); a line of its own, as BuildReuse.unreadText */
    static final String NOT_OPENED = "\nThe app could not open the game for the last step, so some graphics may be missing. You can play it. To complete it, tap Prepare again and keep the app on the screen.";

    private static final String NOT_READY = "This phone is not ready for the game, so its graphics setup cannot finish. ";

    /** 3DECKER-NX: {@link #failure}'s reason on a phone that fails the readiness check, in a player's words: missing "Missing: a, b", otherDriver whether the app has
     *  other GPU drivers for this GPU; line, the check's line for the log. Peanuts Native #3697 (thehobbit85, GPL-3.0) */
    public static String notReady(String missing, boolean otherDriver, String line) {
        return NOT_READY + missing + "." + (otherDriver ? " Another GPU driver may have it: pick one in Settings › GPU driver, then tap Retry." : "") + "\n" + line;
    }

    /** What the build says for the reason the game's side wrote: the card shows the first line, Details the rest */
    static String failed(String why) { return why.startsWith(NOT_READY) ? why : "Finishing graphics setup stopped. " + Prepare.RETRY_SHARE + "\n" + why; }

    static File error(File dir) { return new File(dir, "capture-error.txt"); }
}
