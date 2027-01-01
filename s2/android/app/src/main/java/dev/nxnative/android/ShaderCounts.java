package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: how many shaders Prepare refused, above all the compute ones, and how many it made without an image or texture whose place it could not find: one line for
 * the end of the step's log and for the start of the game's log, the two a player's report carries. Read from what the shader build prints (vk_android_build.py,
 * prepare_partial.py), which stays as it is: a change there is a new library version, and every game would be prepared again.
 * No Android class here: the JVM test drives it.
 */
final class ShaderCounts {
    /** In the pack's folder: the line of the last Prepare that made its shaders */
    static final String FILE = "shader-counts.txt";
    private static final Pattern TOTAL = Pattern.compile("shaders (\\d+): ok (\\d+),.*");
    private static final Pattern COMPUTE = Pattern.compile("by stage: (?:.*, )?cs (\\d+)/(\\d+)(?:,.*)?");
    private static final Pattern STOPPED = Pattern.compile("\\[RED\\] (\\d+) of (\\d+) shaders did not build: .*");
    private static final Pattern UNRESOLVED = Pattern.compile("\\[[a-z -]+ failed\\]\\s+(\\d+)\\s.*statically resolved image handle.*");
    private static final Pattern LEFT_OUT = Pattern.compile("(\\d+)\\s+Failed to find handle source for bindless access of type \"?(\\w+).*");
    private static final Pattern KEPT = Pattern.compile("kept from older libraries: (\\d+) shaders .*");

    private long ok = -1, total, kept, computeOk = -1, compute, unresolved, images, textures;

    /** line: one trimmed line of the shaders step's log */
    void line(String line) {
        Matcher m;
        if ((m = TOTAL.matcher(line)).matches()) { ok = Long.parseLong(m.group(2)); total = Long.parseLong(m.group(1)); }
        else if ((m = COMPUTE.matcher(line)).matches()) { computeOk = Long.parseLong(m.group(1)); compute = Long.parseLong(m.group(2)); }
        else if ((m = STOPPED.matcher(line)).matches()) { total = Long.parseLong(m.group(2)); ok = total - Long.parseLong(m.group(1)); }
        else if ((m = KEPT.matcher(line)).matches()) kept = Long.parseLong(m.group(1));
        else if ((m = UNRESOLVED.matcher(line)).matches()) unresolved += Long.parseLong(m.group(1));
        else if ((m = LEFT_OUT.matcher(line)).matches()) {
            if (m.group(2).contains("image")) images += Long.parseLong(m.group(1));
            else textures += Long.parseLong(m.group(1));
        }
    }

    /** The counts as one line; null when the step printed none (a library kept whole, a step that stopped before its end) */
    String text() {
        if (ok < 0) return null;
        StringBuilder s = new StringBuilder("shaders refused in Prepare: ").append(total - ok).append(" of ").append(total);
        if (computeOk >= 0) s.append("; compute ").append(compute - computeOk).append(" of ").append(compute);
        if (unresolved > 0) s.append("; ").append(unresolved).append(" for an image whose place was not found");
        if (images + textures > 0) s.append("; made without one they use (place not found): images ").append(images).append(", textures ").append(textures);
        if (kept > 0) s.append("; ").append(kept).append(" kept from before, not in the count of those made without one");
        return s.toString();
    }

    /** text in the pack's folder, or no file for null: an earlier Prepare's must not speak for these shaders */
    static void write(File packDir, String text) throws IOException {
        File f = new File(packDir, FILE);
        if (text == null) Files.deleteIfExists(f.toPath());
        else Files.write(f.toPath(), (text + "\n").getBytes(StandardCharsets.UTF_8));
    }

    /** The pack's line, null when it has none */
    static String read(File packDir) {
        try {
            String s = new String(Files.readAllBytes(new File(packDir, FILE).toPath()), StandardCharsets.UTF_8).trim();
            return s.isEmpty() ? null : s;
        } catch (IOException e) { return null; }
    }
}
