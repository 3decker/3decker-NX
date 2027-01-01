package dev.nxnative.android;

import android.content.Context;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: how long a game's first build takes here, for Home's "Not prepared yet" covers: the profile's shader count (Profile.shaderTotal: what Prepare
 * translates) times this phone's own time a shader, learned from its finished builds (build-logs: "[end] ready: … (after 3 min 41 s)"), plus the steps
 * that do not depend on the shaders. On a Galaxy Z Fold6 (Adreno 750), 2026-12-17: 8 to 24 ms a shader (Mario Kart 8 Deluxe 29,785 shaders in 3 min 35 s,
 * Super Mario RPG 82,032 in 10 min 39 s, Princess Peach Showtime 56,594 in 20 min 17 s). A phone with no build yet starts from a slower guess.
 */
public final class BuildEstimate {
    private BuildEstimate() {}

    static final double FIXED_S = 30, GUESS_MS = 12;   // the Fold6 median is 8 ms; a slower phone starts a bit above it until its first build
    private static final Pattern END = Pattern.compile("\\[end\\] ready: .*?\\(after (\\d+) min (\\d+) s\\)");
    private static volatile double learnedMs = -1;
    private static volatile long learnedAt;

    /** "about 3 to 5 min" (or "under 1 min") for a game's first build, null when the app has no profile for it */
    public static String words(Context c, String titleId) {
        Profile p = titleId == null ? null : Profile.of(titleId);
        if (p == null) return null;
        double s = seconds(p.shaderTotal, msPerShader(c));
        return text(s);
    }

    /**
     * A Build of a pack an app update left behind (Prepare adopts it and redoes only the step that changed): {label, words}, the label "Quick update" when
     * most of the work is kept, "Update needed" when every shader is translated again (another shader chain with no delta manifest: the code is still kept).
     * Off the main thread: it reads the pack's shader folder. Null without a profile
     */
    public static String[] update(Context c, String titleId, File pack, File game) {
        Profile p = titleId == null ? null : Profile.of(titleId);
        if (p == null || pack == null) return null;
        int n;
        long code = 0;   // bytes of code to rewrite: none known when the code is this app's
        try {
            Pack k = Pack.read(pack);
            if (game == null || !Boolean.TRUE.equals(PackCheck.code(c, k, game))) for (String m : k.modules) code += new File(pack, m + ".patched.bin").length();
        } catch (java.io.IOException | RuntimeException e) { code = 0; }
        try { n = updateShaders(p.shaderTotal, Pack.libraryProblem(pack, titleId) != null, Pack.deltaShaders(pack, titleId), Pack.libraryOf(pack) != null); }
        catch (RuntimeException e) { n = p.shaderTotal; }
        int all = p.shaderTotal;
        if (dev.peanuts.build.BuildPipeline.remakeDue(c, pack, titleId)) n = all = Math.max(all, dev.peanuts.build.BuildPipeline.shadersIn(pack));   // 3DECKER-NX: another translator's library: all of them (a profile without shader tables has no total)
        return new String[] {quick(n, all) ? "Quick update" : "Update needed", text(updateSeconds(n, msPerShader(c)) + codeSeconds(code))};
    }

    static final double CODE_S = 40, UPDATE_FIXED_S = 20;   // a code-only redo (rewrite_reuse keeps the modules that did not change); the steps around a shader redo
    static final double CODE_S_PER_MB = 0.5;   // rewriting a big game's code with 2.0.0: 0.25 to 0.4 s a MB on a Fold 6 (Odyssey 14 s, Donkey Kong Country Returns HD 63, Mortal Kombat 1 82, the N64 app's 898 MB 231), more on slower phones
    static final long CODE_FREE_MB = 20;     // what CODE_S already covers

    /** Pure: the seconds a game's code adds by its size */
    static double codeSeconds(long bytes) { return Math.max(0, bytes / 1048576 - CODE_FREE_MB) * CODE_S_PER_MB; }
    static final int CHANGED_SHARE = 20;   // shader_reuse's "same deps": about one shader in this many is assumed changed when the shader tables moved

