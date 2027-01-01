package dev.nxnative.android;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: the GPU driver a game's run had, from its log, for the report's driver line. That line named the driver picked when the report was written, and a player who
 * had just changed it after a crash blamed the new one (report #7919). No Android classes, so the JVM test runs it
 */
final class RunDriver {
    private RunDriver() {}

    static final String SYSTEM = "System driver";
    // The words looked for are short on purpose: report_lines.py takes a longer text here for a new line of the log, and the old line that has it would stay out of the reports
    private static final int LINES = 4000;   // all of it is written while the game starts
    private static final Pattern PICKED = Pattern.compile("GPU driver: (.+) \\((/.*?)\\)(?:, hooks in .*)? \\(picked in the launcher");
    private static final Pattern RAN = Pattern.compile("\\[vk\\] driver: (.+?), driver ID \\d+.*; (custom \\(DM_VK_DRIVER\\)|the system's)\\s*$");
    private static final String NOTE = " (picked in ";   // after both: the phone's own is said in the app's language on the Switch 2 side
    private static final String ENV = "DM_VK_DRIVER=", SET = "] env ";   // together: the launcher's line of a variable

    /**
     * The driver's name as the launcher shows it, SYSTEM for the phone's own, null when the log does not say. The engine's line decides between the two (a driver that did
     * not load leaves the phone's own). A driver named by a DM_VK_DRIVER line of env.txt has no name here: the one it gives itself. Without the engine's line (a start
     * that stopped before it, or the Switch 2 engine, which leaves it out) it is the one the start was given
     */
    static String of(File log) {
        if (log == null || !log.isFile()) return null;
        String label = null, dir = null, env = null, ran = null;
        boolean picked = false, system = false;
        try (BufferedReader r = new BufferedReader(new InputStreamReader(Files.newInputStream(log.toPath()), StandardCharsets.UTF_8))) {
            String l;
            for (int i = 0; i < LINES && !(picked && ran != null) && (l = r.readLine()) != null; i++) {
                int at = l.indexOf(ENV);
                if (at >= SET.length() && l.startsWith(SET, at - SET.length())) { env = l.substring(at + ENV.length()).trim(); continue; }   // the last one counts
                Matcher m;
                if (!picked && l.contains(NOTE)) { picked = true; if ((m = PICKED.matcher(l)).find()) { label = m.group(1); dir = m.group(2); } }
                else if (ran == null && (m = RAN.matcher(l)).find()) { ran = m.group(1); system = m.group(2).startsWith("the"); }
                else if (l.contains("DM_VK_DRIVER") && l.contains("driver is used")) system = true;
            }
        } catch (IOException | RuntimeException e) { return null; }
        if (system) return SYSTEM;
        boolean own = env != null && !env.isEmpty() && !env.equals("system");
        if (label != null && (own ? same(env, dir) : env == null)) return label;
        if (ran != null) return ran;
        return picked && !own ? SYSTEM : null;
    }

    private static boolean same(String a, String b) { return a.replaceAll("/+$", "").equals(b.replaceAll("/+$", "")); }
}
