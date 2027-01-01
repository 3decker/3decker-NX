package dev.nxnative.android;

import android.app.Activity;
import android.app.Service;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Message;
import android.os.Messenger;
import android.os.RemoteException;
import android.util.Log;

/**
 * 3DECKER-NX: what the phone's own GPU driver has, asked before the first Prepare (ApkGate), without a screen. Until then only the Readiness screen and a game's start asked
 * it, so a player waited for a whole Prepare to learn that no game opens there. The same question as theirs (Native.readiness), in a process of its own (":gpucheck"): a
 * process opens one driver for its whole life, and a driver that fails takes only that process down. The process ends with its answer. The launcher keeps the facts as the
 * other two do (Prefs.rememberFacts); without an answer nothing is known, nothing is said and the Prepare goes on.
 */
public final class GpuCheck extends Service {
    private static final String TAG = dev.peanuts.LogTags.NXNATIVE, FACTS = "facts";
    private static final long WAIT_MS = 8000;
    private static boolean running;   // main thread

    private final Messenger door = new Messenger(new Handler(Looper.getMainLooper(), m -> {
        Messenger back = m.replyTo;
        if (back != null) new Thread(() -> {
            String f;
            try {
                Native.load(Profile.first().titleId);   // any game's host asks the driver, as on the Readiness screen
                f = Native.readiness(new String[0]);
            } catch (RuntimeException e) { f = "unchecked=" + e.getMessage(); }
            Message r = Message.obtain();
            Bundle b = new Bundle();
            b.putString(FACTS, f);
            r.setData(b);
            try { back.send(r); } catch (RemoteException e) { /* the launcher is gone */ }
        }, "nxreadiness").start();
        return true;
    }));

    @Override public IBinder onBind(Intent i) { return door.getBinder(); }

    @Override public void onDestroy() {
        super.onDestroy();
        android.os.Process.killProcess(android.os.Process.myPid());   // the driver and the host's memory with it: the next check opens the driver again
    }

    /** then runs once on the main thread: true with the phone's own driver's facts read now and kept, false without an answer (too late, no process, an error): what an earlier
     *  check kept is then not today's. Main thread, and not while one runs (ApkGate keeps the taps) */
    static void run(Activity a, java.util.function.Consumer<Boolean> then) {
        if (running) return;
        running = true;
        Context app = a.getApplicationContext();
        Handler ui = new Handler(Looper.getMainLooper());
        ServiceConnection[] conn = new ServiceConnection[1];
        java.util.function.Consumer<String> end = f -> {
            if (!running || conn[0] == null) return;
            running = false;
            ui.removeCallbacksAndMessages(null);
            try { app.unbindService(conn[0]); } catch (RuntimeException e) { /* not bound */ }
            conn[0] = null;
            java.util.Map<String, String> read = f == null ? null : Readiness.facts(f);
            boolean ok = Recommend.known(read) && !read.containsKey("error") && !read.containsKey("unchecked");
            if (ok) Prefs.rememberFacts(app, Recommend.SYSTEM, f);
            Log.i(TAG, "GPU check before a Prepare: " + (f == null ? "no answer" : ok ? "answered" : "nothing read"));
            then.accept(ok);
        };
        Messenger reply = new Messenger(new Handler(Looper.getMainLooper(), m -> { end.accept(m.getData().getString(FACTS)); return true; }));
        conn[0] = new ServiceConnection() {
            @Override public void onServiceConnected(ComponentName n, IBinder b) {
                Message m = Message.obtain();
                m.replyTo = reply;
                try { new Messenger(b).send(m); } catch (RemoteException e) { end.accept(null); }
            }
            @Override public void onServiceDisconnected(ComponentName n) { end.accept(null); }   // the driver took the process down
        };
        boolean bound;
        try { bound = app.bindService(new Intent(app, GpuCheck.class), conn[0], Context.BIND_AUTO_CREATE); }
        catch (RuntimeException e) { Log.w(TAG, "GPU check before a Prepare did not start: " + e); bound = false; }
        if (!bound) { end.accept(null); return; }
        dev.peanuts.ui.Toasts.makeText(a, "Checking…", android.widget.Toast.LENGTH_SHORT).show();
        ui.postDelayed(() -> end.accept(null), WAIT_MS);
    }
}