    /**
     * Pure: the shaders such a Build translates. 0 when the pack's shaders are this app's (only the code is redone); the delta manifest's count when it has one;
     * with a library of this shader chain from other shader tables, shader_reuse's check sample (one in 50, 16 to 1,000) plus the share assumed changed; else all
     */
    static int updateShaders(int total, boolean shadersStale, int delta, boolean sameChain) {
        if (!shadersStale) return 0;
        if (delta >= 0) return delta;
        if (sameChain) return Math.min(total, Math.max(16, Math.min(1000, total / 50)) + total / CHANGED_SHARE);
        return Math.max(0, total);
    }

    /** Pure: the seconds of such a Build */
    static double updateSeconds(int shaders, double ms) { return shaders <= 0 ? CODE_S : UPDATE_FIXED_S + shaders * ms / 1000.0; }

    /** Pure: whether it keeps most of the work (fewer than half the shaders translated) */
    static boolean quick(int shaders, int total) { return shaders * 2 < Math.max(1, total) || shaders <= 0; }

    /** Pure: the build's seconds for a shader count at a time a shader */
    static double seconds(int shaders, double ms) { return FIXED_S + Math.max(0, shaders) * ms / 1000.0; }

    /** Pure: the words for seconds, a range since one phone's builds vary by about a third */
    static String text(double s) {
        if (s < 60) return "under 1 min";
        long lo = Math.max(1, Math.round(s * 0.8 / 60)), hi = Math.max(lo + 1, (long) Math.ceil(s * 1.3 / 60));
        if (hi >= 60) return "about " + Math.max(1, Math.round(s / 3600.0)) + " h";
        return "about " + lo + " to " + hi + " min";
    }

    private static volatile boolean reading;

    /** This phone's time a shader (learn): what was read last, GUESS_MS before; a read of the logs runs off the main thread, every ten minutes at most */
    static double msPerShader(Context c) {
        long now = System.currentTimeMillis();
        if (!reading && now - learnedAt > 600_000) {
            reading = true;
            learnedAt = now;
            Context app = c.getApplicationContext();
            new Thread(() -> { try { learnedMs = learn(app); } finally { reading = false; } }, "nx-build-estimate").start();
        }
        return learnedMs > 0 ? learnedMs : GUESS_MS;
    }

    /** The median time a shader over this phone's finished builds of games with many shaders; GUESS_MS without one */
    static double learn(Context c) {
        List<Double> rates = new ArrayList<>();
        File[] logs = dev.peanuts.build.BuildLogShare.dir(c).listFiles((d, n) -> n.endsWith(".log"));
        if (logs != null) for (File f : logs) {
            String id = f.getName().replace(".log", "");
            Profile p = Profile.of(id);
            if (p == null || p.shaderTotal < 3000 || f.length() > 4_000_000) continue;   // a few shaders say nothing about the rate
            Double secs = lastReady(f);
            if (secs == null) continue;
            double r = (secs - FIXED_S) * 1000.0 / p.shaderTotal;
            if (r > 1 && r < 500) rates.add(r);
        }
        double ms = GUESS_MS;
        if (!rates.isEmpty()) { Collections.sort(rates); ms = rates.get(rates.size() / 2); }
        return ms;
    }

    /** The seconds of the log's last finished build, null without one or when it kept most of its shaders from before (not a whole build) */
    private static Double lastReady(File f) {
        Double out = null;
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(f), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null; ) {
                if (!l.contains("[end] ready:")) continue;
                if (l.contains("were kept from before")) { out = null; continue; }
                Matcher m = END.matcher(l);
                if (m.find()) out = Integer.parseInt(m.group(1)) * 60.0 + Integer.parseInt(m.group(2));
            }
        } catch (java.io.IOException | RuntimeException e) { return null; }
        return out;
    }
}
