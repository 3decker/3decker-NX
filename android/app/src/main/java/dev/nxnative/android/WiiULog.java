package dev.nxnative.android;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: the part of Cemu's log (files/cemu/log.txt) that a Wii U game's report may carry. By a list of what may go, not of what is taken out: a line goes
 * only when the whole of it is one of the kinds below, and what it may hold in each place is said there (a number, a word of a short list). Cemu writes paths,
 * the account, the game's own messages, controllers and network lines in the same file: those, and any line that is not known here (a new one of a later Cemu,
 * two lines mixed), stay on the phone. The registers, the code around a crash and the stack's contents stay too: they are the game's memory, which can hold a
 * name. The clock becomes the seconds since the log began. Plain Java, so that its tests run on a computer (WiiULogJvmTest).
 * Cemu empties its log at each start of either of its processes, so after a crash it would be lost as soon as Wii U is opened again: keepLast, before Cemu starts.
 */
final class WiiULog {
    private WiiULog() {}

    static final String LOG = "log.txt", LAST = "log-last-game.txt", CLEAN = "wiiu-report-log.txt";
    /** Read from a long log: its start (the phone, the game, the settings) and its end */
    static final int HEAD = 256 << 10, TAIL = 2 << 20;
    private static final int LINE = 2000, SAME = 5;

    // ---- What may go ----

