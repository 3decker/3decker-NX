package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.media.AudioDeviceCallback;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.Gravity;
import android.view.PixelCopy;
import android.view.View;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.Toast;

import androidx.activity.ComponentActivity;
import androidx.lifecycle.DefaultLifecycleObserver;
import androidx.lifecycle.Lifecycle;
import androidx.lifecycle.LifecycleOwner;

import com.swordfish.libretrodroid.GLRetroView;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;
import dev.peanuts.ui.Sheet;

import kotlin.Unit;
import kotlin.coroutines.Continuation;
import kotlin.coroutines.CoroutineContext;
import kotlin.coroutines.EmptyCoroutineContext;

/**
 * 3DECKER-NX: what the pause menu of every console on LibretroDroid shares (GbaActivity, N64Activity): three save states with their picture and date, fast forward at
 * 2x, 3x or 4x, and the automatic state of the moment the player leaves, offered at the next start and never loaded without a yes (RetroState has the files and the rules).
 * <p>
 * The core is asked for its state on LibretroDroid's drawing thread, where it runs: a core that draws with OpenGL (PlayStation above 1x) reads its picture memory from there only.
 * A file is written on a thread of its own, in order; close() waits for it before the process ends.
 */
final class RetroPlay {
    private static final String TAG = "nxretro";
    private static final int CORE_MS = 3000;     // the longest wait for the core: under Android's 5 s for a screen that does not answer
    private static final int PICTURE = 320;      // a state's picture, its longer side in pixels

    /** The game screen */
    interface Host {
        /** A sheet is over the game: it stands still and its buttons rest */
        void sheet();
        /** No sheet is left: the game goes on */
        void closed();
        /** The game runs now: no menu, on the screen */
        boolean playing();
    }

    private final ComponentActivity a;
    private final Host host;
    private final String console, title, name, core;
    private final File dir, states;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService files = Executors.newSingleThreadExecutor(r -> new Thread(r, "retro-state"));
    private HandlerThread copies;
    private GLRetroView view;
    private String game = "";     // the fingerprint (RetroState.game)
    private boolean ready;        // the game runs and the start's question is answered: leaving keeps an automatic state
    private boolean declined;
    private long startedAt;
    private Taken leaving;        // taken as the game stops, written once its battery save is on disk

    RetroPlay(ComponentActivity a, Host host, String console, String title, File dir, String name) {
        this.a = a;
        this.host = host;
        this.console = console;
        this.title = title;
        this.dir = dir;
        this.name = name;
        states = new File(dir, "states");
        String words = OtherGames.core(console);   // "mGBA 0.10.5 (LibretroDroid 0.14.0)": the core's part
        int lib = words.indexOf(" (");
        core = lib > 0 ? words.substring(0, lib) : words;
    }

    /** Which game this is, before it starts (RetroState.game) */
    void game(String mark) { game = mark; }

    /** The first picture is on the screen. save: the battery save the game started with, or null */
    void started(GLRetroView v, byte[] save) {
        view = v;
        startedAt = SystemClock.elapsedRealtime();
        // added after LibretroDroid's own observer, so told of the pause before it: the core and its drawing thread still work
        a.getLifecycle().addObserver(new DefaultLifecycleObserver() {
            @Override public void onPause(LifecycleOwner o) { leave(); }
            @Override public void onResume(LifecycleOwner o) { tell(unsaved.show()); autosaveOn(); }
        });
        RetroState.Info i = RetroState.info(auto());
        if (RetroState.offer(i, core, game)) ask(i, RetroState.saveChanged(i, save)); else { declined = i != null && !i.broken; ready = true; }   // not offered (another version of the emulator made it): it stays for a while too, for Load state
    }

    /** The emulator stopped: it is not asked for a state again */
    void stopped() { ready = false; view = null; fast = false; autosaveOff(); }

    // ---- The core

