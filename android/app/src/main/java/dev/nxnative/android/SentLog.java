package dev.nxnative.android;

import java.io.File;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;

/**
 * 3DECKER-NX: the part of a log that goes with a report, made once: what the report's window shows (SentLogUi) and what Send sends are this same text, also when the
 * game goes on writing its log meanwhile
 */
final class SentLog {
    private final FutureTask<String> text;
    /** What names it for SendOnce */
    final String name;

    private SentLog(String name, FutureTask<String> text) { this.name = name; this.text = text; }

    /** A log's part (Feedback.logExcerpt; a Wii U game's is already cleaned, by WiiULog's list), made off the main thread; null: no log */
    static SentLog of(File log) {
        if (log == null) return null;
        FutureTask<String> t = new FutureTask<>(() -> WiiULog.cleaned(log) ? WiiULog.read(log) : Feedback.logExcerpt(log));
        new Thread(t, "report-log").start();
        return new SentLog(log.toString(), t);
    }

    /** The part that was kept with a report that could not be sent (Unsent); null: none */
    static SentLog kept(String log) {
        if (log == null) return null;
        FutureTask<String> t = new FutureTask<>(() -> log);
        t.run();
        return new SentLog("kept", t);
    }

    boolean ready() { return text.isDone(); }

    /** All of it, waiting until it is ready; null when there is nothing to send */
    String text() {
        try {
            String s = text.get();
            return s == null || s.isEmpty() ? null : s;
        } catch (InterruptedException | ExecutionException e) { return null; }
    }
}
