package dev.nxnative.android;

import java.nio.charset.StandardCharsets;

/**
 * WebNx on the JVM, driven by dm/tools/tests/test_android_web_page.py: every check runs, a failed one prints "FAIL ..." and the run ends with exit 1; the last line
 * is "ok &lt;checks&gt;".
 */
public final class WebNxJvmTest {
    private static int checks, fails;
    private static void ck(String what, boolean ok) { checks++; if (!ok) { fails++; System.out.println("FAIL " + what); } }
    private static boolean eq(String a, String b) { return a == null ? b == null : a.equals(b); }

    public static void main(String[] a) {
        String doc = "launcher_pause_menu.htdocs/html/USen/index.html?game=sunshine&camera_h=normal&camera_v=reverse";
        ck("pageUrl keeps the query", eq(WebNx.pageUrl(doc), "https://offline.nx/" + doc));
        ck("pageUrl refuses ..", WebNx.pageUrl("a.htdocs/../../x.html") == null);
        ck("pageUrl refuses an absolute path", WebNx.pageUrl("/a.htdocs/index.html") == null);
        ck("pageUrl refuses another site", WebNx.pageUrl("http://example.com/a.html") == null);
        ck("pageUrl refuses empty", WebNx.pageUrl("") == null && WebNx.pageUrl(null) == null);

        ck("relPath of the page", eq(WebNx.relPath("https://offline.nx/" + doc), "launcher_pause_menu.htdocs/html/USen/index.html"));
        ck("relPath of a relative file, resolved by the WebView", eq(WebNx.relPath("https://offline.nx/launcher_pause_menu.htdocs/css/menu.css"), "launcher_pause_menu.htdocs/css/menu.css"));
        ck("relPath decodes", eq(WebNx.relPath("https://offline.nx/a.htdocs/img/a%20b.png"), "a.htdocs/img/a b.png"));
        ck("relPath cuts the fragment", eq(WebNx.relPath("https://offline.nx/a.htdocs/i.html#top"), "a.htdocs/i.html"));
        ck("relPath refuses an encoded ..", WebNx.relPath("https://offline.nx/a.htdocs/%2e%2e/%2e%2e/x") == null);
        ck("relPath refuses another host", WebNx.relPath("https://example.com/a.htdocs/i.html") == null);
        ck("relPath refuses http", WebNx.relPath("http://offline.nx/a.htdocs/i.html") == null);
        ck("relPath refuses a port", WebNx.relPath("https://offline.nx:8080/a.htdocs/i.html") == null);
        ck("relPath refuses a folder", WebNx.relPath("https://offline.nx/a.htdocs/") == null && WebNx.relPath("https://offline.nx/") == null);
        ck("relPath refuses a file: URL", WebNx.relPath("file:///data/x") == null);

        ck("callback: the launcher return", WebNx.isCallback("http://localhost/return_to_launcher"));
        ck("callback: the settings query", WebNx.isCallback("http://localhost/?camera_h=reverse&camera_v=normal"));
        ck("callback: bare", WebNx.isCallback("http://localhost/") && WebNx.isCallback("http://localhost"));
        ck("callback: not https", !WebNx.isCallback("https://localhost/"));
        ck("callback: not another host", !WebNx.isCallback("http://localhost.example.com/") && !WebNx.isCallback("http://example.com/localhost/"));
        ck("callback: not the page", !WebNx.isCallback("https://offline.nx/a.htdocs/i.html"));
        ck("callback: not another port", !WebNx.isCallback("http://localhost:8080/"));

        ck("mime html", eq(WebNx.mime("a/index.HTML"), "text/html"));
        ck("mime css js png", eq(WebNx.mime("x.css"), "text/css") && eq(WebNx.mime("x.js"), "application/javascript") && eq(WebNx.mime("x.png"), "image/png"));
        ck("mime unknown", eq(WebNx.mime("x.bin"), "application/octet-stream") && eq(WebNx.mime("noext"), "application/octet-stream"));
        ck("text types", WebNx.isText("text/css") && WebNx.isText("application/javascript") && !WebNx.isText("image/png"));

        String tag = "<script>" + WebNx.SHIM + "</script>" + WebNx.FONT_CSS, vp = WebNx.VIEWPORT;
        ck("inject after <head>, the viewport last in it", eq(inj("<!DOCTYPE html><html><head><title>t</title></head></html>"), "<!DOCTYPE html><html><head>" + tag + "<title>t</title>" + vp + "</head></html>"));
        ck("inject after <HEAD lang=..>", eq(inj("<html><HEAD lang=\"en\"><meta></HEAD></html>"), "<html><HEAD lang=\"en\">" + tag + "<meta>" + vp + "</HEAD></html>"));
        ck("inject: <header> is no head", eq(inj("<!doctype html><body><header>x</header></body>"), "<!doctype html>" + tag + vp + "<body><header>x</header></body>"));
        ck("inject without head or doctype: first", eq(inj("<p>x</p>"), tag + vp + "<p>x</p>"));
        ck("inject keeps UTF-8", eq(inj("<head>\u00e9\u65e5\u672c</head>"), "<head>" + tag + "\u00e9\u65e5\u672c" + vp + "</head>"));
        String plain = new String(WebNx.inject("<head></head>".getBytes(StandardCharsets.UTF_8), true), StandardCharsets.UTF_8);
        ck("inject a page the game waits for: PLAIN after the stand-in", eq(plain, "<head><script>" + WebNx.SHIM + "\n" + WebNx.PLAIN + "</script>" + WebNx.FONT_CSS + vp + "</head>"));
        ck("inject: a page the game wants without the footer", new String(WebNx.inject("<head></head>".getBytes(StandardCharsets.UTF_8), true, false), StandardCharsets.UTF_8).contains("window.__nxNoFooter = true;\n" + WebNx.PLAIN));
        String how = "clear\nnofooter\ncallback http://game.nx/end";
        ck("how the game wants its page", WebNx.says(how, "clear") && WebNx.says(how, "nofooter") && !WebNx.says(how, "footer") && !WebNx.says("", "clear") && !WebNx.says(null, "clear")
                && eq(WebNx.callback(how), "http://game.nx/end") && eq(WebNx.callback(""), "") && eq(WebNx.callback(null), ""));
        ck("the game's own callback URL ends its page", WebNx.isCallback("http://game.nx/end?game=1", "http://game.nx/end") && WebNx.isCallback("http://localhost/x", "http://game.nx/end")
                && WebNx.isCallback("http://localhost/x", "") && !WebNx.isCallback("http://game.nx/end", "") && !WebNx.isCallback("http://game.nx/end", null)
                && !WebNx.isCallback("https://offline.nx/a.html", "https://offline.nx/") && !WebNx.isCallback("anything", "a"));
        ck("inject: a session's page has no PLAIN", !inj("<head></head>").contains(WebNx.PLAIN));
        ck("plain has no </script>", !WebNx.PLAIN.toLowerCase().contains("</script"));
        ck("plain: taps are the browser's", WebNx.PLAIN.contains("window.__nxPlain = true") && WebNx.SHIM.contains("window.__nxPlain ? null : item(e.target)") && WebNx.SHIM.contains("!window.__nxPlain && item(e.target)"));
        ck("viewport: the console's 1280 across", eq(vp, "<meta name=\"viewport\" content=\"width=1280,user-scalable=no\">"));
        ck("font: the private-use button icons from the served font", WebNx.FONT_CSS.contains("url('/__nx/nintendo_ext.ttf')") && WebNx.FONT_CSS.contains("unicode-range:U+E000-E1FF")
                && eq(WebNx.relPath("https://offline.nx/" + WebNx.FONT_PATH), WebNx.FONT_PATH));

        String page = "launcher_pause_menu.htdocs/html/es/index.html";
        ck("site root: the page's .htdocs folder", eq(WebNx.siteRoot(page), "launcher_pause_menu.htdocs"));
        ck("site root: none outside one", WebNx.siteRoot("html/es/index.html") == null && WebNx.siteRoot("index.html") == null && WebNx.siteRoot(null) == null);
        ck("under root: css's ../../img/ (resolved to /img/)", eq(WebNx.underRoot(WebNx.relPath("https://offline.nx/img/basic_sunshine.png"), "launcher_pause_menu.htdocs"),
                "launcher_pause_menu.htdocs/img/basic_sunshine.png"));
        ck("under root: a file already under it has no other place", WebNx.underRoot("launcher_pause_menu.htdocs/img/a.png", "launcher_pause_menu.htdocs") == null);
        ck("under root: no root, no other place", WebNx.underRoot("img/a.png", null) == null);
        ck("under root: still no way out", WebNx.relPath("https://offline.nx/%2e%2e/img/a.png") == null);

        ck("shim defines nx and its parts", WebNx.SHIM.contains("window.nx = lenient(nx, '')") && WebNx.SHIM.contains("sendMessage") && WebNx.SHIM.contains("endApplet")
                && WebNx.SHIM.contains("setAssign") && WebNx.SHIM.contains("playReport") && WebNx.SHIM.contains("window." + WebNx.BRIDGE));
        ck("shim has no </script>", !WebNx.SHIM.toLowerCase().contains("</script"));
        ck("deliver quotes", eq(WebNx.deliver("appear"), "window.__nxDeliver && window.__nxDeliver(\"appear\");"));
        ck("quote escapes", eq(WebNx.quote("a\"b\\c\nd</script>\u2028"), "\"a\\\"b\\\\c\\nd\\u003c/script>\\u2028\""));
        ck("exit reasons as the host's", WebNx.EXIT_NO_CHOICE == 0 && WebNx.EXIT_BACK == 2 && WebNx.EXIT_REQUESTED == 3 && WebNx.EXIT_CALLBACK_URL == 4 && WebNx.EXIT_WINDOW_CLOSED == 5);

        // The controller the page reads (Super Mario 3D All-Stars' pause menu: pad 0's buttons B 0, A 1, Y 2, X 3, - 8, + 9; A as key 32, the D-pad as 37..40)
        ck("shim: pad 0 in the console's order", WebNx.SHIM.contains("B: 0, A: 1, Y: 2, X: 3") && WebNx.SHIM.contains("MINUS: 8, PLUS: 9") && WebNx.SHIM.contains("'getGamepads'"));
        ck("shim: A is key 32, the D-pad 37..40", WebNx.SHIM.contains("A: 32, LEFT: 37, UP: 38, RIGHT: 39, DOWN: 40"));
        ck("shim: a tap moves the page's cursor, then chooses", WebNx.SHIM.contains("addEventListener('click'") && WebNx.SHIM.contains("walkTo(t)") && WebNx.SHIM.contains("addEventListener('mousedown'"));
        ck("shim: an item with normal / reverse switches with Right", WebNx.SHIM.contains("[id$=\"_normal\"],[id$=\"_reverse\"]') ? 'RIGHT' : 'A'"));
        ck("shim: Back is the page's B", WebNx.SHIM.contains("window.__nxBack = function") && eq(WebNx.BACK, "(window.__nxBack ? window.__nxBack() : false)"));
        ck("pad script", eq(WebNx.pad("A", true), "window.__nxPad && window.__nxPad(\"A\", true);"));
        ck("pad names in ControlsDoc.PRESS's order", WebNx.PAD_NAMES.length == 16 && eq(WebNx.PAD_NAMES[0], "A") && eq(WebNx.PAD_NAMES[WebNx.BIT_B], "B")
                && eq(WebNx.PAD_NAMES[10], "PLUS") && eq(WebNx.PAD_NAMES[11], "MINUS") && eq(WebNx.PAD_NAMES[WebNx.BIT_LEFT], "LEFT") && eq(WebNx.PAD_NAMES[WebNx.BIT_UP], "UP")
                && eq(WebNx.PAD_NAMES[WebNx.BIT_RIGHT], "RIGHT") && eq(WebNx.PAD_NAMES[WebNx.BIT_DOWN], "DOWN"));
        ck("edges: none", WebNx.padEdges(5, 5) == null);
        ck("edges: A down", eq(WebNx.padEdges(0, 1), WebNx.pad("A", true)));
        ck("edges: let go first, then press", eq(WebNx.padEdges(1L << WebNx.BIT_UP, 1L << WebNx.BIT_DOWN), WebNx.pad("UP", false) + WebNx.pad("DOWN", true)));
        ck("edges: B is Back, not a pad press", WebNx.padEdges(0, 1L << WebNx.BIT_B) == null);
        ck("stick: right and up", WebNx.stickBits(0.9f, 0.8f) == (1L << WebNx.BIT_RIGHT | 1L << WebNx.BIT_UP));
        ck("stick: left and down", WebNx.stickBits(-0.9f, -0.8f) == (1L << WebNx.BIT_LEFT | 1L << WebNx.BIT_DOWN));
        ck("stick: the middle", WebNx.stickBits(0.3f, -0.4f) == 0);
        int[] f = WebNx.fit(0f, 557.6f, 1856f, 1044.2f);
        ck("fit: the picture's place and size in whole pixels", f != null && f[0] == 0 && f[1] == 558 && f[2] == 1856 && f[3] == 1044);
        ck("fit: no picture", WebNx.fit(0, 0, 0, 0) == null && WebNx.fit(0, 0, 100, 1) == null);
        float[] m = WebNx.middle(1856, 2160);
        ck("middle: a portrait screen, 16:9 across it", m != null && m[0] == 0 && m[2] == 1856 && m[3] == 1044 && m[1] == 558);
        float[] l = WebNx.middle(2376, 1080);
        ck("middle: a wide screen, 16:9 up it", l != null && l[3] == 1080 && l[2] == 1920 && l[0] == 228 && l[1] == 0);

        System.out.println(fails == 0 ? "ok " + checks : "failed " + fails + " of " + checks);
        if (fails != 0) System.exit(1);
    }
    private static String inj(String html) { return new String(WebNx.inject(html.getBytes(StandardCharsets.UTF_8)), StandardCharsets.UTF_8); }
}