    /** Whole lines, one each. # is a number (decimal or hex) and nothing else */
    private static final String[] LINES = {
        "------- Init Vulkan graphics backend -------", "------- Init Audio backend -------", "------- Init Audio input backend -------", "------- Loaded title -------",
        "------- Active settings -------", "------- Activate graphic packs -------", "------- Run title -------",
        "TitleId: #-#", "TitleId: #", "TitleVersion: v#", "TitleRegion: JP", "TitleRegion: EU", "TitleRegion: US", "Mounting title #", "Mounting failed",
        "Mounting failed: Game meta information is either missing, inaccessible or not valid (missing or invalid .xml files in code and meta folder)",
        "Failed to mount title to virtual storage", "Unable to find RPX executable", "Launched titleId is not the base of a title",
        "Launching executable in standalone mode due to incorrect layout or missing meta files", "Update: Not present", "DLC: Not present",
        "RPX hash (updated): #", "RPX hash (base): #", "RPXHash: # (Update: #)", "RPL link time: #ms", "HLE scan time: #ms", "RAM: #MB", "Console language: #",
        "Full sync at GX2DrawDone: true", "Full sync at GX2DrawDone: false", "Strict shader mul: true", "Strict shader mul: false", "Async compile: true", "Async compile: false",
        "Accurate barriers are disabled!",
        // the GPU and its driver
        "Driver version (as stored in device info): #", "Vulkan instance version: #.#", "VulkanLimits: UBAlignment # nonCoherentAtomSize #", "Vulkan device memory info:",
        "Heap # - Size #MB Flags #", "Memory # - HeapIndex # Flags #", "Loaded custom driver", "Failed to load custom driver",
        "Vulkan: present_wait extension: supported", "Vulkan: present_wait extension: unsupported", "VK_KHR_dynamic_rendering: supported", "VK_KHR_dynamic_rendering: not supported",
        "VK_EXT_custom_border_color is present but only with limited support. Cannot emulate arbitrary border color",
        "VK_EXT_custom_border_color not supported. Cannot emulate arbitrary border color", "VK_EXT_depth_clip_enable not supported",
        "VK_EXT_pipeline_creation_cache_control not supported. Cannot use asynchronous shader and pipeline compilation",
        "VK_EXT_pipeline_robustness not supported. Falling back to robustBufferAccess", "[Vulkan-Info] Using non-coherent memory for uniform data",
        "Shader round mode control not available on this device or driver. Some rendering issues might occur.",
        "The selected GPU could not be found or is not suitable. Falling back to first available device instead",
        "No physical GPU could be found with the required extensions and swap chain support.", "The following required Vulkan instance extensions are not supported:",
        "Vulkan loader not available.", "Vulkan loader not available. Outdated graphics driver or Vulkan runtime not installed?", "Vulkan cant list devices because Vulkan loader failed",
        "vkEnumerateInstanceVersion not available. Outdated graphics driver or Vulkan runtime?", "Vulkan: Unable to create a logical device. Error #",
        "Cannot create an Android Vulkan surface: #", "Vulkan: Can't find immediate present mode", "Vulkan: Can't find mailbox present mode",
        "Vulkan: Present mode 'immediate' not available. Vsync might not behave as intended", "Vulkan: Swapchain image count less than 2 may cause problems",
        "Host buffer cache mode is only available on unified memory systems, using device shared mode instead",
        "Failed to import host memory as a buffer, using device shared mode instead", "Unable to import host memory to Vulkan buffer. Use default cache system instead",
        // the picture: shaders, pipelines, textures, memory
        "Shader cache loaded with # shaders. Commited mem #MB. Took #ms", "Shader cache entry # invalid, deleting...", "Cached Vulkan pipeline corrupted or has unknown version",
        "Failed to open Vulkan pipeline cache: #", "can't retrieve pipeline cache data: #", "can't write pipeline cache to disk",
        "Failed to create graphics pipeline. Error #", "Failed to create graphics pipeline for surface copy. Error # Info:", "Failed to create pipeline layout: #",
        "Unable to compile shader #", "Shader # accesses PV/PS without writing to it", "Vulkan: Shader error",
        "Skipping drawcalls due to shader error", "Vulkan-Info: Pipeline creation failed due to invalid shader(s)",
        "Vulkan-Info: Shader # uses 1D texture but bound texture has mismatching type (dim: #)", "Vulkan-Info: Shader # uses 2D texture but bound texture has mismatching type (dim: #)",
        "Geometry shader not found in cache", "Pixel shader not found in cache", "Vertex shader not found in cache", "Unsupported shader ALU operand sel #",
        "_emitAttributeDecodeGLSL(): Unsupported fmt # nfa # signed # endian #", "ShaderDescription::analyzeShaderCode(): Missing implementation for CF opcode #",
        "Copyshader: Unknown 23_7 clause # found", "Unsupported color texture format #", "Unsupported depth texture format #", "Unsupported texture readback format #",
        "Unsupported vertex format: #", "unsupported vertex format #", "unimplemented vertex fetch type #", "Unsupported primitive mode #", "Unimplemented primitive type #",
        "Unexpected TileMode # in AddrLib", "cannot clear color texture with format #, because it's not renderable",
        "_copySlice(): Unable to sync textures with mismatching scale ratio (due to texture rule)", "_writeReadbackTextureToMemory(): Texture has invalid address",
        "_writeReadbackTextureToMemory(): Texture has multiple slices (not supported)", "Drawcall with no color buffer or depth buffer attached", "Rendertarget invalid",
        "Ending render pass due to render target self-dependency", "Texture readback is not supported for textures with modified resolution. Texture: # #x#",
        "draw call overflowed and corrupted uniform ringbuffer. expect visual corruption", "itDrawImmediate - Unsupported index type", "Invalid itHeaderType #",
        "GPU: Invalid itMemWrite to null pointer", "Detected error in GPU command buffer", "Latte: WAIT_MEM_OP_NEVER encountered", "[LatteCP] itType=0 registerBase=#",
        "Failed to allocate texture memory chunk with size #MB. Trying again with smaller allocation size", "Unable to allocate image memory chunk (# heaps)",
        "Out-of-memory in GPU buffer (trying to allocate: #KB) Cleaning up cache...", "Out-of-memory in GPU buffer during split operation", "Failed to free enough memory in GPU buffer",
        "VkTextureChunkedHeap: Invalid alignment #", "Internal heap error. # #", "Internal texture heap error", "VHeap internal error", "virtualBufferHeap_createEntry: Pool empty",
        "Failed to bind buffer (CreateBuffer)", "Failed to bind buffer (CreateBufferFromHostMemory)", "Failed to create buffer (CreateBuffer)", "Failed to create default sampler",
        "Failed to allocate command buffers: #", "Wait for VerticalBlank failed", "Vulkan-Error: Exhausted query pool", "Vulkan-Error: Failed to create query pool with error #",
        "Vulkan-Error: Failed to create render pass", "vkGetFenceStatus returned unexpected error #", "vkWaitForFences: Returned VK_TIMEOUT on infinite fence",
        "vkWaitForFences: Returned unhandled error #", "vkGetPhysicalDeviceSurfaceCapabilitiesKHR failed. Error #", "vkGetPhysicalDeviceSurfaceFormatsKHR failed. Error #",
        "vkGetPhysicalDeviceSurfacePresentModesKHR failed. Error #", "Unrecoverable error in Vulkan renderer", "Unrecoverable error in Vulkan swapchain",
        // the recompiler and the game's loading
        "Recompiler initialized", "Recompiler disabled. Command line --force-interpreter or force-multicore-interpreter was passed",
        "Recompiler: # address ranges stay interpreted (norec.txt)", "Attempting to recompile function outside of allowed code area", "Failed to allocate memory for recompiler (#)",
        "Recompiler was unable to link segment [#-#] to #", "PPCRecompilerAArch64Gen_imlInstruction_r_r(): Unsupported operation #",
        "PPCRecompilerAArch64Gen_imlInstruction_r_s32(): Unsupported operation #", "PPCRecompilerAArch64Gen_imlInstruction_r_r_s32(): Unsupported operation #",
        "PPCRecompilerAArch64Gen_imlInstruction_r_r_r(): Unsupported operation #", "PPCRecompiler_generateAArch64Code(): Unsupported iml type #",
        "PPCRecompiler_generateAArch64Code(): some jumps exceeded the +/-128MB offset.", "RPLLoader: Unable to load RPL due to errors",
        "The title terminated the process by calling coreinit.exit(#)", "OSPanic!",
        // what an unrecoverable error says after "Msg: "
        "Msg: Failed to create texture image", "Msg: Error attempting to create a swapchain", "Msg: Error attempting to retrieve the count of swapchain images",
        "Msg: Error attempting to retrieve swapchain images", "Msg: Failed to create renderpass for swapchain", "Msg: Failed to create imageviews for swapchain",
        "Msg: Failed to create framebuffer for swapchain", "Msg: Failed to create semaphore for swapchain present", "Msg: Failed to create semaphore for swapchain acquire",
        "Msg: Failed to create fence for swapchain", "Msg: Failed to allocate buffer memory for VkBufferChunkedHeap", "Msg: Failed to find suitable memory type (# #)",
        "Msg: Ran out of VRAM for textures", "Msg: Failed to create descriptor set layout for shader #", "Msg: Failed to create placeholder descriptor set layout for shader #",
        "Msg: Failed to create semaphore for command buffer", "Msg: failed to submit command buffer. Error #", "Msg: Failed to create new Vulkan pipeline cache: #",
        "Msg: Failed to create descriptor pool!", "Msg: Failed to create texture sampler", "Msg: failed to allocate descriptor set for surface copy operation",
        "Msg: Failed to create framebuffer image view for copy surface operation",
        // a crash's headings
        "Game info", "Not running", "Active PPC instance", "Not active", "PPC stack trace", "PPC threads", "None active",
        "Host PC is not in a loaded library (recompiled PPC code), code around it:", "Unhandled exception from java code",
    };
    private static final String CRASH = "Error: signal ", JAVA_CRASH = "Unhandled exception from java code", LOADED = "------- Loaded title -------", MOUNTING = "Mounting title ";

