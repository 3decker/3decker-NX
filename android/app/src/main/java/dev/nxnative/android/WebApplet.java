package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.graphics.Color;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * A game's offline web page (nn::web::OfflineWebSession; the host's hle_web_session.c through nxlaunch.c): Super Mario 3D All-Stars' pause menus are pages of the
 * title's HtmlDocument, which the importer keeps in the .nup. The host hands the page here when the game starts it (hidden, as the console loads it in the
 * background), shows it when the game calls Appear, passes the game's messages to it and takes its own (WebNx's window.nx stand-in), and ends it when it goes to
 * http://localhost/... (its choices, as the console's callback URL), on nx.endApplet or Back with nothing of the page's to do (no choice: the game keeps its
 * settings), or when the game asks it to end. A WebView over the game's picture (GameActivity.picture; its viewport the console browser's 1280 CSS pixels wide: WebNx.VIEWPORT),
 * under the in-game panel. While it shows, the controller and the on-screen controls are the page's controller (WebNx's navigator.getGamepads stand-in, A and the
 * D-pad also as the keys the console's browser gives: WebNx.SHIM), Back and B are the page's B, and a tap on an item moves the page's cursor there and chooses it.
 * A touch on an on-screen control goes to the controls under the page, not to the page.
 *
 * <p>The page loads only its own files, read from the host (Native.webRead): any other address is refused. When it cannot load or the game's screen goes, the host
 * is told (Native.webEvent kind 2) and answers the game on its own, so the game never waits on a page that is not there.
 */
final class WebApplet {
    private WebApplet() {}

    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final int BACK_WAIT_MS = 3000;   // how long a page the game waits for may take to say whether Back was its own
    static final int LOAD = 0, APPEAR = 1, SEND = 2, EXIT = 3, CLOSE = 4, PAGE = 5;   // front.h FRONT_WEB_*

    private static volatile GameActivity screen;   // set on the UI thread, read by op too
    private static Page page;             // UI thread: the session's page, null when none

    private static final class Page {
        final String url; WebView view; boolean loaded, shown, ended;
        final boolean plain, clear;                        // a page the game waits for (WebNx.PLAIN); over the game's picture, not on white
        final boolean footer; final String callback;       // the console's footer under it; the callback URL the game gave ("": http://localhost/ only)
        final List<String> pending = new ArrayList<>();   // the game's messages before the page loaded
        boolean noFontSaid;
        long padBits;                                      // a real controller's buttons held, as WebNx.PAD_NAMES bits (its stick and hat as the D-pad)
        Page(String url, boolean plain, String how) {
            this.url = url; this.plain = plain; clear = !plain || WebNx.says(how, "clear"); footer = !WebNx.says(how, "nofooter"); callback = WebNx.callback(how);
        }
    }

    /** Called by nxlaunch.c on a thread of its own (front.h front_web): 1 taken, -1 refused. Never waits on the page */
    static int op(int op, byte[] a, byte[] b) {
        String sa = a == null ? null : new String(a, StandardCharsets.UTF_8);
        if (op == LOAD || op == PAGE) {
            String url = WebNx.pageUrl(sa);
            if (url == null) { Native.note("[RED] web page: the document path cannot be served: " + sa); return -1; }
            if (screen == null) return -1;
            String how = b == null || op != PAGE ? "" : new String(b, StandardCharsets.UTF_8);
            if (op == PAGE) UI.post(() -> { load(url, true, how); appear(); }); else UI.post(() -> load(url, false, how));
            return 1;
        }
        switch (op) {
            case APPEAR: UI.post(WebApplet::appear); return 1;
            case SEND: if (sa != null) UI.post(() -> send(sa)); return 1;
            case EXIT: UI.post(() -> { Page p = page; if (p != null) end(p, WebNx.EXIT_REQUESTED, ""); }); return 1;
            case CLOSE: UI.post(WebApplet::close); return 1;
            default: return -1;
        }
    }

