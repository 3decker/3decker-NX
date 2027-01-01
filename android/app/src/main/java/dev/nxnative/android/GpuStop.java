package dev.nxnative.android;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: the step where the graphics chip stopped, for the log's part of a report (the owner's yes, 2027-01-01), only when that log shows a GPU failure
 * ({@link ExitNotice#gpuLost}). Made from the engines' own lines, which stay on the phone as they are: "GPU steps: " (vka_crumb_gpu.c, only with DM_VK_BREADCRUMB=2 or 3) and
 * "GPU at crash: " (vka_crashgpu.h, always written at a crash). What goes is made again here from a list: the kind of step, the pipeline's hash and the shaders' keys. No number of
 * theirs, no address and no other word; a line of another shape says nothing. Switch 2's own steps (DM_VK_CRUMBS) are "GPU hang: breadcrumb" lines, which reports had before
 */
final class GpuStop {
    /** The most lines; the last one is the last step begun when there are more */
    static final int MAX = 12;
    static final String HEAD = "… (where the graphics chip stopped) …\n";

    private static final Pattern STEP = Pattern.compile("\\] (?:vk: )?GPU steps: (the last done(?:, in the command buffer before)?|NOT DONE, the first \\(the likeliest\\)|begun, not done|the last begun(?: \\(its done word is further on\\))?"
            + "|not one begun; the first of it|the next, not begun \\(it stopped between the two\\)): step \\d+, (.*)");
    private static final Pattern KIND = Pattern.compile("the end of render pass|render pass|draw(?: indexed)?(?: mesh)?|dispatch|(?:copy|blit|resolve)_image(?!_)|(?:copy|update|fill)_buffer(?!_)|copy_buffer_to_image|copy_image_to_buffer"
            + "|clear_(?:color|depth)_image|the command buffer's end");
    private static final Pattern PIPE = Pattern.compile("\\bpipeline [0-9a-f]{16}(?: (?:vs|fs|gs|tcs|tes|cs|ts|ms) [0-9a-f]{16}){0,8}(?![0-9a-f])");
    private static final Pattern AT_CRASH = Pattern.compile("\\] GPU at crash: its last part of \\d+: (.*)");
    private static final Pattern DRAW = Pattern.compile("; last draw (vs [0-9a-f]{16} fs [0-9a-f]{16})(?![0-9a-f])"), DISPATCH = Pattern.compile("; last dispatch (cs [0-9a-f]{16})(?![0-9a-f])");

    private final LinkedHashSet<String> steps = new LinkedHashSet<>();
    private boolean lost;

    /** A line of the log, as the engine wrote it */
    void line(String raw) {
        if (raw.contains("GPU steps: ") || raw.contains("GPU at crash: ")) {
            String s = step(raw);
            if (s != null) steps.add(s);
        } else if (!lost) lost = ExitNotice.gpuLost(raw);
    }

    /** What goes of one line, null: nothing */
    static String step(String raw) {
        Matcher m = STEP.matcher(raw);
        if (m.find()) {
            Matcher k = KIND.matcher(m.group(2)), p = PIPE.matcher(m.group(2));
            return k.lookingAt() ? "GPU stop: " + m.group(1) + ": " + k.group() + (p.find() ? ", " + p.group() : "") : null;
        }
        m = AT_CRASH.matcher(raw);
        if (!m.find()) return null;
        Matcher d = DRAW.matcher(m.group(1)), c = DISPATCH.matcher(m.group(1));
        String s = (d.find() ? ", last draw " + d.group(1) : "") + (c.find() ? ", last dispatch " + c.group(1) : "");
        return s.isEmpty() ? null : "GPU stop: the first work not done" + s;
    }

    /** The lines, HEAD before them; "" when the log shows no GPU failure or has no step */
    String text() {
        if (!lost || steps.isEmpty()) return "";
        List<String> l = new ArrayList<>(steps);
        if (l.size() > MAX) { String end = l.get(l.size() - 1); l = new ArrayList<>(l.subList(0, MAX - 1)); l.add(end); }
        return HEAD + String.join("\n", l) + "\n";
    }
}