    private static final String NUM = "-?(?:0x)?[0-9a-fA-F]{1,16}";
    private static final Set<String> FIXED = new HashSet<>();
    private static final Map<String, List<Pattern>> NUMBERED = new HashMap<>();   // by the words before the first number
    private static final int KEY = 4;
    static {
        for (String l : LINES) {
            if (l.indexOf('#') < 0) { FIXED.add(l); continue; }
            StringBuilder p = new StringBuilder();
            for (String s : l.split("#", -1)) p.append(p.length() == 0 ? "" : NUM).append(Pattern.quote(s));
            NUMBERED.computeIfAbsent(l.substring(0, KEY), k -> new ArrayList<>()).add(Pattern.compile(p.toString()));
        }
    }

    /** The lines with a word of a short list in them, whole too; they go as they are */
    private static final Pattern WORDS = Pattern.compile(
        "------- Init Cemu (?:\\d{1,3}\\.\\d{1,3}(?:\\.\\d{1,3})?|[0-9a-f]{7,40}) -------"
        + "|CPU-Mode: (?:Single-core interpreter|Single-core recompiler|Dual-core recompiler|Multi-core recompiler|Auto|unknown)(?: \\(gameprofile\\))?"
        + "|Load shared libraries: (?:true|false)(?: \\(gameprofile\\))?|Use precompiled shaders: (?:auto|true|false|unknown)(?: \\(gameprofile\\))?|Platform: Android"
        + "|Using GPU: (?:Adreno(?: \\(TM\\))? \\d{3,4}[A-Z]?|Turnip Adreno(?: \\(TM\\))? \\d{3,4}[A-Z]?(?:v\\d)?|Mali-[GT]\\d{2,4}(?: ?MC\\d{1,2})?|Immortalis-G\\d{3}(?: MC\\d{1,2})?|(?:Samsung )?Xclipse \\d{3,4}|PowerVR [A-Z]{1,3}-?\\d{2,5}[A-Z0-9-]{0,10})"
        + "|(?:Driver version: )?Driver Build: [0-9a-f]{4,12}, I[0-9a-f]{6,12}, \\d{1,12}|Date: \\d\\d/\\d\\d/\\d\\d(?:\\d\\d)?|Compiler Version: [A-Z]{0,3}[0-9.]{3,24}"
        + "|Driver version: (?:Mesa \\d{2}\\.\\d{1,2}\\.\\d{1,2}(?:-devel|-rc\\d)?(?: \\(git-[0-9a-f]{6,12}\\))?|v\\d\\.r\\d{2}p\\d{1,2}-\\d{2}[a-z]{3}\\d\\.[0-9a-f]{32}|\\d{1,4}(?:\\.\\d{1,5}){0,3})"
        + "|Error: signal \\d{1,2}:");

