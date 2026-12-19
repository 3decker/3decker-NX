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
 * 3DECKER-NX: how long a game's first build takes here, for Home's "Build needed" covers: the profile's shader count (Profile.shaderTotal: what Prepare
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
