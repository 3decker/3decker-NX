// 3DECKER-NX: whether a companion is made for the game version the player has, said before it is installed
package dev.peanuts;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Two answers. {@link #says}: from the release's own words ("1.2.0 and 1.4.3"), before anything is downloaded: only a hint. The words name the newest version and
 * leave others out (Super Mario Odyssey's says 1.4.1 and takes 1.3.0 too), so a NO means "other words than yours", never "it will not work".
 * {@link #takes}: from the package's list of builds, once it is downloaded and before it is put in place; the runtime's own rule
 * (dm/peanuts/rt/mods/mod_module.cpp GameModule::Load), so it is exact. No Android class: CompanionFitJvmTest runs it.
 */
public final class CompanionFit {
    private CompanionFit() {}

    public enum Says { YES, NO, UNKNOWN }

    private static final Pattern NUMBER = Pattern.compile("(?<![\\w.])(v)?(\\d+(?:\\.\\d+)*)([a-z]?)(?![\\w]|\\.\\d)");

    /**
     * text: the game versions in the release's words; version: the game's, as the player sees it ("1.4.3", null when not known); code: its number (v589824, -1
     * when not known). NO only when the words list plain versions and the game's is none of them
     */
    public static Says says(String text, String version, long code) {
        if (text == null || text.isEmpty()) return Says.UNKNOWN;
        if (version != null) version = version.toLowerCase(Locale.ROOT).replaceAll("(?<=\\d)[a-z]+$", "");   // "1.7.3d" is the 1.7.3 the words name
        if (version != null && !version.matches("\\d.*")) version = null;
        String t = text.toLowerCase(Locale.ROOT);
        boolean any = false, near = false;
        Matcher m = NUMBER.matcher(t);
        while (m.find()) {
            if (m.group(1) != null) { if (code >= 0 && m.group(2).equals(Long.toString(code))) return Says.YES; continue; }
            if (m.group(2).indexOf('.') < 0) continue;
            any = true;
            if (version == null) continue;
            if (same(m.group(2), version)) return Says.YES;
            if (digits(m.group(2)).equals(digits(version)) || (m.group(2) + ".").startsWith(version + ".") || (version + ".").startsWith(m.group(2) + ".")) near = true;
        }
        if (code == 0 && t.contains("base game")) return Says.YES;
        if (!any || version == null || near || t.matches("(?s).*\\b(to|or later|or newer|and later|and newer|any|all|base game)\\b.*")) return Says.UNKNOWN;
        return Says.NO;
    }

    /** 1.5 and 1.5.0 are the same version */
    private static boolean same(String a, String b) { return trim(a).equals(trim(b)); }
    private static String trim(String v) { return v.replaceAll("(\\.0)+$", ""); }
    /** "1.05" and "1.0.5", "2.00" and "2.0.0": written another way, so never a NO */
    private static String digits(String v) { return v.replace(".", "").replaceAll("0+$", ""); }

    /** The release's words with the numbers players do not know ("v589824") as the versions they do, when the app's profile names them */
    public static String words(String text, Map<Long, String> names) {
        Matcher m = Pattern.compile("\\(v(\\d+)\\)|\\bv(\\d+)\\b").matcher(text == null ? "" : text);
        StringBuffer out = new StringBuffer();
        while (m.find()) {
            String n = null;
            try { n = names == null ? null : names.get(Long.parseLong(m.group(1) != null ? m.group(1) : m.group(2))); } catch (NumberFormatException e) { /* a longer number: as it is */ }
            m.appendReplacement(out, Matcher.quoteReplacement(m.group(1) != null ? n == null ? m.group() : "" : n == null ? m.group() : n));
        }
        m.appendTail(out);
        return out.toString().replaceAll("\\s+", " ").replace(" ,", ",").trim();
    }

    /** Whether a module's build list takes the running game's build: one is the start of the other, never under 16 digits. An unknown build or an empty list: yes */
    public static boolean takes(Collection<String> builds, String build) {
        if (build == null || build.length() < 16 || builds == null || builds.isEmpty()) return true;
        String host = build.toUpperCase(Locale.ROOT), cut = host;
        while (cut.length() > 16 && cut.endsWith("0")) cut = cut.substring(0, cut.length() - 1);
        for (String x : builds) {
            String b = x.toUpperCase(Locale.ROOT);
            if (!b.isEmpty() && (host.startsWith(b) || b.startsWith(cut))) return true;
        }
        return false;
    }

    /** PN_BUILD_ID's value in a game's env lines, null without it */
    public static String buildId(String env) {
        if (env != null) for (String line : env.split("\n")) {
            String l = line.trim();
            if (l.startsWith("PN_BUILD_ID=")) { String id = l.substring("PN_BUILD_ID=".length()).trim(); return id.isEmpty() ? null : id; }
        }
        return null;
    }

    /** The profile's version whose main module is this build, null when none is (rows: version → its modules' build ids) */
    public static Long version(Map<Long, Map<String, String>> rows, String build) {
        if (rows == null || build == null) return null;
        for (Map.Entry<Long, Map<String, String>> e : rows.entrySet()) {
            String main = e.getValue() == null ? null : e.getValue().get("main");
            List<String> one = new ArrayList<>();
            if (main != null && main.length() >= 16) one.add(main);
            if (!one.isEmpty() && takes(one, build)) return e.getKey();
        }
        return null;
    }
}
