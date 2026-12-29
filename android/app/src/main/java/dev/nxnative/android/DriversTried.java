package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/**
 * 3DECKER-NX: the GPU drivers a game was started with on this phone, one name a line, and whether a report first asks to try others: many faults are the
 * driver's and go away with another one. The list stays on the phone; a report says how many (drivers_tried). No Android classes, so the JVM test runs it
 */
final class DriversTried {
    private DriversTried() {}

    static final int ENOUGH = 3;
    private static final int KEEP = 12;

    static List<String> names(String stored) {
        List<String> l = new ArrayList<>();
        if (stored != null) for (String s : stored.split("\n")) if (!s.trim().isEmpty() && !l.contains(s.trim())) l.add(s.trim());
        return l;
    }

    /** The stored list with this driver in it, the newest KEEP */
    static String add(String stored, String driver) {
        List<String> l = names(stored);
        String d = driver == null ? "" : driver.replace('\n', ' ').trim();
        if (!d.isEmpty() && !l.contains(d)) l.add(d);
        return String.join("\n", l.subList(Math.max(0, l.size() - KEEP), l.size()));
    }

    /** The number a report carries (drivers_tried), -1 when it has none */
    static int count(String said) {
        try { int n = Integer.parseInt(said == null ? "" : said.trim()); return n > 0 ? n : -1; } catch (NumberFormatException e) { return -1; }
    }

    /** The kinds another driver can change: not the sound, a preparation, or a game that works */
    static boolean concerns(Feedback.Kind k) { return k == Feedback.Kind.CRASH || k == Feedback.Kind.GRAPHICS || k == Feedback.Kind.PERFORMANCE; }

    /** tried: how many, -1 when the app does not know (no play session since the app keeps the list); told: the player already chose to send without trying more, for this game */
    static boolean ask(Feedback.Kind k, int tried, boolean told) { return concerns(k) && !told && tried < ENOUGH; }
}
