package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.Gravity;
import android.widget.FrameLayout;
import android.widget.ProgressBar;

import java.io.File;

/**
 * Between two programs of a game (Programs.ask): waits until the game's process has ended and its memory is free, then starts the program the game asked for in a
 * new one. In the launcher's process, which outlives the game's. A program that cannot start is said in a dialog, whose buttons go to Home or back to the
 * collection's own menu (program 0).
 * <p>
 * 3DECKER-NX: after Asterwake 2.0.1, without its wait after every game; the messages are after the Switch 1 side's ProgramSwitchActivity
 */
public final class ProgramLaunch extends Activity {
    private static final long POLL_MS = 50, KILL_AFTER_MS = 8000, GIVE_UP_MS = 12000;   // GameActivity.endProcess takes up to about 5.3 s (the lower screen's cover, the pipeline cache)
    private static final long MEMORY_POLL_MS = 200, MEMORY_MS = 2000;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private long since;
    private boolean mayKill = true;
    private long goneAt, freeBefore = -1;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        root.addView(new ProgressBar(this), new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.CENTER));
        setContentView(root);
        since = SystemClock.uptimeMillis();
        waitForEnd();
    }

    private void waitForEnd() {
        int pid = getIntent().getIntExtra(Programs.OLD_PID, 0);
        long waited = SystemClock.uptimeMillis() - since;
        if (pid <= 0 || !ExitWatch.alive(this, pid)) {
            if (pid > 0 && !memoryBack()) { ui.postDelayed(this::waitForEnd, MEMORY_POLL_MS); return; }
            new Thread(this::resolve, "nx-program").start();
            return;
        }
        if (waited > GIVE_UP_MS) { Log.e("nxnative", "the game's process " + pid + " does not end"); home(false); return; }
        if (waited > KILL_AFTER_MS && mayKill) {
            mayKill = false;
            Log.w("nxnative", "the game's process " + pid + " did not end by itself");
            android.os.Process.killProcess(pid);
        }
        ui.postDelayed(this::waitForEnd, POLL_MS);
    }

    private boolean memoryBack() {
        long now = SystemClock.uptimeMillis();
        if (goneAt == 0) goneAt = now;
        ActivityManager.MemoryInfo m = new ActivityManager.MemoryInfo();
        getSystemService(ActivityManager.class).getMemoryInfo(m);
        boolean back = RunGuard.memoryBack(freeBefore, m.availMem, now - goneAt, MEMORY_MS);
        freeBefore = m.availMem;
        return back;
    }

    /** The program's pack, checked as a frontend's start is (reads files: off the main thread) */
    private void resolve() {
        String id = getIntent().getStringExtra("title_id"), had = getIntent().getStringExtra("pack"), problem = getIntent().getStringExtra(Programs.PROBLEM);
        File game = game();
        int program = getIntent().getIntExtra(Programs.PROGRAM, 0);
        Game card = null;
        for (Game g : Game.load(this)) if (GameList.samePath(g.gameDir, game.getPath())) { card = g; break; }
        String shown = String.valueOf(getIntent().getStringExtra("name")), whole = card == null ? shown : card.name;
        String name = id == null ? null : program == 0 ? whole : program == 1 && card != null && id.equals(Edition.program1(game)) ? Edition.name(card) : Profile.of(id) != null ? Profile.of(id).name : null;
        if (name == null || name.isEmpty()) name = say("part {} of the game", String.valueOf(program + 1));
        File pack = null;
        String why = null;
        if (problem != null)
            why = !Programs.LACKS.equals(problem) ? problem
                    : say("Your game files of {} do not include {}. Add the full game with its update, then prepare it again.", whole, name);
        else if (Profile.of(id) == null && (program > 1 || !Profile.canGenerate(id)))
            why = say("This game of {} is not supported by this app yet, so it cannot be played for now. The collection's other games can still be played.", whole);
        else {
            pack = had != null ? new File(had) : card != null && card.titleId.equalsIgnoreCase(id) ? new File(card.packDir)
                    : program > 0 ? Programs.pack(this, game, id) : Folders.packFor(this, game, id);
            if (FrontendLaunch.playable(this, game, id, pack) == null)
                why = say("{} is not ready to play yet. On Home, open {} and press Play to see what it needs.", name, whole);
        }
        String reason = why, title = name;
        File ready = pack;
        ui.post(() -> {
            if (isFinishing() || isDestroyed()) return;
            if (reason == null) play(id, title, game, ready);
            else cannot(reason, program);
        });
    }

    /** An English sentence of the app's tables in its language, each {} filled in order; in Arabic a value stands in an isolate, as in AutoBackup.fill */
    private String say(String en, String... values) {
        String t = S2Hooks.t(this, en);
        boolean arabic = t.chars().anyMatch(x -> x >= 0x600 && x < 0x700);
        StringBuilder b = new StringBuilder();
        int from = 0;
        for (String v : values) {
            int i = t.indexOf("{}", from);
            if (i < 0) break;
            b.append(t, from, i).append(arabic ? "\u2068" + v + "\u2069" : v);
            from = i + 2;
        }
        return b.append(t, from, t.length()).toString();
    }

    private File game() { return new File(String.valueOf(getIntent().getStringExtra("game"))); }

    private void play(String id, String name, File game, File pack) {
        Intent to = new Intent(this, GameActivity.class).putExtras(getIntent()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra("title_id", id).putExtra("name", name).putExtra("pack", pack.getPath());
        to.removeExtra(Programs.OLD_PID);
        Game.touch(this, new Game(id, name, game.getPath(), pack.getPath()));   // as every start: the card of this game file is the one played last (AutoBackup)
        startActivity(to);
        GameReturn.remember(this, id, name, game.getPath(), pack.getPath());   // the app's icon goes back to this program while it runs
        finish();
    }

    /** The game asked for a program that cannot start: why, then Home, or the game's own first program (a collection's menu) again */
    private void cannot(String why, int program) {
        PadFocus.Builder b = new PadFocus.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert);
        b.setTitle(S2Hooks.t(this, "Cannot switch game")).setMessage(why).setCancelable(false).setPositiveButton(android.R.string.ok, (d, w) -> home(false));
        if (program > 0) b.setNegativeButton(say("Return to {}", String.valueOf(getIntent().getStringExtra("name"))), (d, w) -> home(true));
        b.show();
    }

    /** Home; again: with the game's own Play, which starts its first program */
    private void home(boolean again) {
        Intent to = new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        if (again) to.putExtra("frontend_game", game().getPath());
        startActivity(to);
        finish();
    }

    /** Back, pressed while the game ends, does not close the wait: nothing would come after it */
    @Override public void onBackPressed() { }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        super.onDestroy();
    }
}
