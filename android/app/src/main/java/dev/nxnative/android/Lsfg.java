package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;
import android.view.View;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.TextView;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.List;

/**
 * Lossless Scaling frame generation (LSFG): the user's own Lossless.dll and the settings. The DLL is never part of the APK: the launcher looks for it in a few known places on
 * the phone's storage (it has All files access), takes the first it finds, and keeps a copy in the app's private files; the user can also pick it by hand. The host reads
 * the copy (DM_LSFG_DLL) and the settings (DM_LSFG*), and takes changes made while the game runs through Native.frameGenSet.
 */
final class Lsfg {
    private Lsfg() {}

    /** The places looked in, in order; then the app's own folders */
    static final String[] KNOWN = {"/storage/emulated/0/Documents/Emulation/bios/Lossless.dll", "/storage/emulated/0/Switch2/Lossless.dll", "/storage/emulated/0/Download/Lossless.dll"};
    static final int[] MULTS = {2, 3, 4}, TARGETS = {0, 60, 90, 120}, FLOWS = {25, 50, 75, 100};
    /** 3DECKER-NX: the engine (DM_FG_ENGINE, vka_framegen.c): 0 automatic (Lossless Scaling when a Lossless.dll is found, else built-in), 2 built-in (ZeroFG), 1 Lossless Scaling */
    static final int[] ENGINES = {0, 2, 1};

    static File privateCopy(Context c) { return new File(c.getFilesDir(), "lsfg/Lossless.dll"); }

    /** 3DECKER-NX: Legacy's frame generation is experimental: Vulkan 1.1 / 1.2 drivers, where it was never run before; the host turns it off for the run where the
     *  driver lacks what it needs (vka_framegen.c, "the GPU lacks ...") and the game tells the player once (GameActivity.fgNotice). Off by default, as everywhere */
    static final boolean EXPERIMENTAL = "legacy".equals(BuildConfig.NX_FLAVOR);
    /** The switch's name, marked experimental in Legacy */
    static String title() { return EXPERIMENTAL ? "Frame generation (experimental)" : "Frame generation"; }
    /** The status means frame generation cannot run on this phone's GPU or driver (either engine), as vka_framegen.c words it */
    static boolean cannotRun(String status) {
        if (status == null || !status.startsWith("-1 ")) return false;
        String why = status.substring(3);
        return why.startsWith("the GPU lacks") || why.startsWith("built-in frame generation (ZeroFG) unavailable");
    }

    private static SharedPreferences prefs(Context c) { return Prefs.of(c); }
    static boolean on(Context c) { return prefs(c).getBoolean("lsfg", false); }
    /** On or off for one game: its own (the game's page, the in-game panel), else Settings'. Only on / off is per game; the other three are for every game */
    static boolean on(Context c, String titleId) { return titleId == null ? on(c) : prefs(c).getBoolean(Prefs.gameKey("lsfg", titleId), on(c) && !BatterySaver.on(c, titleId)); }   // 3DECKER-NX: Battery saver: off unless turned on for this game
    static void on(Context c, String titleId, boolean v) { prefs(c).edit().putBoolean(titleId == null ? "lsfg" : Prefs.gameKey("lsfg", titleId), v).commit(); }
    static int multiplier(Context c) { return prefs(c).getInt("lsfg_mult", 2); }
    /** 3DECKER-NX: the engine for every game (ENGINES), live in game */
    static int engine(Context c) { return prefs(c).getInt("fg_engine", 0); }
    /** 3DECKER-NX: the engine's name as the Engine choice says it (Settings' row) */
    static String engineName(Context c) { int e = engine(c); return e == 2 ? "Built-in" : e == 1 ? "Lossless Scaling" : "Automatic"; }
    /** 3DECKER-NX: the launch log's frame generation line: on or off, why off (Battery saver), and which engine runs; the Lossless.dll search only when that engine can use it */
    static String launchNote(Context c, String titleId) {
        boolean on = on(c, titleId);
        if (!on) return "frame generation: off" + (titleId != null && on(c) && BatterySaver.on(c, titleId) && !prefs(c).contains(Prefs.gameKey("lsfg", titleId))
                ? " (Battery saver: on for a game only when switched on in that game's settings)" : "");
        boolean dll = note.startsWith("Lossless.dll from") || note.startsWith("Lossless.dll: ");
        int e = engine(c);
        boolean builtIn = e == 2 || (e == 0 && !dll);
        return "frame generation: on, engine " + engineName(c) + " -> " + (builtIn ? "built-in (ZeroFG, needs no Lossless.dll)" : "Lossless Scaling; " + note);
    }
    static int target(Context c) { return prefs(c).getInt("lsfg_target", 0); }
    /** Motion estimation resolution, % of the picture: 50 by default (at 1280x720 on an Adreno 740, 3x at the game's own 33 fps where 100 % was not worth one
     *  generated frame). The old Auto (0) was the full size: read as 100 */
    static int flow(Context c) { int v = prefs(c).getInt("lsfg_flow", 50); return v <= 0 ? 100 : v; }
    /** PEANUTS: automatic motion estimation (DM_LSFG_AUTOFLOW): the resolution above is the most it uses, lowered a step while frame generation takes over a quarter of the
     *  game's frame time on the GPU. On by default; off keeps the chosen resolution. From the next start */
    static boolean autoFlow(Context c) { return prefs(c).getBoolean("lsfg_autoflow", true); }
    /** PEANUTS: pause during movies (DM_LSFG_MOVIE): no frames generated while a game movie plays, so a player that takes one picture per game frame keeps its sound in step
     *  (Super Mario RPG's theater scenes). Off by default; from the next start */
    static boolean pauseMovies(Context c) { return prefs(c).getBoolean("lsfg_movie", false); }

