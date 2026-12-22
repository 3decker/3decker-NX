package dev.peanuts.ctl;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** The app's one JSON reader and writer (dm/tools/tests/test_android_json.py); prints "ok" */
public class JsonJvmTest {
    static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    static boolean refused(String text) {
        try { Json.read(text); return false; } catch (IllegalArgumentException e) { return true; }
    }

    public static void main(String[] args) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("s", "quote \" back \\ line\n tab\t \u2028 é");
        m.put("i", 7);
        m.put("l", 5_000_000_000L);
        m.put("d", 1.5);
        m.put("t", true);
        m.put("n", null);
        m.put("a", Arrays.asList(1, "x", new ArrayList<>(), new LinkedHashMap<>()));
        Object back = Json.read(Json.write(m));
        check(back.equals(m), "round trip: " + back);
        check(new ArrayList<>(((Map<?, ?>) back).keySet()).equals(new ArrayList<>(m.keySet())), "keys in order");

        // the typed reads the updater and the cheats import use: a field of another type counts as absent
        Map<?, ?> r = (Map<?, ?>) Json.read("{\"tag_name\": \"v1.6.1\", \"draft\": false, \"prerelease\": true, \"size\": 461373440123, \"n\": 3, \"x\": \"3\"}");
        check("v1.6.1".equals(Json.str(r, "tag_name")) && Json.str(r, "size") == null && Json.str(r, "none") == null, "str");
        check(Json.bool(r, "prerelease") && !Json.bool(r, "draft") && !Json.bool(r, "x"), "bool");
        check(Json.num(r, "size") == 461373440123L && Json.num(r, "n") == 3 && Json.num(r, "x") == 0, "num");
        check(r.get("n") instanceof Integer && r.get("size") instanceof Long, "an Integer when it fits, else a Long");

        // escapes, whitespace, nesting
        check("a/b\u00e9".equals(Json.read("\"a\\/b\\u00e9\"")), "escapes");
        check(((List<?>) Json.read(" [ 1 ,\r\n 2 ] ")).size() == 2, "whitespace");
        StringBuilder deep = new StringBuilder();
        for (int k = 0; k < 65; k++) deep.append('[');
        for (int k = 0; k < 65; k++) deep.append(']');
        check(refused(deep.toString()), "deeper than 64");
        check(!refused("[[[[]]]]"), "a few levels");

        // not JSON
        for (String bad : new String[] {"", "{", "[1,", "{\"a\" 1}", "\"open", "1 2", "{1: 2}", "tru", "\"\\u12\""})
            check(refused(bad), "refused: " + bad);
        check(refused(null), "no text");
        System.out.println("ok");
    }
}
