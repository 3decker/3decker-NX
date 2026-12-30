package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.PixelCopy;
import android.view.SurfaceView;
import android.view.View;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;
import dev.peanuts.ui.Sheet;

/**
 * 3DECKER-NX: save states of a Switch game (experimental, the game's setting Save states; the host's dm/host/hle_savestate.c, from SwitchUNative, MIT: NOTICE.md). The game
 * menu's Save states opens a sheet with the places, each with its picture, date and size, in the style of the classic consoles' (RetroPlay); a place offers Save, Load and
 * Delete. A state is of one build of the app and one version of the game, and holds the game's memory, never its save files: loading one leaves the save on the storage as it
 * is, and the game then saves over it with what the state knew. So Load asks first and copies the save before it.
 */
final class SaveStates {
    private SaveStates() {}

    private static final String TAG = "3decker-states";
    static final int SLOTS = 4;
    private static final int BOUND_AT = 112, BOUND_N = 96;   // hle_savestate.c hdr_t.bound: why a state loads in the run that made it only
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static boolean busy;                                          // UI thread: a state is being written or read
    private static final List<Integer> later = new ArrayList<>();         // the screen's events that came meanwhile

    /** Whether this app has them (the standard and Legacy ones; the Mali one only for a developer, below) and the player turned them on for this game */
    static boolean available(Context c) { return BuildConfig.NX_GENERIC_HOST && (!"mali".equals(BuildConfig.NX_FLAVOR) || developer(c)); }
    static boolean on(Context c, String titleId) { return available(c) && Prefs.saveStates(c, titleId) && !Pack.guestVulkan(titleId); }