    // ---- The crash: each of these is written again from its parts ----

    private static final Pattern FAULT = Pattern.compile("Fault address 0x([0-9a-f]{16}) host PC 0x([0-9a-f]{16}) LR 0x([0-9a-f]{16}) SP 0x([0-9a-f]{16})");
    private static final Pattern GUEST = Pattern.compile("Fault is in PPC address space: guest address 0x([0-9a-f]{8})");
    private static final Pattern MODULE = Pattern.compile("Host PC module (?:.*/)?([^/]+) \\+0x([0-9a-f]{1,10}) \\((.*)\\)");
    private static final Pattern FRAME = Pattern.compile("(\\d{1,3})# (.*) in (?:.*/)?([^/]+)");
    private static final Pattern BARE = Pattern.compile("(\\d{1,3})# (0x[0-9A-Fa-f]{1,16})");
    private static final Pattern GLSL = Pattern.compile("(GLSL (?:parsing|linking) failed for [0-9a-f]{16}_[0-9a-f]{16}): \".*");   // the compiler's own words after it stay
    private static final Pattern PPC = Pattern.compile("IP 0x([0-9a-f]{8}) LR 0x([0-9a-f]{8}) Thread 0x([0-9a-f]{8})");
    private static final Pattern TRACE = Pattern.compile("Trace starting at SP(?:/r1)? ([0-9a-f]{8})(?: r1 = [0-9a-f]{8})?");
    private static final Pattern CALL = Pattern.compile("SP ([0-9a-f]{8}) ReturnAddr ([0-9a-f]{8})(?:   \\((.*)\\))?");
    private static final Pattern THREAD = Pattern.compile("([0-9a-f]{8}) Ent ([0-9a-f]{8}) IP ([0-9a-f]{8}) LR ([0-9a-f]{8}) (UNDEFINED|SUSPENDED|NONE|READY|RUNNING|WAITING|MORIBUND) +(Aff [01]{3} Pri +-?\\d{1,3}) Name .*");
    /** Android's and this app's own libraries: no other name goes (a driver's file can be named by the player) */
    private static final Pattern LIB = Pattern.compile("libCemuAndroid\\.so|lib(?:c|m|dl|log|c\\+\\+|c\\+\\+_shared|art|binder|utils|cutils|gui|ui|hwui|hardware|vulkan|android|android_runtime|aaudio|aaudio_internal|audioclient"
        + "|OpenSLES|SDL2|EGL|GLESv2|nativewindow|nativeloader|adrenotools|main_hook|gsl_alloc_hook|file_redirect_hook|hook_impl|gsl|llvm-glnext|llvm-qgl|llvm-qcom|GLES_mali|vulkan_freedreno)\\.so"
        + "|vulkan\\.(?:adreno|msm[a-z0-9]{1,12}|mali|samsung|powervr|sdm\\d{3}|sm\\d{4}|ad\\d{2})\\.so|linker64|app_process64|boot[a-z-]{0,40}\\.oat");
    private static final Pattern SYMBOL = Pattern.compile("[A-Za-z_~][A-Za-z0-9_:~<>,*&()\\[\\]$.= +-]{0,1500}");
    private static final Pattern ADDRESS = Pattern.compile("0x[0-9A-Fa-f]{1,16}");
    /** The console's own libraries: a call into one is named, one of the game's is an address only */
    private static final Pattern CONSOLE = Pattern.compile("((?:coreinit|gx2|nsysnet|nsyskbd|nsysuhs|nsyshid|vpad|vpadbase|padscore|snd_core|snd_user|sndcore2|snduser2|proc_ui|sysapp|erreula|swkbd|h264|dmae|avm|tve|tcl|uvc|uvd|mic|camera|zlib125|nlibcurl|nlibnss|ntag|nfc|lzma920|nn_[a-z]{2,10})(?:\\.rpl)?\\.[A-Za-z_][A-Za-z0-9_]{0,100}\\+0x[0-9a-f]{1,8})");
    private static final String OWN = "(?:java|javax|android|androidx|kotlin|kotlinx|com\\.android|dalvik|libcore|info\\.cemu|dev\\.nxnative|dev\\.peanuts)(?:\\.[\\w$]{1,80}){1,12}";
    private static final Pattern THROWN = Pattern.compile("((?:Caused by: |Suppressed: )?" + OWN + "(?:Exception|Error))(?::.*)?");   // its message stays: it can name a file
    private static final Pattern AT = Pattern.compile("at (" + OWN + "(?:\\.<init>|\\.<clinit>)?)\\((?:([A-Z][A-Za-z0-9_]{0,60}\\.(?:java|kt):\\d{1,6})|[^()]*)\\)");
    private static final Pattern MORE = Pattern.compile("\\.\\.\\. \\d{1,4} more");

