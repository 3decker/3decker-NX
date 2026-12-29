package dev.nxnative.android;

import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

/**
 * An application of several programs: a collection and the games its menu starts, a Switch game and its Switch 2 Edition. The host starts once per process, so
 * when a game starts another program (nn::oe::ExecuteProgram), restarts itself, or a program that another one started ends, {@link #ask} hands over: ProgramLaunch,
 * in the launcher's process, waits for this game process to end and starts the other program in a new one. Each program has its own title ID, code, shaders and
 * pack (DumpLayout.programId, pack_android.py --program); the save and the game's settings are the application's.
 * <p>
 * 3DECKER-NX: after Asterwake 2.0.1. A program that cannot start is said by ProgramLaunch in a dialog, as the Switch 1 side's ProgramSwitchActivity does
 */
final class Programs {
    private Programs() {}

    /** ProgramLaunch's intent, and the new game screen's: what the host gets back in its environment (hle_oe.c, hle_account.c) */
    static final String PROGRAM = "program", OLD_PID = "program_old_pid", PARAM = "program_param", PREVIOUS = "program_previous", USERS = "program_users", STARTED = "program_started";   // STARTED: another program started it, also after it restarted itself
    /** Why the program cannot start, found before the hand-over: LACKS (the game files do not hold it) or the error's own words */
    static final String PROBLEM = "program_problem", LACKS = "lacks";
    private static final int HAND_OVER_S = 5;

    private static volatile GameActivity screen;

    static void screen(GameActivity a) { screen = a; }

    static void gone(GameActivity a) { if (screen == a) screen = null; }

    /**
     * Called by nxlaunch.c on a thread of its own while the game's thread waits: asked is a program's index, RunGuard.RESTART or RunGuard.ENDED. True once
     * ProgramLaunch is on its way (to the other program, or to say why there is none), and this process then ends as at Stop; false: nothing starts, and the host
     * ends unless the game had ended itself
     */
    static boolean ask(int asked, byte[] param, String users) {
        GameActivity a = screen;
        if (a == null) { Native.note("[RED] programs: the game's screen is closed: program " + asked + " does not start"); return false; }
        Intent now = a.getIntent();
        int running = Profile.program(a.titleId());
        int next = RunGuard.nextProgram(asked, running, now.getBooleanExtra(STARTED, false));
        if (next < 0) return false;
        File game = new File(String.valueOf(now.getStringExtra("game")));
        String id = null, problem = null;
        try {
            id = next == running ? a.titleId() : next == 0 ? Pack.titleIdOf(game) : DumpLayout.programId(game, next);
            if (id == null || Profile.program(id) != next) { id = null; problem = LACKS; }
        } catch (IOException e) {   // the file could not be read: that says nothing about what it holds
            problem = String.valueOf(e.getMessage());
        }
        if (problem != null) Native.note("[RED] programs: program " + next + (LACKS.equals(problem) ? " is not in " + game.getName() : ": " + problem));
        Intent to = new Intent(a, ProgramLaunch.class).putExtras(now).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra("title_id", id).putExtra(PROGRAM, next).putExtra(OLD_PID, android.os.Process.myPid())
                .putExtra(PARAM, hex(param)).putExtra(PREVIOUS, running).putExtra(USERS, users)
                .putExtra(STARTED, next != running || now.getBooleanExtra(STARTED, false)).putExtra(PROBLEM, problem);
        if (next != running) to.removeExtra("pack");   // the program's own: ProgramLaunch finds it
        FutureTask<Boolean> over = new FutureTask<>(() -> a.handOver(to));
        a.runOnUiThread(over);
        boolean taken;
        try {
            taken = over.get(HAND_OVER_S, TimeUnit.SECONDS);
        } catch (TimeoutException e) {
            taken = !over.cancel(false);   // not cancelled: it ran after all
        } catch (InterruptedException | ExecutionException e) {
            taken = false;
        }
        Native.note(taken ? "programs: program " + running + " hands over to program " + next + " (" + id + ")" : "[RED] programs: program " + next + " could not be started");
        return taken;
    }

    static String hex(byte[] b) {
        StringBuilder s = new StringBuilder(b.length * 2);
        for (byte x : b) s.append(Character.forDigit(x >> 4 & 15, 16)).append(Character.forDigit(x & 15, 16));
        return s.toString();
    }

    /**
     * The pack of program n &gt; 0 of a game: the app's packs/&lt;its ID&gt;, else &lt;its ID&gt;-work/android-pack beside the game as pack_android.py writes it, else
     * the one the phone prepared for the generic host, packs/&lt;its ID&gt;-&lt;build&gt; (not the wider Folders.packFor, whose Pack.find takes any pack inside the
     * dump folder, program 0's too). null when it has none yet
     */
    static File pack(Context c, File game, String id) {
        File g = game.getAbsoluteFile();
        for (File d : new File[] {AppStorage.pack(c, id), new File(g.getParentFile(), id + "-work/android-pack"), AppStorage.pack(c, g, id)})
            if (new File(d, "pack.tsv").isFile()) return d;
        return null;
    }
}