    /** Where the DLL in use came from (for the main screen and the log) */
    static String note = "";

    private static boolean looksLikeDll(File f) {
        if (!f.isFile() || f.length() < 100_000) return false;
        try (InputStream in = new FileInputStream(f)) { return in.read() == 'M' && in.read() == 'Z'; } catch (IOException | SecurityException e) { return false; }
    }

    private static void copy(InputStream in, File to) throws IOException {
        File dir = to.getParentFile();
        if (dir != null && !dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot create " + dir);
        File tmp = new File(to.getPath() + ".part");
        try (OutputStream out = new FileOutputStream(tmp)) {
            byte[] b = new byte[1 << 16]; int n;
            while ((n = in.read(b)) > 0) out.write(b, 0, n);
        }
        if (!tmp.renameTo(to)) throw new IOException("cannot replace " + to);
    }

    /** The DLL to use: the first known place that has one (copied into private files when the copy differs from it), else an earlier copy. Null = none. */
    static File find(Context c) {
        File copy = privateCopy(c);
        File ext = c.getExternalFilesDir(null);
        String[] where = ext != null ? new String[KNOWN.length + 1] : KNOWN;
        if (ext != null) { System.arraycopy(KNOWN, 0, where, 0, KNOWN.length); where[KNOWN.length] = new File(ext, "Lossless.dll").getPath(); }
        for (String p : where) {
            File f = new File(p);
            if (!looksLikeDll(f)) continue;
            try {
                if (!copy.isFile() || copy.length() != f.length() || copy.lastModified() != f.lastModified()) {
                    try (InputStream in = new FileInputStream(f)) { copy(in, copy); }
                    copy.setLastModified(f.lastModified());
                }
                note = "Lossless.dll from " + p;
                return copy;
            } catch (IOException | SecurityException e) {
                note = "Lossless.dll at " + p + " could not be copied: " + e.getMessage();
            }
        }
        if (looksLikeDll(copy)) { note = "Lossless.dll: the copy picked earlier"; return copy; }
        if (note.isEmpty() || !note.contains("could not")) note = "Lossless.dll not found (looked in Documents/Emulation/bios, Switch2, Download and the app's files)";
        return null;
    }

    /** The manual pick (the fallback when it is in none of the known places): copied into private files. Null = done, else the error. */
    static String install(Context c, Uri uri) {
        try (InputStream in = c.getContentResolver().openInputStream(uri)) {
            if (in == null) return "cannot open " + uri;
            copy(in, privateCopy(c));
        } catch (IOException | SecurityException e) { return e.getMessage(); }
        if (!looksLikeDll(privateCopy(c))) { privateCopy(c).delete(); return "that file is not a Windows DLL"; }
        note = "Lossless.dll: picked by hand";
        return null;
    }

    /** The host's switches for a run (env.txt lines come after these and win) */
    static void env(Context c, String titleId, List<String> env) {
        File dll = find(c);
        if (dll != null) env.add("DM_LSFG_DLL=" + dll.getPath());
        env.add("DM_LSFG=" + (on(c, titleId) ? 1 : 0));
        env.add("DM_FG_ENGINE=" + engine(c));   // 3DECKER-NX
        env.add("DM_LSFG_MULT=" + multiplier(c));
        env.add("DM_LSFG_TARGET=" + target(c));
        env.add("DM_LSFG_FLOW=" + flow(c));
        env.add("DM_LSFG_AUTOFLOW=" + (autoFlow(c) ? 25 : 0));   // PEANUTS
        env.add("DM_LSFG_MOVIE=" + (pauseMovies(c) ? 1 : 0));   // PEANUTS
    }

    private static RadioGroup choice(Context c, int[] values, int current, String[] labels, java.util.function.IntConsumer pick) {
        RadioGroup g = new RadioGroup(c);
        g.setOrientation(LinearLayout.HORIZONTAL);
        for (int i = 0; i < values.length; i++) {
            RadioButton b = new RadioButton(c);
            b.setText(labels[i]);
            b.setId(1000 + i);
            g.addView(b);
            if (values[i] == current) b.setChecked(true);
        }
        g.setOnCheckedChangeListener((gr, id) -> pick.accept(values[id - 1000]));
        return g;
    }

    /** The settings rows (main screen dialog and the in-game panel); apply runs after each change (in game: Native.frameGenSet). titleId: the game whose own on / off the
     *  switch keeps (the in-game panel), null for Settings'. Returns the status line (null without LSFG in this build) */
    static TextView rows(Context c, LinearLayout box, String status, String titleId, Runnable apply) {
        TextView head = new TextView(c);
        head.setText(title());   // 3DECKER-NX: (experimental) in Legacy;: two engines (built-in ZeroFG, or Lossless Scaling with your own Lossless.dll)
        head.setPadding(0, 24, 0, 0);
        box.addView(head);
        if (!BuildConfig.NX_LSFG) { TextView t = new TextView(c); t.setText(dev.peanuts.smooth.DevView.panel(c, "Not in this build (built with -PnxLsfg=false)."));   /* PEANUTS: Developer view off: player words */ box.addView(t); return null; }
        // The options only where they apply: everything below the switch only with frame generation on; the frames per game frame only with a fixed rate (with a
        // target the multiplier follows the target)
        LinearLayout opts = new LinearLayout(c), fixed = new LinearLayout(c);
        opts.setOrientation(LinearLayout.VERTICAL); fixed.setOrientation(LinearLayout.VERTICAL);
        Runnable vis = () -> { opts.setVisibility(on(c, titleId) ? View.VISIBLE : View.GONE); fixed.setVisibility(target(c) == 0 ? View.VISIBLE : View.GONE); };
        CheckBox on = new CheckBox(c);
        on.setText(title());
        on.setChecked(on(c, titleId));
        on.setOnCheckedChangeListener((b, v) -> { on(c, titleId, v); vis.run(); apply.run(); });
        box.addView(on);
        if (titleId != null) { TextView own = new TextView(c); own.setText("On or off is kept for this game. The other choices count for every game."); own.setTextSize(12); box.addView(own); }
        TextView st = new TextView(c);
        st.setText(status);
        st.setTextSize(12);
        box.addView(st);
        TextView l0 = new TextView(c); l0.setText("Engine"); opts.addView(l0);   // 3DECKER-NX
        opts.addView(choice(c, ENGINES, engine(c), new String[]{"Automatic", "Built-in", "Lossless Scaling"}, v -> { prefs(c).edit().putInt("fg_engine", v).commit(); apply.run(); }));
        TextView l0n = new TextView(c); l0n.setText("Automatic uses Lossless Scaling when your Lossless.dll is found, else the built-in engine (ZeroFG), which needs no file."); l0n.setTextSize(12); opts.addView(l0n);
        TextView l2 = new TextView(c); l2.setText("Target frame rate"); opts.addView(l2);
        opts.addView(choice(c, TARGETS, target(c), new String[]{"Fixed", "60", "90", "120"}, v -> { prefs(c).edit().putInt("lsfg_target", v).commit(); vis.run(); apply.run(); }));
        TextView l1 = new TextView(c); l1.setText("Frames per game frame"); fixed.addView(l1);
        fixed.addView(choice(c, MULTS, multiplier(c), new String[]{"2x", "3x", "4x"}, v -> { prefs(c).edit().putInt("lsfg_mult", v).commit(); apply.run(); }));
        opts.addView(fixed);
        TextView l3 = new TextView(c); l3.setText("Motion detail (motion estimation; lower is faster; Lossless Scaling only)"); opts.addView(l3);
        opts.addView(choice(c, FLOWS, flow(c), new String[]{"25%", "50%", "75%", "100%"}, v -> { prefs(c).edit().putInt("lsfg_flow", v).commit(); apply.run(); }));
        CheckBox af = new CheckBox(c);   // PEANUTS: DM_LSFG_AUTOFLOW
        af.setText("Lower it automatically when the GPU is busy (from the next start)");
        af.setChecked(autoFlow(c));
        af.setOnCheckedChangeListener((b, v) -> prefs(c).edit().putBoolean("lsfg_autoflow", v).commit());
        opts.addView(af);
        CheckBox mv = new CheckBox(c);   // PEANUTS: DM_LSFG_MOVIE
        mv.setText("Pause during movies, so cutscenes keep in step with their sound (from the next start)");
        mv.setChecked(pauseMovies(c));
        mv.setOnCheckedChangeListener((b, v) -> prefs(c).edit().putBoolean("lsfg_movie", v).commit());
        opts.addView(mv);
        TextView mode = new TextView(c);   // Eden ports only the performance shader set (lossless_dll.h PerformanceShader); the quality set would need its own chain
        mode.setText(dev.peanuts.smooth.DevView.panel(c, "Mode: performance (the only shader set this frame generation uses)"));   // (ZeroFG has one mode)   // PEANUTS: Developer view off: player words
        mode.setTextSize(12);
        opts.addView(mode);
        box.addView(opts);
        vis.run();
        return st;
    }

    static void push(Context c, String titleId) {
        boolean enabled = on(c, titleId);
        dev.peanuts.display.RunningDisplayMode.beforeFrameGeneration(c, enabled);   // PEANUTS: release the window request before enabling FG
        Native.frameGenEngine(engine(c));   // 3DECKER-NX
        Native.frameGenSet(enabled, multiplier(c), target(c), flow(c));
    }
}
