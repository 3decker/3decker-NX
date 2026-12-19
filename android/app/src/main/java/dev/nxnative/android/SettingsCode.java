package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 3DECKER-NX: a game's performance settings as one short code a player can share, import, or send in a report (the reports' settings_code line, from which
 * the weekly summary picks what works for others: CommunitySettings). Only the settings that are about how the game runs (KEYS, and the profile's options
 * opt_*), each with the one type the app reads it as, so a code from anywhere can never put a value of the wrong type in (a crash at the next read) or touch
 * anything else (driver, cheats, controls, folders). The code: "3DNX1." + base64url("&lt;title ID&gt;|key=value;…"). No Android classes: the JVM test drives it
 */
final class SettingsCode {
    private SettingsCode() {}

    static final String PREFIX = "3DNX1.";
    /** The settings a code carries and the type each is read as: i int, b boolean, f float, s short word */
    static final Map<String, Character> KEYS = new LinkedHashMap<>();
    static {
        KEYS.put("fps_cap", 'i'); KEYS.put("res_scale", 'i'); KEYS.put("console_mode", 'i'); KEYS.put("drs2", 'i');
        KEYS.put("ndsr_choice2", 'i'); KEYS.put("ndsr_sharp", 'f'); KEYS.put("gsr2_clarity", 'i'); KEYS.put("dlss_sharp", 'i'); KEYS.put("dlss_mode", 'i');
        KEYS.put("scene_res", 's'); KEYS.put("res_preset", 's');
        KEYS.put("ram_saver", 'b'); KEYS.put("decouple", 'b'); KEYS.put("hold60", 'b'); KEYS.put("full_vegetation", 'b');
    }

    static Character type(String key) {
        if (key.startsWith("opt_") && key.matches("opt_[A-Za-z0-9_]{1,60}")) return 'b';
        return KEYS.get(key);
    }

    /** A game's own values (the prefs' "key@titleId" entries) as a code; null when the game has none of its own */
    static String encode(String titleId, Map<String, ?> prefs) {
        StringBuilder b = new StringBuilder();
        String tail = "@" + titleId;
        for (Map.Entry<String, ?> e : new java.util.TreeMap<>(prefs).entrySet()) {
            String k = e.getKey();
            if (!k.endsWith(tail)) continue;
            String key = k.substring(0, k.length() - tail.length());
            Character t = type(key);
            Object v = e.getValue();
            if (t == null || !fits(t, v)) continue;
            if (b.length() > 0) b.append(';');
            b.append(key).append('=').append(v);
        }
        if (b.length() == 0) return null;
        return PREFIX + java.util.Base64.getUrlEncoder().withoutPadding().encodeToString((titleId + "|" + b).getBytes(StandardCharsets.UTF_8));
    }

    private static boolean fits(char t, Object v) {
        switch (t) {
            case 'i': return v instanceof Integer;
            case 'b': return v instanceof Boolean;
            case 'f': return v instanceof Float;
            default: return v instanceof String && ((String) v).matches("[A-Za-z0-9._:-]{1,40}");
        }
    }

    static final class Parsed {
        final String titleId;
        final Map<String, Object> values;
        Parsed(String titleId, Map<String, Object> values) { this.titleId = titleId; this.values = values; }
    }

    /** A code read back, each value checked and typed; null when it is not a valid code */
    static Parsed decode(String code) {
        if (code == null) return null;
        code = code.trim();
        int at = code.indexOf(PREFIX);
        if (at < 0) return null;
        String body = code.substring(at + PREFIX.length()).split("\\s")[0];
        if (body.isEmpty() || body.length() > 2000) return null;
        String text;
        try { text = new String(java.util.Base64.getUrlDecoder().decode(body), StandardCharsets.UTF_8); } catch (IllegalArgumentException e) { return null; }
        int bar = text.indexOf('|');
        if (bar != 16) return null;
        String id = text.substring(0, 16).toUpperCase(java.util.Locale.ROOT);
        if (!id.matches("[0-9A-F]{16}")) return null;
        Map<String, Object> out = new LinkedHashMap<>();
        for (String kv : text.substring(17).split(";")) {
            int eq = kv.indexOf('=');
            if (eq <= 0) return null;
            String k = kv.substring(0, eq), v = kv.substring(eq + 1);
            Character t = type(k);
            if (t == null) return null;
            try {
                switch (t) {
                    case 'i': { int n = Integer.parseInt(v); if (n < -1000 || n > 100_000) return null; out.put(k, n); break; }
                    case 'b': if (!v.equals("true") && !v.equals("false")) return null; out.put(k, Boolean.parseBoolean(v)); break;
                    case 'f': { float f = Float.parseFloat(v); if (!(f >= 0 && f <= 10)) return null; out.put(k, f); break; }
                    default: if (!v.matches("[A-Za-z0-9._:-]{1,40}")) return null; out.put(k, v);
                }
            } catch (NumberFormatException e) { return null; }
        }
        return out.isEmpty() ? null : new Parsed(id, out);
    }

    /** The values as lines for the player ("fps_cap = 30") */
    static String describe(Parsed p) {
        StringBuilder b = new StringBuilder();
        for (Map.Entry<String, Object> e : p.values.entrySet()) b.append(e.getKey()).append(" = ").append(e.getValue()).append('\n');
        return b.toString().trim();
    }
}