    /** On the thread the core runs on; null when it fails or does not answer. Never waits for ever */
    private <T> T core(Callable<T> what) {
        GLRetroView v = view;
        if (v == null) return null;
        FutureTask<T> t = new FutureTask<>(what);
        v.queueEvent(t);
        try { return t.get(CORE_MS, TimeUnit.MILLISECONDS); }
        catch (TimeoutException e) { t.cancel(false); Log.w(TAG, "the core did not answer"); }
        catch (ExecutionException e) { Log.w(TAG, "the core: " + e.getCause()); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        return null;
    }

    private boolean give(byte[] state) {
        GLRetroView v = view;
        return v != null && Boolean.TRUE.equals(core(() -> v.unserializeState(state, false)));
    }

    /** A state to the core. One it does not take may leave it half changed: it then goes back to where it was */
    private boolean load(byte[] state) {
        GLRetroView v = view;
        if (state == null || v == null) return false;
        byte[] was = core(() -> v.serializeState(false));
        if (give(state)) { auto.loaded(memory()); return true; }   // the save memory came with the state: not a save of the game (RetroAutosave)
        if (RetroState.usable(was)) give(was);
        return false;
    }

    // ---- Taking a state

    private static final class Taken {
        final byte[] state;
        final long time = System.currentTimeMillis();
        final CompletableFuture<Bitmap> screen;
        Taken(byte[] state, CompletableFuture<Bitmap> screen) { this.state = state; this.screen = screen; }
    }

    private Taken take() {
        GLRetroView v = view;
        if (v == null) return null;
        byte[] s = core(() -> v.serializeState(false));
        return RetroState.usable(s) ? new Taken(s, screen(v)) : null;
    }

    /** The game's picture on the screen, without the buttons over it; null in it when Android has none */
    private CompletableFuture<Bitmap> screen(GLRetroView v) {
        CompletableFuture<Bitmap> f = new CompletableFuture<>();
        try {
            int w = v.getWidth(), h = v.getHeight();
            float k = Math.min(1, 1.5f * PICTURE / Math.max(w, h));
            Bitmap b = Bitmap.createBitmap(Math.max(1, Math.round(w * k)), Math.max(1, Math.round(h * k)), Bitmap.Config.ARGB_8888);
            if (copies == null) { copies = new HandlerThread("retro-picture"); copies.start(); }
            PixelCopy.request(v, b, r -> f.complete(r == PixelCopy.SUCCESS ? b : null), new Handler(copies.getLooper()));
        } catch (RuntimeException e) {   // no surface now
            f.complete(null);
        }
        return f;
    }

    /** The picture as the file keeps it, or empty: a state without one is as good */
    private static byte[] jpeg(CompletableFuture<Bitmap> screen) {
        try {
            Bitmap b = screen.get(1, TimeUnit.SECONDS);
            if (b == null) return new byte[0];
            int w = b.getWidth(), h = b.getHeight();
            int[] px = new int[w * h];
            b.getPixels(px, 0, w, 0, 0, w, h);
            int[] in = RetroState.trim(px, w, h);
            Bitmap cut = Bitmap.createBitmap(b, in[0], in[1], in[2] - in[0], in[3] - in[1]);
            float k = Math.min(1, (float) PICTURE / Math.max(cut.getWidth(), cut.getHeight()));
            Bitmap small = Bitmap.createScaledBitmap(cut, Math.max(1, Math.round(cut.getWidth() * k)), Math.max(1, Math.round(cut.getHeight() * k)), true);
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            return small.compress(Bitmap.CompressFormat.JPEG, 85, o) ? o.toByteArray() : new byte[0];
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (ExecutionException | TimeoutException | RuntimeException e) {
            Log.w(TAG, "a state's picture: " + e);
        }
        return new byte[0];
    }

    /** On the files' thread */
    private RetroState.Result write(File f, Taken t, byte[] save) {
        RetroState.Info i = new RetroState.Info();
        i.core = core;
        i.game = game;
        i.time = t.time;
        i.save = save != null && save.length > 0;
        i.saveCrc = i.save ? RetroState.crc(save) : 0;
        i.picture = jpeg(t.screen);
        return RetroState.write(f, i, t.state, dir.getUsableSpace());
    }

    // ---- The automatic state

    private File auto() { return RetroState.auto(dir, name, game); }

    /** The game is about to stop (the app goes to the background, or the game is closed) */
    private void leave() {
        leaving = null;
        if (!ready || !keeps() || SmallFiles.PS2.equals(console) || auto().isFile() && RetroState.keepOld(declined, SystemClock.elapsedRealtime() - startedAt)) return;
        leaving = take();
        if (leaving == null) Log.w(TAG, "no automatic state: the core gave none");
    }

    /** The game stopped and its battery save is on disk (onPause's end). save: that save, or null */
    void left(byte[] save) {
        Taken t = leaving;
        leaving = null;
        if (t == null) return;
        files.execute(() -> {
            RetroState.Result r = write(auto(), t, save);
            Log.i(TAG, "automatic state: " + r);
        });
    }

    // ---- The battery save while the game is played (RetroAutosave: when; RetroSave: how)

    private final RetroAutosave auto = new RetroAutosave();
    private RetroSave battery;
    private volatile int turn;   // a write that waits for the files' thread is made only in its own turn: the one the player leaves with takes it
    private final Runnable look = new Runnable() {
        @Override public void run() {
            if (host.playing()) lookNow(false); else auto.still();
            main.postDelayed(this, RetroAutosave.LOOK_MS);
        }
    };

    /** The game runs, with this battery save: from now on it is written while it is played too */
    void autosave(RetroSave battery) {
        this.battery = battery;
        autosaveOn();
    }

    private void autosaveOn() {
        main.removeCallbacks(look);
        auto.still();
        if (battery != null && view != null && a.getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.STARTED)) main.postDelayed(look, 0);
    }

    /** The screen writes the save itself now (the player leaves, the emulator stopped): no look and no waiting write after this */
    void autosaveOff() {
        main.removeCallbacks(look);
        turn++;
    }

    /** The pause menu opens: a save the game has finished is written now */
    void menuOpens() { if (battery != null && view != null) lookNow(true); }

    /** The core's save memory, on the screen's thread, which ends the core: never after that. Null when it cannot be read */
    private byte[] memory() {
        GLRetroView v = view;
        if (v == null || !a.getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.CREATED)) return null;
        try { return v.serializeSRAM(false); }
        catch (RuntimeException e) { Log.w(TAG, "battery save not read from the core: " + e); return null; }
    }