    private static final Pattern TIME = Pattern.compile("\\[(\\d\\d):(\\d\\d):(\\d\\d)\\.(\\d{3})\\] ?(.*)");

    /** What goes of a line (without its clock), or null: it stays on the phone */
    static String line(String l) {
        if (l.length() > LINE) return null;
        String s = l.trim();
        if (FIXED.contains(s)) return s;
        List<Pattern> ps = s.length() < KEY ? null : NUMBERED.get(s.substring(0, KEY));
        if (ps != null) for (Pattern p : ps) if (p.matcher(s).matches()) return s;
        if (WORDS.matcher(s).matches()) return s;
        Matcher m;
        if ((m = FAULT.matcher(s)).matches()) return "Fault address " + host(m.group(1)) + " host PC " + host(m.group(2)) + " LR " + host(m.group(3)) + " SP " + host(m.group(4));
        if ((m = GUEST.matcher(s)).matches()) return "Fault is in PPC address space: guest address 0x" + m.group(1);
        if ((m = MODULE.matcher(s)).matches()) return "Host PC module " + lib(m.group(1)) + " +0x" + m.group(2) + symbol(m.group(1), m.group(3));
        if ((m = FRAME.matcher(s)).matches()) return m.group(1) + "# " + (ADDRESS.matcher(m.group(2)).matches() ? host(hex16(m.group(2))) + " " : "") + "in " + lib(m.group(3)) + symbol(m.group(3), m.group(2));
        if ((m = BARE.matcher(s)).matches()) return m.group(1) + "# " + host(hex16(m.group(2)));
        if ((m = GLSL.matcher(s)).matches()) return m.group(1);
        if ((m = PPC.matcher(s)).matches()) return "IP " + code(m.group(1)) + " LR " + code(m.group(2)) + " Thread 0x" + m.group(3);
        if ((m = TRACE.matcher(s)).matches()) return "Trace starting at SP " + m.group(1);
        if ((m = CALL.matcher(s)).matches()) {
            Matcher c = m.group(3) == null ? null : CONSOLE.matcher(m.group(3));
            return "SP " + m.group(1) + " ReturnAddr " + code(m.group(2)) + (c != null && c.matches() ? " (" + c.group(1) + ")" : "");
        }
        if ((m = THREAD.matcher(s)).matches()) return m.group(1) + " Ent " + code(m.group(2)) + " IP " + code(m.group(3)) + " LR " + code(m.group(4)) + " " + m.group(5) + " " + m.group(6);
        if ((m = THROWN.matcher(s)).matches()) return m.group(1);
        if ((m = AT.matcher(s)).matches()) return "at " + m.group(1) + (m.group(2) == null ? "" : "(" + m.group(2) + ")");
        return MORE.matcher(s).matches() ? s : null;
    }

