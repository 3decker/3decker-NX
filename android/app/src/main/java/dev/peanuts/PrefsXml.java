package dev.peanuts;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * 3DECKER-NX: the text of a settings file, in Android's own format (SharedPreferencesImpl, XmlUtils.writeMapXml), for SafePrefs. Android's reader gives nothing for a
 * file cut short; this one gives what came before the damage, and says so (whole). It also takes what Android's XML reader takes and a general one does not: control
 * characters in a text (&amp;#31;). No Android classes
 */
final class PrefsXml {
    final Map<String, Object> map = new HashMap<>();
    final boolean whole;

    private final String s;
    private int at, amp = -1;

    PrefsXml(String text) {
        s = text;
        boolean ok;
        try { file(); ok = true; } catch (RuntimeException e) { ok = false; }   // cut short, or not such a file
        whole = ok;
    }

    // ---- Reading ----

    private static final class Bad extends RuntimeException { private static final long serialVersionUID = 1; Bad(String m) { super(m, null, false, false); } }

    private String tag;                          // the one just read
    private final Map<String, String> attrs = new HashMap<>();
    private boolean end, closed;                 // </tag>; <tag ... />

    private void file() {
        next();
        if (end || !tag.equals("map")) throw new Bad("no map");
        if (closed) return;
        for (;;) {
            if (quick()) continue;
            next();
            if (end) { if (tag.equals("map")) return; throw new Bad(tag); }
            String name = attrs.get("name");
            Object v = value();
            if (v != null) map.put(name, v);
        }
    }
    /**
     * One setting as Android writes it, on a line of its own; false: not one of those, and nothing moved. Found with startsWith and indexOf, which are compiled code from
     * the first call: a letter at a time took 0.3 s for 1500 settings in a process just started, whose own code is not compiled yet
     */
    private boolean quick() {
        int b = at;
        if (b < s.length() && s.charAt(b) == '\n') b++;
        if (!s.startsWith("    <", b)) return false;
        b += 5;
        String t = s.startsWith("string name=\"", b) ? "string" : s.startsWith("boolean name=\"", b) ? "boolean" : s.startsWith("int name=\"", b) ? "int"
                : s.startsWith("long name=\"", b) ? "long" : s.startsWith("float name=\"", b) ? "float" : null;
        if (t == null) return false;
        b += t.length() + 7;
        int e = s.indexOf('"', b);
        if (e < 0) return false;
        boolean text = t.equals("string");
        String then = text ? "\">" : "\" value=\"", last = text ? "</string>" : "\" />";
        int v = e + then.length();
        if (!s.startsWith(then, e)) return false;
        int z = s.indexOf(text ? '<' : '"', v);
        if (z < 0 || !s.startsWith(last, z)) return false;
        String k = plain(b, e), o = plain(v, z);
        map.put(k, text ? o : t.equals("boolean") ? Boolean.valueOf(o) : t.equals("int") ? Integer.valueOf(o) : t.equals("long") ? Long.valueOf(o) : (Object) Float.valueOf(o));
        at = z + last.length();
        return true;
    }
    /** The value of the tag just opened, read to its end; null for null */
    private Object value() {
        String t = tag, v = attrs.get("value");
        boolean c = closed;
        Object o;
        switch (t) {
            case "string": return c ? "" : text(t);
            case "set": {
                Set<String> set = new HashSet<>();
                if (!c) for (;;) {
                    next();
                    if (end) { if (tag.equals("set")) break; throw new Bad(tag); }
                    Object one = value();
                    if (one != null && !(one instanceof String)) throw new Bad("set");
                    set.add((String) one);
                }
                return set;
            }
            case "int": o = Integer.valueOf(v); break;
            case "long": o = Long.valueOf(v); break;
            case "float": o = Float.valueOf(v); break;
            case "boolean": if (v == null) throw new Bad(t); o = Boolean.valueOf(v); break;
            case "null": o = null; break;
            default: throw new Bad(t);
        }
        if (!c) { next(); if (!end || !tag.equals(t)) throw new Bad(t); }
        return o;
    }
    private String text(String t) {
        int e = s.indexOf('<', at);
        if (e < 0) throw new Bad("cut");
        String v = plain(at, e);
        at = e;
        next();
        if (!end || !tag.equals(t)) throw new Bad(t);
        return v;
    }
    /** The next tag; the header, comments and the space between tags passed over */
    private void next() {
        for (;;) {
            while (at < s.length() && (Character.isWhitespace(s.charAt(at)) || s.charAt(at) == '\uFEFF')) at++;
            if (s.startsWith("<?", at)) at = past("?>");
            else if (s.startsWith("<!--", at)) at = past("-->");
            else break;
        }
        if (at >= s.length() || s.charAt(at) != '<') throw new Bad("no tag");
        at++;
        end = s.charAt(at) == '/';
        if (end) at++;
        closed = false;
        attrs.clear();
        tag = word();
        for (;;) {
            space();
            char c = s.charAt(at);
            if (c == '>') { at++; return; }
            if (c == '/' && s.charAt(at + 1) == '>') { at += 2; closed = true; return; }
            String k = word();
            space();
            if (s.charAt(at++) != '=') throw new Bad(k);
            space();
            char q = s.charAt(at++);
            if (q != '"' && q != '\'') throw new Bad(k);
            int e = s.indexOf(q, at);
            if (e < 0) throw new Bad("cut");
            attrs.put(k, plain(at, e));
            at = e + 1;
        }
    }
    private int past(String what) { int e = s.indexOf(what, at); if (e < 0) throw new Bad("cut"); return e + what.length(); }
    private void space() { while (Character.isWhitespace(s.charAt(at))) at++; }
    private String word() {
        int b = at;
        while (Character.isLetterOrDigit(s.charAt(at)) || "_:-.".indexOf(s.charAt(at)) >= 0) at++;
        if (b == at) throw new Bad("no name");
        return s.substring(b, at);
    }
    private String plain(int b, int e) {
        if (amp < b) { amp = s.indexOf('&', b); if (amp < 0) amp = Integer.MAX_VALUE; }   // the next one in the file, looked for once
        if (amp >= e) return s.substring(b, e);
        StringBuilder o = new StringBuilder(e - b);
        while (b < e) {
            char c = s.charAt(b);
            if (c != '&') { o.append(c); b++; continue; }
            int z = s.indexOf(';', b);
            if (z < 0 || z >= e) throw new Bad("&");
            String n = s.substring(b + 1, z);
            switch (n) {
                case "amp": o.append('&'); break;
                case "lt": o.append('<'); break;
                case "gt": o.append('>'); break;
                case "quot": o.append('"'); break;
                case "apos": o.append('\''); break;
                default:
                    if (!n.startsWith("#")) throw new Bad(n);
                    int p = n.startsWith("#x") ? Integer.parseInt(n.substring(2), 16) : Integer.parseInt(n.substring(1));
                    o.appendCodePoint(p);
            }
            b = z + 1;
        }
        return o.toString();
    }

    // ---- Writing ----

    static String text(Map<String, Object> map) {
        StringBuilder o = new StringBuilder(map.size() * 64 + 80).append("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n");
        if (map.isEmpty()) return o.append("<map />\n").toString();
        o.append("<map>\n");
        for (Map.Entry<String, Object> e : map.entrySet()) {
            Object v = e.getValue();
            String t = v instanceof String ? "string" : v instanceof Integer ? "int" : v instanceof Long ? "long" : v instanceof Float ? "float" : v instanceof Boolean ? "boolean" : "set";
            o.append("    <").append(t);
            if (e.getKey() != null) { o.append(" name=\""); esc(o, e.getKey()); o.append('"'); }
            if (t.equals("string")) { o.append('>'); esc(o, (String) v); o.append("</string>\n"); }
            else if (!t.equals("set")) o.append(" value=\"").append(v).append("\" />\n");
            else if (((Set<?>) v).isEmpty()) o.append(" />\n");
            else {
                o.append(">\n");
                for (Object one : (Set<?>) v) {
                    if (one == null) { o.append("        <null />\n"); continue; }
                    o.append("        <string>"); esc(o, (String) one); o.append("</string>\n");
                }
                o.append("    </set>\n");
            }
        }
        return o.append("</map>\n").toString();
    }
    private static void esc(StringBuilder o, String v) {
        for (int i = 0; i < v.length(); i++) {
            char c = v.charAt(i);
            if (c == '&') o.append("&amp;"); else if (c == '<') o.append("&lt;"); else if (c == '>') o.append("&gt;"); else if (c == '"') o.append("&quot;");
            else if (c < ' ') o.append("&#").append((int) c).append(';');
            else o.append(c);
        }
    }
}
