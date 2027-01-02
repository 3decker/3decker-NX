package dev.nxnative.android;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: a player's report for the reports repository (FeedbackFlow asks for it): its category, a rating of 1 to 5 and the facts the app knows, as "key: value"
 * lines the weekly summary reads back (tools/reports/weekly.py in the reports repository, which parses the same keys). The link opens GitHub's issue form of that
 * category with the lines in its box "report"; nothing is sent by the app. Every value goes through {@link #scrub}: no paths, file names, addresses or e-mail.
 * Pure Java, no Android.
 */
final class Feedback {
    private Feedback() {}

    static final String REPO = "3decker/3decker-NX-reports";
    static final String NEW_ISSUE = "https://github.com/" + REPO + "/issues/new";
    static final int FORMAT = 1;
    static final int MAX_URL = 7500;   // GitHub refuses longer links: the last lines are cut first
    /** The reports Worker (3decker-NX-reports/worker): Send opens the issue for the player, no GitHub account needed. Empty: only Open GitHub */
    static final String SEND_URL = "https://3decker-nx-reports.3deckertool.workers.dev/report";

    /** The Worker's request body: {kind, title, report, what}, what scrubbed like the report */
    static String sendBody(Kind k, String title, String report, String what) { return sendBody(k, title, report, what, null); }

    /** The same with the game's log excerpt (logExcerpt), when the player left "Attach the log" on; null or empty: none */
    static String sendBody(Kind k, String title, String report, String what, String log) { return sendBody(k, title, report, what, log, 0); }

    /** 3DECKER-NX: the same with the number of an earlier report this one continues; 0: none. The Worker
     *  checks it is an issue of the reports repository, says "Continúa #N" in the new issue, labels it continuacion and links it from #N */
    static String sendBody(Kind k, String title, String report, String what, String log, int continues) {
        return "{\"kind\":" + quote(k.key) + ",\"title\":" + quote(title) + ",\"report\":" + quote(report) + ",\"what\":" + quote(sentWhat(what))
                + (log == null || log.isEmpty() ? "" : ",\"log\":" + quote(log)) + (continues > 0 ? ",\"continues\":" + continues : "") + "}";
    }

    /** What the player wrote, as it goes: cleaned like the report */
    private static String sentWhat(String what) { return scrubWords(what == null ? "" : what.trim(), 3000); }

    /** 3DECKER-NX: "See everything that is sent": what sendBody puts in the request, the log aside (SentLogUi shows that one). The kind is the report's category line. test_sent_log.py
     *  compares the two, so what is added to the request is added here */
    static String shown(String title, String report, String what, int continues) {
        String words = sentWhat(what), first = "continues: #" + continues;
        return title + "\n\n" + report + (continues > 0 && !("\n" + report + "\n").contains("\n" + first + "\n") ? "\n" + first : "")   // WorksNow's report says it itself
                + (words.isEmpty() ? "" : "\n\nwhat: " + words);
    }

    /** At most this many characters of log go with a report (the Worker takes 60,000, and a GitHub comment 65,536) */
    static final int LOG_MAX = 48_000;
    static final int LOG_HEAD = 80, LOG_TAIL = 600;   // lines from the start (build, settings, device) and from the end (where a game stops)
    static final int LOG_CRASH = 100;   // 3DECKER-NX: lines kept from the last "[dm] CRASH" on (fault, fault maps, pc, crash thread, bt, stack scan: about 30 to 70 lines) up to the thread dump, which pushed them out of the tail
    // 3DECKER-NX: with the crash header also the lines that ran just before it and the last [RED] lines before it, which the thread dump pushed out of the tail too
    // (Breath of the Wild, reports #70/#71: a SIGSEGV with only the header and the dump, nothing of what the game and the host did before)
    static final int LOG_BEFORE = 40, LOG_RED = 24;
    /** 3DECKER-NX: said once, as the game starts its sound or its shaders: after the head and long before the tail, so they fell in the lines not sent (the burst of the
     *  sound's stream in none of six reports of one phone, #969 to #1075). The first LOG_ONCE of them go between the head and the tail */
    static final int LOG_ONCE = 28;
    static final int LOG_QTRACE = 60;   // of the end's lines, how many may be a GPU hang's submission list (reports #1126, #1130: some 450 of them pushed out all the rest)
    private static final Pattern ONCE = Pattern.compile("\\baudio #\\d+ (?:AAudio stream: |OpenAudioOut )|\\baudio #\\d+: the stream asks |\\bcompute lane: |\\bcompute crash memory: |\\bGPU (?:page fault|faults?) \\(Mali\\): |\\bbackground pipeline compiles: |"
        + "\\bStandardAllocator 0x\\w+ refused |\\ba32: (?:Luigi's Mansion 2 HD's|GPU memory pool |heap 0x)|\\bmemory maps by origin: ");   // a 32-bit game short of memory (reports 2132, 2649); Switch 2: whose the memory maps are (report 3457)
    /** 3DECKER-NX: the engine's line with the driver that really ran (vka_dev.c; the launcher's own names the one that was picked). One goes with a report, the newest: it counts as one of
     *  LOG_NEW. "custom GPU driver: " is another line, with a folder in it */
    private static final Pattern DRIVER = Pattern.compile("\\[vk\\] driver: ");
    /** 3DECKER-NX: whether this start took mods or cheats, which goes with every report that has a game's log (the owner's yes, 2027-01-01): on or off and how many cheats, no names. A report's
     *  mods_on and cheats_on say what is switched on, also when the start skipped it */
    private static final String STARTED = "[nxlaunch] this start: mods ";
    /** mods: the start takes at least one; cheats: how many the player turned on in the folder the host got (a master code runs without being turned on and is not counted) */
    static String startLine(boolean mods, int cheats) { return STARTED + (mods ? "on" : "off") + ", cheats " + (cheats > 0 ? "on (" + cheats + ")" : "off"); }
    /** 3DECKER-NX: at most this many of the technical lines the engine writes since 2.0.5 go with a report, all kinds together: the DRIVER line, the NEW ones and what a GPU hang says the GPU
     *  was doing (a Switch 2 hang may write some 80: vk_android vka_hang_disp_dump, vka_crumbs_dump), the count of the ones left out included. The log on the phone keeps them all.
     *  A new line in the engine's default log gets its words in NEW_RED or NEW_REST */
    static final int LOG_NEW = 13;
    private static final Pattern NEW_RED = Pattern.compile("\\[RED\\] (?:\\S+: no memory pool given |save commit: |web page: no answer to Back |\\[nxlaunch\\] another user's save has |the save is still in use |\\[gl\\] beside NVN: )");
    private static final Pattern NEW_REST = Pattern.compile("\\[vk\\] (?:.{1,80}: read through a copy|.{1,60} in one piece of memory: |0x\\w+\\+0x\\w+ \\(.*\\) lies across parts of |copy over a new texture: |compute shader \\w+: listed for a limit|texture pool slots: \\d+ written |"
        + "shader parts cache: its stamp renewed|guest copy kind \\d+: )|\\bfs rename to a read-only mount: |\\bthe save .* is in use \\(a backup or restore\\): |\\bthe save was free after ");
    private static final Pattern HANG_BEST = Pattern.compile("\\bGPU hang: (?:that address is |the part a readback waited for: |being recorded: frame |  that one is breadcrumb |breadcrumbs \\(|breadcrumb \\d+ \\(the last written\\))");
    private static final Pattern HANG_GOOD = Pattern.compile("\\bGPU hang: (?:recorded before: frame |breadcrumb \\d+ \\(written out of order\\)|[0-9a-f]{16}'s (?:queue|tree) at )");
    private static final Pattern HANG_REST = Pattern.compile("\\bGPU hang: (?:breadcrumb \\d+ \\(|what was recorded from submission |submission \\d+ part \\d+: |  node \\d+: |\\d+ dispatches and groups of draws from )");

    /** 3DECKER-NX: the kinds of these lines that go with a report. A word taken out of here keeps that kind on the phone, every line of it: hang (what the GPU was doing at a hang; that it
     *  hung and in which submission goes as before), driver (DRIVER), save (saves' errors and waits), memory (memory pools and copies), other (the rest of NEW_RED and NEW_REST).
     *  Not in it, as nobody agreed to send it yet: copies (UNCHANGED, a part of the "pace cost" line on a Mali; without the word the line goes as in 2.0.4),
     *  passes (KIND_PASSES: how often a render pass was opened again on the same targets, vka_draw.c vka_rp_bar_stats; what split the passes before a mesh draw, vka_exec.c vka_memu_cut_stats);
     *  dispatches (KIND_DISPATCHES: which compute work a game recorded and this host did not run, and why, vka_dispmiss.h);
     *  reads (KIND_READS: the names of the game's files read last before a crash, and where in them, fs_reads.h fs_reads_last);
     *  parts (KIND_PARTS: how many draws a game's render conditions left out, nvn_rcstat.h; which texture lies over a longer one's start and is not shared with it, vka_tex.c level_child;
     *  which texture a shader read through the pool as zeros, DM_VK_POOL_FB_NOW and DM_VK_POOL_FB_LOG);
     *  image (KIND_IMAGE: which copies between images a Vulkan game makes, vka_guest_fix.h gx_copy_seen; which shader or program the phone's OpenGL refuses in a game that uses
     *  NVN too, vka_glcheck.h). With the word image, the image lines from the middle of the log go too, inside the same LOG_NEW;
     *  engine2 (NewLines: every line the Switch 2 engine writes since 2.0.5, and the pieces its older lines got);
     *  steps (KIND_STEPS: what the GPU was at when the device was lost, vka_crumb_gpu.c, DM_VK_BREADCRUMB=2 or 3; and what it was doing at any crash, vka_crashgpu.h, always written; the report of a game whose GPU failed has what GpuStop makes of them, never the lines);
     *  shaders (KIND_SHADERS: the stage, lengths and addresses of a shader the library lacks, nvn_keylook.h);
     *  perms (KIND_PERMS: the mode and owner of a save file the phone would not open, hle_fs.c open_own_again; that the open failed goes as before);
     *  waits (KIND_WAITS: what the game's threads wait for once no picture comes, hle_thread.c stopped_main, and svc_thread_dump's stack of a thread in no wait; a write that faulted for ever, nvn_dirty.c; a report's stuck_at is made of the first ones, never the lines);
     *  hid (KIND_HID: the names of the controller calls the host does not take over, hid_service.h; that a game asked for one it does not serve goes as before);
     *  sticks (KIND_STICKS: how often a controller's sticks report and what they cost, stick_rate.h);
     *  build (KIND_BUILD: how many shaders Prepare refused, ShaderCounts of the Switch 2 side; which module of a dump no build row names; a resource whose code was not read; what a game's capture start gave;
     *  NewLines.TOOLS: every text that the app and its tools have for a build's logs since 2.1.4) */
    static String logKinds = "hang driver save memory other";   // not final: the tests take words out
    private static final Pattern KIND_SAVE = Pattern.compile("\\[RED\\] save commit: |user's save has |\\bthe save (?:is still in use |.* is in use \\(a backup|was free after )|\\bfs rename to a read-only");
    private static final Pattern KIND_IMAGE = Pattern.compile("\\[vk\\] guest copy kind \\d+: |\\[RED\\] \\[gl\\] beside NVN: ");
    private static final Pattern KIND_STEPS = Pattern.compile("\\] (?:vk: )?GPU (?:steps|at crash): ");   // vka_crumb_gpu.c, vka_crashgpu.h
    private static final Pattern KIND_SHADERS = Pattern.compile("\\[vk\\] missing shader [0-9a-f]{16}: ");   // nvn_keylook.h: the line beside "is not in the shader library", which goes as before
    private static final Pattern KIND_PERMS = Pattern.compile("fs: a file the game keeps c");   // hle_fs.c, both engines
    private static final Pattern KIND_WAITS = Pattern.compile("\\] (?:stopped picture|write that never ended): ");
    private static final Pattern KIND_HID = Pattern.compile("\\] (?:hid service: |sf: hid )");
    private static final Pattern KIND_STICKS = Pattern.compile("\\] input: sticks\\b");
    private static final Pattern KIND_BUILD = Pattern.compile("shaders refused in Prepare: \\d+ of |note: \\S+ build \\S+ was not compared: |: a CompiledBytecode resource without a |capture start: ");   // in the log of a game and in the step's (stepEnd)
    private static final Pattern KIND_MEMORY = Pattern.compile("no memory pool given |read through a copy|in one piece of memory: |lies across parts of |\\] copy over a new texture: |\\] texture pool slots: ");

    private static final Pattern UNCHANGED = Pattern.compile("; copied again unchanged \\d+ % of \\d+ MB looked at \\([^()]*\\)");   // vk_android_mali vka_mem.c vka_mali_up_share
    private static final Pattern KIND_PASSES = Pattern.compile("\\[vk\\] (?:a pass reopened on the same targets |render passes split for a mesh draw, )");
    private static final Pattern KIND_READS = Pattern.compile("\\] last reads of game files, ");
    private static final Pattern KIND_PARTS = Pattern.compile("\\] (?:render conditions per frame: |texture serial \\d+ .{1,80} begins where serial \\d+ does |pool slots at once: |pool read of a null slot: )");
    private static final Pattern KIND_DISPATCHES = Pattern.compile("\\[vk\\] dispatches not run up to frame \\d+: ");

    // ---- NewLines: the texts are formats as in C; a line is looked up by its first letters ----
    private static final Pattern CONV = Pattern.compile("%(?:%|[-+ #0]*(?:\\*|\\d+)?(?:\\.(?:\\*|\\d+))?(?:hh|h|ll|l|z|j|t|L)?[a-zA-Z])");
    private static final String[] TAGS = {"[dm] ", "[RED] ", "vk: ", "[vk] ", "[nvn] "};   // report_lines.py TAGS
    private static final int FIRST = 6;   // letters of the look-up
    private static final java.util.Map<String, java.util.List<Object>> NEW2 = new java.util.HashMap<>();   // the first letters ("": it starts with a value) → a text without values, or its pattern
    private static final java.util.List<String> PIECE_KEYS = new java.util.ArrayList<>();
    private static final java.util.List<Pattern> PIECE = new java.util.ArrayList<>();
    private static final java.util.List<String> TOOL_KEYS = new java.util.ArrayList<>();   // NewLines.TOOLS: the longest words of each
    private static final java.util.List<Pattern> TOOL = new java.util.ArrayList<>();   // null: a text without values
    static {
        for (String f : NewLines.LINES) {
            String head = head(f), key = head.length() < FIRST ? "" : head.substring(0, FIRST);
            java.util.List<Object> to = NEW2.get(key); if (to == null) NEW2.put(key, to = new java.util.ArrayList<>());
            to.add(f.equals(head) ? head : pattern(f, ".*"));
        }
        for (String f : NewLines.PIECES) {
            String best = "";
            for (String s : CONV.split(f)) if (s.length() > best.length()) best = s;
            PIECE_KEYS.add(best); PIECE.add(pattern(f, "[^;]*"));
        }
        for (String f : NewLines.TOOLS) {
            String best = "";
            for (String s : CONV.split(f)) if (s.length() > best.length()) best = s;
            TOOL_KEYS.add(best); TOOL.add(f.equals(head(f)) ? null : pattern(f, ".*"));
        }
    }

    private static String head(String format) { Matcher m = CONV.matcher(format); return m.find() ? format.substring(0, m.start()) : format; }

    private static Pattern pattern(String format, String lastWords) {
        StringBuilder b = new StringBuilder(); Matcher m = CONV.matcher(format); int at = 0;
        while (m.find()) {
            if (m.start() > at) b.append(Pattern.quote(format.substring(at, m.start())));
            char c = format.charAt(m.end() - 1);
            b.append(c == '%' ? "%" : c == 's' ? m.end() == format.length() ? lastWords : ".*?" : " *[-+.\\w()]+"); at = m.end();   // (nil), -0.5, 1e+06
        }
        if (at < format.length()) b.append(Pattern.quote(format.substring(at)));
        return Pattern.compile(b.toString());
    }

    /** Whether the Switch 2 engine writes this line only since 2.0.5 */
    private static boolean engine2(String l) {
        int at = Integer.MAX_VALUE;   // what logcat puts before it is not the engine's
        for (String t : new String[] {"[dm] ", "[RED] ", "[nxlaunch] "}) { int i = l.indexOf(t); if (i >= 0) at = Math.min(at, i); }
        if (at == Integer.MAX_VALUE) at = 0;
        for (boolean more = true; more; ) { more = false; for (String t : TAGS) if (l.startsWith(t, at)) { at += t.length(); more = true; } }
        String s = l.substring(at);
        return oneOf(NEW2.get(""), s) || s.length() >= FIRST && oneOf(NEW2.get(s.substring(0, FIRST)), s);
    }

    private static boolean oneOf(java.util.List<Object> texts, String s) {
        if (texts != null) for (Object o : texts) if (o instanceof String ? s.equals(o) : ((Pattern) o).matcher(s).matches()) return true;
        return false;
    }

    /** Whether the app or a tool it runs says this in a build's logs only since 2.1.4; a line of an engine is none of theirs */
    private static boolean ofTools(String l) {
        if (!l.contains("[dm] ")) for (int i = 0; i < TOOL.size(); i++) if (l.contains(TOOL_KEYS.get(i)) && (TOOL.get(i) == null || TOOL.get(i).matcher(l).find())) return true;
        return false;
    }

    /** An older line without the pieces the Switch 2 engine adds to it since 2.0.5 */
    private static String withoutPieces(String l) {
        for (int i = 0; i < PIECE.size(); i++) if (l.contains(PIECE_KEYS.get(i))) l = PIECE.get(i).matcher(l).replaceAll("");
        return l;
    }

    /** The kind of a line (logKinds' words), null for one that is none of them */
    static String kind(String l) {
        if (KIND_PERMS.matcher(l).find()) return "perms";   // before engine2: the Switch 2 engine has the same line, and a yes to its lines is no yes to this
        if (engine2(l)) return "engine2";
        if (l.contains("GPU hang: ")) return HANG_BEST.matcher(l).find() || HANG_GOOD.matcher(l).find() || HANG_REST.matcher(l).find() ? "hang" : null;
        if (KIND_STEPS.matcher(l).find()) return "steps";
        if (KIND_SHADERS.matcher(l).find()) return "shaders";
        if (KIND_WAITS.matcher(l).find()) return "waits";
        if (KIND_HID.matcher(l).find()) return "hid";
        if (KIND_STICKS.matcher(l).find()) return "sticks";
        if (KIND_BUILD.matcher(l).find() || ofTools(l)) return "build";
        if (DRIVER.matcher(l).find()) return "driver";
        if (KIND_DISPATCHES.matcher(l).find()) return "dispatches";
        if (KIND_PASSES.matcher(l).find()) return "passes";
        if (KIND_READS.matcher(l).find()) return "reads";
        if (KIND_PARTS.matcher(l).find()) return "parts";
        if (!NEW_RED.matcher(l).find() && !NEW_REST.matcher(l).find()) return null;
        return KIND_IMAGE.matcher(l).find() ? "image" : KIND_SAVE.matcher(l).find() ? "save" : KIND_MEMORY.matcher(l).find() ? "memory" : "other";
    }

    /** Whether this line stays on the phone: of a kind that logKinds does not name */
    private static boolean stays(String l) { String k = kind(l); return k != null && !java.util.Arrays.asList(logKinds.split(" ")).contains(k); }

    /** Of these lines, the ones past max of the new kinds: the least useful, and the later of two alike */
    static java.util.List<Integer> newLeftOut(java.util.List<String> lines, int max) {
        java.util.List<java.util.List<Integer>> rank = new java.util.ArrayList<>(); for (int i = 0; i < 4; i++) rank.add(new java.util.ArrayList<>());
        int all = 0, last = -1;   // last: the dispatch's line, which "that one is breadcrumb" is about
        for (int i = 0; i < lines.size(); i++) {
            String l = lines.get(i); boolean hang = l.contains("GPU hang: ");
            int r = !hang ? NEW_RED.matcher(l).find() ? 0 : NEW_REST.matcher(l).find() ? 3 : -1 : HANG_BEST.matcher(l).find() ? 0 : HANG_GOOD.matcher(l).find() ? 1 : HANG_REST.matcher(l).find() ? 2 : -1;
            if (r < 0) continue;
            if (r == 0 && l.contains("  that one is breadcrumb ") && last >= 0 && rank.get(2).remove((Integer) last)) rank.get(0).add(last);
            if (r == 2 && l.contains(": compute ")) last = i;
            rank.get(r).add(i); all++;
        }
        java.util.List<Integer> out = new java.util.ArrayList<>(); if (all <= max) return out;
        int left = max - 1;
        for (java.util.List<Integer> k : rank) for (int i : k) if (left > 0) left--; else out.add(i);
        java.util.Collections.sort(out); return out;
    }
    /** Log lines never sent: the player's own ids and the key and save locations */
    private static final Pattern LOG_DROP = Pattern.compile("(?i)\\b(?:DM_UID|DM_NX_KEYS|DM_SAVE|DM_ROMFS|DM_AOC_DIR|NX_SIGN|token|password)\\b");

    private static final Pattern HEX32 = Pattern.compile("[0-9a-fA-F]{32,}");
    /** 3DECKER-NX: an NCA's file name: 32 hex digits that are its content's hash, no secret, beside words as "ticket" and "title.keys" in the importer's errors */
    private static final Pattern NCA_NAME = Pattern.compile("(?i)(?<![0-9a-f])[0-9a-f]{32}(?:\\.cnmt)?\\.nc[az]\\b");
    private static final Pattern KEYWORD = Pattern.compile("(?i)key|title|master|prod|common|aes|kek|rights");

    /** 3DECKER-NX: the line the in-game menu's Mark this moment writes (Native.note), so a player can point at a fault in the log */
    static final String MARK = "[3decker-NX] mark ";
    /** The newest marks kept when they fall between the head and the tail */
    static final int LOG_MARKS = 12;

    /** A mark: its number, the clock, the minutes played, and what was read then (NaN, or a value under -100: not read) */
    static String markLine(int n, String clock, long minutes, float fps, int socC, float batteryC) {
        return MARK + n + " at " + clock + ", " + minutes + " min into the game: "
                + (Float.isNaN(fps) ? "no new frames" : Math.round(fps) + " fps")
                + (socC < -100 ? "" : ", SoC " + socC + " C")
                + (Float.isNaN(batteryC) ? "" : ", battery " + Math.round(batteryC) + " C");
    }

    /** How many marks the log has (0: none, or no log) */
    static int marks(java.io.File log) {
        if (log == null || !log.isFile()) return 0;
        int n = 0;
        try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(new java.io.FileInputStream(log), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null; ) if (l.contains(MARK)) n++;
        } catch (java.io.IOException | RuntimeException e) { return n; }
        return n;
    }

    /** The part of a game's log a report carries: its first LOG_HEAD lines and its last LOG_TAIL, each line cleaned as Share log's digest is (no keys,
     *  long hex as <hex>) and as the report is (scrub: no paths, file names, e-mail or addresses); lines naming ids, keys or saves left out.
     *  Cut from the start of the tail when longer than LOG_MAX. Null when there is no log or it cannot be read */
    static String logExcerpt(java.io.File log) { return logExcerpt(log, LOG_MAX); }

    /** 3DECKER-NX: logExcerpt for a report of a game: with the step where the GPU stopped when the log shows that it failed (GpuStop). A question to the developer has logExcerpt's */
    static String reportLog(java.io.File log) { return logExcerpt(log, LOG_MAX, new GpuStop()); }

    /** 3DECKER-NX: as logExcerpt, within max characters (a smaller one when the Worker refused the first as too big; the crash header still kept) */
    static String logExcerpt(java.io.File log, int LOG_MAX) { return logExcerpt(log, LOG_MAX, null); }

    private static String logExcerpt(java.io.File log, int LOG_MAX, GpuStop stop) {
        if (log == null || !log.isFile()) return null;
        if (log.getParentFile() != null && log.getParentFile().getName().equals("cemu")) return null;   // 3DECKER-NX: Cemu's log goes by WiiULog's list, never by these rules
        // 3DECKER-NX (reports #316, #339): a Switch 2 game's preparation has no build log: its step's own log is what the report gets
        java.util.regex.Matcher own = STEP_LOG.matcher(log.getName());
        if (own.matches() && log.getParentFile() != null && log.getParentFile().getName().equals("logs")) return stepEnd(log, own.group(1), LOG_MAX);
        // 3DECKER-NX (report #217): a build log whose newest run failed at a step carries the end of that step's own log (its traceback), which the summary
        // log has not: the summary's excerpt gets the room that is left
        String step = BUILD_LOG.matcher(log.getName()).matches() ? stepLog(log, Math.min(STEP_MAX, LOG_MAX / 3)) : null;
        if (step != null) {
            String sum = summaryExcerpt(log, LOG_MAX - step.length() - 2, null);
            return sum == null ? step : sum + "\n\n" + step;
        }
        return summaryExcerpt(log, LOG_MAX, stop);
    }

    /** A game's build log (BuildLog.file: &lt;title ID&gt;.log, the older &lt;title ID&gt;.1.log); a game's run logs are &lt;title ID&gt;-&lt;date&gt;.log */
    private static final Pattern BUILD_LOG = Pattern.compile("[0-9A-Fa-f]{16}(?:\\.1)?\\.log");
    /** Prepare's lines: the job's file (job.json; its logs/&lt;step&gt;.log beside it) and the step it failed at */
    private static final Pattern JOB_LINE = Pattern.compile("prepare: job (.+?) \\((?:new|resumed[^)]*)\\), pack ");
    private static final Pattern FAILED_AT = Pattern.compile("prepare: the (?:job failed|job paused|packer's process ended) at (\\w+)");
    /** The log of one step of a job (&lt;job folder&gt;/logs/&lt;step&gt;.log) */
    private static final Pattern STEP_LOG = Pattern.compile("(identify|rewrite|split|shaders|pack)\\.log");
    private static final Pattern TRACEBACK = Pattern.compile("Traceback \\(most recent call last\\):");
    /** A traceback's frame: its file's folders go (its name stays: it says which tool), so no folder of the phone is sent */
    private static final Pattern PY_FRAME = Pattern.compile("File \"[^\"]*[/\\\\]([^\"/\\\\]+)\"");
    /** The failed step's log: its last STEP_TAIL lines, its last traceback in full (up to STEP_TRACE lines) when it starts before them; at most STEP_MAX characters */
    static final int STEP_TAIL = 40, STEP_TRACE = 80, STEP_MAX = 12_000;

    /**
     * 3DECKER-NX (report #217): for a build log (BuildLog) whose newest run failed at a step of the on-device job ("prepare: the job failed at rewrite"), the end
     * of that step's own log (&lt;job folder&gt;/logs/&lt;step&gt;.log, where the tool's traceback is), cleaned as the rest of a report's log, within max characters.
     * Null when the newest run did not fail at a step or that log is not there. The player could not attach Share build log's zip to a report
     */
    static String stepLog(java.io.File buildLog, int max) {
        String text = tailText(buildLog, 256 << 10);
        int s = text.lastIndexOf("[start] ");
        String run = s < 0 ? text : text.substring(s);
        java.util.regex.Matcher j = JOB_LINE.matcher(run), f = FAILED_AT.matcher(run);
        String job = null, step = null;
        while (j.find()) job = j.group(1);
        while (f.find()) step = f.group(1);
        if (job == null || step == null) return null;
        java.io.File dir = new java.io.File(job).getParentFile();
        java.io.File sl = dir == null ? null : new java.io.File(new java.io.File(dir, "logs"), step + ".log");
        return sl == null || !sl.isFile() ? null : stepEnd(sl, step, max);
    }

    /** The end of a step's log, with its last traceback, within max characters; null when there is nothing in it */
    private static String stepEnd(java.io.File sl, String step, int max) {
        String t = tailText(sl, 512 << 10);
        if (t.isEmpty()) return null;
        java.util.List<String> lines = new java.util.ArrayList<>(java.util.Arrays.asList(t.split("\r?\n", -1)));
        if (sl.length() > (512 << 10) && !lines.isEmpty()) lines.remove(0);   // a line cut by the read
        lines.removeIf(Feedback::stays);   // 3DECKER-NX: logKinds
        while (!lines.isEmpty() && lines.get(lines.size() - 1).trim().isEmpty()) lines.remove(lines.size() - 1);
        int n = lines.size(), from = Math.max(0, n - STEP_TAIL), tb = -1;
        for (int i = n - 1; i >= 0; i--) if (TRACEBACK.matcher(lines.get(i)).find()) { tb = i; break; }
        StringBuilder trace = new StringBuilder(), end = new StringBuilder();
        if (tb >= 0 && tb < from) {
            int to = Math.min(from, tb + STEP_TRACE);
            for (int i = tb; i < to; i++) cleanIndented(lines.get(i), trace);
            if (to < from) trace.append("… (").append(from - to).append(" lines not sent) …\n");
        } else if (from > 0) trace.append("… (").append(from).append(" lines not sent) …\n");
        for (int i = from; i < n; i++) cleanIndented(lines.get(i), end);
        String head = "… (the end of logs/" + step + ".log, the step that stopped) …\n";
        int room = max - head.length();
        if (room <= 0) return null;
        String tr = trace.toString();
        if (tr.length() > room / 2) { int cut = tr.lastIndexOf('\n', room / 2 - 1); tr = cut > 0 ? tr.substring(0, cut + 1) : ""; }
        String out = head + tr + cutTail(end.toString(), room - tr.length());
        return out.trim();
    }

    /** A step log's line cleaned as clean does, with its indent kept (a traceback reads by it) and a traceback frame's file without its folders */
    private static void cleanIndented(String l, StringBuilder out) {
        StringBuilder c = new StringBuilder();
        clean(PY_FRAME.matcher(l).replaceAll("File \"$1\""), c);
        if (c.length() == 0) return;
        String in = l.substring(0, l.length() - l.replaceFirst("^\\s+", "").length()).replace('\t', ' ');
        out.append(in.length() > 16 ? in.substring(0, 16) : in).append(c);
    }

    /** The last bytes of a file as text (as BuildLog.tail), "" when it cannot be read */
    private static String tailText(java.io.File f, int bytes) {
        try (java.io.RandomAccessFile r = new java.io.RandomAccessFile(f, "r")) {
            long len = r.length(), from = Math.max(0, len - bytes);
            byte[] b = new byte[(int) (len - from)];
            r.seek(from);
            r.readFully(b);
            return new String(b, StandardCharsets.UTF_8);
        } catch (java.io.IOException | RuntimeException e) { return ""; }
    }

    /**
     * 3DECKER-NX: why Mortal Kombat 11 draws at 30 fps by itself, for the log's part of a report (the owner's yes, 2027-01-01, for that game alone). Mortal Kombat 1 writes the same
     * line (nrs_why: its 30 fps mode is in or out at a cap of 30), and that one waits for SEND_MK1_30FPS: hle_fpslock.c skip_say writes the number of the reason and the second of the session when it changes. That line stays on the phone (NewLines); what goes is made again here from its two numbers, the last MAX changes
     */
    static final class Own30 {
        static final int MAX = 12;
        static final String HEAD = "… (the game's own 30 fps mode: its reason and the second of the session) …\n";
        private static final Pattern LINE = Pattern.compile("^\\[dm\\] main: 30 fps reason of the game (0|0x[0-9a-f]{1,8}) at (\\d{1,7}) s$");
        private final java.util.ArrayDeque<String> last = new java.util.ArrayDeque<>();

        private final boolean sent;

        /** log: a run's, named by its title ID (&lt;title ID&gt;-&lt;date&gt;.log); any other game's number stays on the phone */
        Own30(java.io.File log) {
            String n = log.getName().toUpperCase(java.util.Locale.ROOT);
            sent = n.startsWith("0100F2200C984000-") || SEND_MK1_30FPS && n.startsWith("01006560184E6000-");
        }

        void line(String raw) {
            if (!sent || !raw.contains("30 fps reason of the game")) return;
            java.util.regex.Matcher m = LINE.matcher(raw.trim());
            if (!m.matches()) return;
            last.addLast("30 fps reason: " + m.group(1) + " at " + m.group(2) + " s");
            if (last.size() > MAX) last.removeFirst();
        }

        /** The lines, HEAD before them; "" when the game wrote none */
        String text() { return last.isEmpty() ? "" : HEAD + String.join("\n", last) + "\n"; }
    }

    private static boolean qtrace(String l) { return l.contains("[vk] qtrace "); }

    /** logExcerpt's head and tail of one log, within LOG_MAX characters */
    private static String summaryExcerpt(java.io.File log, int LOG_MAX, GpuStop stop) {
        if (LOG_MAX <= 0) return null;
        java.util.List<String> head = new java.util.ArrayList<>(); java.util.ArrayDeque<String> tail = new java.util.ArrayDeque<>(); int n = 0;
        java.util.List<String> crash = new java.util.ArrayList<>(); int crashLeft = 0, traces = 0;
        boolean crashed = false;
        Own30 own30 = new Own30(log);   // 3DECKER-NX: a report only (stop), as GpuStop
        java.util.ArrayDeque<String> before = new java.util.ArrayDeque<>(), reds = new java.util.ArrayDeque<>();   // the last lines after the head, the last [RED] lines
        java.util.List<String> once = new java.util.ArrayList<>();   // the first ONCE lines after the head
        String driver = null, started = null;   // the last DRIVER line after the head; the STARTED one
        java.util.List<String> image = new java.util.ArrayList<>();   // the KIND_IMAGE lines after the head: the refusals first (none while logKinds has not their word)
        java.util.ArrayDeque<String> marked = new java.util.ArrayDeque<>();   // the last marks after the head
        java.util.List<String> pre = new java.util.ArrayList<>(), preRed = new java.util.ArrayList<>();   // as they were at the last CRASH line
        try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(new java.io.FileInputStream(log), StandardCharsets.UTF_8))) {
            Repeats rep = new Repeats();   // 3DECKER-NX: runs of a repeated line or block (up to 8 lines) come as their first copy and a count
            java.util.List<String> got = new java.util.ArrayList<>();
            Lines in = new Lines(r);   // 3DECKER-NX
            for (String raw; ; ) {
                raw = in.read();
                if (raw != null && stop != null) { stop.line(raw); own30.line(raw); }
                if (raw != null && stays(raw)) continue;   // 3DECKER-NX: logKinds
                if (raw != null && !crashed) { crashed = raw.contains("[dm] CRASH"); if (!SEND_DAMAGED && DAMAGED_FILE.matcher(raw).find()) continue; }   // 3DECKER-NX: before any crash it is the game's own stop that looked (fs_reads.h fs_stop_check)
                if (raw == null) rep.finish(got); else rep.add(raw, got);
                for (String l : got) {
                if (l.contains("[dm] CRASH")) {
                    crash.clear(); crash.add(l); crashLeft = LOG_CRASH - 1;
                    pre = new java.util.ArrayList<>(before); preRed = new java.util.ArrayList<>(reds); preRed.removeAll(pre);
                }
                else if (crashLeft > 0) { if (l.startsWith("[dm] thread 0x")) crashLeft = 0; else { crash.add(l); crashLeft--; } }   // the dump's first thread ends the header
                if (n < LOG_HEAD) head.add(l);
                else {
                    if (once.size() < LOG_ONCE && ONCE.matcher(l).find()) once.add(l);
                    if (DRIVER.matcher(l).find()) driver = l;
                    if (l.contains(STARTED)) started = l;
                    if (KIND_IMAGE.matcher(l).find()) { if (l.contains("[RED]")) image.add(0, l); else image.add(l); }
                    if (l.contains(MARK)) { marked.addLast(l); if (marked.size() > LOG_MARKS) marked.removeFirst(); }
                    tail.addLast(l);
                    if (qtrace(l) && ++traces > LOG_QTRACE) {   // the newest are the ones that tell what hung
                        for (java.util.Iterator<String> i = tail.iterator(); i.hasNext(); ) if (qtrace(i.next())) { i.remove(); traces--; break; }
                    }
                    if (tail.size() > LOG_TAIL && qtrace(tail.removeFirst())) traces--;
                    before.addLast(l); if (before.size() > LOG_BEFORE) before.removeFirst();
                    if (l.contains("[RED]")) { reds.addLast(l); if (reds.size() > LOG_RED) reds.removeFirst(); }
                }
                n++;
                }
                got.clear();
                if (raw == null) break;
            }
        } catch (java.io.IOException | RuntimeException e) { return null; }
        StringBuilder h = new StringBuilder(), t = new StringBuilder();
        int skipped = n - head.size() - tail.size();
        java.util.List<String> end = new java.util.ArrayList<>(head); end.addAll(tail);
        java.util.List<Integer> out = newLeftOut(end, driver == null ? LOG_NEW : LOG_NEW - 1);   // 3DECKER-NX
        int newRoom = driver == null ? LOG_NEW : LOG_NEW - 1;   // what the lines in the head and the tail leave of LOG_NEW, for the image lines between them
        for (String l : end) { String k = kind(l); if (k != null && !k.equals("driver") && !k.equals("engine2")) newRoom--; }
        image.removeAll(new java.util.HashSet<>(end));
        pre.removeAll(image); preRed.removeAll(image);   // (counted and sent once, below)
        if (!out.isEmpty()) {
            java.util.Set<String> gone = new java.util.HashSet<>(); for (int i : out) gone.add(end.get(i));
            int cut = head.size();
            end.set(out.get(0), "… (" + out.size() + " more technical lines are in the phone's log) …");
            for (int k = out.size() - 1; k > 0; k--) { int i = out.get(k); end.remove(i); if (i < cut) cut--; }
            head = new java.util.ArrayList<>(end.subList(0, cut)); end = end.subList(cut, end.size());
            pre.removeAll(gone); preRed.removeAll(gone);
        } else end = end.subList(head.size(), end.size());
        for (String l : head) clean(l, h);
        for (String l : end) clean(l, t);
        String mid = skipped > 0 ? "… (" + skipped + " lines not sent) …\n" : "";
        StringBuilder c = new StringBuilder();
        for (String l : crash) clean(l, c);
        if (!c.toString().isEmpty() && !preRed.isEmpty()) { c.append("… ([RED] lines before the crash) …\n"); for (String l : preRed) clean(l, c); }
        if (!c.toString().isEmpty() && !pre.isEmpty()) { c.append("… (the lines before the crash) …\n"); for (String l : pre) clean(l, c); }
        int room = LOG_MAX - h.length() - mid.length();
        if (room < 0) {   // the head cut on a line's end, never inside a line (or a character's two halves)
            int cut = h.lastIndexOf("\n", Math.max(0, LOG_MAX / 4));
            h.setLength(Math.max(0, cut + 1)); room = LOG_MAX - h.length() - mid.length();
        }
        String ts = cutTail(t.toString(), room);
        // 3DECKER-NX: the ONCE lines the tail does not have
        StringBuilder o = new StringBuilder();
        if (image.size() > Math.max(0, newRoom)) image = image.subList(0, Math.max(0, newRoom));
        once.addAll(0, image);
        if (driver != null) once.add(0, driver);
        if (started != null) once.add(0, started);
        for (String l : once) {
            StringBuilder one = new StringBuilder(); clean(l, one);
            if (one.length() > 0 && !ts.contains(one) && o.length() + one.length() < room / 4) o.append(one);
        }
        // 3DECKER-NX: and the player's marks the tail does not have: a mark says where the fault was seen
        StringBuilder m = new StringBuilder();
        for (String l : marked) {
            StringBuilder one = new StringBuilder(); clean(l, one);
            if (one.length() > 0 && !ts.contains(one) && m.length() + one.length() < room / 4) m.append(one);
        }
        String gpu = stop == null ? "" : stop.text();   // 3DECKER-NX: made from a list, nothing else of those lines
        if (gpu.length() >= room / 4) gpu = "";
        String own = own30.text(); if (gpu.length() + own.length() < room / 4) gpu += own;
        if (o.length() > 0 || m.length() > 0 || !gpu.isEmpty()) {
            mid += gpu;
            if (m.length() > 0) mid += "… (the player's marks, from the lines not sent) …\n" + m;
            if (o.length() > 0) mid += "… (from the lines not sent: mods and cheats, sound, shaders and GPU faults) …\n" + o;
            mid += "… (the end of the log) …\n";
            room = LOG_MAX - h.length() - mid.length(); ts = cutTail(t.toString(), room);
        }
        String cs = c.toString();
        // 3DECKER-NX: the crash header the tail lost goes before the tail, and the tail gives up its oldest lines for it
        String first = cs.indexOf('\n') > 0 ? cs.substring(0, cs.indexOf('\n')) : cs;
        if (cs.length() >= room / 2) {   // a header longer than half the room keeps its first lines (the CRASH line, fault, crash thread and bt come first)
            int cut = cs.lastIndexOf('\n', Math.max(0, room / 2 - 1));
            cs = cut > 0 ? cs.substring(0, cut + 1) : "";
        }
        if (!first.isEmpty() && !cs.isEmpty() && !ts.contains(first) && h.indexOf(first) < 0) {   // not when the head or the tail already has it
            String at = "… (the crash, from further up) …\n" + cs + "… (the end of the log) …\n";
            ts = at + cutTail(t.toString(), room - at.length());
        }
        return (h + mid + ts).trim();
    }

    /** 3DECKER-NX: a log's lines with each run of a repeated line or block of up to MAX lines (the same apart from a logcat time/pid prefix) as its
     *  first copy and a line "[… the 6 lines above repeat 98 more times]": spam (report #65, a block of six hid npad lines filling the whole tail)
     *  no longer pushes out what matters. Crash and [RED] lines always come as they are. Lines wait in pending (at most MAX) until known not to start a run */
    static final class Repeats {
        static final int MAX = 8;
        private static final Pattern PREFIX = Pattern.compile("^\\s*(?:\\[\\s*\\d+\\.\\d+\\]\\s*)?(?:\\d{2,4}-\\d\\d(?:-\\d\\d)?[ T])?(?:\\d\\d:\\d\\d:\\d\\d(?:[.,]\\d+)?\\s+)?(?:\\d+\\s+\\d+\\s+[VDIWEFA]\\s+)?");
        private final java.util.ArrayDeque<String> seen = new java.util.ArrayDeque<>();   // keys of the last MAX lines given out
        private final java.util.ArrayList<String> pending = new java.util.ArrayList<>(), pendingKeys = new java.util.ArrayList<>();   // raw lines not given out yet, their keys
        private java.util.List<String> block;   // the repeating block's keys while in a run, else null
        private final java.util.ArrayList<String> part = new java.util.ArrayList<>();   // raw lines of a copy matched so far
        private int more;   // whole copies after the first

        static String key(String l) { return PREFIX.matcher(l).replaceFirst("").trim(); }
        private static boolean kept(String l) { return l.contains("[dm] CRASH") || l.contains("[RED]"); }

        void add(String l, java.util.List<String> out) {
            if (kept(l)) { finish(out); give(l, out); return; }
            if (block != null) {
                if (key(l).equals(block.get(part.size()))) { part.add(l); if (part.size() == block.size()) { more++; part.clear(); } return; }
                java.util.List<String> back = endRun(out);
                for (String b : back) add(b, out);
                add(l, out); return;
            }
            pending.add(l); pendingKeys.add(key(l));
            java.util.List<String> all = new java.util.ArrayList<>(seen);
            all.addAll(pendingKeys);
            for (int q = 1; q <= MAX && q <= pending.size(); q++) {
                if (2 * q > all.size()) break;
                if (!all.subList(all.size() - q, all.size()).equals(all.subList(all.size() - 2 * q, all.size() - q))) continue;
                java.util.List<String> lead = new java.util.ArrayList<>(pending.subList(0, pending.size() - q));
                pending.clear(); pendingKeys.clear();
                for (String p : lead) give(p, out);
                block = new java.util.ArrayList<>(all.subList(all.size() - q, all.size())); more = 1; part.clear();
                return;
            }
            if (pending.size() > MAX) { pendingKeys.remove(0); give(pending.remove(0), out); }
        }

        /** The end of the log, or a line kept as it is: the run's count, then the lines still waiting */
        void finish(java.util.List<String> out) {
            java.util.List<String> back = block != null ? endRun(out) : new java.util.ArrayList<>();
            java.util.List<String> wait = new java.util.ArrayList<>(pending);
            pending.clear(); pendingKeys.clear();
            for (String p : wait) give(p, out);
            for (String b : back) give(b, out);
        }

        private java.util.List<String> endRun(java.util.List<String> out) {
            int p = block.size();
            if (more * p >= 2) give(p == 1 ? "[… the line above repeats " + more + (more == 1 ? " more time]" : " more times]")
                    : "[… the " + p + " lines above repeat " + more + (more == 1 ? " more time]" : " more times]"), out);
            else give(seenLast(), out);   // one copy of one line: the line itself
            block = null;
            java.util.List<String> back = new java.util.ArrayList<>(part); part.clear();
            return back;
        }

        private String last;
        private String seenLast() { return last; }

        private void give(String l, java.util.List<String> out) {
            out.add(l); last = l;
            seen.addLast(key(l)); if (seen.size() > MAX) seen.removeFirst();
        }
    }

    /**
     * 3DECKER-NX: a log the player picked (Report from another emulator, OtherEmu: another app's log, a .txt or a Word file's text): each line cleaned as a game
     * log's (clean: no paths, file names, e-mail, addresses or keys; a key's line left out), runs of a repeated line or block as one (Repeats), and when it is
     * longer than max characters its first quarter and its end, with how many lines were not sent between them
     */
    static String textExcerpt(String text, int max) {
        if (text == null || max <= 0) return "";
        Repeats rep = new Repeats();
        java.util.List<String> got = new java.util.ArrayList<>();
        StringBuilder all = new StringBuilder();
        for (String raw : text.split("\r\n|\r|\n", -1)) {
            rep.add(raw, got);
            for (String l : got) clean(l, all);
            got.clear();
        }
        rep.finish(got);
        for (String l : got) clean(l, all);
        String s = all.toString();
        if (s.length() <= max) return s.trim();
        int cut = s.lastIndexOf('\n', Math.max(0, max / 4 - 1));
        String head = cut > 0 ? s.substring(0, cut + 1) : "";
        String rest = s.substring(head.length());
        String tail = cutTail(rest, max - head.length() - 48);
        int skipped = lines(rest) - lines(tail);
        return (head + "… (" + skipped + " lines not sent) …\n" + tail).trim();
    }

    private static int lines(String s) {
        int n = 0;
        for (int i = 0; i < s.length(); i++) if (s.charAt(i) == '\n') n++;
        return n;
    }

    private static String cutTail(String ts, int room) {
        if (ts.length() > room) { ts = ts.substring(ts.length() - Math.max(0, room)); int nl = ts.indexOf('\n'); if (nl >= 0) ts = ts.substring(nl + 1); }
        return ts;
    }

    /** 3DECKER-NX: the names a player typed, in a log line of an engine of before 1.7.1 or of another emulator (the Worker's scrubNames has the same rules: change both) */
    private static final Pattern USERS = Pattern.compile("\\bDM_USERS=(.*)");
    private static final String NAME = "<name>";
    private static final Object[][] NAMES = {
        {Pattern.compile("\\b(DM_NICK|DM_KBD)=.+"), "$1=" + NAME},
        {Pattern.compile("(?i)(\\baccount: \\d+ user\\(s\\), the game starts with )(?!user \\d+ \\().*?( \\((?:<hex>|[0-9a-f]{32})\\)|)\\s*$"), "$1" + NAME + "$2"},
        {Pattern.compile("(\\baccount: user selector: )(?!user \\d+ \\().*( \\(\\d+ of \\d+ offered\\))"), "$1" + NAME + "$2"},
        {Pattern.compile("(\\baccount: DM_USERS entry )\".*"), "$1" + NAME},
        {Pattern.compile("(\\bswkbd: title '.{0,600}?' initial )'.{0,600}'( limit -?\\d+ min -?\\d+)"), "$1" + NAME + "$2"},
        {Pattern.compile("(\\bswkbd: .{0,900}?\\bOK )'.*"), "$1" + NAME},
        {Pattern.compile("(\\bswkbd: the game's text check asks to confirm )'.{0,600}'( \\(\")"), "$1" + NAME + "$2"},
        {Pattern.compile("(\\bswkbd: the game's text check refused )'.{0,600}'( \\(result )"), "$1" + NAME + "$2"},
        {Pattern.compile("(\\bmp: (?:node|join from link) \\d+ (?:joins )?\\()\".{0,600}\"(, LocalCommunicationVersion)"), "$1" + NAME + "$2"},
        {Pattern.compile("(?i)((?:user|nick|player|profile|account)[ _-]?name[\"']?[ \\t]*(?:=|:(?!:))[ \\t]*)(?:\"[^\"]*\"(?=[ \\t]*(?:[,;)}\\]]|$))|'[^']*'(?=[ \\t]*(?:[,;)}\\]]|$))|(?!<name>)\\S.*)"), "$1" + NAME},
    };
    private static final String VALUE = "(?:\"[^\"]*\"|'[^']*'|[^\\s\"',;&)}\\]]+)";
    /** 3DECKER-NX: what opens a door or names a device, by the word before it or by its shape (the Worker's scrubSecrets has the same rules: change both). No line of the app is known to write most of them */
    private static final Object[][] SECRETS = {
        // internet play's room code lets anyone in (peanuts-docs/multiplayer/PLAY-TOGETHER.md: Share log hides it): four groups of four, one of them with a digit, or 16 symbols after the word
        {Pattern.compile("(?i)\\b(DM_COOP_ROOM[\"']?[ \\t]*[=:][ \\t]*)" + VALUE), "$1<code>"},
        {Pattern.compile("(?i)(?<![\\w-])(?=[a-z-]*\\d)[a-z0-9]{4}(?:-[a-z0-9]{4}){3}(?![\\w-])"), "<code>"},
        {Pattern.compile("(?i)(\\brooms?(?:[ _-]?codes?)?[\"']?(?: is| was)?[ \\t]*[=:]?[ \\t]*[\"']?)(?:[a-z0-9]{4}(?:-[a-z0-9]{4}){3}|(?=[a-z]*\\d)[a-z0-9]{16}|(?-i:[A-Z0-9]{4}(?: [A-Z0-9]{4}){3}))(?![\\w-])"), "$1<code>"},
        {Pattern.compile("(?i)(\\bauthorization[\"']?[ \\t]*[=:][ \\t]*[\"']?(?:(?:bearer|basic|token)[ \\t]+)?)[^\\s\"',;]+"), "$1<secret>"},
        {Pattern.compile("(?i)(\\bbearer[ \\t]+)[\\w.~+/=-]{16,}"), "$1<secret>"},
        {Pattern.compile("(?i)(\\b(?:(?:access|refresh|id|auth|session|api|bearer|user)[ _-]?token|(?:api|client|access|auth|private)[ _-]?(?:key|secret))[\"']?[ \\t]*[=:][ \\t]*)" + VALUE), "$1<secret>"},
        {Pattern.compile("(?i)([?&](?:key|token|sig|signature|auth|code|pass|password|secret|session|user)=)[^&\\s\"']+"), "$1<secret>"},
        {Pattern.compile("(?i)(\\b[a-z][a-z0-9+.-]{1,15}://)[^/\\s@]{1,200}@"), "$1<secret>@"},
        {Pattern.compile("\\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\\w{20,}|AIza[\\w-]{20,}|eyJ[\\w-]{8,}\\.[\\w-]{4,}(?:\\.[\\w-]*)?)"), "<secret>"},
        {Pattern.compile("(?i)(\\b(?:ro\\.(?:boot\\.)?serialno|(?:device|phone|hardware)[ _-]serial(?:[ _-]?(?:number|no))?|serial (?:number|no))[\"']?\\]?[ \\t]*[=:][ \\t]*\\[?)" + VALUE), "$1<id>"},
        {Pattern.compile("(?i)(\\b(?:android[ _-]?id|imei\\d?|meid)[\"']?[ \\t]*[=:]?[ \\t]*)(?:\"[^\"]*\"|(?=[a-f]*\\d)[0-9a-f]{14,16}\\b)"), "$1<id>"},
        {Pattern.compile("(?i)(\\bb?ssid[\"']?[ \\t]*[=:]?[ \\t]*)\"[^\"]*\""), "$1<name>"},
        {Pattern.compile("(?i)(\\bssid[ \\t]*[=:][ \\t]*)[^,;\"\\s][^,;\"]*"), "$1<name>"},
    };

    /** A line without a room code, a token or a device's own number; what each was stays */
    private static String secrets(String l) {
        for (Object[] r : SECRETS) l = ((Pattern) r[0]).matcher(l).replaceAll((String) r[1]);
        return l;
    }

    /** A line without the names a player typed (the app's users, a game's keyboard, a co-op partner, another emulator's user or nickname); how many users stays */
    static String names(String l) { return secrets(who(queueEnd(l))); }

    private static String who(String l) {
        java.util.regex.Matcher u = USERS.matcher(l);
        if (u.find()) {   // one <name> each: a comma inside a name comes percent-encoded (Users.pct)
            StringBuilder b = new StringBuilder(l.substring(0, u.start(1))).append(NAME);
            for (int i = u.start(1); i < l.length(); i++) if (l.charAt(i) == ',') b.append(',').append(NAME);
            return b.toString();
        }
        for (Object[] r : NAMES) l = ((Pattern) r[0]).matcher(l).replaceAll((String) r[1]);
        return l;
    }

    /** 3DECKER-NX: the same of an engine of before 2.1.3, which named a save's or an SD card's file too */
    private static final String OLD_MISSED = "before the abort: files it asked for that are not there";

    private static final Pattern AMIIBO = Pattern.compile("(\\bamiibo: )[^\\r\\n]+( placed \\()"), AMIIBO_ID = Pattern.compile("(\\bamiibo(?:: cannot keep| picture) )[0-9a-fA-F]{16}\\b(?:-[0-9a-fA-F]+\\b)?");

    /** 3DECKER-NX: a report's or a shared copy's text without which amiibo was placed: the line names it by its ID and UID (peanuts_amiibo.c) or its name (AmiiboStand); a failure names its ID. One line or more; null stays null */
    static String amiibo(String text) {
        if (text == null || !text.contains("amiibo")) return text;   // most of a shared log of many MB
        return AMIIBO_ID.matcher(AMIIBO.matcher(text).replaceAll("$1<amiibo>$2")).replaceAll("$1<amiibo>");
    }

    /**
     * 3DECKER-NX: what a game had in its memory does not go in a report. A crash's registers and the words of its stack are the game's memory: eight letters fit in one (a player's name, what
     * was typed), and reports are public. In a dump's line a place in a module stays as it is (main+0x12ab), a register's number stays up to 0xffff, and everything else is said by its
     * kind: null, small, low (under 16 MB), data (as an address of the game's data), code (an address in a library), other. Of the stack only the places in modules stay. Any other line loses the numbers that
     * read as text. The log on the phone keeps everything. Running it again on its own result changes nothing
     */
    static final class NoMemory {
        private NoMemory() {}
        private static final long SMALL = 0xFFFF, PLACE = 0x1FFFFFFFL;   // a module is under 512 MB, and four letters are 0x20202020 or more
        /** The lines that are words of the stack or of an object and nothing else: they do not go */
        private static final Pattern RAW = Pattern.compile("^(?:.*\\[dm\\])?\\s*(?:(?:[0-9a-f]{1,16}|\\?)\\s+){1,}(?:[0-9a-f]{1,16}|\\?)\\s*$|\\bstack sp\\+0x\\S+:|\\bbytes below sp:|\\bwaited-for object, \\d+ bytes from ");
        /** An object's words after its first lines: cut there */
        private static final Pattern BYTES = Pattern.compile("(\\u2192 \\d+ bytes from ).*?( \\(first 8 bytes = [^)]*\\))?:.*");
        /** A line of memory: no number of it stays, not even a small one (several in a row may spell a word) */
        private static final Pattern WORDS = Pattern.compile("\\*x\\d+:|\\bnull write, object |\\bfile read: |\\bstack scan |\\bpeek\\b|\\block \\S+ not lent|\\bholds (?:0x[0-9a-f]+ ){2}");
        private static final Pattern DUMP = Pattern.compile("\\bCRASH\\b|\\bcrash (?:first|thread|again)|\\[dm\\] (?:fault|bt:|fp=|code |null |nvn last|state dump|WATCH|POLL|x\\d)|\\bhost thread 0x|\\[dm\\] thread 0x|\\[dm\\]   0x[0-9a-f]+ |\\bguest stack:"
                + "|\\b[xX]\\d{1,2}\\s*[=:]\\s*(?:0x)?[0-9a-fA-F]+\\b|\\b(?:x\\d{1,2}|lr|sp|pst)\\s+[0-9a-f]{16}\\b|\\bsvc 0x[0-9a-f]+\\(|\\bfault addr(?:ess)?\\b"
                + "|\\ba32: (?:guest |Break\\(|the fault |GetInfo\\(|svc |0x| *\\w+\\(0x|the game called |a game thread |stopped )|\\bUNIMPL |\\block word |\\bowner \\S+ word |\\[dm\\] +mutex |\\binvalid handle |\\br\\d{1,2}\\s*[=:]");   // the last: a 32-bit game's
        private static final Pattern TEXT = Pattern.compile("(\\[dm\\] x\\d+ text: )\".*"), QUOTED = Pattern.compile("(\\[(?:0x)?[0-9a-f]+\\])\"[^\"]*\"?");
        private static final Pattern SAYS = Pattern.compile("(?i)assert|abort|corrupt|detected|fail|error|invalid|fatal|panic|exception|overflow|out of memory");
        /** 3DECKER-NX: Unreal's own fatal error, copied from the stack (stack_text.h): where it stopped in the engine's source, and its words of a fault */
        private static final Pattern FATAL = Pattern.compile("(the game's fatal error: )(.*)"), SOURCE = Pattern.compile("LowLevelFatalError|\\[Line: ?\\d{1,6}\\]|\\[File: ?(?:[^\\]]*[/\\\\])?(Unknown|\\w+\\.(?:cpp|h|inl))\\]");
        private static final Pattern MAP = Pattern.compile("(\\bfault maps: [> ]*)([0-9a-f]{6,16})-([0-9a-f]{6,16}) ([rwxps-]{4})\\b(?: [0-9a-f]+ \\S+ \\d+)?");
        private static final Pattern RUN = Pattern.compile("\\b(?:[0-9a-fA-F]{2} ){5,}[0-9a-fA-F]{2}\\b");
        /** name+0x12 | +0x12= | 0x12 | a bare word of 8 to 16 digits | a long decimal number */
        private static final Pattern NUMBER = Pattern.compile("([A-Za-z_][\\w.$:~<>-]*)\\+(0x[0-9a-fA-F]+)|(\\+0x[0-9a-fA-F]{1,4}=)|(-?)0x([0-9a-fA-F]+)|(?<![\\w.+-])([0-9a-fA-F]{8,16})(?![\\w.])|(?<![\\w.+-])((?=[a-f]*\\d)[0-9a-f]{1,7})(?![\\w.:%-])");
        /** Not a pipeline's or a shader's identifier: the app and the driver make them */
        private static final Pattern HEX = Pattern.compile("(?<!\\bpipeline |\\bshader )(?<!\\w)0x([0-9a-fA-F]{6,16})(?![0-9a-zA-Z])");

        /** One line; null: nothing of it goes */
        static String line(String l) {
            if (l.isEmpty() || l.indexOf("x") < 0 && l.indexOf("[dm]") < 0 && l.indexOf("pst ") < 0 && !RUN.matcher(l).find()) return RAW.matcher(l).find() && letters(l) ? null : l;
            if (RAW.matcher(l).find()) return null;
            l = RUN.matcher(l).replaceAll("<bytes>");
            l = BYTES.matcher(l).replaceFirst("$1data$2");
            Matcher t = TEXT.matcher(l);
            if (t.find()) {   // the game's own message may name the player: its words of a fault alone
                return l.substring(0, t.end(1)) + says(l.substring(t.end(1)));
            }
            t = FATAL.matcher(l);
            if (t.find()) {
                StringBuilder b = new StringBuilder(); String rest = t.group(2);
                for (Matcher s = SOURCE.matcher(rest); s.find(); ) b.append(s.group(1) != null ? "[File:" + s.group(1) + "]" : s.group()).append(' ');
                return l.substring(0, t.end(1)) + (b + says(SOURCE.matcher(rest).replaceAll(" "))).trim();
            }
            l = QUOTED.matcher(l).replaceAll("$1<text>");
            Matcher m = MAP.matcher(l);
            if (m.find()) l = l.substring(0, m.end(1)) + kib(m.group(2), m.group(3)) + " " + m.group(4) + l.substring(m.end());
            boolean words = WORDS.matcher(l).find(), dump = words || DUMP.matcher(l).find();
            return dump ? numbers(l, words) : texts(l);
        }

        /** The same of several lines (a report kept from before, a tombstone's) */
        static String text(String s) {
            if (s == null) return null;
            StringBuilder b = new StringBuilder(); boolean first = true;
            for (String l : s.split("\n", -1)) { String c = line(l); if (c == null) continue; if (!first) b.append('\n'); b.append(c); first = false; }
            return b.toString();
        }

        private static String says(String l) {
            java.util.Set<String> had = new java.util.LinkedHashSet<>();
            for (Matcher s = SAYS.matcher(l); s.find(); ) had.add(s.group().toLowerCase(java.util.Locale.ROOT));
            return String.join(", ", had);
        }

        private static boolean letters(String l) { return l.trim().length() > 8; }

        private static String kib(String lo, String hi) {
            try { return ((Long.parseUnsignedLong(hi, 16) - Long.parseUnsignedLong(lo, 16)) >>> 10) + " KiB"; } catch (NumberFormatException e) { return "other"; }
        }

        private static String numbers(String l, boolean words) {
            StringBuilder b = new StringBuilder(); int at = 0; Matcher m = NUMBER.matcher(l);
            while (m.find()) {
                String s = m.group(), to = s;
                if (m.group(1) != null) to = value(m.group(2).substring(2)) > PLACE || value(m.group(2).substring(2)) < 0 ? m.group(1) + "+other" : s;
                else if (m.group(3) != null) to = s;
                else if (m.group(7) != null) to = !words || !value(l, m.start()) ? s : s.equals("0") ? "null" : "small";   // a small number of an object's words, written without 0x
                else {
                    String h = m.group(5) != null ? m.group(5) : m.group(6); long v = value(h);
                    String before = l.substring(0, m.start());
                    if (m.group(5) != null && !words && (v >= 0 && v <= SMALL || v >= 0xFFFF0000L && v <= 0xFFFFFFFFL || v < 0 && v >= -0x10000 && h.length() == 16)) to = s;   // a count that went under zero is small too: -1, of 32 or 64 bits
                    else if (m.group(5) != null && !words && block(v)) to = s;
                    else if (m.group(5) != null && handle(before, v)) to = s;
                    else if (m.group(5) == null && before.matches(".*#\\d+ +pc ") && v > 0 && v <= PLACE) to = s;   // a tombstone's frame: a place in its library
                    else if (before.endsWith("esr ") && v >>> 31 == 1) to = s;   // the processor's own word of a fault: its first byte is no letter
                    else if (l.startsWith(" (", m.end()) && NUMBER.matcher(l).region(m.end() + 2, l.length()).lookingAt() && !l.startsWith("first", m.end() + 2)) to = "code";
                    else to = v == 0 ? "null" : v > 0 && v <= SMALL ? "small" : v > 0 && v < 0x1000000 ? "low" : v >= 0x100000000L && v < 0x8000000000L ? "data" : "other";
                }
                b.append(l, at, m.start()).append(to); at = m.end();
            }
            return b.append(l, at, l.length()).toString();
        }

        /** A block's size, or the place of its last header when the block came back null (0xffffe0: Unity's allocator in a dozen games): a single bit, or that less 0x20. No text reads so */
        private static boolean block(long v) { return v > 0 && v <= 0x100000000L && ((v & v - 1) == 0 || (v + 0x20 & v + 0x1F) == 0); }

        /** Whether a number without 0x is one of an object's words, not the line's own (a count, a name's digits) */
        private static boolean value(String l, int i) { int c = l.indexOf(':', l.indexOf("[dm]") + 4); return c >= 0 && i > c || i > 0 && l.charAt(i - 1) == '='; }

        private static long value(String h) {
            try { return h.length() > 16 ? Long.MIN_VALUE : Long.parseUnsignedLong(h, 16); } catch (NumberFormatException e) { return Long.MIN_VALUE; }
        }

        /** A thread's handle, where the engine says one: the engine makes them, and none of them has a letter in its second byte (handle_table.h: 0x1000 to 0x1fff in the low 15 bits) */
        private static final Pattern OF = Pattern.compile("(?:\\bthread |\\[dm\\]\\s+|\\bowner |\\block word |\\bhandle |\\bhandoff of |\\bwaits for |\\bwaited for |\\bended by |\\bby )$");
        private static boolean handle(String before, long v) { return v > 0 && v < 0x80000000L && (v & 0x7FFF) >= 0x1000 && (v & 0x7FFF) < 0x2000 && OF.matcher(before).find(); }

        /** Any other line: a number that reads as four letters or more, or as two of 16 bits, is not said */
        private static String texts(String l) {
            StringBuilder b = null; int at = 0;
            for (Matcher m = HEX.matcher(l); m.find(); ) {
                if (!readable(value(m.group(1)))) continue;
                if (b == null) b = new StringBuilder();
                b.append(l, at, m.start()).append("other"); at = m.end();
            }
            return b == null ? l : b.append(l, at, l.length()).toString();
        }

        static boolean readable(long v) {
            int run = 0, wide = 0;
            for (int i = 0; i < 8; i++) { int c = (int) (v >>> 8 * i) & 0xFF; run = c >= 0x20 && c < 0x7F ? run + 1 : 0; if (run >= 4) return true; }
            for (int i = 0; i < 4; i++) { int c = (int) (v >>> 16 * i) & 0xFFFF; wide = c < 0x250 && Character.isLetterOrDigit(c) ? wide + 1 : 0; if (wide >= 2) return true; }
            return false;
        }
    }

    private static void clean(String l, StringBuilder out) {
        if (!java.util.Arrays.asList(logKinds.split(" ")).contains("engine2")) l = withoutPieces(l);
        if (l.contains("[vk] pace cost") && !java.util.Arrays.asList(logKinds.split(" ")).contains("copies")) l = UNCHANGED.matcher(l).replaceAll("");
        String c = cleanLine(l, l.contains("[vk] pace cost") ? 1400 : 500, null);
        if (c != null && !c.isEmpty()) out.append(c).append('\n');
    }

    /**
     * One log line without what is private: the one place that says what goes, for a report's lines (folders null: one line of at most max characters) and for the copy
     * Share log and the build log's .zip send (CleanLog; folders: the player's own). null: the whole line is a key's or an account's. A shared copy
     * is read for its technical lines, so there the spacing, the length, Android's own paths, a library's name and a driver's four-number version stay ({@link #hide})
     */
    static String cleanLine(String l, int max, Folders folders) {
        boolean share = folders != null;
        if (!share && (l.contains(GAME_FILES) || l.contains(OLD_MISSED))) return null;   // 3DECKER-NX: the report's missing_files line has them
        l = amiibo(l);
        if (!share && (l = NoMemory.line(l)) == null) return null;   // 3DECKER-NX: not in Share log's copy
        Needs n = share ? new Needs(l) : null;   // a report's line: every pattern
        if (!share || n.words) l = who(l);
        if (!share || n.secret) l = secrets(l);   // first: a name may hold anything the patterns below look for
        // 3DECKER-NX (report #470): the line that says why an import stopped names an NCA and a key by its name, and was left out whole as a key's line: 14 tries in
        // the report and not one reason. The NCA's name goes first; a line with a key's value still goes
        if (!share || n.nca) l = NCA_NAME.matcher(l).replaceAll("<nca>");
        if ((!share || n.words) && LOG_DROP.matcher(l).find() && !(share && PARSER.matcher(l).find())) return null;
        if ((!share || n.hex) && HEX32.matcher(l).find() && KEYWORD.matcher(l).find() && !(share && TECH.matcher(l).find())) return null;   // a key's line (as LogDigest.keyLike) is never sent; in a shared [vk] line the digits alone go
        String c = share ? n.hex ? LONG_HEX.matcher(hide(l, n, folders)).replaceAll("<hex>") : hide(l, n, folders) : HEX32.matcher(scrub(l, max)).replaceAll("<hex>");   // whole paths first (spaces and all), then long hex
        // An environment line's value that held a path is sent as <path> alone: a path with spaces (a folder named by the player) ends the PATH match at its first space
        java.util.regex.Matcher env = share && !n.slash ? null : ENV_PATH.matcher(c);
        if (env != null && env.find()) c = c.substring(0, env.end());
        return share ? c : PATH_REST.matcher(TECH.matcher(l).find() ? c : PATH_MORE.matcher(c).replaceAll("")).replaceAll("<path>");   // and any path's rest after a space ("<path> SWITCH/MY GAMES/game.nup; pack ..."), up to a ; or the line's end
    }

    // ---- 3DECKER-NX: a shared copy's line ----

    /** The lines a shared copy is read for: the GPU's and a crash's. A file's or a path's words are not looked for past its own word there */
    private static final Pattern TECH = Pattern.compile("\\[(?:vk|gl)\\]|\\bCRASH\\b|\\bGPU\\b|\\[dm\\] (?:fault|bt\\b|code |pc\\b|x\\d|null |stack|state dump| )|#\\d+ +pc [0-9a-f]{8}");
    /** A parser's "token" is no secret: a shader's or a JSON's syntax error */
    private static final Pattern PARSER = Pattern.compile("(?i)\\b(?:unexpected|invalid|illegal|expected|unknown)\\b[^=:]{0,40}\\btoken\\b");
    /** A line's time and tags: no file name reaches back over them */
    private static final Pattern START = Pattern.compile("^\\s*(?:\\d{2,4}-\\d\\d(?:-\\d\\d)?[ T])?(?:\\d\\d:\\d\\d:\\d\\d(?:[.,]\\d+)?\\s+)?(?:\\d+\\s+\\d+\\s+[VDIWEF]\\s+)?(?:\\[\\s*\\d+\\.\\d+\\]\\s*)?"
            + "(?:\\[(?:[a-z][a-z0-9_-]{0,15}|RED|3decker-NX)\\]\\s*)*");
    /** As HEX32, but a library's BuildId stays: a crash's frames are read with it */
    private static final Pattern LONG_HEX = Pattern.compile("(?<!BuildId: )(?<![0-9a-fA-F])[0-9a-fA-F]{32,}");
    private static final Pattern OS_PATH = Pattern.compile("(?i)/(?:system|vendor|apex|proc|odm|product)\\b.*");
    private static final Pattern LIBRARY = Pattern.compile("/([\\w.+-]+\\.so)$");
    private static final Pattern EXT = Pattern.compile("(?i)" + Feedback.FILE_EXT);
    private static final Pattern DOTTED = Pattern.compile("\\.\\w{1,5}$");
    /** A game's program modules: their names are the console's (main.nso+0x1234 in a crash) */
    private static final Pattern MODULE = Pattern.compile("(?i)\\.(?:nso|npdm)");
    /** Extensions of the app's and the tools' own files too: the name is one word, the words before it stay */
    private static final Pattern PLAIN_EXT = Pattern.compile("(?i)\\.(?:log|tsv|txt|bin|dat|md)");
    /** No version, whatever the word before it: a home network's address, or one with a port */
    private static final Pattern HOME = Pattern.compile("^(?:10|127|192\\.168|169\\.254|172\\.(?:1[6-9]|2\\d|3[01])|100\\.(?:6[4-9]|[7-9]\\d|1[01]\\d|12[0-7]))\\.|:");
    private static final Pattern VERSION_BEFORE = Pattern.compile("(?i)\\b(?:conformance|version|driver|vulkan|api|firmware|sdk)[ :=]{0,3}v?$");

    /**
     * The player's own folders, for one copy of a log: a path with spaces ends where one of them ends, or where a file or folder of the phone ends ("scan of
     * /storage/emulated/0/My Games found 3": My Games is there). list: a folder's names, null when it cannot be read; each folder is read once
     */
    static final class Folders {
        final String[] known;
        final java.util.function.Function<String, String[]> list;
        private final Map<String, String[]> read = new LinkedHashMap<>();

        /** What end found: the whole path is one of the phone's; or its last part, up to the first space, is */
        boolean exact, there;

        Folders(String[] known, java.util.function.Function<String, String[]> list) { this.known = known; this.list = list; }

        /** Where the path at s of the line ends, e being its first space, as the phone's own names say; e when they do not */
        int end(String l, int s, int e) {
            exact = there = false;
            for (int at = l.lastIndexOf('/', e - 1); at >= s && e < l.length() && l.charAt(e) == ' '; ) {
                String dir = l.substring(s, at + 1);
                String[] names = read.get(dir);
                if (names == null) {
                    if (read.size() >= 256) read.clear();
                    try { names = list.apply(dir); } catch (SecurityException x) { /* not ours to read */ }
                    read.put(dir, names = names == null ? new String[0] : names);
                }
                int best = -1;
                for (String n : names) {
                    int x = at + 1 + n.length();
                    if (x == e && l.startsWith(n, at + 1)) there = true;
                    if (x > e && x > best && l.startsWith(n, at + 1) && (x == l.length() || !Character.isLetterOrDigit(l.charAt(x)))) best = x;
                }
                if (best < 0) return e;   // the part before may have been there: the path is not known to end here ("My Games/Gone Folder")
                e = best;
                if (e >= l.length() || l.charAt(e) != '/') { exact = true; return e; }
                there = false;
                while (e < l.length() && !Character.isWhitespace(l.charAt(e))) e++;
                at = l.lastIndexOf('/', e - 1);
            }
            return e;
        }
    }

    /**
     * What the patterns need at least to match, looked for in one pass: in a shared log of tens of MB most lines have none of it, and each pattern run on every
     * line took most of the time. It only says which patterns cannot match; test_android_clean_log.py compares the result with every pattern run
     */
    private static final class Needs {
        static boolean all;   // the test's: every pattern runs
        boolean slash = all, at = all, ext = all, hex = all, words = all, nca = all, secret = all;
        int dots = all ? 9 : 0, colons = all ? 9 : 0, dashes = all ? 9 : 0;

        Needs(String l) {
            int run = 0, n = l.length();
            for (int i = 0; i < n; i++) {
                char c = l.charAt(i);
                if (c >= '0' && c <= '9' || c >= 'a' && c <= 'f' || c >= 'A' && c <= 'F') { if (++run >= 32) hex = true; continue; }
                run = 0;
                if (c == '/' || c == '\\' || c == '%' && i + 1 < n && l.charAt(i + 1) == '3') slash = true;
                else if (c == '-') { dashes++; if (i >= 14 && l.charAt(i - 5) == '-' && l.charAt(i - 10) == '-') secret = true; }   // (a room code's three)
                else if (c == '?' || c == '&') secret = true;
                else if (c == '@') at = true;
                else if (c == ':') colons++;
                else if (c == '.') {
                    dots++;
                    char x = i + 1 < n ? l.charAt(i + 1) : ' ';
                    if (x >= 'a' && x <= 'z' || x >= 'A' && x <= 'Z' || x == '3' || x == '7') ext = true;   // FILE_EXT's first characters
                }
            }
            String s = l.toLowerCase(java.util.Locale.ROOT);
            for (String w : WORDS) if (s.contains(w)) { words = true; break; }
            if (at && s.contains("://")) secret = true;
            if (!secret) secret = door(s);
            nca |= s.contains(".nc");
        }
    }
    /** A word of every rule of NAMES, USERS and LOG_DROP */
    private static final String[] WORDS = {"name", "dm_", "account", "swkbd", "mp: ", "nx_sign", "token", "password"};
    /** A word of every rule of SECRETS that has no "?", "&", "://" or dashes. "serial", "key" and "android" alone are in many technical lines: those need their second word too */
    private static final String[] DOORS = {"room", "token", "secret", "bearer", "authorization", "ssid", "imei", "meid", "eyj", "aiza"};
    private static final String[][] DOORS2 = {{"serial", "serialno", "serial n", "device", "phone", "hardware"}, {"key", "api", "client", "access", "auth", "private"},
        {"android", "android id", "android_id", "android-id", "androidid"}, {"gh", "ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_"}};
    private static boolean door(String s) {
        for (String w : DOORS) if (s.contains(w)) return true;
        for (String[] d : DOORS2) if (s.contains(d[0])) for (int i = 1; i < d.length; i++) if (s.contains(d[i])) return true;
        return false;
    }

    static void everyPattern(boolean on) { Needs.all = on; }

    /** A line without paths, file names, mail and network addresses, all the rest as it was */
    private static String hide(String l, Needs n, Folders folders) {
        String t = l;
        if (n.slash || n.ext) {
            boolean tech = TECH.matcher(t).find();
            java.util.regex.Matcher st = START.matcher(t);
            int from = st.find() ? st.end() : 0;
            if (n.slash) t = paths(t, from, tech, folders);
            if (n.ext) t = files(t, from, tech);
        }
        if (n.at) t = replace(MAIL, t, "<mail>", false);
        if (n.dots >= 3) t = replace(IP, t, "<address>", true);
        if (n.colons >= 2) t = IP6.matcher(t).replaceAll("<address>");
        if (n.colons >= 2 || n.dashes >= 5) t = MAC.matcher(t).replaceAll("<address>");
        return t;
    }

    /** Every match goes, except a version: a driver's four numbers (conformance 1.4.0.0), an Android interface's (mapper@4.0-impl.so) */
    private static String replace(Pattern p, String t, String with, boolean address) {
        java.util.regex.Matcher m = p.matcher(t);
        StringBuilder b = null;
        int at = 0;
        while (m.find()) {
            if (address ? !HOME.matcher(m.group()).find() && VERSION_BEFORE.matcher(t.substring(Math.max(0, m.start() - 24), m.start())).find() : m.group().matches("[^@]*@\\d+\\.\\d.*")) continue;
            if (b == null) b = new StringBuilder();
            b.append(t, at, m.start()).append(with);
            at = m.end();
        }
        return b == null ? t : b.append(t, at, t.length()).toString();
    }

    /** Each path that is not Android's own as &lt;path&gt;, its words after a space too; a library in it keeps its name (a crash's maps and frames) */
    private static String paths(String l, int from, boolean tech, Folders folders) {
        java.util.regex.Matcher m = PATH.matcher(l);
        StringBuilder b = null;
        int at = 0;
        while (m.find()) {
            int s = m.start(), e = m.end();
            if (s < at || OS_PATH.matcher(m.group()).matches()) continue;
            for (String k : folders.known) if (k.length() > 1 && l.startsWith(k, s)) { int x = s + k.length(); while (x < l.length() && !Character.isWhitespace(l.charAt(x))) x++; e = Math.max(e, x); }
            e = folders.end(l, s, e);
            boolean exact = folders.exact;   // the phone has this very path
            char q = s > 0 ? l.charAt(s - 1) : 0;
            int close = q == '"' || q == '\'' ? closing(l, q, s) : -1;
            if (close >= 0) e = close;
            else if (!exact) {
                while (e > s + 1 && ":;,)]}\"'".indexOf(l.charAt(e - 1)) >= 0) e--;
                char end = e < l.length() ? l.charAt(e) : 0;
                if (end != ':' && end != ';' && end != '"' && !l.startsWith("/data/", s)) {   // the app's private folders have no spaces
                    int stop = stop(l, e), before = s - 1;
                    while (before >= from && l.charAt(before) == ' ') before--;
                    boolean value = before < from || l.charAt(before) == ':' || l.charAt(before) == '=';
                    if (!DOTTED.matcher(l.substring(s, e)).find()) {   // cut at a space in the file's own name: up to the first extension
                        java.util.regex.Matcher x = EXT.matcher(l);
                        if (x.find(e) && x.end() <= stop) e = x.end();
                    }
                    if (value && !tech) e = stop;   // "folder: /storage/emulated/0/My Games": all of it is the path
                    else for (int i = stop - 1; i > e; i--) if (l.charAt(i) == '/' && !(Character.isDigit(l.charAt(i - 1)) && i + 1 < stop && Character.isDigit(l.charAt(i + 1)))) {
                        e = i + 1;
                        while (e < stop && !Character.isWhitespace(l.charAt(e))) e++;
                        break;
                    }
                }
                if (!folders.there) e = more(l, e, tech);
            }
            if (b == null) b = new StringBuilder();
            b.append(l, at, s).append("<path>");
            java.util.regex.Matcher lib = LIBRARY.matcher(l.substring(s, e));
            if (lib.find()) b.append('/').append(lib.group(1));
            at = e;
        }
        return b == null ? l : b.append(l, at, l.length()).toString();
    }

    /** A path's next words when the phone does not know it: capitals go on with a folder's name ("Gone Folder of Ana found 3"), a sentence goes on in small letters */
    private static final String MORE_WORD = "(?: (?:of|de|del|da|do|la|el|the|and|y|e|&|-))* (?!(?:No|Not|Permission|Operation|Input|Invalid|Bad|Error|Failed|Exception|Is|File)\\b)"
            + "\\p{Lu}(?=[^\\s/]*\\p{Ll})[\\p{L}\\p{N}'’()-]*(?=[/\\s.,;:)\\]\"']|$)";
    private static final Pattern MORE = Pattern.compile("\\G" + MORE_WORD), PATH_MORE = Pattern.compile("(?<=<path>)(?:" + MORE_WORD + ")+");
    private static int more(String l, int from, boolean tech) {
        java.util.regex.Matcher m = MORE.matcher(l);
        int e = from, sure = from;   // in a technical line only words that a "/" follows
        while (e < l.length() && l.charAt(e) == ' ' && !DOTTED.matcher(l.substring(Math.max(0, l.lastIndexOf('/', e - 1)), e)).find() && m.find(e)) {
            e = m.end();
            if (e < l.length() && l.charAt(e) == '/') { while (e < l.length() && !Character.isWhitespace(l.charAt(e)) && ";\"".indexOf(l.charAt(e)) < 0) e++; sure = e; }
        }
        return tech ? sure : e;
    }

    /** The quote that closes a quoted path: one before a letter is a name's own (Ana's games); -1 without one */
    private static int closing(String l, char q, int s) {
        for (int i = l.indexOf(q, s); i >= 0; i = l.indexOf(q, i + 1)) if (i + 1 >= l.length() || !Character.isLetterOrDigit(l.charAt(i + 1))) return i;
        return -1;
    }

    /** Where a path's words must have ended: a "; ", a quote, a ":" before a space, the line's end */
    private static int stop(String l, int e) {
        for (int i = e; i < l.length(); i++) {
            char c = l.charAt(i);
            if (c == ';' || c == '"' || c == ':' && (i + 1 >= l.length() || l.charAt(i + 1) == ' ')) return i;
        }
        return l.length();
    }

    /** Each file name as &lt;file&gt;, as FILE: back to the separator before it, or its own word alone in a technical line and for a plain extension */
    private static String files(String l, int from, boolean tech) {
        java.util.regex.Matcher m = EXT.matcher(l);
        StringBuilder b = null;
        int at = 0;
        while (m.find()) {
            if (MODULE.matcher(m.group()).matches()) continue;
            boolean word = tech || PLAIN_EXT.matcher(m.group()).matches();
            int p = m.start(), min = Math.max(at, Math.min(from, m.start()));
            while (p > min && "<>/\\:;=,\"'".indexOf(l.charAt(p - 1)) < 0 && !(word && Character.isWhitespace(l.charAt(p - 1)))) p--;
            int w = p;
            while (w > 0 && !Character.isWhitespace(l.charAt(w - 1))) w--;
            if (w < p && OS_PATH.matcher(l.substring(w, p)).matches()) continue;
            while (p < m.start() && l.charAt(p) == ' ') p++;
            if (b == null) b = new StringBuilder();
            b.append(l, at, p).append("<file>");
            at = m.end();
        }
        return b == null ? l : b.append(l, at, l.length()).toString();
    }

    static String quote(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char ch : s.toCharArray()) {
            if (ch == '"' || ch == '\\') b.append('\\').append(ch);
            else if (ch == '\n') b.append("\\n");
            else if (ch == '\r') b.append("\\r");
            else if (ch == '\t') b.append("\\t");
            else if (ch < 0x20) b.append(String.format(java.util.Locale.ROOT, "\\u%04x", (int) ch));
            else b.append(ch);
        }
        return b.append('"').toString();
    }

    /** A report's category: its key (the summary's), the issue form, the title's word and the player's words for it */
    enum Kind {
        CRASH("crash", "1_crash.yml", "Crash", "It closed or froze"),
        BUILD("build", "2_build.yml", "Build", "It could not be prepared"),
        GRAPHICS("graphics", "3_graphics.yml", "Graphics", "It draws wrong"),
        PERFORMANCE("performance", "4_performance.yml", "Performance", "It runs slowly or stutters"),
        /** 3DECKER-NX: sent as the kind performance, which every reader of the reports knows, with the line "problem: sound" (the Worker adds the label sonido) */
        SOUND("performance", "4_performance.yml", "Sound", "The sound is wrong"),
        WORKS("works", "5_works.yml", "Works", "It works");

        final String key, form, word, words;
        Kind(String key, String form, String word, String words) { this.key = key; this.form = form; this.word = word; this.words = words; }

        static Kind of(String key) {
            for (Kind k : values()) if (k.key.equals(key)) return k;
            return null;
        }
    }

    /** The rating's words, 1 to 5 */
    static final String[] STARS = {"Unplayable", "Poor", "Playable", "Good", "Great"};

    static String stars(int n) {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < n; i++) s.append('★');
        return s.toString();
    }

    private static final Pattern PATH_REST = Pattern.compile("<path>\\s[^;\\n]*/[^;\\n]*");
    private static final Pattern ENV_PATH = Pattern.compile("\\benv [A-Z0-9_]+=<path>");
    private static final Pattern PATH = Pattern.compile("(?i)(?:content|file|smb|s?ftp|nfs)://\\S*|(?:\\b(?:tree|document)/)?\\b(?:primary|[0-9a-f]{4}-[0-9a-f]{4})%3A\\S*|\\b(?:tree|document)/(?:primary|[0-9a-f]{4}-[0-9a-f]{4}):\\S*"
            + "|(?<![\\w.:])(?-i:/home/[^\\s/]+/|/Users/|/Volumes/)\\S*|(?<![\\w:\\\\])\\\\\\\\[\\w.$-]+\\\\\\S*|(?<![\\w.])/(?:storage|sdcard|data|mnt|system|vendor|apex|proc|odm|product)(?:/\\S*)?|\\b[a-z]:[\\\\/]\\S*");
    /** 3DECKER-NX: the extensions of the files a player has: every console's games (GameFiles, OtherGames, Gba, Nds, N64, Nes, Snes, Sega, Ps1, Psp, Dc), saves, keys and logs */
    private static final String FILE_EXT = "\\.(?:nsp|nsz|xci|xcz|nup|nca|ncz|nro|nso|npdm|rar|zip|7z|iso|cso|wbfs|rvz|gcz|gcm|ciso|wia|wad|tgc|nfs|dol|wua|wud|wux|wuhb|rpx|cia|zcia|3ds|3dsx|z3dsx|cci|zcci|cxi|zcxi"
            + "|gb|gbc|gba|nds|dsi|z64|n64|v64|nes|unf|unif|sfc|smc|swc|fig|md|gen|smd|sms|gg|32x|ws|wsc|ngp|ngc|lnx|lyx|pce|cue|gdi|cdi|chd|zso|zar|xex|pbp|m3u|srm|keys|log|tsv|txt|bin|dat|sav)\\b";
    private static final Pattern FILE = Pattern.compile("(?i)[^<>/\\\\:;=,\"'\\n]*" + FILE_EXT);
    /** 3DECKER-NX: a file name in the player's own words: one word ending in a game's or a log's extension ("FIFA23[v0].nsp"), never the words before it (report #128:
     *  FILE took a whole clause, from the comma before it to ".nsp", and the report read "problema,<file> solamente") */
    private static final Pattern FILE_WORD = Pattern.compile("(?i)[^\\s<>/\\\\:;=,\"']*" + FILE_EXT);
    // (bounded: an unbounded run before @ took minutes on a long line of letters)
    private static final Pattern MAIL = Pattern.compile("[\\w.+-]{1,64}@[\\w-]{1,63}(?:\\.[\\w-]{1,63})+");
    // a game version of four numbers (1.0.26.0) in its own lines is no address: "game_version: ", "update 2228224 (", "made for version 2228224 (" (report #533)
    private static final Pattern IP = Pattern.compile("(?<!game_version: )(?<!\\b(?:version|update|runs) \\d{1,10} \\()\\b\\d{1,3}(?:\\.\\d{1,3}){3}(?::\\d+)?\\b");
    /** 3DECKER-NX: an IPv6 address: a link's own (fe80::…), a home network's (fc, fd) or a public one (2…, at least four parts, so a date is not one) */
    private static final Pattern IP6 = Pattern.compile("(?i)(?<![\\w:])(?:fe80:(?:[0-9a-f]{0,4}:){1,6}|(?:2[0-9a-f]{3}|f[cd][0-9a-f]{2}):(?:[0-9a-f]{0,4}:){2,6})[0-9a-f]{1,4}(?![\\w:])");
    private static final Pattern MAC = Pattern.compile("(?i)\\b[0-9a-f]{2}(?::[0-9a-f]{2}){5}\\b|(?<![\\w-])[0-9a-f]{2}(?:-[0-9a-f]{2}){5}(?![\\w-])");

    /** A value without what could name the player or their files: paths, file names (spaces and all: a game file's name back to the separator before it, so a
     *  dump's or a download's tags go too), e-mail, network addresses; one line, at most max characters */
    static String scrub(String s, int max) { return scrub(s, max, FILE); }

    /** 3DECKER-NX: as scrub, for what the player wrote (a report's "What happened?", a follow-up's answer): a file name goes as one word, the words around it stay */
    static String scrubWords(String s, int max) { return scrub(s, max, FILE_WORD); }

    private static String scrub(String s, int max, Pattern file) {
        if (s == null) return "";
        StringBuilder n = new StringBuilder();   // 3DECKER-NX: line by line: a report's crash_line is a log's line, and a player may paste one
        for (String l : s.split("\n", -1)) n.append(n.length() > 0 ? "\n" : "").append(names(l));
        String t = PATH.matcher(n).replaceAll("<path>");
        t = file.matcher(t).replaceAll("<file>");
        t = MAIL.matcher(t).replaceAll("<mail>");
        t = replace(IP, t, "<address>", true);   // (a driver's four-number version stays)
        t = IP6.matcher(t).replaceAll("<address>");
        t = MAC.matcher(t).replaceAll("<address>");
        t = t.replaceAll("[\\r\\n\\t]+", " ").replaceAll(" {2,}", " ").trim();
        return t.length() > max ? t.substring(0, max - 1).trim() + "…" : t;
    }

    /** 3DECKER-NX: the host's line with the game's own files it asked for and did not get (fs_missing.h FS_MISS_HEAD): of a crash, a stop or an error the game showed */
    static final String GAME_FILES = "[dm] game files not found, the newest first: ", MISSING = "missing_files";
    static final int MISSING_MAX = 5, MISSING_LEN = 95;   // FS_MISS, FS_MISS_LEN
    /** What the host writes for one: inside the game's data (romfs) or its add-on content (dlc), plain characters */
    private static final Pattern GAME_FILE = Pattern.compile("(?:romfs|dlc):/[\\x20-\\x7e&&[^|<>\"`\\\\]]+");

    /** The report's missing_files line: the last of these lines in the log's end, null without one. The host puts only the game's own files in it, by the mount each was asked from */
    static String missingFiles(java.io.File log) {
        if (log == null || !log.isFile()) return null;
        String t = tailText(log, 1 << 20);
        int at = t.lastIndexOf("\n" + GAME_FILES);
        if (at < 0) return null;
        int s = at + 1 + GAME_FILES.length(), e = t.indexOf('\n', s);
        String v = missing(t.substring(s, e < 0 ? t.length() : e));
        return v.isEmpty() ? null : v;
    }

    /** Of these names, the ones with the host's own form, within its limits */
    private static String missing(String v) {
        StringBuilder b = new StringBuilder(); int n = 0;
        for (String f : v.trim().split(" \\| ")) if (n < MISSING_MAX && f.length() <= MISSING_LEN && GAME_FILE.matcher(f).matches()) b.append(n++ > 0 ? " | " : "").append(f);
        return b.toString();
    }

    // ---- 3DECKER-NX: what the owner agreed on 2027-01-01 that a report may say of the run's log, as lines of the report, which the player reads before sending.
    // The log's own lines (kinds reads, parts, shaders) still stay on the phone: each line here is made again from the numbers and the words that its pattern knows, so nothing
    // else of a log's line can come with it. Not when the player leaves the log out (withoutLog)

    /** The game's own files read just before it closed and where in them; what was left out of the picture; the shaders the game did not find or could not read; the graphics memory;
     *  and, since 2.1.9 (the owner's yes, the same day), where in its code the game was when its picture stopped. 2.1.9 also has the share of skipped draws in not_drawn */
    static final String LAST_FILES = "last_files", NOT_DRAWN = "not_drawn", MISSING_SHADERS = "missing_shaders", GRAPHICS_MEMORY = "graphics_memory", STUCK_AT = "stuck_at";
    /** What the check of the game's file found as the game stopped itself (fs_reads.h fs_stop_check), one of these words alone, never which file; none for a damaged one, whose crash_id says it.
     *  Without it a report that says game-abort cannot tell a whole file from one that was not checked (Mortal Kombat 1, report #3126). Not sent: SEND_FILE_CHECK */
    static final boolean SEND_FILE_CHECK = false, SEND_MK1_30FPS = false;   // new data: each only with the owner's own yes, and then with PRIVACY.md, FROM_LOG_NOTE and a note in changes/next
    /** What 2.1.9 found out about damaged files and 2.1.8 did not send, which waits for the owner's yes as well: a crash_id of its new rows (game-file-damaged, game-file-holes, crash-file-holes,
     *  pack-damaged: LogDigest.Verdict.idBefore goes instead), the line that names the damaged file when the game stopped itself (after a crash it goes as before) and the damaged shaders in
     *  missing_shaders. What the player sees on the phone is the same either way */
    static final boolean SEND_DAMAGED = false;
    /** The crash_id a report says. found: the one the player's notice shows; before: what 2.1.8 would have found in the same log (null: not known) */
    static String crashId(String found, String before) { return SEND_DAMAGED || before == null ? found : before; }
    static final String FILE_CHECK = "file_check", WHOLE = "whole", UNCHECKED = "not checked", OTHER_BYTES = "read differently";
    static final java.util.List<String> FROM_LOG = java.util.Collections.unmodifiableList(java.util.Arrays.asList(FILE_CHECK, LAST_FILES, NOT_DRAWN, MISSING_SHADERS, GRAPHICS_MEMORY, STUCK_AT));
    static final int STUCK_THREADS = 8, STUCK_FRAMES = 8;   // the engine names at most eight threads at a stop
    static final int FILES_MAX = 6, PARTS_MAX = 5, SHADERS_MAX = 32;   // FS_READS_last's six; the engine names a run's first 32 missing shaders
    // None of them is an address of the phone's memory or a value that could hold what is in the game's: four letters in 32 bits are 0x20202020 or more, and no number here reaches that
    // (N, F: counts, sizes, MiB; D: a picture's side; L: its levels; X: its format; AT: a place in a module of the game, not in memory). Another number: its item is left out.
    // The place and the length of a read (POS, LEN) are those of a read that the host cut to the file's own size. A shader's identifier is a hash
    private static final String N = "(\\d{1,8})", F = "(-?\\d{1,7}(?:\\.\\d{1,2})?)", D = "(\\d{1,5})", L = "(\\d{1,2})", X = "(0|0x[0-9a-f]{1,3})", AT = "0x1?[0-9a-f]{1,7}";
    private static final String POS = "(0|0x[0-9a-f]{1,10})", LEN = "(0|0x[0-9a-f]{1,8})";
    private static final Pattern STOP_CHECK = Pattern.compile("^\\[dm\\] fs: the game stopped; (?:the file it names|a container's table|a file whose first bytes it read as zeros): "
            + "(?:(as it was imported \\(its SHA-256 matches\\))(, but the game got other first bytes than a container's)?|not checked: .{1,80})$");
    private static final Pattern DAMAGED_FILE = Pattern.compile("\\[dm\\] \\[RED\\] fs: the game file .+ is damaged on this phone: ");   // as LogDigest's
    private static final String READS_HEAD = "[dm] last reads of game files, the newest first: ";
    /** One file of fs_reads.h's line: its name (the last part, as it is in the game's data), the place and the length read */
    private static final Pattern READ = Pattern.compile("\\G(.{1,60}?) \\+" + POS + " " + LEN + "(?:, |$)");
    private static final Pattern PLAIN_NAME = Pattern.compile("[A-Za-z0-9_(\\[][A-Za-z0-9 _.+()\\[\\]#~-]{0,59}");
    /** A name as a player's own files have: never said, wherever the line got it */
    private static final Pattern PLAYERS = Pattern.compile("(?i)\\.(?:nsp|nsz|xci|xcz|nup|nca|ncz|nro|keys|sav|srm|zip|rar|7z|log)\\b");
    private static final Pattern RC = Pattern.compile("\\] render conditions per frame: " + F + " asked, " + F + " said no: " + F + " draws left out[;,] ");
    private static final Pattern OVER = Pattern.compile("\\] texture serial \\d+ " + D + "x" + D + " format " + X + " \\(" + L + " levels\\) begins where serial \\d+ does \\(" + L + " levels");
    private static final Pattern EMPTY_READ = Pattern.compile("\\] pool read of a null slot: seen at frame \\d+, texture ID \\d+ serial \\d+ " + D + "x" + D + "x" + D + " format " + X + " ");
    private static final Pattern AT_ONCE = Pattern.compile("\\] pool slots at once: \\d+ written .{1,80}; " + N + " null reads with an image there");
    private static final Pattern NO_SHADER = Pattern.compile("\\bshader ([0-9a-f]{16}) \\(program stage (\\d)\\) is not in the shader library");
    private static final String WHERE = "(?:(\\S{1,60})\\+(" + AT + "|0)|none|0x[0-9a-f]+ \\(in no module\\)|0 \\(in no module\\))";
    private static final Pattern SHADER = Pattern.compile("\\[vk\\] missing shader ([0-9a-f]{16}): (?:(\\?|vertex|hull|domain|geometry|pixel|compute|task|mesh), control " + N + " bytes at " + WHERE + ", code " + N + " bytes at " + WHERE
            + "|control at .{1,90} cannot be read, code at .{1,90}); key made (at SetShaders|at the first draw|when is not known)(?:, its bytes now (cannot be read|give the same key|give another key))?$");
    private static final String STAGE = "vertex|tess control|tess evaluation|geometry|fragment|compute|task|mesh|\\?";   // vka_shader.c stage_name
    /** A shader the library has and that does not unpack (vka_skipwarn.h vks_pack_damaged) */
    private static final Pattern DAMAGED = Pattern.compile("\\bshader ([0-9a-f]{16}) \\((" + STAGE + ")\\): (?:zstd: |not SPIR-V \\().*; its draws are skipped");
    private static final Pattern SKIPPED = Pattern.compile("\\] vk: (\\d{1,3}) % of draws skipped over the last \\d{1,5} frames \\(causes: ([^()]*)\\): ");
    private static final String CAUSE = "(?:mesh draws without VK_EXT_mesh_shader|shaders refused|pipelines not made|features the device lacks|shaders missing from the pack|guest memory the GPU cannot see) \\d{1,8}";   // vks_name, both engines
    private static final Pattern A_CAUSE = Pattern.compile("(?:^|, )(" + CAUSE + ")(?=,|$)");
    // hle_thread.c stopped_thread: the thread's handle and name, its wait, what holds the mutex, where it runs, the return addresses on its stack. Of the handles only which thread of
    // the list it is; no name; of the places only a module's offset
    private static final Pattern STOPPED = Pattern.compile("\\] stopped picture: (\\d{1,5}) s: (0x[0-9a-f]{1,8}) '.{0,64}?' in (no guest wait|a mutex|a condition variable|an address|a sync object)(?= for \\d|, )(.*)$");
    private static final Pattern STOPPED_FOR = Pattern.compile("^ for (\\d{1,6}\\.\\d) s(?:, held by (0x[0-9a-f]{1,8}) '|(, its word ))?"), STOPPED_IN = Pattern.compile("^, (?:(in a host wait)|in (svc 0x[0-9a-f]{1,2})\\b|(runs at)|(ended)|(not read))");
    private static final Pattern PLACE = Pattern.compile("([^ ,()+]+)\\+([^ ,()+]+)|\\(host code\\)"), OFFSET = Pattern.compile(AT + "|0");
    private static final String A_PLACE = "(?:(?:main|rtld|sdk|subsdk\\d|module)\\+(?:" + AT + ")|host|\\?)", A_THREAD = "(?:main thread|thread \\d)";
    private static final Pattern MEMORY = Pattern.compile("\\] image cache limit " + N + " MiB\\b.*?\\bimages " + N + " MiB(?:.*?\\bimage heap " + N + " MiB, budget " + N + " MiB, usage " + N + " MiB)?");
    /** What each of these lines may hold, item by item: asked again of the finished report, whoever made the line */
    private static final Map<String, Pattern> ITEM = new LinkedHashMap<>();
    static {
        ITEM.put(LAST_FILES, Pattern.compile("(" + PLAIN_NAME.pattern() + "|[A-Za-z0-9 _.+()\\[\\]#~-]{0,60}…[A-Za-z0-9 _.+()\\[\\]#~-]{0,60}) \\+" + POS + " " + LEN));
        ITEM.put(NOT_DRAWN, Pattern.compile("render conditions: " + F + " asked, " + F + " said no, " + F + " draws left out per frame|texture " + D + "x" + D + " format " + X + " levels " + L + " over one of levels " + L
                + "|texture " + D + "x" + D + "x" + D + " format " + X + " read empty|" + N + " textures read empty with a picture made"
                + "|\\d{1,3} % of draws skipped(?:: " + CAUSE + "(?:, " + CAUSE + "){0,2})?"));
        ITEM.put(STUCK_AT, Pattern.compile("no picture for \\d{1,5} s|" + A_THREAD + ": (?:(?:a mutex|a condition variable|an address|a sync object) for \\d{1,6}\\.\\d s(?: held by (?:" + A_THREAD + "|another thread|no thread))?"
                + "|in the host|svc 0x[0-9a-f]{1,2}|runs at " + A_PLACE + "(?: from " + A_PLACE + ")?(?:, " + A_PLACE + "){0,2}|ended|not read)(?:; stack(?: " + A_PLACE + "){1," + STUCK_FRAMES + "})?"));
        ITEM.put(MISSING_SHADERS, Pattern.compile((SEND_DAMAGED ? "[0-9a-f]{16} (?:" + STAGE + ") damaged|" : "") + "[0-9a-f]{16}(?: stage \\d)?(?: (?:\\?|vertex|hull|domain|geometry|pixel|compute|task|mesh) control " + N + " at (?:main|rtld|sdk|subsdk\\d|module|none)(?:\\+" + AT + ")? code " + N
                + " at (?:main|rtld|sdk|subsdk\\d|module|none)(?:\\+" + AT + ")?)?(?: made (?:set|draw|\\?))?(?: now (?:unread|same|other))?|at least"));
        ITEM.put(FILE_CHECK, Pattern.compile(WHOLE + "|" + UNCHECKED + "|" + OTHER_BYTES));
        ITEM.put(GRAPHICS_MEMORY, Pattern.compile("images " + N + " of " + N + " MiB(?:, used " + N + ", free " + N + ", limit " + N + ", heap " + N + " MiB)?"));
    }

    /** These lines of a run's log, the ones it has; none for no log */
    static Map<String, String> fromLog(java.io.File log) {
        Map<String, String> m = new LinkedHashMap<>();
        if (log == null || !log.isFile()) return m;
        String reads = null, rc = null, atOnce = null, memory = null, skipped = null, check = null; java.util.List<String[]> stop = new java.util.ArrayList<>(); boolean noMods = false, mods = false, damaged = false;
        java.util.Set<String> parts = new java.util.LinkedHashSet<>(); Map<String, String> keys = new LinkedHashMap<>(), made = new LinkedHashMap<>();
        try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(new java.io.FileInputStream(log), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null; ) {
                if (l.length() > 2000) continue;
                if (l.startsWith(READS_HEAD)) { reads = l.substring(READS_HEAD.length()); continue; }
                if (l.contains("] fs: the game stopped; ")) {   // several files: the word that says most of a fault
                    Matcher x = STOP_CHECK.matcher(l);
                    if (x.find()) { String w = x.group(1) == null ? UNCHECKED : x.group(2) == null ? WHOLE : OTHER_BYTES; if (check == null || w.equals(OTHER_BYTES) || check.equals(WHOLE)) check = w; }
                    continue;
                }
                if (DAMAGED_FILE.matcher(l).lookingAt()) { damaged = true; continue; }
                if (l.contains(STARTED)) { if (l.contains(STARTED + "off")) noMods = true; else mods = true; continue; }
                if (l.contains("render conditions per frame: ")) { Matcher x = RC.matcher(l); if (x.find()) rc = "render conditions: " + x.group(1) + " asked, " + x.group(2) + " said no, " + x.group(3) + " draws left out per frame"; }
                else if (l.contains(" begins where serial ")) { Matcher x = OVER.matcher(l); if (x.find() && parts.size() < PARTS_MAX - 2) parts.add("texture " + x.group(1) + "x" + x.group(2) + " format " + x.group(3) + " levels " + x.group(4) + " over one of levels " + x.group(5)); }
                else if (l.contains("] pool read of a null slot: ")) { Matcher x = EMPTY_READ.matcher(l); if (x.find() && parts.size() < PARTS_MAX - 2) parts.add("texture " + x.group(1) + "x" + x.group(2) + "x" + x.group(3) + " format " + x.group(4) + " read empty"); }
                else if (l.contains("] pool slots at once: ")) { Matcher x = AT_ONCE.matcher(l); if (x.find() && !x.group(1).equals("0")) atOnce = x.group(1) + " textures read empty with a picture made"; }
                else if (l.contains(" is not in the shader library")) { Matcher x = NO_SHADER.matcher(l); if (x.find()) keys.putIfAbsent(x.group(1), " stage " + x.group(2)); }
                else if (SEND_DAMAGED && l.contains("; its draws are skipped")) { Matcher x = DAMAGED.matcher(l); if (x.find()) keys.putIfAbsent(x.group(1), " " + x.group(2) + " damaged"); }
                else if (l.contains(" of draws skipped over the last ")) { Matcher x = SKIPPED.matcher(l); if (x.find()) skipped = x.group(1) + " % of draws skipped" + causes(x.group(2)); }
                else if (l.contains("] stopped picture: ")) {
                    Matcher x = STOPPED.matcher(l);
                    if (x.find()) {
                        String[] t = {x.group(1), x.group(2), x.group(3), x.group(4)};
                        boolean other = false; for (String[] o : stop) other |= !o[0].equals(t[0]) || o[1].equals(t[1]);
                        if (other) stop.clear();   // another stop, or the same one later: the last one goes
                        if (stop.size() < STUCK_THREADS) stop.add(t);
                    }
                }
                else if (l.contains("[vk] missing shader ")) { Matcher x = SHADER.matcher(l); if (x.find()) { keys.putIfAbsent(x.group(1), ""); made.putIfAbsent(x.group(1), shader(x)); } }
                else if (l.contains("] image cache limit ")) {
                    Matcher x = MEMORY.matcher(l);
                    if (x.find()) memory = "images " + x.group(2) + " of " + x.group(1) + " MiB" + (x.group(3) == null || x.group(4).equals("0") ? "" : ", used " + x.group(5) + ", free "
                            + Math.max(0, Integer.parseInt(x.group(4)) - Integer.parseInt(x.group(5))) + ", limit " + x.group(4) + ", heap " + x.group(3) + " MiB");
                }
            }
        } catch (java.io.IOException | RuntimeException e) { return new LinkedHashMap<>(); }
        if (SEND_FILE_CHECK && check != null && !damaged) m.put(FILE_CHECK, check);
        // only when the log says that the run took no mod: with one, a file may be the mod's, and its name its maker's or the player's
        String files = reads == null || !noMods || mods ? "" : lastFiles(reads);
        if (!files.isEmpty()) m.put(LAST_FILES, files);
        java.util.List<String> p = new java.util.ArrayList<>(); if (skipped != null) p.add(skipped); if (rc != null) p.add(rc); if (atOnce != null) p.add(atOnce); p.addAll(parts);
        if (!p.isEmpty()) m.put(NOT_DRAWN, String.join(" | ", p));
        if (!keys.isEmpty()) {
            java.util.List<String> k = new java.util.ArrayList<>(); if (keys.size() >= SHADERS_MAX) k.add("at least");   // the engine stops naming them there
            for (Map.Entry<String, String> e : keys.entrySet()) if (k.size() < SHADERS_MAX + 1) k.add(e.getKey() + e.getValue() + made.getOrDefault(e.getKey(), ""));
            m.put(MISSING_SHADERS, String.join(" | ", k));
        }
        if (memory != null) m.put(GRAPHICS_MEMORY, memory);
        if (!stop.isEmpty()) m.put(STUCK_AT, stuckAt(stop));
        return m;
    }

    private static String causes(String said) {
        StringBuilder b = new StringBuilder(); int n = 0; Matcher x = A_CAUSE.matcher(said);
        while (n < 3 && x.find()) b.append(n++ == 0 ? ": " : ", ").append(x.group(1));
        return b.toString();
    }

    /** One stop's threads, each {seconds without a picture, handle, its wait, the rest of its line} */
    private static String stuckAt(java.util.List<String[]> stop) {
        StringBuilder b = new StringBuilder("no picture for " + stop.get(0)[0] + " s");
        for (int i = 0; i < stop.size(); i++) {
            String[] t = stop.get(i); int s = t[3].lastIndexOf("; stack:"); String head = s < 0 ? t[3] : t[3].substring(0, s), what;
            if (!t[2].equals("no guest wait")) {
                Matcher f = STOPPED_FOR.matcher(head); if (!f.find()) continue;
                what = t[2] + " for " + f.group(1) + " s" + (f.group(2) != null ? " held by " + thread(stop, f.group(2)) : f.group(3) != null ? " held by no thread" : "");
            } else {
                Matcher f = STOPPED_IN.matcher(head); if (!f.find()) continue;
                if (f.group(3) == null) what = f.group(1) != null ? "in the host" : f.group(2) != null ? f.group(2) : f.group(4) != null ? "ended" : "not read";
                else {
                    java.util.List<String> at = places(head.substring(f.end()), 4); if (at.isEmpty()) continue;
                    what = "runs at " + at.get(0) + (at.size() > 1 ? " from " + at.get(1) : "") + (at.size() > 2 ? ", " + String.join(", ", at.subList(2, at.size())) : "");
                }
            }
            java.util.List<String> st = s < 0 ? java.util.List.of() : places(t[3].substring(s), STUCK_FRAMES);
            b.append(" | ").append(thread(stop, t[1])).append(": ").append(what).append(st.isEmpty() ? "" : "; stack " + String.join(" ", st));
        }
        return b.toString();
    }

    /** A handle as the thread's place in the list; the console's main thread is always 0x1001 */
    private static String thread(java.util.List<String[]> stop, String handle) {
        if (handle.equals("0x1001")) return "main thread";
        for (int i = 0; i < stop.size(); i++) if (stop.get(i)[1].equals(handle)) return "thread " + (i + 1);
        return "another thread";
    }

    private static java.util.List<String> places(String s, int max) {
        java.util.List<String> l = new java.util.ArrayList<>(); Matcher x = PLACE.matcher(s);
        while (l.size() < max && x.find()) l.add(x.group(1) == null ? "host" : OFFSET.matcher(x.group(2)).matches() ? where(x.group(1), x.group(2)) : "?");
        return l;
    }

    private static String shader(Matcher x) {
        String at = x.group(2) == null ? "" : " " + x.group(2) + " control " + x.group(3) + " at " + where(x.group(4), x.group(5)) + " code " + x.group(6) + " at " + where(x.group(7), x.group(8));
        String now = x.group(10);
        return at + " made " + (x.group(9).equals("at SetShaders") ? "set" : x.group(9).equals("at the first draw") ? "draw" : "?") + (now == null ? "" : " now " + (now.equals("cannot be read") ? "unread" : now.equals("give the same key") ? "same" : "other"));
    }

    /** The console's own names for a game's modules; any other one is "module" (a mod may bring it); an address in none is not said */
    private static String where(String module, String at) {
        if (module == null) return "none";
        return (module.matches("main|rtld|sdk|subsdk\\d") ? module : "module") + "+" + (at.equals("0") ? "0x0" : at);
    }

    /** The names of fs_reads.h's line that are plain names and have nothing a player could be known by: the others are left out, and all of them from where the line is not as the host writes it */
    private static String lastFiles(String line) {
        StringBuilder b = new StringBuilder(); int n = 0, end = 0; Matcher x = READ.matcher(line);
        while (x.find() && n < FILES_MAX) {
            end = x.end(); String f = x.group(1).trim();
            if (!PLAIN_NAME.matcher(f).matches() || !f.equals(names(f)) || PLAYERS.matcher(f).find() || MAIL.matcher(f).find() || IP.matcher(f).find() || MAC.matcher(f).find()) continue;
            for (Matcher h; (h = HEX32.matcher(f)).find(); ) f = f.substring(0, h.start() + 8) + "…" + f.substring(h.end());   // a bundle's name by its hash: its start tells it
            b.append(n++ > 0 ? " | " : "").append(f).append(" +").append(x.group(2)).append(' ').append(x.group(3));
        }
        return b.toString();
    }

    /** One of these lines' value, with only the items that have its form */
    private static String known(String key, String v) {
        StringBuilder b = new StringBuilder(); int n = 0;
        for (String s : String.valueOf(v).split(" \\| ")) if (n <= SHADERS_MAX && ITEM.get(key).matcher(s).matches()) b.append(n++ > 0 ? " | " : "").append(s);
        return b.toString();
    }

    // 3DECKER-NX: why the app itself stopped, outside a game (AppStop makes the line from Android's record; agreed by the owner on 2027-01-01)
    static final String APP_STOPPED = "app_stopped", NO_STACK = "no stack kept", NOT_OURS = "not in the app's code";   // no stack; one without the app's code
    static final int STOP_FRAMES = 12;
    /** The first one, an app that did not respond, is the only one with a stack */
    static final String[] STOP_KINDS = {"not responding", "error in the app", "crash in native code", "out of memory", "over Android's memory limit for one app", "too many resources", "could not start", "ended by a signal"};
    /** The app's own classes: their packages, and names as a compiler writes them */
    static final String STOP_CLASS = "dev\\.(?:nxnative\\.android|peanuts)(?:\\.[a-z][a-z0-9]{0,19}){0,3}\\.[A-Z][A-Za-z0-9_]{0,39}(?:\\$[A-Za-z0-9_]{1,40}){0,3}";
    static final String STOP_METHOD = "(?:[A-Za-z_][A-Za-z0-9_$]{0,79}|<init>|<clinit>)";
    private static final Pattern STOP_FRAME = Pattern.compile(STOP_CLASS + "\\." + STOP_METHOD + ":\\d{1,5}");

    /** That line if it is one AppStop writes, else "": asked of the finished report, whoever made it */
    static String appStop(String line) {
        if (line == null) return "";
        int at = line.indexOf(" | ");
        String kind = at < 0 ? line : line.substring(0, at);
        boolean stack = kind.equals(STOP_KINDS[0]);
        if (!java.util.Arrays.asList(STOP_KINDS).contains(kind) || stack != at >= 0) return "";
        if (!stack) return kind;
        String rest = line.substring(at + 3);
        if (rest.equals(NO_STACK) || rest.equals(NOT_OURS)) return line;
        String[] f = rest.split(" < ", -1);
        if (f.length > STOP_FRAMES) return "";
        for (String s : f) if (!STOP_FRAME.matcher(s).matches()) return "";
        return line;
    }

    /** 3DECKER-NX: a crash's crash_android line, from either engine's notice: the reason's and the status's numbers, and what Android's or the phone's description is known to say, in
     *  words of ours. The description itself is free text (another app's name, a path, a touch's place) and is never sent */
    private static final Pattern ANDROID_END = Pattern.compile("^reason (-?\\d{1,3}), status (-?\\d{1,5})(, in the background)?(?:, (.*))?$", Pattern.DOTALL);
    private static final String[][] SAYS_END = {   // a part of the description in small letters, and what is said of it: the first one found
            {"lmkd", "low memory killer"}, {"memorylimiter", "memory limiter"}, {"oom", "out of memory kill"}, {"mem_pressure", "memory pressure"}, {"umms_pressure", "memory pressure"},
            {"swipeupclean", "swiped away"}, {"swipupclean", "swiped away"}, {"swipe-up clean", "swiped away"}, {"onekeyclean", "cleaned by the phone"}, {"o-kill", "o-kill"}, {"too many empty", "too many empty processes"},
            {"unsignaled fence", "input timed out, the picture waits for the GPU"}, {"does not have a focused window", "input timed out, no focused window"}, {"for focusevent", "input timed out at a focus change"},
            {"for motionevent", "input timed out at a touch"}, {"for keyevent", "input timed out at a button"}, {"input dispatching timed out", "input timed out"}};

    // The preparation log's line on a run that Android ended (BuildService): its description goes the same way. Older logs have it too, so it is done here and not where it is written
    private static final Pattern QUEUE_END = Pattern.compile("(queue: the last run of .*? step \\([a-z_0-9 ]+, status -?\\d+), (.*?)((?:, in the thread [^,()]*)?\\); start \\d+ of \\d+.*)$");

    private static final Pattern QUEUE_CUT = Pattern.compile("queue: the last run of .*? step \\([a-z_0-9 ]+, status -?\\d+(?=, )");   // the same line in a shape QUEUE_END does not know: nothing after the status goes
    // Prepare's lines on the packer's end (PackerEnd.text), with the same description: after it only the crashes' number, where it crashed and the line's own end
    private static final Pattern PACKER_END = Pattern.compile("(prepare: .*?(?:the packer's process ended at .*? since \\(|last end: )[a-z_0-9 ]+, status -?\\d+), (.*)$");
    private static final Pattern PACKER_REST = Pattern.compile("(?:^|, )\\d+ crashes in this run|; (?:thread '|SIG|signal |fault |abort message: )|\\): (?:the job is kept as paused|starting it again)$");

    private static String queueEnd(String l) {
        if (l.contains("queue: the last run of ")) {
            Matcher m = QUEUE_END.matcher(l), cut = QUEUE_CUT.matcher(l);
            return m.find() ? l.substring(0, m.start()) + m.group(1) + saysEnd(m.group(2)) + m.group(3) : cut.find() ? l.substring(0, cut.end()) : l;
        }
        Matcher p = l.contains("prepare: ") ? PACKER_END.matcher(l) : null;
        if (p == null || !p.find()) return l;
        String said = p.group(2);
        Matcher r = PACKER_REST.matcher(said);
        int at = r.find() ? r.start() : said.length();
        String rest = said.substring(at);
        return l.substring(0, p.start()) + p.group(1) + saysEnd(said.substring(0, at)) + (rest.isEmpty() || rest.startsWith(",") || rest.startsWith(";") || rest.startsWith(")") ? "" : ", ") + rest;
    }

    /** A log's lines, with the "queue: the last run of" one whole again when Android's description in it had a line break (logs written before 2.1.8): each part got the line's own time */
    private static final class Lines {
        private static final Pattern WHOLE = Pattern.compile("\\); start \\d+ of \\d+"), AT = Pattern.compile("^\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d:\\d\\d\\.\\d{3} ");
        private final java.io.BufferedReader r;
        private String next;   // read, and not given yet

        Lines(java.io.BufferedReader r) { this.r = r; }

        String read() throws java.io.IOException {
            String l = next != null ? next : r.readLine();
            next = null;
            if (l == null || !l.contains("queue: the last run of ") || WHOLE.matcher(l).find()) return l;
            Matcher at = AT.matcher(l);
            String time = at.find() ? at.group() : null;
            StringBuilder b = new StringBuilder(l);
            while ((next = r.readLine()) != null) {
                boolean same = time != null && next.startsWith(time);
                if (!same && AT.matcher(next).find()) break;   // the next line of the log
                b.append(' ').append(same ? next.substring(time.length()) : next);
                boolean whole = WHOLE.matcher(next).find();
                next = null;
                if (whole) break;
            }
            return b.toString();
        }
    }

    private static final Pattern OOM = Pattern.compile("(?<![a-z])oom(?![a-z])");   // the word alone, not in "zoom" or "room"

    static String crashAndroid(String line) {
        Matcher m = ANDROID_END.matcher(line == null ? "" : line.trim());
        if (!m.find()) return "";
        return "reason " + m.group(1) + ", status " + m.group(2) + (m.group(3) == null ? "" : m.group(3)) + saysEnd(m.group(4));
    }

    private static String saysEnd(String android) {   // ", " and our words for Android's description, or "" when it is not a known one
        String d = android == null ? "" : android.toLowerCase(java.util.Locale.ROOT), said = "";
        for (String[] s : SAYS_END) if ((s[0].equals("oom") ? OOM.matcher(d).find() : d.contains(s[0])) || d.equalsIgnoreCase(s[1])) { said = ", " + s[1]; break; }   // (its own words again: the same)
        return said;
    }

    /** A report without these lines, nor why the app itself stopped (AppStop): the player left the log out */
    static String withoutLog(String report) {
        StringBuilder b = new StringBuilder();
        for (String l : report.split("\n")) { int i = l.indexOf(": "); if (i < 0 || !FROM_LOG.contains(l.substring(0, i)) && !l.startsWith(APP_STOPPED + ": ")) b.append(b.length() > 0 ? "\n" : "").append(l); }
        return b.toString();
    }

    /** The report's lines: format, category and rating first, then each fact (empty ones left out), each scrubbed */
    static String report(Kind k, int rating, Map<String, String> facts) {
        Map<String, String> m = new LinkedHashMap<>();
        m.put("format", String.valueOf(FORMAT));
        m.put("category", k.key);
        if (rating >= 1 && rating <= 5) m.put("rating", String.valueOf(rating));
        if (k == Kind.SOUND) m.put("problem", "sound");   // ReportList.SOUND
        if (facts != null) m.putAll(facts);
        StringBuilder s = new StringBuilder();
        for (Map.Entry<String, String> e : m.entrySet()) {
            // a version of four numbers (1.0.26.0) looks like an address on its own (report #1129): scrub knows it by the words before it
            String at = e.getKey().equals("game_version") ? "game_version: " : "";
            String v = scrub(at + (e.getKey().startsWith("crash_") ? NoMemory.text(amiibo(e.getValue())) : e.getValue()), e.getKey().equals("settings") ? 1200 : 300);
            v = v.startsWith(at) ? v.substring(at.length()) : v;
            if (e.getKey().equals(MISSING)) v = names(missing(String.valueOf(e.getValue())));   // 3DECKER-NX: names of the game's own files: scrub takes any file's name out
            if (e.getKey().equals("game")) v = scrub(siteTags(e.getValue()), 300);   // 3DECKER-NX
            if (FROM_LOG.contains(e.getKey())) v = !SEND_FILE_CHECK && e.getKey().equals(FILE_CHECK) ? "" : known(e.getKey(), e.getValue());
            if (e.getKey().equals(APP_STOPPED)) v = appStop(e.getValue());
            if (e.getKey().equals("crash_android")) v = crashAndroid(e.getValue());
            if (!v.isEmpty()) s.append(e.getKey()).append(": ").append(v).append('\n');
        }
        return fitted(s.toString().trim());
    }

    /** The most characters of a report's lines: the reports' service refuses a report over 12,000, and a few lines are added after this */
    static final int REPORT_MAX = 11_000;

    /** The report with the longest of the log's lines (FROM_LOG) shortened by its last items until it fits: one that is too long would not be sent at all */
    static String fitted(String report) {
        while (report.length() > REPORT_MAX) {
            String[] l = report.split("\n"); int at = -1;
            for (int i = 0; i < l.length; i++) { int c = l[i].indexOf(": "); if (c > 0 && FROM_LOG.contains(l[i].substring(0, c)) && (at < 0 || l[i].length() > l[at].length())) at = i; }
            if (at < 0) return report;   // none of them left: as it is
            int cut = l[at].lastIndexOf(" | ");
            l[at] = cut < 0 ? "" : l[at].substring(0, cut);
            StringBuilder b = new StringBuilder(); for (String x : l) if (!x.isEmpty()) b.append(b.length() > 0 ? "\n" : "").append(x);
            report = b.toString();
        }
        return report;
    }

    // 3DECKER-NX: a game's name that comes from the player's file may name the web site the file is from ("Some Game [example.com]"). That never goes in a report or a request.
    // Endings of a bare address: only the ones that are no word of a title, as Gear.Club Unlimited 2 and ESP Ra.De. are games; in brackets or after www. any usual one
    private static final String SITE_ENDS = "com|net|org|xyz|biz|info|icu|ws|cc", SITE_ANY = SITE_ENDS + "|co|io|me|to|tv|site|online|club|top|app|pro|link|store|live|fun|vip|dev|space|website|ru|br|mx|es|pt|eu|in|us|uk|fr|de|it|pl|cn|jp|kr|id|vn|th";
    private static final String SITE_REST = "(?:\\.[a-z]{2})?(?![A-Za-z0-9])(?:/[^\\s()\\[\\]{}]*)?";
    private static final Pattern SITE_IN_BRACKETS = Pattern.compile("(?i)[(\\[{\u3010\uFF08\u300C][^()\\[\\]{}\u3010\u3011\uFF08\uFF09\u300C\u300D]*?(?<![a-z0-9.])(?:[a-z0-9-]+\\.){0,3}(?=[a-z0-9-]*[a-z])[a-z0-9-]{3,}\\.(?:" + SITE_ANY + ")" + SITE_REST
            + "[^()\\[\\]{}\u3010\u3011\uFF08\uFF09\u300C\u300D]*[)\\]}\u3011\uFF09\u300D]");
    private static final Pattern SITE_WWW = Pattern.compile("(?i)(?<![a-z0-9])(?:https?:/{0,2}(?:www\\d?\\.)?|www\\d?\\.)(?:[a-z0-9-]+\\.){1,3}(?:" + SITE_ANY + ")" + SITE_REST);
    private static final Pattern SITE_BARE = Pattern.compile("(?i)(?:\\.|(?<![a-z0-9-]))(-*)((?=[a-z0-9-]*[a-z])[a-z0-9-]{2,}[a-z0-9])\\.(?:" + SITE_ENDS + ")" + SITE_REST + "-*");

    /** A name without the web sites it names; the same text when it names none. "Game" when nothing else is in it */
    static String siteTags(String name) {
        if (name == null || name.indexOf('.') < 0) return name;
        String s = SITE_WWW.matcher(SITE_IN_BRACKETS.matcher(name).replaceAll(" ")).replaceAll(" ");
        Matcher m = SITE_BARE.matcher(s);
        StringBuffer b = new StringBuffer();
        while (m.find()) {   // "Some Game-example.com": only the part after the last hyphen is the site's, when the rest may be the game's (a capital, or nothing else in the name)
            String host = m.group(2), around = s.substring(0, m.start()) + s.substring(m.end()); int cut = host.lastIndexOf('-');
            boolean whole = cut < 0 || host.equals(host.toLowerCase(java.util.Locale.ROOT)) && around.replaceAll("\\(?0[14]00[0-9A-Fa-f]{12}\\)?", "").matches("(?s).*\\p{L}.*");
            m.appendReplacement(b, Matcher.quoteReplacement(whole ? " " : host.substring(0, cut) + " "));
        }
        s = m.appendTail(b).toString();
        if (s.equals(name)) return name;
        s = s.replaceAll("[(\\[{]\\s*[)\\]}]", " ").replaceAll("\\s+", " ").replaceAll("^[\\s\\-\u2013\u2014_~|+\u00B7.,:@]+|[\\s\\-\u2013\u2014_~|+\u00B7,:@]+$", "");
        return s.isEmpty() ? "Game" : s.startsWith("(0") ? "Game " + s : s;
    }

    /** "[Performance] Super Mario Galaxy 2 · Adreno 750 · Turnip (27.0.0) · ★★★★" */
    static String title(Kind k, String game, String gpu, String driver, int rating) {
        StringBuilder t = new StringBuilder("[").append(k.word).append("] ").append(scrub(siteTags(game), 80));
        if (gpu != null && !gpu.isEmpty()) t.append(" · ").append(scrub(gpu, 40));
        t.append(" · ").append(driver == null || driver.isEmpty() ? "System driver" : scrub(driver, 50));
        if (rating >= 1 && rating <= 5) t.append(" · ").append(stars(rating));
        return t.toString();
    }

    /** The issue link: the category's form, the title and the report's lines in its box, the last lines cut so the link stays under MAX_URL */
    static String url(Kind k, String title, String report) {
        String base = NEW_ISSUE + "?template=" + enc(k.form) + "&title=" + enc(title) + "&report=";
        String r = report;
        while (!r.isEmpty() && base.length() + enc(r).length() > MAX_URL) {
            int nl = r.lastIndexOf('\n');
            r = nl < 0 ? "" : r.substring(0, nl);
        }
        return base + enc(r);
    }

    /** The report's lines back, key → value (the summary's reading, here for the test) */
    static Map<String, String> parse(String report) {
        Map<String, String> m = new LinkedHashMap<>();
        if (report == null) return m;
        for (String l : report.split("\n")) {
            int i = l.indexOf(": ");
            if (i > 0 && l.substring(0, i).matches("[a-z_0-9]+")) m.put(l.substring(0, i), l.substring(i + 2).trim());
        }
        return m;
    }

    /**
     * 3DECKER-NX: whether a run's log is of a preparation boot (ShaderCapture: silent, with an empty save), by the environment lines it starts with. A sound report
     * carried one and said nothing of the player's session (report #2132)
     */
    static boolean preparationLog(java.io.File log) {
        byte[] b = new byte[16384]; int n = 0, r;
        try (java.io.InputStream in = new java.io.FileInputStream(log)) { while (n < b.length && (r = in.read(b, n, b.length - n)) > 0) n += r; }
        catch (java.io.IOException e) { return false; }
        return new String(b, 0, n, java.nio.charset.StandardCharsets.UTF_8).contains("env DM_GLSLC_CAPTURE=");
    }

    /** 3DECKER-NX: whether a session's figures (SessionStats) are of the run with this log (&lt;title ID&gt;-&lt;yyyyMMdd-HHmmss&gt;.log): by the log's name, or for a file of before 1.7.1 by when it ended */
    static boolean ofRun(Map<String, String> m, String newestLog) {
        if (newestLog == null) return true;   // no log left to tell by
        if (m.get("log") != null) return m.get("log").equals(newestLog);
        java.util.regex.Matcher t = java.util.regex.Pattern.compile("-(\\d{8}-\\d{6})\\.log$").matcher(newestLog);
        if (!t.find()) return true;
        try { return Long.parseLong(m.getOrDefault("ended", "0")) >= new java.text.SimpleDateFormat("yyyyMMdd-HHmmss", java.util.Locale.ROOT).parse(t.group(1)).getTime(); }
        catch (java.text.ParseException | NumberFormatException e) { return true; }
    }

    /** RAM in whole GB, as a phone's box says it (7.4 → 8) */
    static String ramGb(long bytes) {
        double gb = bytes / (1024.0 * 1024 * 1024);
        int[] sizes = {2, 3, 4, 6, 8, 12, 16, 18, 24, 32};
        for (int s : sizes) if (gb <= s + 0.25) return String.valueOf(s);
        return String.valueOf(Math.round(gb));
    }

    static String enc(String s) {   // the Charset overload is Android 13's: on 12 it ended the app (NoSuchMethodError)
        try { return URLEncoder.encode(s, "UTF-8").replace("+", "%20"); } catch (java.io.UnsupportedEncodingException e) { throw new IllegalStateException(e); }
    }
}