    /** An address of the phone's memory; a value that cannot be one was data (eight letters of a text fit in it) */
    private static String host(String h) { return h.startsWith("0000") || h.startsWith("b400") ? "0x" + h : "(no address)"; }
    private static String hex16(String h) { String d = h.substring(2).toLowerCase(Locale.ROOT); return "0000000000000000".substring(d.length()) + d; }
    /** An address of the game's code, which is under 0x10000000 on the console; else as above */
    private static String code(String h) { return h.charAt(0) == '0' ? "0x" + h : "(no code)"; }
    private static String lib(String n) { return LIB.matcher(n).matches() ? n : "(another library)"; }
    private static String symbol(String lib, String s) {
        if (!LIB.matcher(lib).matches() || !SYMBOL.matcher(s).matches()) return "";
        return " (" + (s.length() > 200 ? s.substring(0, 200) + "…" : s) + ")";
    }

    // ---- The excerpt ----

    /** What goes of a whole log, within max characters: its start, and its end up to a crash; null when nothing in it may go. Of a log with more than one game, the last */
    static String excerpt(String log, int max) {
        List<String> out = new ArrayList<>();
        List<Integer> of = new ArrayList<>();   // each line's place in the log's text, to leave out the games before the last one
        Map<String, Integer> seen = new HashMap<>();
        int stayed = 0, first = game(log, log.indexOf(LOADED)), last = game(log, log.lastIndexOf(LOADED)), at = 0;
        long t0 = -1;
        boolean crash = false;
        try (BufferedReader r = new BufferedReader(new StringReader(log))) {
            for (String raw; (raw = r.readLine()) != null; ) {
                int here = at;
                at = Math.min(log.length(), at + raw.length() + 1);
                if (at > 0 && at < log.length() && log.charAt(at - 1) == '\r' && log.charAt(at) == '\n') at++;
                String l = raw.replace("\0", "");   // a hole left by Cemu's other process
                if (l.trim().isEmpty() || l.trim().matches("-{20,60}")) continue;
                if (first >= 0 && here + raw.length() > first && here + raw.length() < last) continue;   // another game's
                String when = "";
                Matcher m = TIME.matcher(l);
                if (m.matches()) {
                    long t = ((Integer.parseInt(m.group(1)) * 60L + Integer.parseInt(m.group(2))) * 60 + Integer.parseInt(m.group(3))) * 1000 + Integer.parseInt(m.group(4));
                    if (t0 < 0) t0 = t;
                    long d = Math.floorMod(t - t0, 86_400_000L);
                    when = String.format(Locale.ROOT, "[+%d.%03d] ", d / 1000, d % 1000);
                    l = m.group(5);
                }
                String c = line(l);
                if (c == null) { stayed++; continue; }
                if (c.startsWith(CRASH) || c.equals(JAVA_CRASH)) crash = true;
                int n = seen.merge(c, 1, Integer::sum);
                if (!crash && n > SAME) continue;
                out.add(when + c + (!crash && n == SAME ? "  (not repeated after this)" : ""));
            }
        } catch (IOException e) { return null; }   // a StringReader: never
        if (out.isEmpty()) return null;
        String head = "Cemu's log, only the kinds of line the app knows; " + stayed + " other lines stayed on the phone\n";
        return cut(head + String.join("\n", out), max);
    }

    /** Where a game's lines begin in the log: its "Mounting title", before its "Loaded title" (at) */
    private static int game(String log, int at) {
        int m = at < 0 ? -1 : log.lastIndexOf(MOUNTING, at);
        return m < 0 || m < log.lastIndexOf(LOADED, at - 1) ? at : m;
    }

