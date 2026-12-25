package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 3DECKER-NX: what caused a run's stutters, from its log's [longframe] lines (nvn_longframe.h, the same in the Switch 1 and Switch 2 hosts): how many long frames, the
 * worst one, and each cause's share of the time lost. Read only when a report is made or the game's page shows the last session: nothing runs while the game plays, and
 * the host writes the same lines as before.
 * <p>
 * Each line goes to the first cause that took 40 % of the frame, by dm/tools/longframes.py's rules (its summary() gives the same numbers: test_android_long_frames.py runs
 * both on the same lines). The time lost is the frame's length over 1/60 s. Left out: the first minute (as SessionStats' drops: starts and first loads), frames of 1/50 s
 * or less (printed for their GPU time only), a frame that holds a pause of the app, and any of 10 s or more. The log does not say when a game shows a loading screen, so
 * a later load counts. Plain Java (LongFramesJvmTest).
 */
final class LongFrames {
    private LongFrames() {}

    static final int SHADERS = 0, TEXTURES = 1, GPU = 2, FILES = 3, CPU = 4, UNKNOWN = 5;
    static final String[] KEYS = {"shaders", "textures", "gpu", "files", "cpu", "unknown"};
    static final double SKIP_S = 60, MIN_MS = 20, MAX_MS = 10_000, FRAME_MS = 1000 / 60.0;
    static final int TAIL_BYTES = 8 << 20;   // a very long run: its last part (about 5,000 lines)
    private static final int RESUME_FRAMES = 10;   // a frame's line comes 8 frames late: the one that holds a pause is at most this far after the first line that follows it
    private static final byte[] LINE = "[dm] [longframe] ".getBytes(StandardCharsets.US_ASCII), RESUMED = "[dm] [nvn] graphics resumed".getBytes(StandardCharsets.US_ASCII);

    /** The sums; lost: ms over 1/60 s by cause */
    static final class Sum {
        int count;
        double worstMs;
        final double[] lost = new double[KEYS.length];
        private boolean resumed;
        private double skipTo = -1;

        double lostMs() { double t = 0; for (double v : lost) t += v; return t; }

        /** Whole percents that add up to 100 (the largest remainders get what rounding down left), all 0 with nothing lost */
        int[] percents() {
            int[] p = new int[lost.length];
            double all = lostMs();
            if (all <= 0) return p;
            double[] rest = new double[p.length];
            int left = 100;
            for (int i = 0; i < p.length; i++) { double v = lost[i] * 100 / all; p[i] = (int) v; rest[i] = v - p[i]; left -= p[i]; }
            for (; left > 0; left--) {
                int b = 0;
                for (int i = 1; i < rest.length; i++) if (rest[i] > rest[b]) b = i;
                p[b]++;
                rest[b] = -1;
            }
            return p;
        }

        void add(String l) {
            if (l.contains("[nvn] graphics resumed")) { resumed = true; return; }
            double f = num(l, "] frame "), fr = num(l, "whole frame "), t = num(l, " (");
            if (Double.isNaN(f) || Double.isNaN(fr) || Double.isNaN(t) || !l.contains(" ms, submit+present ")) return;   // a line cut before its numbers
            if (resumed) { resumed = false; skipTo = f + RESUME_FRAMES; }
            if (f <= skipTo || t < SKIP_S || fr <= MIN_MS || fr >= MAX_MS) return;
            count++;
            worstMs = Math.max(worstMs, fr);
            lost[cause(l, fr)] += fr - FRAME_MS;
        }

        /** The report's lines: nothing without a long frame (which is not "none": a guest Vulkan game's log has no such lines); a cause with 0 % is left out */
        Map<String, String> facts() {
            Map<String, String> m = new LinkedHashMap<>();
            if (count == 0) return m;
            m.put("stutter_count", String.valueOf(count));
            m.put("stutter_worst_ms", String.valueOf(Math.round(worstMs)));
            m.put("stutter_lost_s", String.format(java.util.Locale.ROOT, "%.1f", lostMs() / 1000));
            int[] p = percents();
            for (int i = 0; i < p.length; i++) if (p[i] > 0) m.put("stutter_" + KEYS[i] + "_pct", String.valueOf(p[i]));
            return m;
        }

        /** The last session's sentence for the player (English, i18n tables): only when one known cause has 60 % of a second or more lost in 10 long frames or more; else null */
        String words() {
            if (count < 10 || lostMs() < 1000) return null;
            int[] p = percents();
            for (int i = 0; i < UNKNOWN; i++) if (p[i] >= 60) return WORDS[i];
            return null;
        }
    }

    static final String[] WORDS = {
        "Most of the stutters came from preparing graphics: they usually get better the second time.",
        "Most of the stutters came from loading the game's textures.",
        "Most of the stutters came from the graphics chip: it had too much to draw. A lower resolution can help.",
        "Most of the stutters came from reading the game's files.",
        "Most of the stutters came from the processor: it had too much to do.",
    };

