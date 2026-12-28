package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * 3DECKER-NX: the consoles the player hides from Home and All consoles, and the games each had then: a game that was not there brings its console back. Pure, for
 * the JVM test (ConsoleSwipeJvmTest). Kept as one line, "gc=1a2b,3c4d;psp=?": a console and its games' short codes; ?: hidden, its games not read yet.
 */
final class ConsoleHide {
    private ConsoleHide() {}

    private static final String UNREAD = "?";

    /** The line kept as console to the codes of its games, null while they are not known; a console this version does not know is left out */
    static Map<String, Set<String>> parse(String kept) {
        Map<String, Set<String>> out = new LinkedHashMap<>();
        if (kept != null) for (String p : kept.split(";")) {
            int t = p.indexOf('=');
            String k = t < 0 ? "" : p.substring(0, t), v = p.substring(t + 1);
            if (!java.util.Arrays.asList(ConsoleSwipe.DEFAULT_ORDER).contains(k)) continue;
            Set<String> codes = null;
            if (!v.equals(UNREAD)) {
                codes = new TreeSet<>();
                for (String c : v.split(",")) if (!c.isEmpty()) codes.add(c);
            }
            out.put(k, codes);
        }
        return out;
    }

    static String format(Map<String, Set<String>> hidden) {
        StringBuilder s = new StringBuilder();
        for (Map.Entry<String, Set<String>> e : hidden.entrySet())
            s.append(s.length() > 0 ? ";" : "").append(e.getKey()).append('=').append(e.getValue() == null ? UNREAD : String.join(",", e.getValue()));
        return s.toString();
    }

    private static String code(String game) { return Integer.toHexString(game.hashCode()); }

    /**
     * The games of a console were read, all of them (whole) or not (a folder or card that could not be read now): keeps them the first time; later, a game it did not
     * have shows the console again. A game that is gone changes nothing: a card taken out and put back is no new game. True when hidden changed
     */
    static boolean read(Map<String, Set<String>> hidden, String console, Collection<String> games, boolean whole) {
        if (!hidden.containsKey(console)) return false;
        Set<String> had = hidden.get(console), now = new TreeSet<>();
        for (String g : games) now.add(code(g));
        if (had == null) {
            if (!whole) return false;
            hidden.put(console, now);
            return true;
        }
        if (had.containsAll(now)) return false;
        hidden.remove(console);
        return true;
    }

    /** Whether console may be hidden: one of those this APK has must stay */
    static boolean may(List<String> present, Collection<String> hidden, String console) {
        List<String> left = new ArrayList<>(present);
        left.removeAll(hidden);
        left.remove(console);
        return !left.isEmpty();
    }
}
