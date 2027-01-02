package dev.peanuts.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The game index row (BuildConfig.NX_PROFILES, Profile.parse) of a game a .pnk kit adds, from data only: build.gradle nxProfiles, column by column.
 * Only for a game.tsv without a row of PnkKit.CODE_KEYS (PnkKit refuses the others), so the columns those rows fill stay empty here, as do the ones
 * Gradle takes from files a kit does not bring (patches.py, vk_delta.tsv, the README). peanuts/tests/test_pnk_kit.py runs Gradle's own code and compares.
 */
final class KitRow {
    private final String id;
    private final Map<String, byte[]> files;   // the game's folder, by the names in it
    private final List<String[]> lines = new ArrayList<>();

    private KitRow(String id, Map<String, byte[]> files) {
        this.id = id;
        this.files = files;
        for (String l : text("game.tsv").split("\r?\n")) lines.add(l.split("\t"));
    }

    /** The row, its columns joined by tabs; IOException naming the game.tsv key when a row is one Gradle stops at */
    static String of(String id, Map<String, byte[]> files) throws IOException { return new KitRow(id, files).row(); }

    /** The game's shader inputs digest (column 3 of its row), which its library's stamp will name */
    static String inputs(String id, Map<String, byte[]> files) throws IOException { return new KitRow(id, files).shaderInputs(); }

    private String text(String name) { byte[] b = files.get(name); return b == null ? "" : new String(b, StandardCharsets.UTF_8); }

    private List<String[]> rows(String key) {
        List<String[]> out = new ArrayList<>();
        for (String[] c : lines) if (c.length > 1 && c[0].equals(key)) out.add(c);
        return out;
    }

    private boolean has(String key) { return !rows(key).isEmpty(); }
    /** The first row's first value, trimmed; "" without one */
    private String first(String key) { List<String[]> r = rows(key); return r.isEmpty() ? "" : r.get(0)[1].trim(); }
    private boolean one(String key) { for (String[] c : rows(key)) if (c[1].trim().equals("1")) return true; return false; }

    private static String flat(String s) { return s.replaceAll("[\t\n\\\\\"]", " "); }
    private static String clean(String s) { return flat(s).replaceAll("[;|]", ",").trim(); }
    private static String join(List<String> l, String sep) { return String.join(sep, l); }
    private static String rest(String[] c, int from) { return c.length > from ? join(Arrays.asList(c).subList(from, c.length), " ") : ""; }
    private static String col(String[] c, int i) { return c.length > i ? c[i].trim() : ""; }
    private static IOException bad(String key) { return new IOException(key); }
    private static List<String> words(String[] c, int from) {
        List<String> out = new ArrayList<>();
        for (int i = from; i < c.length; i++) for (String w : c[i].trim().split("\\s+")) if (!w.isEmpty()) out.add(w);
        return out;
    }

    /** 3DECKER-NX: build.gradle speed30Of without its test results (peanuts/speed-at-30.tsv: the APK's own games) */
    private String speed30() {
        boolean display = false;
        for (String[] c : rows("present_interval")) display |= c[1].trim().equals("display");
        for (String k : new String[] {"fps_limit_present", "fpslocker", "fps_memory", "fpslocker_plan", "fps_plan", "fps_plan_120", "fps_modes"}) display &= !has(k);
        return display ? "keeps" : "";
    }

    private String row() throws IOException {
        String[] r = new String[62];
        Arrays.fill(r, "");
        r[0] = id;
        r[1] = has("name") ? flat(rows("name").get(0)[1]) : id;
        r[2] = String.valueOf(shaderKeys().size());
        r[3] = shaderInputs();
        r[4] = builds();
        r[5] = readiness();
        r[6] = status();
        r[9] = resolution();
        r[10] = romfsChecks();
        r[11] = has("gpu_timestamps") ? first("gpu_timestamps") : "segment";
        r[12] = first("android_window");
        r[15] = first("fps_limit").equals("0") ? "" : first("fps_limit");
        r[16] = has("dlss_standin") ? "1" : "";
        r[17] = has("fps_limit_present") ? "1" : "";
        r[19] = has("mesh_vegetation_cut") ? "1" : "";
        r[20] = options();
        r[21] = scenes();
        r[22] = presets();
        r[24] = recommend();
        r[26] = presetFrom();
        r[27] = one("link_play") ? "1" : "";
        r[31] = among("fps_limit_max", "30", "60", "90", "120");
        r[34] = among("fps_limit_min", "20", "30");
        r[35] = fpsModes();
        r[38] = has("fps_owned_default") ? "1" : "";
        r[41] = first("fps_target").matches("[1-9][0-9]*") ? first("fps_target") : "";
        r[43] = has("thermal_cap") ? "1" : "";
        r[44] = optionGroups();
        r[45] = joined("local_play");
        r[46] = threadTuning();
        boolean handheld = false;
        for (String[] c : rows("op_mode")) handheld |= c[1].trim().equals("handheld");
        r[47] = handheld ? "handheld" : "";
        screenMode(r);
        r[53] = one("needs_firmware_fonts") ? "1" : "";
        r[56] = joined("online_play");
        r[59] = first("remake_before").matches("\\d+(\\.\\d+)*(\\+\\d+)?(@\\d+)?") ? first("remake_before") : "";   // 3DECKER-NX
        among("fps_own_rate", "20", "30"); r[60] = joined("fps_own_rate");   // 3DECKER-NX: "30", or "30 may_close"
        r[61] = speed30();   // 3DECKER-NX
        return String.join("\t", r);
    }

