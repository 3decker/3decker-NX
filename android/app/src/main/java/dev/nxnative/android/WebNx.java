package dev.nxnative.android;

import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

/**
 * The plain part of a game's offline web page (WebApplet; the host's hle_web_session.c): where the page's files are served from, which URLs end the page, the
 * {@code window.nx} stand-in the page talks to the console through, and the file types. No Android classes, so the JVM tests (WebNxJvmTest) run it as the app does.
 *
 * <p>The page is served from {@link #ORIGIN} (a made-up host nothing on the network answers: every request under it is a file of the title's own HtmlDocument,
 * read through the host, and every other request is refused, so the page stays offline). A navigation to {@code http://localhost/...} ends the page with that URL
 * (OfflineExitReason CallbackUrlReached), the way the console's browser hands the game the page's choices.
 *
 * <p>The {@code window.nx} stand-in follows the one yuzu's Qt web applet injects (src/yuzu/applets/qt_web_browser_scripts.h, WINDOW_NX_SCRIPT: nx.addEventListener,
 * endApplet, playSystemSe, sendMessage, setCursorScrollSpeed, nx.footer.setAssign / unsetAssign / setFixed, nx.playReport.incrementCounter /
 * setCounterSetIdentifier; Copyright 2020 yuzu Emulator Project, GPL-2.0-or-later, used here under the GPL-3.0 of this app), written again for a WebView:
 * sendMessage reaches the game (the content messages of nn::web::OfflineWebSession), the game's messages reach the page's "message" listeners, a footer button
 * the page assigns runs when that controller button is pressed, and any other nx call is answered by a no-op rather than an error that would stop the page.
 */
final class WebNx {
    private WebNx() {}

    /** Where the page's files are served from; a document path follows it as it is (its query included) */
    static final String ORIGIN = "https://offline.nx/";
    private static final String HOST = "offline.nx";

    /** The URL a document path (from html-document/, with its query) is loaded from; null for one that could leave the pages */
    static String pageUrl(String doc) {
        if (doc == null || doc.isEmpty() || doc.startsWith("/") || doc.contains("\\") || doc.contains("://")) return null;
        String path = doc; int q = cut(doc);
        if (q >= 0) path = doc.substring(0, q);
        return pathOk(path) ? ORIGIN + doc : null;
    }
    private static int cut(String s) { int q = s.indexOf('?'), h = s.indexOf('#'); return q < 0 ? h : h < 0 ? q : Math.min(q, h); }

    /** The file a URL asks for (from html-document/, decoded, its query cut), null when it is not one of the page's files */
    static String relPath(String url) {
        if (url == null) return null;
        URI u;
        try { u = new URI(url); } catch (Exception e) { return null; }
        if (!"https".equalsIgnoreCase(u.getScheme()) || !HOST.equalsIgnoreCase(u.getHost()) || u.getPort() != -1) return null;
        String p = u.getPath();   // decoded
        if (p == null || !p.startsWith("/")) return null;
        p = p.substring(1);
        return pathOk(p) ? p : null;
    }

    /** A path of plain names: no empty, "." or ".." part, no backslash, not a folder */
    static boolean pathOk(String p) {
        if (p == null || p.isEmpty() || p.startsWith("/") || p.endsWith("/") || p.indexOf('\\') >= 0 || p.indexOf('\0') >= 0) return false;
        for (String s : p.split("/", -1)) if (s.isEmpty() || s.equals(".") || s.equals("..") || s.length() > 0x300) return false;
        return true;
    }

    /** A URL that ends the page and goes back to the game with it (the console's callback URL: http://localhost/ and anything under it) */
    static boolean isCallback(String url) {
        if (url == null) return false;
        URI u;
        try { u = new URI(url); } catch (Exception e) { return false; }
        return "http".equalsIgnoreCase(u.getScheme()) && "localhost".equalsIgnoreCase(u.getHost()) && (u.getPort() == -1 || u.getPort() == 80);
    }

    /** A file's type by its extension, for the WebView */
    static String mime(String path) {
        String p = path == null ? "" : path.toLowerCase(Locale.ROOT); int dot = p.lastIndexOf('.');
        switch (dot < 0 ? "" : p.substring(dot + 1)) {
            case "html": case "htm": return "text/html";
            case "css": return "text/css";
            case "js": return "application/javascript";
            case "json": return "application/json";
            case "png": return "image/png";
            case "jpg": case "jpeg": return "image/jpeg";
            case "gif": return "image/gif";
            case "webp": return "image/webp";
            case "svg": return "image/svg+xml";
            case "bmp": return "image/bmp";
            case "ico": return "image/x-icon";
            case "woff": return "font/woff";
            case "woff2": return "font/woff2";
            case "ttf": return "font/ttf";
            case "otf": return "font/otf";
            case "mp3": return "audio/mpeg";
            case "ogg": return "audio/ogg";
            case "wav": return "audio/wav";
            case "mp4": return "video/mp4";
            case "webm": return "video/webm";
            case "txt": return "text/plain";
            case "xml": return "application/xml";
            default: return "application/octet-stream";
        }
    }
    static boolean isText(String mime) { return mime.startsWith("text/") || mime.equals("application/javascript") || mime.equals("application/json") || mime.equals("application/xml") || mime.equals("image/svg+xml"); }

    /** The name of the launcher's bridge object in the page (WebApplet's addJavascriptInterface): sendMessage(String), endApplet(), log(String) */
    static final String BRIDGE = "__nxHost";

