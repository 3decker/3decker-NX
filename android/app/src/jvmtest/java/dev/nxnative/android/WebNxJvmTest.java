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

        String tag = "<script>" + WebNx.SHIM + "</script>";
        ck("inject after <head>", eq(inj("<!DOCTYPE html><html><head><title>t</title></head></html>"), "<!DOCTYPE html><html><head>" + tag + "<title>t</title></head></html>"));
        ck("inject after <HEAD lang=..>", eq(inj("<html><HEAD lang=\"en\"><meta></HEAD></html>"), "<html><HEAD lang=\"en\">" + tag + "<meta></HEAD></html>"));
        ck("inject: <header> is no head", eq(inj("<!doctype html><body><header>x</header></body>"), "<!doctype html>" + tag + "<body><header>x</header></body>"));
        ck("inject without head or doctype: first", eq(inj("<p>x</p>"), tag + "<p>x</p>"));
        ck("inject keeps UTF-8", eq(inj("<head>\u00e9\u65e5\u672c</head>"), "<head>" + tag + "\u00e9\u65e5\u672c</head>"));

        ck("shim defines nx and its parts", WebNx.SHIM.contains("window.nx = lenient(nx, '')") && WebNx.SHIM.contains("sendMessage") && WebNx.SHIM.contains("endApplet")
                && WebNx.SHIM.contains("setAssign") && WebNx.SHIM.contains("playReport") && WebNx.SHIM.contains("window." + WebNx.BRIDGE));
        ck("shim has no </script>", !WebNx.SHIM.toLowerCase().contains("</script"));
        ck("deliver quotes", eq(WebNx.deliver("appear"), "window.__nxDeliver && window.__nxDeliver(\"appear\");"));
        ck("quote escapes", eq(WebNx.quote("a\"b\\c\nd</script>\u2028"), "\"a\\\"b\\\\c\\nd\\u003c/script>\\u2028\""));
        ck("button", eq(WebNx.button("B"), "(window.__nxButton ? window.__nxButton(\"B\") : false)"));
        ck("exit reasons as the host's", WebNx.EXIT_NO_CHOICE == 0 && WebNx.EXIT_REQUESTED == 3 && WebNx.EXIT_CALLBACK_URL == 4);

        System.out.println(fails == 0 ? "ok " + checks : "failed " + fails + " of " + checks);
        if (fails != 0) System.exit(1);
    }
    private static String inj(String html) { return new String(WebNx.inject(html.getBytes(StandardCharsets.UTF_8)), StandardCharsets.UTF_8); }
}