    private Set<String> shaderKeys() {
        Set<String> map = new LinkedHashSet<>();
        for (String l : text("shader_map.tsv").split("\r?\n")) {
            if (l.isEmpty() || l.startsWith("#") || l.startsWith("package\t")) continue;
            String[] c = l.split("\t");
            if (c.length > 3) map.add(c[3]);
        }
        if (!files.containsKey("shader_seen.tsv") || !files.containsKey("shader_map.tsv")) return map;
        Set<String> sel = new LinkedHashSet<>();
        for (String l : text("shader_seen.tsv").split("\r?\n"))
            if (l.matches("(?s)[0-9a-f]{16}.*") && map.contains(l.substring(0, 16))) sel.add(l.substring(0, 16));
        Set<String> keys = new LinkedHashSet<>(sel);
        for (String t : new String[] {"shader_pairs.tsv", "pso_pairs.tsv"})
            for (String l : text(t).split("\r?\n")) {
                if (l.trim().isEmpty() || l.startsWith("#")) continue;
                String[] c = l.trim().split("\\s+");
                if (c.length == 2 && sel.contains(c[0]) && map.contains(c[1])) keys.add(c[1]);
            }
        return keys;
    }

    /** dm/gfx/tools/dmsh_chain.py INPUT_TABLES, in its order */
    static final String[] INPUT_TABLES = {"shader_facts.tsv", "shader_map.tsv", "shader_map.tsv.conflicts.tsv", "shader_pairs.tsv", "pso_pairs.tsv", "bf_want.tsv",
            "geo_mesh.tsv", "dual_want.tsv"};