    /** The number after the first key that has one, NaN when there is none */
    static double num(String l, String key) { return num(l, key, 0); }
    private static double num(String l, String key, int from) {
        for (int i = l.indexOf(key, from); i >= 0; i = l.indexOf(key, i + 1)) {
            int s = i + key.length(), e = s;
            if (e < l.length() && l.charAt(e) == '-') e++;
            int d = e;
            while (e < l.length() && (l.charAt(e) >= '0' && l.charAt(e) <= '9' || l.charAt(e) == '.')) e++;
            if (e == d) continue;
            try { return Double.parseDouble(l.substring(s, e)); } catch (NumberFormatException x) { /* not a number of ours */ }
        }
        return Double.NaN;
    }
    private static double or0(String l, String key) { double v = num(l, key); return Double.isNaN(v) ? 0 : v; }
    /** The number after key2, which follows key */
    private static double then(String l, String key, String key2) {
        int i = l.indexOf(key);
        if (i < 0) return 0;
        double v = num(l, key2, i + key.length());
        return Double.isNaN(v) ? 0 : v;
    }

    /** longframes.py's cause() and GROUPS, in the same order */
    static int cause(String l, double fr) {
        double need = 0.4 * Math.max(fr, 1e-6);
        double kept = or0(l, "kept-result pipelines waited for ") + or0(l, "pipeline states filled ");
        if (then(l, "lock waited for: ", "replay ") + then(l, "lock waited for: ", "others ") >= need) return UNKNOWN;   // a memory pool's placement
        if (kept >= need || (or0(l, "new pipelines ") > 0 && then(l, "shader libraries ", ", ") + or0(l, "waited for prewarm ") + kept >= need)) return SHADERS;
        if (or0(l, "MB / ") >= need) return TEXTURES;
        if (then(l, "new images ", ", ") >= need) return TEXTURES;
        if (or0(l, "texture prepare ") >= need) return TEXTURES;
        if (or0(l, "the texture lock ") + or0(l, "the texture lock to register ") >= need) return TEXTURES;
        double gpu = or0(l, "GPU "), span = num(l, "span "), rec = or0(l, "replay recording "), recCpu = num(l, "(its CPU ");
        if (!Double.isNaN(span) && span - gpu >= need) return UNKNOWN;   // the GPU waited for the recording
        if (gpu >= need) return Double.isNaN(span) && or0(l, "new pipelines ") > 0 ? SHADERS : GPU;
        if (or0(l, "GPU fences ") >= need) return rec - gpu < need ? GPU : !Double.isNaN(recCpu) && rec - recCpu < need ? CPU : UNKNOWN;
        boolean busy = recCpu >= need || busiest(l) >= 0.5;   // (NaN: false)
        if (or0(l, "the replay worker ") >= need) return busy ? CPU : UNKNOWN;
        if (or0(l, "the present queue ") >= need) return UNKNOWN;
        if (or0(l, "this thread's CPU ") >= need) return CPU;
        if (then(l, "files: read ", "MB ") >= need) return FILES;
        if (or0(l, "guest waits ") >= need || or0(l, "service waits ") >= need || or0(l, "sleeps ") >= need) return busy ? CPU : UNKNOWN;   // another of the game's threads
        if (or0(l, "page faults ") >= 50) return FILES;   // read back from storage
        return UNKNOWN;   // the screen's pace (acquire), or nothing that explains it
    }

    /** The busiest thread's share of the time it was measured over (not the app's own threads that work beside the game), 0 without the remark */
    private static double busiest(String l) {
        int i = l.indexOf("busiest threads over ");
        if (i < 0) return 0;
        double over = num(l, "busiest threads over ", i);
        int end = l.indexOf(';', i);
        String s = l.substring(i, end < 0 ? l.length() : end);
        double top = 0;
        for (int q = s.indexOf('\''); q >= 0; q = s.indexOf('\'', q)) {
            int z = s.indexOf("' ", q + 1);
            if (z < 0) break;
            String name = s.substring(q + 1, z);
            double v = num(s, "' ", z);
            if (!Double.isNaN(v) && (!name.startsWith("vk-") || name.equals("vk-replay"))) top = Math.max(top, v);
            q = z + 1;
        }
        return over > 0 ? top / over : 0;
    }

    private static String kept;   // the last log read (its path, length and time) and its sums: the page and the report ask for the same one
    private static Sum keptSum;

    /** A log's sums; empty ones for no log or one that cannot be read. Its last line only when it is whole (the game may be writing it) */
    static synchronized Sum of(File log) {
        if (log == null || !log.isFile()) return new Sum();
        String key = log.getPath() + "|" + log.length() + "|" + log.lastModified();
        if (key.equals(kept)) return keptSum;
        Sum s = new Sum();
        try (RandomAccessFile r = new RandomAccessFile(log, "r")) {
            long n = r.length(), from = Math.max(0, n - TAIL_BYTES);
            r.seek(from);
            boolean cut = from > 0;   // starts inside a line
            byte[] b = new byte[1 << 16];
            int have = 0, got;
            while ((got = r.read(b, have, b.length - have)) > 0) {
                have += got;
                int start = 0;
                for (int i = have - got; i < have; i++) {
                    if (b[i] != '\n') continue;
                    if (!cut && (starts(b, start, i, LINE) || starts(b, start, i, RESUMED))) s.add(new String(b, start, i - start, StandardCharsets.UTF_8));
                    cut = false;
                    start = i + 1;
                }
                if (start == 0 && have == b.length) { cut = true; have = 0; continue; }   // a line longer than the buffer: not ours
                System.arraycopy(b, start, b, 0, have - start);
                have -= start;
            }
        } catch (IOException e) { return new Sum(); }
        kept = key;
        keptSum = s;
        return s;
    }

    private static boolean starts(byte[] b, int from, int to, byte[] what) {
        if (to - from < what.length) return false;
        for (int i = 0; i < what.length; i++) if (b[from + i] != what[i]) return false;
        return true;
    }
}
