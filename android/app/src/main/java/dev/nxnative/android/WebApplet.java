package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.graphics.Color;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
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
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * A game's offline web page (nn::web::OfflineWebSession; the host's hle_web_session.c through nxlaunch.c): Super Mario 3D All-Stars' pause menus are pages of the
 * title's HtmlDocument, which the importer keeps in the .nup. The host hands the page here when the game starts it (hidden, as the console loads it in the
 * background), shows it when the game calls Appear, passes the game's messages to it and takes its own (WebNx's window.nx stand-in), and ends it when it goes to
 * http://localhost/... (its choices, as the console's callback URL), on nx.endApplet or Back with nothing of the page's to do (no choice: the game keeps its
 * settings), or when the game asks it to end. A WebView over the game, under the in-game panel; while it shows, the controller moves through the page (the D-pad
 * and the left stick as arrow keys, A as Enter, B, X, Y, L and R as the page's footer buttons) and nothing reaches the game.
 *
 * <p>The page loads only its own files, read from the host (Native.webRead): any other address is refused. When it cannot load or the game's screen goes, the host
 * is told (Native.webEvent kind 2) and answers the game on its own, so the game never waits on a page that is not there.
 */
final class WebApplet {
    private WebApplet() {}

    private static final Handler UI = new Handler(Looper.getMainLooper());
    static final int LOAD = 0, APPEAR = 1, SEND = 2, EXIT = 3, CLOSE = 4;   // front.h FRONT_WEB_*

    private static volatile GameActivity screen;   // set on the UI thread, read by op too
    private static Page page;             // UI thread: the session's page, null when none

    private static final class Page {
        final String url; WebView view; boolean loaded, shown, ended;
        final List<String> pending = new ArrayList<>();   // the game's messages before the page loaded
        int stickX, stickY;                                // the last stick / hat direction sent as an arrow (-1, 0, 1)
        Page(String url) { this.url = url; }
    }

    /** Called by nxlaunch.c on a thread of its own (front.h front_web): 1 taken, -1 refused. Never waits on the page */
    static int op(int op, byte[] a, byte[] b) {
        String sa = a == null ? null : new String(a, StandardCharsets.UTF_8);
        if (op == LOAD) {
            String url = WebNx.pageUrl(sa);
            if (url == null) { Native.note("[RED] web page: the document path cannot be served: " + sa); return -1; }
            if (screen == null) return -1;
            UI.post(() -> load(url));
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
    private static void load(String url) {
        close();
        GameActivity a = screen;
        if (a == null || a.isFinishing() || a.isDestroyed()) { failed(null, "no game screen"); return; }
        Page p = new Page(url);
        WebView w;
        try { w = new WebView(a); }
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
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        w.setBackgroundColor(Color.TRANSPARENT);
        w.setVerticalScrollBarEnabled(false); w.setHorizontalScrollBarEnabled(false);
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
        int at = a.panelView() != null ? root.indexOfChild(a.panelView()) : -1;   // under the in-game panel
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        if (at >= 0) root.addView(w, at, lp); else root.addView(w, lp);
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
        @JavascriptInterface public void log(String s) { Native.note("web page: " + s); }
    }

    private static final class Client extends WebViewClient {
        private final Page p;
        Client(Page p) { this.p = p; }
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {   // the WebView's own thread
            String url = r.getUrl().toString();
            if (WebNx.isCallback(url)) {
                if (r.isForMainFrame()) UI.post(() -> end(p, WebNx.EXIT_CALLBACK_URL, url));
                return empty();
            }
            String rel = WebNx.relPath(url);
            if (rel == null) { Native.note("web page: refused " + url); return empty(); }   // offline: nothing but the page's own files
            byte[] b = Native.webRead(rel);
            if (b == null) { Native.note("web page: no file " + rel); return empty(); }
            String mime = WebNx.mime(rel);
            if (mime.equals("text/html")) b = WebNx.inject(b);
            return new WebResourceResponse(mime, WebNx.isText(mime) ? "utf-8" : null, new ByteArrayInputStream(b));
        }
        private static WebResourceResponse empty() { return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", Collections.emptyMap(), new ByteArrayInputStream(new byte[0])); }

        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            String url = r.getUrl().toString();
            if (WebNx.isCallback(url)) { if (r.isForMainFrame()) end(p, WebNx.EXIT_CALLBACK_URL, url); return true; }
            return WebNx.relPath(url) == null;   // only the page's own files open
        }
        @Override public void onPageFinished(WebView v, String url) {
            if (page != p || p.ended) return;
            p.loaded = true;
            for (String m : p.pending) v.evaluateJavascript(WebNx.deliver(m), null);
            p.pending.clear();
            Native.note("web page: loaded " + url);
        }
        @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (r.isForMainFrame() && page == p && !p.ended && !WebNx.isCallback(r.getUrl().toString())) failed(p, "cannot load " + r.getUrl() + ": " + e.getDescription());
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

    /** A key while the page shows: the page's (true), never the game's. Back is {@link #back} */
    static boolean key(KeyEvent e) {
        Page p = page;
        if (!shown()) return false;
        int k = e.getKeyCode(); boolean down = e.getAction() == KeyEvent.ACTION_DOWN, up = e.getAction() == KeyEvent.ACTION_UP;
        switch (k) {
            case KeyEvent.KEYCODE_DPAD_UP: case KeyEvent.KEYCODE_DPAD_DOWN: case KeyEvent.KEYCODE_DPAD_LEFT: case KeyEvent.KEYCODE_DPAD_RIGHT:
                p.view.dispatchKeyEvent(new KeyEvent(e.getDownTime(), e.getEventTime(), e.getAction(), k, e.getRepeatCount())); return true;
            case KeyEvent.KEYCODE_BUTTON_A: case KeyEvent.KEYCODE_DPAD_CENTER: case KeyEvent.KEYCODE_ENTER:
                if (down || up) p.view.dispatchKeyEvent(new KeyEvent(e.getDownTime(), e.getEventTime(), e.getAction(), KeyEvent.KEYCODE_ENTER, e.getRepeatCount()));
                return true;
            case KeyEvent.KEYCODE_BUTTON_B: if (up) back(); return true;
            case KeyEvent.KEYCODE_BUTTON_X: if (up) footer("X"); return true;
            case KeyEvent.KEYCODE_BUTTON_Y: if (up) footer("Y"); return true;
            case KeyEvent.KEYCODE_BUTTON_L1: if (up) footer("L"); return true;
            case KeyEvent.KEYCODE_BUTTON_R1: if (up) footer("R"); return true;
            case KeyEvent.KEYCODE_BUTTON_START: if (up) footer("PLUS"); return true;
            default:
                return (e.getSource() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD;   // no pad key reaches the game while the page shows
        }
    }
    private static void footer(String k) { Page p = page; if (shown()) p.view.evaluateJavascript(WebNx.button(k), null); }

    /** The left stick and the hat as arrow keys while the page shows (a press each time one leaves the middle); true: the page's */
    static boolean motion(MotionEvent e) {
        Page p = page;
        if (!shown() || (e.getSource() & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK) return false;
        float x = e.getAxisValue(MotionEvent.AXIS_HAT_X), y = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
        if (Math.abs(x) < 0.5f) x = e.getAxisValue(MotionEvent.AXIS_X);
        if (Math.abs(y) < 0.5f) y = e.getAxisValue(MotionEvent.AXIS_Y);
        int dx = x > 0.5f ? 1 : x < -0.5f ? -1 : 0, dy = y > 0.5f ? 1 : y < -0.5f ? -1 : 0;
        if (dx != 0 && dx != p.stickX) arrow(p, dx > 0 ? KeyEvent.KEYCODE_DPAD_RIGHT : KeyEvent.KEYCODE_DPAD_LEFT);
        if (dy != 0 && dy != p.stickY) arrow(p, dy > 0 ? KeyEvent.KEYCODE_DPAD_DOWN : KeyEvent.KEYCODE_DPAD_UP);
        p.stickX = dx; p.stickY = dy;
        return true;
    }
    private static void arrow(Page p, int k) {
        long t = SystemClock.uptimeMillis();
        p.view.dispatchKeyEvent(new KeyEvent(t, t, KeyEvent.ACTION_DOWN, k, 0));
        p.view.dispatchKeyEvent(new KeyEvent(t, t, KeyEvent.ACTION_UP, k, 0));
    }

    /** Back (the phone's, or B) while the page shows: the page's B button when it assigned one, else its previous page, else it closes with no choice. True: taken */
    static boolean back() {
        Page p = page;
        if (!shown()) return false;
        p.view.evaluateJavascript(WebNx.button("B"), v -> {
            if (page != p || p.ended || "true".equals(v)) return;
            if (p.view.canGoBack()) p.view.goBack(); else end(p, WebNx.EXIT_NO_CHOICE, "");
        });
        return true;
    }
}