    private String shaderInputs() throws IOException {
        List<String[]> banks = rows("guest_spirv");
        if (!banks.isEmpty()) {
            String[] c = banks.get(0);
            if (banks.size() != 1 || c.length != 5 || !c[1].matches("[0-9a-f]{32}") || !c[2].matches("[0-9a-f]{1,8}") || !c[3].matches("[1-9a-f][0-9a-f]{0,7}")
                    || !c[4].matches("[0-9a-f]{64}")) throw bad("guest_spirv");
            return "spirv:" + String.join(":", Arrays.copyOfRange(c, 1, 5));
        }
        List<String[]> vk = rows("guest_vulkan");
        if (!vk.isEmpty()) {
            if (vk.size() != 1 || vk.get(0).length != 2 || !vk.get(0)[1].matches("[0-9a-f]{32}(,[0-9a-f]{32})*")) throw bad("guest_vulkan");
            return "vulkan:" + vk.get(0)[1];
        }
        boolean noNvn = files.containsKey("vk_capture.tsv") || files.containsKey("gl_capture.tsv");
        for (String[] c : rows("shader_note")) noNvn |= String.join(" ", c).toLowerCase(Locale.ROOT).contains("no nvn shaders");
        if (!files.containsKey("shader_map.tsv") && !noNvn) return "dump:" + id;
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            for (String f : INPUT_TABLES) {
                md.update(("game/" + f + "\0").getBytes(StandardCharsets.UTF_8));
                md.update(files.containsKey(f) ? files.get(f) : "missing".getBytes(StandardCharsets.UTF_8));
                md.update((byte) 0);
            }
            // then game.py's rows (key and values stripped) of the nvn_ and shader_ keys
            for (String l : text("game.tsv").split("\r?\n")) {
                if (l.trim().isEmpty() || l.trim().startsWith("#")) continue;
                String[] c = l.split("\t", -1);
                for (int i = 0; i < c.length; i++) c[i] = c[i].trim();
                if (!c[0].startsWith("nvn_") && !c[0].startsWith("shader_")) continue;
                md.update((c[0] + "\t" + String.join("\t", Arrays.asList(c).subList(1, c.length)) + "\n").getBytes(StandardCharsets.UTF_8));
            }
            StringBuilder h = new StringBuilder();
            for (byte x : md.digest()) h.append(String.format(Locale.ROOT, "%02x", x));
            return h.substring(0, 12);
        } catch (NoSuchAlgorithmException e) { throw new IOException("no SHA-256", e); }
    }

    private String builds() throws IOException {
        Set<String> only = new LinkedHashSet<>(), known = new LinkedHashSet<>();
        for (String[] c : rows("android_builds")) only.addAll(words(c, 1));
        for (String[] c : rows("build")) known.add(c[1].trim());
        if (!known.containsAll(only)) throw bad("android_builds");
        List<String> out = new ArrayList<>();
        for (String[] c : rows("build")) {
            if (!only.isEmpty() && !only.contains(c[1].trim())) continue;
            Matcher m = Pattern.compile("\\d+").matcher(c[1]);
            out.add((m.find() ? m.group() : c[1]) + (c.length > 2 && c[2].matches("\\d+(\\.\\d+)+") ? " @" + c[2] : "") + " " + rest(c, 3));
        }
        return join(out, ";");
    }

    private List<String[]> readinessRows() {
        List<String[]> out = new ArrayList<>();
        for (String l : text("readiness.tsv").split("\r?\n")) if (!l.trim().isEmpty() && !l.startsWith("#")) out.add(l.split("\t"));
        return out;
    }

    private String readiness() {
        List<String> out = new ArrayList<>();
        for (String[] c : readinessRows())
            if (c.length >= 4 && (c[0].equals("required") || c[0].equals("degraded")))
                out.add(clean(c[0]) + "|" + clean(c[1]) + "|" + clean(c[2]) + "|" + clean(rest(c, 3)));
        return join(out, ";");
    }

    private String status() {
        for (String[] c : readinessRows()) if (c.length >= 2 && c[0].equals("status")) return c[1].trim();
        return "";
    }

    private String resolution() {
        List<String> out = new ArrayList<>();
        for (String[] c : rows("graphics_scale")) out.add(col(c, 1) + "=" + col(c, 2) + "/" + col(c, 3));
        return out.isEmpty() ? "" : "scale:" + join(out, ",");
    }

    private String romfsChecks() {
        List<String> out = new ArrayList<>();
        for (String[] c : rows("romfs_check")) if (c.length >= 4) out.add(c[1].trim() + "|" + c[2].trim() + "|" + c[3].trim().replaceAll("[\\\\\"]", " "));
        return join(out, ";");
    }

    private String options() {
        List<String> out = new ArrayList<>();
        for (String[] c : rows("option")) {
            String mode = "restart", implies = "", needs = "", group = "";
            for (String tok : words(c, 4)) {
                if (tok.equals("restart") || tok.equals("live")) mode = tok;
                else if (tok.startsWith("implies=")) implies = tok.substring(8).trim();
                else if (tok.startsWith("needs=")) needs = tok.substring(6).trim();
                else if (tok.startsWith("group=")) group = tok.substring(6).trim();
            }
            List<String> f = new ArrayList<>(Arrays.asList(col(c, 1), col(c, 2), col(c, 3), mode, implies, needs, ""));
            if (!group.isEmpty()) f.add("group=" + group);
            f.replaceAll(KitRow::clean);
            out.add(join(f, "|"));
        }
        return join(out, ";");
    }

    private String optionGroups() {
        List<String> out = new ArrayList<>();
        for (String[] c : rows("option_group")) if (c.length > 3) out.add(clean(c[1]) + "|" + clean(c[2]) + "|" + clean(c[3]));
        return join(out, ";");
    }

    private String scenes() {
        List<String> out = new ArrayList<>();
        if (has("scene_scale_palette"))
            for (String[] c : rows("scene_scale")) {
                if (c.length < 4) continue;
                String name = c[1].trim(), label = c.length > 4 ? rest(c, 4).trim() : name;
                out.add(clean(name) + "|" + clean(label.isEmpty() ? name : label) + "|" + clean(c[2]) + "|" + clean(c[3]));
            }
        for (String[] c : rows("scene_arg")) {
            if (c.length < 5) continue;
            String name = c[1].trim(), label = rest(c, 4).trim(), scale = c[2].trim();
            List<String> args = new ArrayList<>();
            for (String a : c[3].trim().split("\\s+")) args.add(a.replace("{s}", scale));
            out.add(clean(name) + "|" + clean(label.isEmpty() ? name : label) + "|" + clean(scale) + "|arg|" + clean(join(args, " ")));
        }
        return join(out, ";");
    }

    private String presets() {
        Map<String, String[]> outputs = new java.util.HashMap<>();   // window: {width, height, how it was measured}
        for (String[] c : rows("scene_output")) {
            if (c.length < 4 || !c[2].trim().matches("\\d+x\\d+")) continue;
            String[] size = c[2].trim().split("x");
            outputs.put(c[1].trim(), new String[] {size[0], size[1], c[3].trim()});
        }
        List<String> out = new ArrayList<>();
        for (String[] c : rows("res_preset")) {
            if (c.length < 4) continue;
            String name = c[1].trim(), window = c[2].trim(), t = c[3].trim(), label = c.length > 4 ? rest(c, 4).trim() : name, kind = "default", height = "0";
            String[] o = outputs.get(window);
            if (!t.equals("default")) {
                Matcher m = Pattern.compile("^(floor|fixed):(\\d+)$").matcher(t);
                if (!m.find() || !has("scene_scale_palette") || o == null) continue;
                kind = m.group(1);
                height = m.group(2);
            }
            List<String> f = new ArrayList<>(Arrays.asList(name, label.isEmpty() ? name : label, window, kind, height,
                    o != null ? o[0] : "0", o != null ? o[1] : "0", o != null ? o[2] : "open"));
            f.replaceAll(KitRow::clean);
            out.add(join(f, "|"));
        }
        return join(out, ";");
    }

    private String presetFrom() {
        List<String> ids = new ArrayList<>(), out = new ArrayList<>();
        for (String p : presets().split(";")) if (!p.isEmpty()) ids.add(p.split("\\|")[0]);
        for (String[] c : rows("res_preset_from"))
            if (c.length >= 3 && c[1].trim().matches("[A-Za-z0-9_-]+") && ids.contains(c[2].trim()) && !ids.contains(c[1].trim())) out.add(c[1].trim() + "=" + c[2].trim());
        return join(out, ";");
    }

    private String recommend() throws IOException {
        List<String> out = new ArrayList<>();
        for (String[] c : rows("recommend")) {
            List<String> w = words(c, 1);
            if (w.size() < 2 || join(w, " ").contains(";") || join(w, " ").contains("|")) throw bad("recommend");
            out.add(w.get(0) + "|" + join(w.subList(1, w.size()), " "));
        }
        return join(out, ";");
    }

    private String among(String key, String... values) throws IOException {
        if (!has(key)) return "";
        if (!Arrays.asList(values).contains(first(key))) throw bad(key);
        return first(key);
    }

    private String fpsModes() throws IOException {
        List<String[]> r = rows("fps_modes");
        if (r.isEmpty()) return "";
        String value = r.get(0).length == 2 ? r.get(0)[1].trim() : "";
        List<String> modes = Arrays.asList(value.split(",")), all = Arrays.asList("20", "30", "40", "45", "60", "90", "120");
        int before = -1;
        boolean ok = r.size() == 1 && modes.contains("60");
        for (String m : modes) { int at = all.indexOf(m); ok &= at > before; before = at; }
        if (!ok) throw bad("fps_modes");
        return value;
    }

    /** The first row's values, ' ' between them (local_play, online_play) */
    private String joined(String key) {
        List<String[]> r = rows(key);
        if (r.isEmpty()) return "";
        List<String> out = new ArrayList<>();
        for (int i = 1; i < r.get(0).length; i++) if (!r.get(0)[i].trim().isEmpty()) out.add(r.get(0)[i].trim());
        return flat(join(out, " "));
    }

    private String threadTuning() throws IOException {
        List<String> out = new ArrayList<>();
        for (String[] c : rows("android_thread_tuning")) {
            if (c.length != 3 || !c[1].matches("[A-Za-z0-9][A-Za-z0-9._ -]*") || !c[2].matches("[0-9a-f]{32}")) throw bad("android_thread_tuning");
            out.add(c[1] + "|" + c[2]);
        }
        return join(out, ";");
    }

    private void screenMode(String[] r) throws IOException {
        List<String[]> one = rows("screen_mode");
        if (one.size() > 1 || !one.isEmpty() && !Arrays.asList("free", "always", "low_ram", "default").contains(one.get(0)[1].trim())) throw bad("screen_mode");
        String[] mode = one.isEmpty() ? null : one.get(0);
        r[50] = (mode != null ? mode[1].trim().equals("free") : one("screen_mode_free")) ? "1" : "";
        String handheld = mode != null ? mode[1].trim() : first("screen_mode_handheld");
        boolean keep = handheld.equals("always") || handheld.equals("low_ram");
        if (mode == null && has("screen_mode_handheld") && !keep) throw bad("screen_mode_handheld");
        r[51] = keep ? handheld : "";
        String[] note = mode != null ? mode : has("screen_mode_note") ? rows("screen_mode_note").get(0) : null;
        List<String> out = new ArrayList<>();
        for (int i = mode != null ? 2 : 1; note != null && i < note.length; i++) if (!note[i].trim().isEmpty()) out.add(note[i].trim());
        r[52] = flat(join(out, " "));
    }
}
