package dev.nxnative.android;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: why the app itself (not a game: the launcher's process) stopped the last time, for a report's app_stopped line (agreed by the project's owner on 2027-01-01).
 * From Android's record of it only two things are said: its kind, in words of this class, and, when the app did not respond, where the main thread was in this app's own
 * code: class, method and line. The line is made again from what the patterns know (and Feedback.appStop asks the finished report again), so nothing else of the record comes with it: not Android's description, which is free text,
 * nor the trace's header, its other threads, its locks, Android's or another library's code. Pure Java (ExitWatch.appStop asks Android); dm/tools/tests/test_report_app_stop.py
 */
final class AppStop {
    private AppStop() {}

    /** How old a stop may be to be told */
    static final long RECENT_MS = 7L * 24 * 3600 * 1000;
    private static final String[] KINDS = Feedback.STOP_KINDS;

    /** As far as the main thread's part is looked for: it is the trace's first */
    private static final int LINES_MAX = 20_000, LINE_MAX = 2000;
    /** A frame of the app's code. The source file's name is read, never said */
    private static final Pattern FRAME = Pattern.compile("^ +at (" + Feedback.STOP_CLASS + ")\\.(" + Feedback.STOP_METHOD + ")\\([A-Za-z0-9_]{1,60}\\.java:(\\d{1,5})\\)$");

    /** The stop's kind, or null for one that is not told: the player or an update ended it, it ended by itself, or Android took it away while nobody was looking at it */
    static String kind(int reason, String desc, boolean background) {
        switch (reason) {
            case ExitNotice.ANR: return KINDS[0];
            case ExitNotice.CRASH: return KINDS[1];
            case ExitNotice.CRASH_NATIVE: return KINDS[2];
            default:
        }
        if (background || ExitNotice.swipedAway(desc)) return null;
        if (ExitNotice.memoryLimiter(reason, desc)) return KINDS[4];
        switch (reason) {
            case ExitNotice.LOW_MEMORY: return KINDS[3];
            case ExitNotice.EXCESSIVE_RESOURCE_USAGE: return KINDS[5];
            case ExitNotice.INITIALIZATION_FAILURE: return KINDS[6];
            case ExitNotice.SIGNALED: return KINDS[7];
            default: return null;
        }
    }

    /** Whether a stop of this moment is told: in the last days, and of the version that is installed now (updated: when it was) */
    static boolean recent(long at, long now, long updated) { return at <= now && at >= updated && now - at <= RECENT_MS; }

    /** Only this kind's trace is a stack in words (a native crash's is not read here) */
    static boolean hasStack(String kind) { return KINDS[0].equals(kind); }

    /** The line: the kind, and for an app that did not respond the frames of its own code on the main thread, the innermost first. ours: whether the app has a class of this name */
    static String line(String kind, InputStream trace, Predicate<String> ours) {
        if (!hasStack(kind)) return Feedback.appStop(kind);
        List<String> frames = trace == null ? null : frames(trace, ours);
        return Feedback.appStop(kind + " | " + (frames == null ? Feedback.NO_STACK : frames.isEmpty() ? Feedback.NOT_OURS : String.join(" < ", frames)));
    }

    /** The main thread's frames that are of the app's code; null without that thread */
    private static List<String> frames(InputStream trace, Predicate<String> ours) {
        List<String> l = null;
        try {
            BufferedReader r = new BufferedReader(new InputStreamReader(trace, StandardCharsets.UTF_8));
            String s;
            for (int n = 0; n < LINES_MAX && (s = r.readLine()) != null; n++) {
                if (l == null) { if (s.startsWith("\"main\" ") && s.contains(" tid=1 ")) l = new ArrayList<>(); continue; }
                if (s.trim().isEmpty() || s.startsWith("\"")) break;   // the next thread
                if (s.length() > LINE_MAX || l.size() == Feedback.STOP_FRAMES) continue;
                Matcher m = FRAME.matcher(s);
                if (m.find() && ours.test(m.group(1))) l.add(m.group(1) + "." + m.group(2) + ":" + m.group(3));
            }
        } catch (IOException | RuntimeException e) { /* what was read until there */ }
        return l;
    }
}