    private void lookNow(boolean menu) {
        byte[] now = memory();
        if (!auto.look(now, battery.bytes(), SystemClock.elapsedRealtime(), menu)) return;
        int mine = turn;
        files.execute(() -> {
            boolean written = battery.write(now, () -> turn == mine);
            if (turn == mine) main.post(() -> { if (turn == mine) battery(now, written); });
        });
    }

    private final RetroUnsaved unsaved = new RetroUnsaved();

    /**
     * The battery save the core gave (null or empty: a game without one), and whether it was written. When not, the player is told, once a run: now with the
     * game in front, else when it comes back (RetroUnsaved). A game that ends does not come back: Android's own notice then, which outlives this screen
     */
    void battery(byte[] now, boolean written) {
        if (now == null || now.length == 0) return;
        if (written) { unsaved.saved(); return; }
        boolean full = dir.getUsableSpace() < 1 << 20;
        Log.w(TAG, "battery save not written" + (full ? ": no free space" : ""));
        tell(unsaved.failed(SaveNotice.text(full ? 28 : 5, Lang.spanish(a)), a.getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.RESUMED)));   // ENOSPC, else EIO
        String last = a.isFinishing() ? unsaved.show() : null;
        if (last != null) dev.peanuts.ui.Toasts.makeText(a.getApplicationContext(), Lang.any(a, last), Toast.LENGTH_LONG).show();
    }

    private void tell(String notice) {
        if (notice != null) main.post(() -> { if (!a.isDestroyed()) dev.peanuts.ui.Toasts.makeText(a, notice, Toast.LENGTH_LONG).show(); });
    }

    /** The process ends with the game: first what is still being written */
    void close() {
        autosaveOff();
        files.shutdown();
        try { if (!files.awaitTermination(4, TimeUnit.SECONDS)) Log.w(TAG, "a state was still being written"); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    private void ask(RetroState.Info i, boolean saveChanged) {
        host.sheet();
        boolean[] yes = {false};
        Sheet.Body box = new Sheet.Body(a);
        Bitmap b = bitmap(i);
        if (b != null) {
            ImageView p = new ImageView(a);
            p.setImageBitmap(b);
            p.setScaleType(ImageView.ScaleType.FIT_CENTER);
            p.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            LinearLayout.LayoutParams lp = PUi.fill();
            lp.height = PUi.dp(a, 150);
            p.setLayoutParams(lp);
            box.group(p);
        }
        box.text(Lang.format(a, "Do you want to go on from where you left it ({})?", when(i.time)));
        if (saveChanged) box.note(Lang.any(a, "The game's save has changed since then, and going on from there may bring back the older one. The save it has now stays in Restore an earlier save, on the game's page."));
        new Sheet(a).setTitle(title).setView(box)
                .setPositiveButton(Lang.any(a, "Continue where you left off"), (d, w) -> yes[0] = true)
                .setNegativeButton(Lang.any(a, "Start normally"), null)
                .setOnDismissListener(d -> {
                    if (a.isFinishing() || a.isDestroyed()) return;   // not answered: the state stays
                    byte[] s = yes[0] ? RetroState.state(auto()) : null;
                    if (yes[0]) resume(s, 4); else { declined = true; ready = true; }
                    host.closed();
                }).show();
    }

    /** The automatic state to the core; one that is still starting (Nintendo 64) refuses at first, so it runs a little and is asked again */
    private void resume(byte[] state, int tries) {
        if (a.isFinishing() || a.isDestroyed() || view == null) return;
        if (load(state)) { ready = true; toast(Lang.any(a, "State loaded")); return; }
        if (state != null && tries > 1) { main.postDelayed(() -> resume(state, tries - 1), 400); return; }
        declined = true;   // the state stays for a while, as after a no
        ready = true;
        toast(Lang.any(a, "The state could not be loaded"));
    }

    // ---- The menu

    /** The pause menu's lines of this class */
    void menu(List<String> items, List<Runnable> acts) {
        if (keeps()) {
            boolean has = any();
            items.add(Lang.any(a, "Save state")); acts.add(() -> slots(true));
            items.add(Lang.any(a, has ? "Load state" : "Load state (none yet)")); acts.add(() -> { if (has) slots(false); });
        }
        items.add(fastWords()); acts.add(this::fastToggle);
        items.add(Lang.any(a, "Fast forward speed")); acts.add(this::speeds);
    }

    /**
     * Xbox 360's emulator has no save states (X360), and Saturn's says its own are good only until the game is closed (RETRO_SERIALIZATION_QUIRK_SINGLE_SESSION).
     * PlayStation 2 has the three slots, no automatic one: up to 68 MB each time the app goes to the background
     */
    private boolean keeps() { return !SmallFiles.X360.equals(console) && !SmallFiles.SATURN.equals(console); }

    private boolean any() {
        boolean any = RetroState.info(auto()) != null;
        for (int n = 1; n <= RetroState.SLOTS; n++) any |= slot(n).isFile();
        return any;
    }

    String fastWords() { return fast ? Lang.any(a, "Normal speed") : Lang.format(a, "Fast forward ({}x)", Math.min(speed(), phoneMax)); }

    void fastToggle() { fast(!fast); }

    /** The slots straight from the second screen's buttons (RetroPanel), over the running game: it stands still under them */
    void openSlots(boolean save) {
        if (view == null) return;
        if (!keeps()) { toast(Lang.any(a, save ? "The state could not be saved" : "The state could not be loaded")); return; }
        if (!save && !any()) { toast(Lang.any(a, "Load state (none yet)")); return; }
        menuOpens();   // a save the game has finished is written first
        slots(save);
    }

    /** For the second screen's pages (SecondWindow): the game's view, null while there is none, and its name in the settings */
    android.view.SurfaceView picture() { return view; }
    String key() { return console + "/" + name; }

    private File slot(int n) { return RetroState.slot(states, name, n); }

    /** The slots, each with its picture and date; to load, the automatic state too */
    private void slots(boolean save) {
        if (view == null) return;
        host.sheet();
        Sheet.Body box = new Sheet.Body(a);
        Runnable[] next = {host::closed};   // what follows the sheet: the game, or a question first
        android.app.AlertDialog[] sheet = {null};
        for (int n = 1; n <= RetroState.SLOTS + (save ? 0 : 1); n++) {
            boolean auto = n > RetroState.SLOTS;
            File f = auto ? auto() : slot(n);
            RetroState.Info i = RetroState.info(f);
            if (auto && i == null) continue;
            int slot = n;
            View row = row(auto ? Lang.any(a, "Automatic, from when you left the game") : Lang.format(a, "Slot {}", n), i);
            if (!save && (i == null || i.broken)) { row.setAlpha(0.5f); row.setEnabled(false); }
            else row.setOnClickListener(v -> {
                next[0] = () -> { if (save) save(slot, i); else load(f, i); };
                sheet[0].dismiss();
            });
            box.row(row);
        }
        if (save) box.note(Lang.any(a, "The state a slot had is replaced."));
        sheet[0] = new Sheet(a).setTitle(Lang.any(a, save ? "Save state" : "Load state")).setView(box).setNegativeButton(Lang.any(a, "Cancel"), null)
                .setOnDismissListener(d -> { if (!a.isFinishing() && !a.isDestroyed()) next[0].run(); }).show();
    }

    private View row(String head, RetroState.Info i) {
        LinearLayout r = PUi.row(a);
        r.setGravity(Gravity.CENTER_VERTICAL);
        int pad = PUi.dp(a, 8);
        r.setPadding(pad, pad, pad, pad);
        r.setBackground(PUi.ripple(a, PUi.round(0, PUi.dp(a, 12), 0, 0)));
        r.setFocusable(true);
        ImageView p = new ImageView(a);
        p.setBackgroundColor(0xFF000000);
        p.setScaleType(ImageView.ScaleType.FIT_CENTER);
        p.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        Bitmap b = i == null ? null : bitmap(i);
        if (b != null) p.setImageBitmap(b);
        r.addView(p, new LinearLayout.LayoutParams(PUi.dp(a, 96), PUi.dp(a, 72)));
        Sheet.Body words = new Sheet.Body(a);
        words.add(Sheet.heading(a, head), 0);
        words.note(i == null ? Lang.any(a, "Empty") : when(i.time));
        String why = i == null ? null : i.broken ? "This state is damaged and cannot be read." : RetroState.otherGame(i, game) ? "Of another game whose file has the same name."
                : RetroState.otherCore(i, core) ? "Made by another version of the emulator." : null;
        if (why != null) words.note(Lang.any(a, why));
        LinearLayout.LayoutParams lp = PUi.weight();
        lp.setMarginStart(PUi.dp(a, 14));
        r.addView(words, lp);
        return r;
    }

    private static Bitmap bitmap(RetroState.Info i) { return i.picture.length == 0 ? null : BitmapFactory.decodeByteArray(i.picture, 0, i.picture.length); }

    private String when(long ms) { return Lang.date(a, ms) + ", " + Lang.time(a, ms); }

    private void save(int n, RetroState.Info there) {
        if (there != null && !there.broken && RetroState.otherGame(there, game)) {
            question("This slot has a state of another game whose file has the same name. Replace it?", "Replace", () -> save(n));
            return;
        }
        save(n);
        host.closed();
    }

    private void save(int n) {
        Taken t = take();
        if (t == null) { toast(Lang.any(a, "The state could not be saved")); return; }
        files.execute(() -> {
            RetroState.Result r = write(slot(n), t, null);
            main.post(() -> toast(Lang.any(a, r == RetroState.Result.OK ? "State saved" : r == RetroState.Result.NO_SPACE ? "There is not enough free space to save the state." : "The state could not be saved")));
        });
    }

    private void load(File f, RetroState.Info i) {
        Runnable go = () -> toast(Lang.any(a, load(RetroState.state(f)) ? "State loaded" : "The state could not be loaded"));
        if (RetroState.otherGame(i, game)) question("This state is of another game whose file has the same name. It may not load, or the game may fail afterwards.", "Load anyway", go);
        else if (RetroState.otherCore(i, core)) question("Another version of the emulator made this state. It may not load, or the game may fail afterwards.", "Load anyway", go);
        else { go.run(); host.closed(); }
    }

    /** One more question over the paused game */
    private void question(String text, String yes, Runnable go) {
        boolean[] sure = {false};
        new Sheet(a).setTitle(title).setMessage(Lang.any(a, text)).setPositiveButton(Lang.any(a, yes), (d, w) -> sure[0] = true).setNegativeButton(Lang.any(a, "Cancel"), null)
                .setOnDismissListener(d -> {
                    if (a.isFinishing() || a.isDestroyed()) return;
                    if (sure[0]) go.run();
                    host.closed();
                }).show();
    }

    // ---- Fast forward

    private boolean fast, listening;
    private int now = 1;                           // the speed the game has
    private int phoneMax = RetroSpeed.MAX;         // what this phone kept up with in this game
    private int pictures, slow;
    private boolean counting;

    /** This process's own preferences, one file a console, as RetroPads' */
    private SharedPreferences prefs() { return a.getSharedPreferences("retro_play_" + console, Context.MODE_PRIVATE); }

    private int speed() { return RetroSpeed.of(prefs().getInt("fast", RetroSpeed.USUAL)); }

    private void speeds() {
        host.sheet();
        Sheet.Body box = new Sheet.Body(a);
        String[] words = new String[RetroSpeed.SPEEDS.length];
        int at = 0;
        for (int i = 0; i < words.length; i++) {
            words[i] = RetroSpeed.SPEEDS[i] + "x";
            if (RetroSpeed.SPEEDS[i] == Math.min(speed(), phoneMax)) at = i;
        }
        box.group(Sheet.tabs(a, words, at, i -> {
            prefs().edit().putInt("fast", RetroSpeed.SPEEDS[i]).apply();
            phoneMax = RetroSpeed.MAX;   // asked for again: tried again
        }));
        box.note(Lang.any(a, "The sound may crackle at 3x and 4x. With Bluetooth or HDMI sound it goes up to 2x."));
        box.note(Lang.any(a, "For every game of this console."));
        new Sheet(a).setTitle(Lang.any(a, "Fast forward speed")).setView(box).setPositiveButton(Lang.any(a, "Done"), null)
                .setOnDismissListener(d -> {
                    if (a.isFinishing() || a.isDestroyed()) return;
                    if (fast) fast(true);
                    host.closed();
                }).show();
    }

    private void fast(boolean on) {
        GLRetroView v = view;
        if (v == null) return;
        fast = on;
        int want = Math.min(speed(), phoneMax), sound = on ? soundMax() : RetroSpeed.MAX;
        now = on ? Math.min(want, sound) : 1;
        v.setFrameSpeed(now);
        slow = 0;
        if (!on) return;
        if (now < want) toast(Lang.format(a, "This sound output does not go faster: fast forward is at {}x now.", now));
        listen(v);
        main.removeCallbacks(watch);
        pictures = -1;
        main.postDelayed(watch, 1000);
    }

    /** Pictures a second while it goes fast: three slow seconds in a row, and it goes on one step lower */
    private final Runnable watch = new Runnable() {
        @Override public void run() {
            if (!fast || view == null || a.isDestroyed()) return;
            boolean plays = host.playing();
            if (plays && pictures >= 0 && RetroSpeed.sustained(now, pictures) < now) slow++; else slow = 0;
            pictures = plays ? 0 : -1;   // the second a menu closes in is not a whole one
            if (slow >= 3) {
                phoneMax = RetroSpeed.sustained(now, 0);
                now = phoneMax;
                slow = 0;
                view.setFrameSpeed(now);
                toast(Lang.format(a, "This phone cannot run this game any faster: fast forward is at {}x now.", now));
            }
            main.postDelayed(this, 1000);
        }
    };

    /** Counts the pictures (LibretroDroid tells of each on the main thread), and slows down when a sound output that cannot follow is connected */
    private void listen(GLRetroView v) {
        if (!counting) {
            counting = true;
            v.getGLRetroEvents().collect((e, k) -> { if (pictures >= 0) pictures++; return Unit.INSTANCE; }, new Continuation<Unit>() {
                @Override public CoroutineContext getContext() { return EmptyCoroutineContext.INSTANCE; }
                @Override public void resumeWith(Object result) { }
            });
        }
        AudioManager m = a.getSystemService(AudioManager.class);
        if (listening || m == null) return;
        listening = true;
        m.registerAudioDeviceCallback(new AudioDeviceCallback() {
            @Override public void onAudioDevicesAdded(AudioDeviceInfo[] added) { if (fast && now > soundMax()) fast(true); }
        }, main);
    }

    private int soundMax() {
        AudioManager m = a.getSystemService(AudioManager.class);
        if (m == null) return RetroSpeed.USUAL;
        boolean slow = false;
        for (AudioDeviceInfo d : m.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) switch (d.getType()) {
            case AudioDeviceInfo.TYPE_BLUETOOTH_A2DP: case AudioDeviceInfo.TYPE_HDMI: case AudioDeviceInfo.TYPE_HDMI_ARC: case AudioDeviceInfo.TYPE_LINE_DIGITAL:
            case AudioDeviceInfo.TYPE_DOCK: case AudioDeviceInfo.TYPE_IP: case AudioDeviceInfo.TYPE_HEARING_AID:
            case 25: case 26: case 27: case 29: case 30:   // casting (REMOTE_SUBMIX), BLE_HEADSET, BLE_SPEAKER, HDMI_EARC, BLE_BROADCAST: names newer than Android 10
                slow = true;
                break;
            default:
                break;
        }
        try {
            double frames = Double.parseDouble(m.getProperty(AudioManager.PROPERTY_OUTPUT_FRAMES_PER_BUFFER)), rate = Double.parseDouble(m.getProperty(AudioManager.PROPERTY_OUTPUT_SAMPLE_RATE));
            return RetroSpeed.audioMax(1000 * frames / rate, slow);
        } catch (RuntimeException e) {   // a phone that does not say
            return RetroSpeed.USUAL;
        }
    }

    private void toast(String s) { if (!a.isDestroyed()) dev.peanuts.ui.Toasts.makeText(a, s, Toast.LENGTH_SHORT).show(); }
}