    /** Whole lines within max characters: the start, and more of the end */
    static String cut(String s, int max) {
        if (s == null || s.length() <= max) return s;
        String gap = "\n… lines not sent …\n";
        int h = s.lastIndexOf('\n', max / 4);
        if (h < 0) h = 0;
        int room = max - h - gap.length();
        if (room <= 0) return null;
        int t = s.indexOf('\n', s.length() - room - 1);
        return t < 0 ? null : s.substring(0, h) + gap + s.substring(t + 1);
    }

    // ---- The files ----

    /** A log's text: all of it, or its start and its end */
    static String read(File f) {
        if (f == null || !f.isFile()) return null;
        try (RandomAccessFile r = new RandomAccessFile(f, "r")) {
            long n = r.length();
            if (n <= HEAD + TAIL) { byte[] b = new byte[(int) n]; r.readFully(b); return new String(b, StandardCharsets.UTF_8); }
            byte[] a = new byte[HEAD], b = new byte[TAIL];
            r.readFully(a); r.seek(n - TAIL); r.readFully(b);
            String s = new String(a, StandardCharsets.UTF_8), e = new String(b, StandardCharsets.UTF_8);
            return s.substring(0, s.lastIndexOf('\n') + 1) + e.substring(e.indexOf('\n') + 1);   // no line cut in two
        } catch (IOException | RuntimeException e) { return null; }
    }

    private static final Pattern TITLE = Pattern.compile("(?m)^(?:\\[[0-9:.]{12}\\] )?TitleId: ([0-9a-f]{8})-?([0-9a-f]{8})\\s*$");

    /** The title ID of the last game a log tells of, or null when no game started in it */
    static String title(String log) {
        String t = null;
        if (log != null) for (Matcher m = TITLE.matcher(log); m.find(); ) t = m.group(1) + m.group(2);
        return t;
    }

    /** The title ID that Cemu's list (title_list_cache.xml) gives for a game's file, or null */
    static String titleOf(String xml, String path) {
        if (xml == null || path == null) return null;
        Matcher m = Pattern.compile("<title\\b[^>]*\\btitleId=\"([0-9a-fA-F]{16})\"[^>]*>(.*?)</title>", Pattern.DOTALL).matcher(xml);
        while (m.find()) {
            Matcher p = Pattern.compile("<path>(.*?)</path>", Pattern.DOTALL).matcher(m.group(2));
            if (p.find() && DriverStore.unescape(p.group(1).trim()).equals(path)) return m.group(1).toLowerCase(Locale.ROOT);
        }
        return null;
    }

    /**
     * For a report: the newest log of a game, cleaned, in a file of the app's own cache (what the player sees there is what goes), or null. path: the game's
     * file as Cemu's list has it (All consoles), so that no other game's log goes with the report; null: the game that is running (its pause menu)
     */
    static File forReport(File cemu, File cache, String path, int max) {
        File out = new File(cache, CLEAN);
        try {
            Files.deleteIfExists(out.toPath());
            String want = path == null ? null : titleOf(read(new File(cemu, "title_list_cache.xml")), path);
            if (path != null && want == null) return null;
            for (String n : new String[] {LOG, LAST}) {
                String log = read(new File(cemu, n)), t = title(log);
                if (t == null || want != null && !want.equals(t)) continue;
                String x = excerpt(log, max);
                if (x == null) return null;
                Files.write(out.toPath(), x.getBytes(StandardCharsets.UTF_8));
                return out;
            }
        } catch (IOException | RuntimeException e) { return null; }
        return null;
    }

    /** Whether a file is one that forReport made: it goes as it is */
    static boolean cleaned(File f) { return f != null && f.getName().equals(CLEAN); }

    /** In a Cemu process, before Cemu opens (and empties) its log: one where a game started becomes the last game's log, the only one kept; the menus' alone does not
     *  take its place. True when it was kept */
    static boolean keepLast(File cemu) {
        File f = new File(cemu, LOG);
        if (title(read(f)) == null) return false;
        File last = new File(cemu, LAST);
        return f.renameTo(last) || last.delete() && f.renameTo(last);
    }
}