    // ---- the page's life (UI thread) ----
    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    private static void load(String url, boolean plain, String how) {
        close();
        GameActivity a = screen;
        if (a == null || a.isFinishing() || a.isDestroyed()) { failed(null, "no game screen"); return; }
        Page p = new Page(url, plain, how);
        WebView w;
        try { w = new PageView(a); }
        catch (Throwable t) { failed(null, "no WebView on this device: " + t); return; }   // the system WebView missing or being updated
        p.view = w; page = p;
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setSupportZoom(false);
        s.setUseWideViewPort(true);   // the page's viewport (WebNx.VIEWPORT, 1280 CSS pixels) fitted to the view's width
        s.setLoadWithOverviewMode(true);
        s.setTextZoom(100);           // the phone's font size does not resize a page made for 1280x720
        w.setBackgroundColor(!plain ? Color.TRANSPARENT : p.clear ? 0xC0101010 : Color.WHITE);
        w.setVerticalScrollBarEnabled(plain); w.setHorizontalScrollBarEnabled(false);
        w.setOverScrollMode(View.OVER_SCROLL_NEVER);
        w.addJavascriptInterface(new Bridge(p), WebNx.BRIDGE);
        w.setWebViewClient(new Client(p));
        w.setVisibility(View.INVISIBLE);   // loads and runs, not shown (the console's hidden boot mode)
        w.setFocusable(false); w.setFocusableInTouchMode(false);
        place(a, w);
        Native.note("web page: loading " + url);
        w.loadUrl(url);
    }
    private static void place(GameActivity a, WebView w) {
        FrameLayout root = a.rootView(); if (root == null) return;
        ViewGroup old = (ViewGroup) w.getParent(); if (old != null) old.removeView(w);
        int at = a.panelView() != null ? root.indexOfChild(a.panelView()) : -1;   // under the in-game panel, over the on-screen controls
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(1, 1, Gravity.TOP | Gravity.LEFT);   // fit: the picture's place and size
        if (at >= 0) root.addView(w, at, lp); else root.addView(w, lp);
        fit(a, w);
        root.post(() -> { Page p = page; if (p != null && p.view == w && screen == a) fit(a, w); });   // once the screen has its size
    }
    /** The page over the game's picture (GameActivity.picture, in the root's pixels; the middle 16:9 without it): the view's place and size, no scaling */
    private static void fit(GameActivity a, WebView w) {
        FrameLayout root = a.rootView(); if (root == null || w.getParent() != root) return;
        float[] pic = a.picture();
        if (pic == null || !(pic[2] > 1 && pic[3] > 1)) pic = WebNx.middle(root.getWidth(), root.getHeight());
        if (pic == null) return;
        int[] f = WebNx.fit(pic[0], pic[1], pic[2], pic[3]);
        if (f == null) return;
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) w.getLayoutParams();
        if (lp.leftMargin == f[0] && lp.topMargin == f[1] && lp.width == f[2] && lp.height == f[3]) return;
        lp.leftMargin = f[0]; lp.topMargin = f[1]; lp.width = f[2]; lp.height = f[3]; lp.gravity = Gravity.TOP | Gravity.LEFT;
        w.setLayoutParams(lp);
        Native.note("web page: on the picture at " + f[0] + "," + f[1] + " " + f[2] + "x" + f[3] + " (screen " + root.getWidth() + "x" + root.getHeight() + ")");
    }
    /** The game's picture moved (the game's view or the on-screen controls laid out again: a fold, a rotation, Zoom to fill); after the layout pass */
    static void refit() {
        UI.post(() -> { Page p = page; GameActivity a = screen; if (p != null && p.view != null && a != null) fit(a, p.view); });
    }

    /** The page's WebView: a touch that starts on an on-screen control is the controls' (it goes on to the views under the page) */
    private static final class PageView extends WebView {
        PageView(GameActivity a) { super(a); }
        @Override public boolean dispatchTouchEvent(MotionEvent e) {
            if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                GameActivity a = screen; TouchControls tc = a == null ? null : a.touchControls();
                float x = getLeft() + getTranslationX() + e.getX() * getScaleX(), y = getTop() + getTranslationY() + e.getY() * getScaleY();   // pivot 0: the screen's pixels
                if (tc != null && tc.controlAt(x - tc.getLeft(), y - tc.getTop())) return false;
            }
            return super.dispatchTouchEvent(e);
        }
    }
    private static void appear() {
        Page p = page;
        if (p == null || p.ended || p.view == null) return;
        p.shown = true;
        p.view.setVisibility(View.VISIBLE);
        p.view.setFocusable(true); p.view.setFocusableInTouchMode(true);
        p.view.requestFocus();
        Native.note("web page: shown");
    }
    private static void send(String msg) {
        Page p = page;
        if (p == null || p.ended) return;
        if (!p.loaded) { p.pending.add(msg); return; }
        p.view.evaluateJavascript(WebNx.deliver(msg), null);
    }
    /** The page ends: hidden, and the host told (reason WebNx.EXIT_*, its last URL) */
    private static void end(Page p, int reason, String url) {
        if (p.ended) return;
        p.ended = true; p.shown = false;
        if (p.view != null) { p.view.setVisibility(View.INVISIBLE); p.view.setFocusable(false); p.view.setFocusableInTouchMode(false); }
        Native.webEvent(1, reason, (url == null ? "" : url).getBytes(StandardCharsets.UTF_8));
    }
    /** The page cannot be shown: dropped, and the host answers the game on its own from now on */
    private static void failed(Page p, String why) {
        Native.note("[RED] web page: " + why);
        Native.webEvent(2, 0, why.getBytes(StandardCharsets.UTF_8));
        if (p != null && p == page) close();
    }
    private static void close() {
        Page p = page; page = null;
        if (p == null || p.view == null) return;
        p.ended = true;
        WebView w = p.view; p.view = null;
        ViewGroup parent = (ViewGroup) w.getParent(); if (parent != null) parent.removeView(w);
        try { w.stopLoading(); w.destroy(); } catch (Throwable ignored) {}
    }

    /** window.__nxHost (WebNx.SHIM): called on the WebView's own thread */
    private static final class Bridge {
        private final Page p;
        Bridge(Page p) { this.p = p; }
        @JavascriptInterface public void sendMessage(String m) {
            if (p.ended) return;
            Native.webEvent(0, 0, (m == null ? "" : m).getBytes(StandardCharsets.UTF_8));
        }
        @JavascriptInterface public void endApplet() { UI.post(() -> end(p, WebNx.EXIT_NO_CHOICE, "")); }
        /** The footer's Back of a page the game waits for (WebNx.PLAIN), when the page gave it no job */
        @JavascriptInterface public void back() { UI.post(() -> { if (p.plain) end(p, WebNx.EXIT_BACK, ""); }); }
        /** window.close() in a page the game waits for (WebNx.PLAIN) */
        @JavascriptInterface public void closed() { UI.post(() -> { if (p.plain) end(p, WebNx.EXIT_WINDOW_CLOSED, ""); }); }
        @JavascriptInterface public void log(String s) { Native.note("web page: " + s); }
    }

    private static final class Client extends WebViewClient {
        private final Page p;
        Client(Page p) { this.p = p; }
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {   // the WebView's own thread
            String url = r.getUrl().toString();
            if (WebNx.isCallback(url, p.callback)) {
                if (r.isForMainFrame()) UI.post(() -> end(p, WebNx.EXIT_CALLBACK_URL, url));
                return empty();
            }
            String rel = WebNx.relPath(url);
            if (rel == null) { Native.note("web page: refused " + url); return empty(); }   // offline: nothing but the page's own files
            if (rel.equals(WebNx.FONT_PATH)) return font();
            byte[] b = Native.webRead(rel);
            if (b == null) {   // a path that climbed past the page's folder (css/'s ../../img/): the console's site root is that folder
                String in = WebNx.underRoot(rel, WebNx.siteRoot(WebNx.relPath(p.url)));
                if (in != null) { b = Native.webRead(in); if (b != null) rel = in; }
            }
            if (b == null) { Native.note("web page: no file " + rel); return empty(); }
            String mime = WebNx.mime(rel);
            if (mime.equals("text/html")) b = WebNx.inject(b, p.plain, p.footer);
            if (p.plain) return new WebResourceResponse(mime, WebNx.isText(mime) ? "utf-8" : null, 200, "OK", Collections.singletonMap("Content-Security-Policy", WebNx.POLICY), new ByteArrayInputStream(b));
            return new WebResourceResponse(mime, WebNx.isText(mime) ? "utf-8" : null, new ByteArrayInputStream(b));
        }
        /** The button icons' font (WebNx.FONT_PATH): the firmware's own when the player added one, else the app's stand-in (GameFonts), else none */
        private WebResourceResponse font() {
            GameActivity a = screen;
            if (a == null) return empty();
            File[] at = { new File(dev.peanuts.PeanutsPrefs.fontsDir(a), GameFonts.EXT), new File(new File(a.getFilesDir(), "fonts"), GameFonts.EXT) };
            for (File f : at) {
                if (!f.isFile()) continue;
                try { return new WebResourceResponse("font/ttf", null, new ByteArrayInputStream(java.nio.file.Files.readAllBytes(f.toPath()))); }
                catch (java.io.IOException e) { Native.note("web page: the button icons' font " + f.getName() + " cannot be read: " + e.getMessage()); }
            }
            if (!p.noFontSaid) { p.noFontSaid = true; Native.note("web page: no button icons' font (add a firmware, Settings > Console): the page's button icons show as boxes"); }
            return empty();
        }
        private static WebResourceResponse empty() { return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", Collections.emptyMap(), new ByteArrayInputStream(new byte[0])); }

        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            String url = r.getUrl().toString();
            if (WebNx.isCallback(url, p.callback)) { if (r.isForMainFrame()) end(p, WebNx.EXIT_CALLBACK_URL, url); return true; }
            return WebNx.relPath(url) == null;   // only the page's own files open
        }
        @Override public void onPageFinished(WebView v, String url) {
            if (page != p || p.ended) return;
            p.loaded = true;
            for (String m : p.pending) v.evaluateJavascript(WebNx.deliver(m), null);
            p.pending.clear();
            if (p.plain) Native.webEvent(0, 0, "shown".getBytes(StandardCharsets.UTF_8));   // the host: from here on a page that breaks ends as Back does
            Native.note("web page: loaded " + url);
        }
        @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (r.isForMainFrame() && page == p && !p.ended && !WebNx.isCallback(r.getUrl().toString(), p.callback)) failed(p, "cannot load " + r.getUrl() + ": " + e.getDescription());
        }
        @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
            if (page == p) failed(p, "the WebView's renderer ended" + (d.didCrash() ? " (crashed)" : ""));
            return true;   // the app carries on
        }
    }

    // ---- the game's screen ----
    static void screen(GameActivity a) { screen = a; Page p = page; if (p != null && p.view != null) place(a, p.view); }
    static void gone(GameActivity a) {
        if (screen != a) return;
        screen = null;
        Page p = page;
        if (p != null) { Page q = p; if (!q.ended) failed(q, "the game's screen closed"); else close(); }
    }

    /** Whether the page shows (the controller is the page's) */
    static boolean shown() { Page p = page; return p != null && p.shown && !p.ended && p.view != null; }

    /** A key while the page shows: the page's (true), never the game's: the page's controller (WebNx.SHIM). B is Back ({@link #back}) */
    static boolean key(KeyEvent e) {
        Page p = page;
        if (!shown()) return false;
        boolean down = e.getAction() == KeyEvent.ACTION_DOWN, up = e.getAction() == KeyEvent.ACTION_UP;
        String k;
        switch (e.getKeyCode()) {
            case KeyEvent.KEYCODE_DPAD_UP: k = "UP"; break;
            case KeyEvent.KEYCODE_DPAD_DOWN: k = "DOWN"; break;
            case KeyEvent.KEYCODE_DPAD_LEFT: k = "LEFT"; break;
            case KeyEvent.KEYCODE_DPAD_RIGHT: k = "RIGHT"; break;
            case KeyEvent.KEYCODE_BUTTON_A: case KeyEvent.KEYCODE_DPAD_CENTER: case KeyEvent.KEYCODE_ENTER: k = "A"; break;
            case KeyEvent.KEYCODE_BUTTON_B: if (down && e.getRepeatCount() == 0) back(); return true;
            case KeyEvent.KEYCODE_BUTTON_X: k = "X"; break;
            case KeyEvent.KEYCODE_BUTTON_Y: k = "Y"; break;
            case KeyEvent.KEYCODE_BUTTON_L1: k = "L"; break;
            case KeyEvent.KEYCODE_BUTTON_R1: k = "R"; break;
            case KeyEvent.KEYCODE_BUTTON_L2: k = "ZL"; break;
            case KeyEvent.KEYCODE_BUTTON_R2: k = "ZR"; break;
            case KeyEvent.KEYCODE_BUTTON_START: k = "PLUS"; break;
            case KeyEvent.KEYCODE_BUTTON_SELECT: k = "MINUS"; break;
            default: return (e.getSource() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD;   // no pad key reaches the game while the page shows
        }
        int bit = java.util.Arrays.asList(WebNx.PAD_NAMES).indexOf(k);
        long was = p.padBits;
        if (down && e.getRepeatCount() == 0) p.padBits |= 1L << bit;
        else if (up) p.padBits &= ~(1L << bit);
        String js = WebNx.padEdges(was, p.padBits);
        if (js != null) p.view.evaluateJavascript(js, null);
        return true;
    }

    /** The left stick and the hat as the D-pad while the page shows; true: the page's */
    static boolean motion(MotionEvent e) {
        Page p = page;
        if (!shown() || (e.getSource() & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK) return false;
        float x = e.getAxisValue(MotionEvent.AXIS_HAT_X), y = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
        if (Math.abs(x) < 0.5f) x = e.getAxisValue(MotionEvent.AXIS_X);
        if (Math.abs(y) < 0.5f) y = e.getAxisValue(MotionEvent.AXIS_Y);
        long dirs = 1L << WebNx.BIT_LEFT | 1L << WebNx.BIT_UP | 1L << WebNx.BIT_RIGHT | 1L << WebNx.BIT_DOWN;
        long was = p.padBits;
        p.padBits = (p.padBits & ~dirs) | WebNx.stickBits(x, -y);   // Android's y grows down
        String js = WebNx.padEdges(was, p.padBits);
        if (js != null) p.view.evaluateJavascript(js, null);
        return true;
    }

    private static long touchBits;   // UI thread: the on-screen controls' buttons held (WebNx.PAD_NAMES bits, the left stick as the D-pad), page or not
    /** The on-screen controls after a touch (TouchControls.poll): bits as WebNx.PAD_NAMES, the left stick (y up). While the page shows, what changed is the page's; B is Back */
    static void touchPad(long bits, float sx, float sy) {
        long now = bits | WebNx.stickBits(sx, sy), was = touchBits;
        touchBits = now;
        if (now == was || !shown()) return;   // a button held as the page appears stays the game's
        Page p = page;
        if ((now & ~was & 1L << WebNx.BIT_B) != 0) back();
        String js = WebNx.padEdges(was, now);
        if (js != null) p.view.evaluateJavascript(js, null);
    }

    /** Back (the phone's, B on a controller or on screen) while the page shows: the page's B (WebNx.BACK), else its previous page, else it closes with no choice. True: taken.
     *  A page whose own script never comes back answers nothing, and the game would wait for it for ever: one the game waits for ends BACK_WAIT_MS after a Back it did not answer */
    static boolean back() {
        Page p = page;
        if (!shown()) return false;
        boolean[] answered = {false};
        if (p.plain) UI.postDelayed(() -> {
            if (answered[0] || page != p || p.ended) return;
            Native.note("[RED] web page: no answer to Back in " + BACK_WAIT_MS + " ms, the page is ended");
            end(p, WebNx.EXIT_BACK, "");
        }, BACK_WAIT_MS);
        p.view.evaluateJavascript(WebNx.BACK, v -> {
            answered[0] = true;
            if (page != p || p.ended || "true".equals(v)) return;
            if (p.plain) end(p, WebNx.EXIT_BACK, ""); else if (p.view.canGoBack()) p.view.goBack(); else end(p, WebNx.EXIT_NO_CHOICE, "");
        });
        return true;
    }
}