    /** The Mali app carries them, but nobody has tried them on a phone with its engine: they stay hidden there unless env.txt in the app's folder has the line DM_MALI_SAVESTATES=1 (off by default; no screen offers it) */
    private static boolean developer(Context c) {
        File dir = c.getExternalFilesDir(null), f = dir == null ? null : new File(dir, "env.txt");
        boolean on = false;
        try {
            if (f != null && f.isFile()) for (String l : GameActivity.envLines(new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8))) if (l.startsWith("DM_MALI_SAVESTATES=")) on = l.equals("DM_MALI_SAVESTATES=1");
        } catch (IOException | SecurityException e) { return false; }
        return on;
    }

    // ---- What is known before the game starts ----

    /** Why this game cannot have them, whatever the player does (the host's words, hle_savestate.c allowed(); English), or null. pack: its prepared folder, null when it has none yet */
    static String never(Context c, String titleId, String pack) {
        if (!available(c)) return "this version of the app has no save states";
        if (Pack.guestVulkan(titleId)) return "this game draws with Vulkan by itself, and that cannot be saved yet";
        if (pack != null && !pack.isEmpty() && Pack.a32(new File(pack))) return "32-bit games cannot be saved this way yet";
        return null;
    }

    /** What only a run shows (OpenGL, code made while it runs, what it keeps in memory): the refusal of the last try in this game with this build of the app, or null. A file: the game runs in a process of its own */
    static String last(Context c, String titleId) {
        try {
            String[] s = new String(Files.readAllBytes(whyFile(c, titleId).toPath()), StandardCharsets.UTF_8).split("\n", 2);
            return s.length == 2 && s[0].equals(String.valueOf(installed(c))) && !s[1].isEmpty() ? s[1] : null;
        } catch (IOException e) { return null; }
    }

    /** After a try to save: kept when it is the game that cannot, not the moment or a mod; a state that was made takes it away */
    private static void tried(Context c, String titleId, boolean ok, String why) {
        File f = whyFile(c, titleId);
        try {
            if (ok) Files.deleteIfExists(f.toPath());
            else if (why != null && why.contains("cannot be saved") && !why.contains("code mod")) Files.write(f.toPath(), (installed(c) + "\n" + why).getBytes(StandardCharsets.UTF_8));
        } catch (IOException e) { android.util.Log.w(TAG, "why it cannot be saved: " + e); }
    }

    private static File whyFile(Context c, String id) { return new File(c.getFilesDir(), "states/" + id.replaceAll("[^0-9A-Za-z]", "") + ".why"); }

    /** The time this build was installed: a test build keeps its number */
    private static long installed(Context c) {
        try { return c.getPackageManager().getPackageInfo(c.getPackageName(), 0).lastUpdateTime; } catch (android.content.pm.PackageManager.NameNotFoundException e) { return 0; }
    }

    /** A reason of the host's as a sentence in the app's language */
    static String sentence(Context c, String why) {
        String w = why == null || why.isEmpty() ? "" : Lang.any(c, why);
        return w.isEmpty() ? w : Character.toUpperCase(w.charAt(0)) + w.substring(1) + ".";
    }

    /** The line of a game's page (GameAbout): whether this game can have them, and why not */
    static String pageLine(Context c, String titleId, String pack) {
        String no = never(c, titleId, pack), was = no == null ? last(c, titleId) : null;
        return Lang.format(c, "Save states: {}", no != null ? sentence(c, no) : was != null ? Lang.any(c, "They did not work the last time.") + " " + sentence(c, was) : Lang.any(c, "Experimental, off until you turn them on in the game's settings."));
    }

    /** The screen's events to the host (GameActivity): while a state is written or read the game's threads are the host's, so a suspension waits for its end */
    static void lifecycle(Object screen, int event) { if (!Native.EVENTS.takes(screen, event)) return; if (busy) later.add(event); else Native.EVENTS.lifecycle(event); }

    /** A game's states, inside the app: they are of one installed build and take hundreds of MB */
    private static File dir(Context c, String id) { return new File(c.getFilesDir(), "states/" + id.replaceAll("[^0-9A-Za-z]", "")); }

    /** The setting went off: the game's states stay in the app's storage with no place that shows them, so the player says whether they go (one question; nothing without states) */
    static void askLeftOvers(Activity a, String id) {
        File[] fs = dir(a, id).listFiles();
        long n = 0;
        if (fs != null) for (File f : fs) n += f.length();
        if (n == 0) return;
        new Sheet(a).setTitle(Lang.any(a, "Delete this game's states too?"))
                .setMessage(Lang.any(a, "They take {} on this device. The game's own save is not touched.").replace("{}", SaveStore.size(n)))
                .setPositiveButton(Lang.any(a, "Delete"), (d, w) -> { for (File f : fs) if (!f.delete() && f.exists()) android.util.Log.w(TAG, "cannot delete " + f.getName()); })
                .setNegativeButton(Lang.any(a, "Keep"), null).show();
    }

    static void open(Activity a, SurfaceView game) {
        if (busy || a.isFinishing() || a.isDestroyed()) return;
        new Slots(a, game, dir(a, String.valueOf(a.getIntent().getStringExtra("title_id")))).show();
    }

    private static final class Slots {
        final Activity a;
        final SurfaceView game;
        final File dir;

        Slots(Activity a, SurfaceView game, File dir) { this.a = a; this.game = game; this.dir = dir; }

        File state(int n) { return new File(dir, "slot" + n + ".state"); }
        File picture(int n) { return new File(dir, "slot" + n + ".jpg"); }
        File about(int n) { return new File(dir, "slot" + n + ".json"); }
        String t(String en) { return Lang.any(a, en); }

        void show() {
            Sheet.Body box = new Sheet.Body(a);
            AlertDialog[] sheet = {null};
            for (int n = 1; n <= SLOTS; n++) {
                int slot = n;
                View r = row(n);
                r.setOnClickListener(v -> { sheet[0].dismiss(); if (state(slot).isFile()) slot(slot); else save(slot); });
                box.row(r);
            }
            box.note(t("Experimental. A state is not the game's own save: keep saving in the game too. It loads only in the app version that made it."));
            sheet[0] = new Sheet(a).setTitle(t("Save states")).setView(box).setNegativeButton(t("Close"), null).show();
        }

        /** A place that holds a state: load it, replace it or delete it */
        void slot(int n) {
            String no = unusable(n);
            List<CharSequence> items = new ArrayList<>();
            List<Runnable> acts = new ArrayList<>();
            if (no == null) { items.add(t("Load state")); acts.add(() -> askLoad(n)); }
            items.add(t("Save here, over it")); acts.add(() -> save(n));
            items.add(t("Delete")); acts.add(() -> askDelete(n));
            Sheet s = new Sheet(a).setTitle(Lang.format(a, "Slot {}", n)).setItems(items.toArray(new CharSequence[0]), (d, w) -> acts.get(w).run()).setNegativeButton(t("Cancel"), null);
            if (no != null) s.setMessage(t(no));
            s.show();
        }

        void askDelete(int n) {
            new Sheet(a).setTitle(t("Delete this state?")).setMessage(t("The game's own save is not touched."))
                    .setPositiveButton(t("Delete"), (d, w) -> { delete(n); show(); }).setNegativeButton(t("Cancel"), null).show();
        }

        void delete(int n) { for (File f : new File[] {state(n), picture(n), about(n)}) if (f.exists() && !f.delete()) Native.note("save states: cannot delete " + f.getName()); }

        void askLoad(int n) {
            new Sheet(a).setTitle(t("Load this state?"))
                    .setMessage(t("What you did since then is lost. The game's own save stays as it is now, but when the game saves again it writes over it with the progress of this state. A copy of the save is made first."))
                    .setPositiveButton(t("Load"), (d, w) -> load(n)).setNegativeButton(t("Cancel"), null).show();
        }

        /** Why the state in this place cannot load now, or null */
        String unusable(int n) {
            long made = -1, run = 0;
            try {
                JSONObject o = new JSONObject(new String(Files.readAllBytes(about(n).toPath()), StandardCharsets.UTF_8));
                made = o.optLong("app", -1);
                run = o.optLong("run");
            } catch (Exception e) { /* no notes: the host reads the file itself and says */ }
            if (made != -1 && made != version()) return "Made with another version of the app: it cannot load.";
            return !bound(n).isEmpty() && run != run() ? "It could only load until the game was closed." : null;
        }

        /** What was open when the state was made and only that run of the game has; empty: it loads after a restart too */
        String bound(int n) {
            byte[] h = new byte[BOUND_AT + BOUND_N];
            try (RandomAccessFile f = new RandomAccessFile(state(n), "r")) { f.readFully(h); } catch (IOException e) { return ""; }
            int e = BOUND_AT;
            while (e < h.length && h[e] != 0) e++;
            return new String(h, BOUND_AT, e - BOUND_AT, StandardCharsets.UTF_8);
        }

        /** This run of the game's process */
        long run() { return android.os.Process.getStartElapsedRealtime() ^ (long) android.os.Process.myPid() << 40; }

        long version() { return installed(a); }

        View row(int n) {
            LinearLayout r = PUi.row(a);
            r.setGravity(Gravity.CENTER_VERTICAL);
            int pad = PUi.dp(a, 8);
            r.setPadding(pad, pad, pad, pad);
            r.setBackground(PUi.ripple(a, PUi.round(0, PUi.dp(a, 12), 0, 0)));
            r.setFocusable(true);
            File f = state(n);
            boolean there = f.isFile();
            ImageView p = new ImageView(a);
            p.setBackgroundColor(0xFF000000);
            p.setScaleType(ImageView.ScaleType.FIT_CENTER);
            p.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            Bitmap b = there ? BitmapFactory.decodeFile(picture(n).getPath()) : null;
            if (b != null) p.setImageBitmap(b);
            r.addView(p, new LinearLayout.LayoutParams(PUi.dp(a, 96), PUi.dp(a, 54)));
            Sheet.Body words = new Sheet.Body(a);
            words.add(Sheet.heading(a, Lang.format(a, "Slot {}", n)), 0);
            words.note(there ? when(f.lastModified()) + ", " + Math.max(1, f.length() >> 20) + " MB" : t("Empty"));
            String no = there ? unusable(n) : null;
            if (no != null) words.note(t(no));
            else if (there && !bound(n).isEmpty()) words.note(t("Loads only until you close the game."));
            LinearLayout.LayoutParams lp = PUi.weight();
            lp.setMarginStart(PUi.dp(a, 14));
            r.addView(words, lp);
            return r;
        }

        String when(long ms) { return Lang.date(a, ms) + ", " + Lang.time(a, ms); }

        /** The sheet while the host works: it cannot be closed, and says how far it is */
        AlertDialog working(String title) {
            Sheet.Body box = new Sheet.Body(a);
            TextView pct = box.text("0 %");
            box.note(t("The game stands still for a moment. Keep it open until this is done."));
            AlertDialog d = new Sheet(a).setTitle(title).setView(box).setCancelable(false).show();
            UI.post(new Runnable() {
                @Override public void run() {
                    if (!busy) return;
                    int p = Native.stateProgress();
                    if (p >= 0) pct.setText(p + " %");
                    UI.postDelayed(this, 100);
                }
            });
            return d;
        }

        void save(int n) {
            if (busy) return;
            busy = true;
            Bitmap shot = game != null && game.getWidth() > 0 ? Bitmap.createBitmap(480, 270, Bitmap.Config.ARGB_8888) : null;
            AlertDialog d = working(Lang.format(a, "Saving to slot {}", n));
            if (shot == null) { save(n, null, d); return; }
            try { PixelCopy.request(game, shot, r -> save(n, r == PixelCopy.SUCCESS ? shot : null, d), UI); }
            catch (IllegalArgumentException e) { save(n, null, d); }   // no surface now: a state without a picture is as good
        }

        private void save(int n, Bitmap shot, AlertDialog d) {
            new Thread(() -> {
                String[] why = {""};
                boolean ok = false;
                try {
                    Files.createDirectories(dir.toPath());
                    Native.EVENTS.settle(HostEvents.SETTLE_MS);   // a pause asked just before comes first
                    ok = Native.stateSave(state(n).getPath(), why);
                    tried(a, String.valueOf(a.getIntent().getStringExtra("title_id")), ok, why[0]);   // (the host writes a temporary file and names it at the end: a state there before stays until then)
                    if (ok) {
                        Files.deleteIfExists(picture(n).toPath());
                        Files.write(about(n).toPath(), new JSONObject().put("app", version()).put("run", run()).toString().getBytes(StandardCharsets.UTF_8));
                        if (shot != null) try (FileOutputStream o = new FileOutputStream(picture(n))) { shot.compress(Bitmap.CompressFormat.JPEG, 85, o); }
                    }
                } catch (Exception e) {
                    android.util.Log.w(TAG, "a state's notes: " + e);
                    if (!ok) why[0] = "the file cannot be written";
                }
                boolean done = ok;
                UI.post(() -> {
                    end(d);
                    if (!done) { failed("The state was not saved", why[0]); return; }
                    toast(bound(n).isEmpty() ? Lang.format(a, "Saved to slot {}", n) : t("Saved, but it loads only until you close the game: a movie or a sound was open."));
                });
            }, "save-state").start();
        }

        void load(int n) {
            if (busy) return;
            File save = GameActivity.runSave();
            if (save == null) { loadNow(n); return; }
            if (InGamePanel.backingUp) { failed("The state was not loaded", "the save is being copied"); return; }
            busy = InGamePanel.backingUp = true;
            AlertDialog d = working(t("Copying the save"));
            File to = SaveUi.target(a, InGamePanel.game(a));
            new Thread(() -> {
                String err = null;
                for (int i = 0; i < 3; i++) {
                    try { SaveStore.backupRunning(save, to, SaveUi.stamp()); err = null; break; }
                    catch (IOException | RuntimeException e) {
                        err = String.valueOf(e.getMessage());
                        if (err.contains("no save folder")) { err = null; break; }   // no save yet: nothing to copy
                        try { Thread.sleep(400); } catch (InterruptedException ie) { break; }
                    }
                }
                String why = err;
                UI.post(() -> {
                    InGamePanel.backingUp = false;
                    end(d);
                    if (why == null) { loadNow(n); return; }
                    Native.note("[RED] save states: the save was not copied before a load: " + why);
                    failed("The state was not loaded", "the save could not be copied first");
                });
            }, "save-state").start();
        }

        private void loadNow(int n) {
            if (busy || a.isFinishing() || a.isDestroyed()) return;
            busy = true;
            AlertDialog d = working(Lang.format(a, "Loading slot {}", n));
            new Thread(() -> {
                String[] why = {""};
                Native.EVENTS.settle(HostEvents.SETTLE_MS);
                boolean ok = Native.stateLoad(state(n).getPath(), why);
                UI.post(() -> { end(d); if (!ok) failed("The state was not loaded", why[0]); });
            }, "save-state").start();
        }

        /** The host is done: the sheet goes, and what the screen did meanwhile reaches the host now */
        private void end(AlertDialog d) {
            busy = false;
            List<Integer> events = new ArrayList<>(later);
            later.clear();
            for (int e : events) Native.EVENTS.lifecycle(e);
            if (!a.isDestroyed() && d.isShowing()) d.dismiss();
        }

        private void failed(String title, String why) {
            if (a.isFinishing() || a.isDestroyed()) return;
            new Sheet(a).setTitle(t(title)).setMessage(sentence(a, why)).setPositiveButton(t("Close"), null).show();
        }

        private void toast(String s) { if (!a.isDestroyed()) android.widget.Toast.makeText(a, s, android.widget.Toast.LENGTH_LONG).show(); }
    }
}