    /** The window.nx stand-in, run before the page's own scripts (inject) */
    static final String SHIM = String.join("\n",
        "(function () {",
        "  if (window.nx && window.nx.__tdx) return;",
        "  var host = window." + BRIDGE + ";",
        "  function log(s) { try { if (host) host.log(String(s)); } catch (e) {} }",
        "  var listeners = {}, keys = {};",
        "  function noop(path) { return function () { log('nx.' + path + ' (not on this console)'); }; }",
        "  function lenient(obj, path) {",   // an nx call the stand-in does not know is a no-op, not an error that stops the page's script
        "    if (typeof Proxy !== 'function') return obj;",
        "    return new Proxy(obj, { get: function (t, k) { if (k in t || typeof k !== 'string' || k === 'then') return t[k]; return noop(path + k); } });",
        "  }",
        "  window.__nxDeliver = function (data) {",   // a message from the game
        "    var ev = { type: 'message', data: data };",
        "    var l = (listeners.message || []).slice();",
        "    for (var i = 0; i < l.length; i++) { try { l[i].call(window.nx, ev); } catch (e) { log('message listener: ' + e); } }",
        "    if (!l.length) { try { window.dispatchEvent(new MessageEvent('message', { data: data })); } catch (e) { log('message: ' + e); } }",
        "  };",
        "  window.__nxButton = function (k) {",   // a controller button the page assigned (nx.footer.setAssign): true when it ran
        "    var f = keys[k]; if (typeof f !== 'function') return false;",
        "    try { f(); } catch (e) { log('footer ' + k + ': ' + e); }",
        "    return true;",
        "  };",
        "  var footer = {",
        "    setAssign: function (k, label, f, opt) { keys[String(k).toUpperCase()] = f; },",
        "    unsetAssign: function (k) { delete keys[String(k).toUpperCase()]; },",
        "    setFixed: function () {}, setDefaultAssign: function () {}",
        "  };",
        "  var playReport = { incrementCounter: function () {}, setCounterSetIdentifier: function () {}, set: function () {}, setKeyValue: function () {} };",
        "  var nx = {",
        "    __tdx: true,",
        "    addEventListener: function (t, f) { (listeners[t] = listeners[t] || []).push(f); },",
        "    removeEventListener: function (t, f) { var l = listeners[t] || []; var i = l.indexOf(f); if (i >= 0) l.splice(i, 1); },",
        "    sendMessage: function (m) { if (host) host.sendMessage(String(m)); return true; },",
        "    endApplet: function () { if (host) host.endApplet(); },",
        "    playSystemSe: function () {}, setCursorScrollSpeed: function () {},",
        "    footer: lenient(footer, 'footer.'), playReport: lenient(playReport, 'playReport.')",
        "  };",
        "  window.nx = lenient(nx, '');",
        "})();");

    /** An HTML file with the stand-in first: after the head tag when there is one, else before everything (as UTF-8) */
    static byte[] inject(byte[] html) {
        String s = new String(html, StandardCharsets.UTF_8), tag = "<script>" + SHIM + "</script>";
        int at = 0, h = find(s, "<head", true);
        if (h >= 0) { int e = s.indexOf('>', h); if (e >= 0) at = e + 1; }
        else { int d = find(s, "<!doctype", false); if (d >= 0) { int e = s.indexOf('>', d); if (e >= 0) at = e + 1; } }
        ByteArrayOutputStream o = new ByteArrayOutputStream(html.length + tag.length() + 16);
        byte[] a = s.substring(0, at).getBytes(StandardCharsets.UTF_8), t = tag.getBytes(StandardCharsets.UTF_8), b = s.substring(at).getBytes(StandardCharsets.UTF_8);
        o.write(a, 0, a.length); o.write(t, 0, t.length); o.write(b, 0, b.length);
        return o.toByteArray();
    }

    // The first place of a tag's start (case ignored); tagName: the name must end there (<head>, <head lang=..>, not <header>)
    private static int find(String s, String what, boolean tagName) {
        for (int i = 0; i + what.length() <= s.length(); i++) {
            if (!s.regionMatches(true, i, what, 0, what.length())) continue;
            int j = i + what.length();
            if (!tagName || j >= s.length() || !Character.isLetterOrDigit(s.charAt(j))) return i;
        }
        return -1;
    }

    /** The script that hands the page one message from the game */
    static String deliver(String msg) { return "window.__nxDeliver && window.__nxDeliver(" + quote(msg) + ");"; }
    /** The script that runs the page's footer button k (A, B, X, Y, L, R): its value is true when the page had one */
    static String button(String k) { return "(window.__nxButton ? window.__nxButton(" + quote(k) + ") : false)"; }

    /** A string as a JavaScript string literal (JSON's escapes, and the two line separators JavaScript does not take raw in older engines) */
    static String quote(String s) {
        StringBuilder b = new StringBuilder(s.length() + 2).append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': b.append("\\\""); break;
                case '\\': b.append("\\\\"); break;
                case '\n': b.append("\\n"); break;
                case '\r': b.append("\\r"); break;
                case '\t': b.append("\\t"); break;
                case '<': b.append("\\u003c"); break;   // never "</script>" in a script
                default:
                    if (c < 0x20 || c == 0x2028 || c == 0x2029) b.append(String.format(Locale.ROOT, "\\u%04x", (int) c)); else b.append(c);
            }
        }
        return b.append('"').toString();
    }

    /** OfflineExitReason values the host passes on (hle_web_session.c): 0 = the page closed without a choice (the host answers as it would without a page) */
    static final int EXIT_NO_CHOICE = 0, EXIT_REQUESTED = 3, EXIT_CALLBACK_URL = 4;
}
