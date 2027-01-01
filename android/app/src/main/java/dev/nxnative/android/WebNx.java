package dev.nxnative.android;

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

    /** As isCallback, or under the callback URL the game gave for its page (ShowOfflineHtmlPageArg; empty or null: none given) */
    static boolean isCallback(String url, String given) {
        return isCallback(url) || url != null && given != null && given.contains("://") && !given.startsWith(ORIGIN) && url.startsWith(given);
    }

    /** What the host says of a page the game waits for (hle_web_session.c hle_web_show_page), a line each: "clear", "nofooter", "callback <URL>" */
    static boolean says(String how, String what) { return how != null && ("\n" + how + "\n").contains("\n" + what + "\n"); }
    static String callback(String how) {
        if (how != null) for (String l : how.split("\n")) if (l.startsWith("callback ")) return l.substring(9);
        return "";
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

    /** The least time a controller press shows to the page's own loop (it reads the controller once a frame), and the wait for A after a tap moved the cursor */
    static final int PRESS_MS = 100, TAP_AFTER_MOVE_MS = 250;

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
        // The controller as the console's browser gives it to a page: pad 0 of navigator.getGamepads, buttons in the console's order (Super Mario 3D All-Stars'
        // pause menu reads B, X, Y, + and - there every frame, and goes to its callback URL only from that loop), and A and the D-pad also as keys on the
        // focused element (A is the space bar's key code, 32; the D-pad the arrows', 37 to 40). A press shows for at least PRESS_MS, so a quick tap is seen
        "  var PADI = { B: 0, A: 1, Y: 2, X: 3, L: 4, R: 5, ZL: 6, ZR: 7, MINUS: 8, PLUS: 9, LS: 10, RS: 11, UP: 12, DOWN: 13, LEFT: 14, RIGHT: 15 };",
        "  var KEYC = { A: 32, LEFT: 37, UP: 38, RIGHT: 39, DOWN: 40 };",
        "  var held = [], until = [], polled = false;",
        "  for (var i = 0; i < 16; i++) { held.push(false); until.push(0); }",
        "  function now() { return window.performance && performance.now ? performance.now() : Date.now(); }",
        "  function pad() {",
        "    polled = true;",
        "    var t = now(), b = [];",
        "    for (var i = 0; i < 16; i++) { var p = held[i] || t < until[i]; b.push({ pressed: p, touched: p, value: p ? 1 : 0 }); }",
        "    return { id: 'Nintendo Switch controller', index: 0, connected: true, mapping: 'standard', timestamp: t, axes: [0, 0, 0, 0], buttons: b };",
        "  }",
        "  try { Object.defineProperty(navigator, 'getGamepads', { configurable: true, value: function () { return [pad(), null, null, null]; } }); } catch (e) { log('gamepad: ' + e); }",
        "  function key(code, type) {",
        "    var t = document.activeElement || document.body; if (!t) return;",
        "    var ev;",
        "    try { ev = new KeyboardEvent(type, { bubbles: true, cancelable: true, keyCode: code, which: code }); }",
        "    catch (e) { ev = document.createEvent('Event'); ev.initEvent(type, true, true); }",
        "    if (ev.keyCode !== code) { try { Object.defineProperty(ev, 'keyCode', { get: function () { return code; } }); Object.defineProperty(ev, 'which', { get: function () { return code; } }); } catch (e) {} }",
        "    return t.dispatchEvent(ev);",
        "  }",
        // For PLAIN: the same press, and whether the page left the key's default action to the browser; pressed again while held, a repeat of its key. polled: the page reads the pad
        "  window.__nxPress = function (k, down) {",
        "    var i = PADI[k]; if (i === undefined) return true;",
        "    if (down) { if (!held[i]) until[i] = now() + " + PRESS_MS + "; held[i] = true; return KEYC[k] ? key(KEYC[k], 'keydown') : true; }",
        "    if (held[i]) { held[i] = false; if (KEYC[k]) key(KEYC[k], 'keyup'); }",
        "    return true;",
        "  };",
        "  window.__nxPolled = function () { return polled; };",
        "  window.__nxPad = function (k, down) {",   // a controller button pressed or let go (WebApplet: the on-screen controls and a real controller)
        "    k = String(k).toUpperCase(); var i = PADI[k]; if (i === undefined) return false;",
        "    if (down && !held[i]) { held[i] = true; until[i] = now() + " + PRESS_MS + "; if (KEYC[k]) key(KEYC[k], 'keydown'); if (typeof keys[k] === 'function') window.__nxButton(k); }",
        "    else if (!down && held[i]) { held[i] = false; if (KEYC[k]) key(KEYC[k], 'keyup'); }",
        "    return true;",
        "  };",
        "  window.__nxBack = function () {",   // Back: the page's B (its footer's, else B on the controller it reads); false when it takes neither
        "    if (window.__nxButton('B')) return true;",
        "    if (!polled) return false;",
        "    window.__nxPad('B', true); window.__nxPad('B', false);",
        "    return true;",
        "  };",
        // A tap: the item it is on gets the cursor the way the page moves it (the D-pad's keys, so the page's own cursor follows; never the browser's focus, which
        // the page does not know about), then A, or Right on an item with a value to switch (its normal / reverse parts). The page ignores A for 200 ms after
        // some moves, so A comes later after a move
        "  var NAV = [40, 39, 37];",
        "  function item(el) { for (; el && el !== document; el = el.parentNode) if (el.nodeType === 1 && (el.tagName === 'BUTTON' || el.tagName === 'A' || el.hasAttribute('tabindex'))) return el; return null; }",
        "  function walkTo(t) {",
        "    var start = document.activeElement;",
        "    for (var d = 0; d < NAV.length; d++) {",
        "      var moved = false;",
        "      for (var n = 0; n < 24; n++) {",
        "        var was = document.activeElement; key(NAV[d], 'keydown'); key(NAV[d], 'keyup');",
        "        if (document.activeElement === t) return true;",
        "        if (document.activeElement === was) break;",
        "        moved = true;",
        "        if (document.activeElement === start) break;",
        "      }",
        "      if (moved) return false;",   // this way goes round the page's own list without it: no other way (left and right switch values in a list)
        "    }",
        "    return false;",
        "  }",
        "  function choose(t) {",
        "    if (document.activeElement !== t) return;",
        "    var k = t.querySelector('[id$=\"_normal\"],[id$=\"_reverse\"]') ? 'RIGHT' : 'A';",
        "    window.__nxPad(k, true); window.__nxPad(k, false);",
        "  }",
        "  document.addEventListener('mousedown', function (e) { if (!window.__nxPlain && item(e.target)) e.preventDefault(); }, true);",
        "  document.addEventListener('click', function (e) {",
        "    var t = window.__nxPlain ? null : item(e.target); if (!t) return;",
        "    e.preventDefault(); e.stopPropagation();",
        "    if (document.activeElement === t) choose(t);",
        "    else if (walkTo(t)) setTimeout(function () { choose(t); }, " + TAP_AFTER_MOVE_MS + ");",
        "  }, true);",
        "})();");

    /**
     * For a page the game waits for (nn::web::ShowOfflineHtmlPage: Ni no Kuni's agreement and save slots), run after SHIM: a page of links made for the console's
     * browser, which may have no controller code of its own. The controller moves a focus over its links and buttons, or scrolls a page without them, A presses the one
     * in focus, and the footer the console draws is drawn under the page, with the buttons the page gave a job. After igawa6/peanuts-native#3848's offline-page.js
     * (murizada1, GPL-3.0-or-later).
     *
     * <p>A page that does have controller code gets every press too (SHIM's pad and keys), before the browser's own action, as on the console: a key the page
     * prevents, or answers by moving the focus itself, has no other action; B goes to a page that reads the pad first, and ends the page PAGE_B_MS later if it is still
     * there and gave B no job. A is the same, so one press does one thing: a page that reads the pad has PAGE_B_MS after the button is let go to answer it (a click, a
     * change on the page, another address, its end), and then the launcher does nothing. Only when nothing happened is the press the launcher's: it clicks what the page
     * itself put the focus on, or the launcher's own cursor once that shows; a cursor still hidden is shown first, and nothing is clicked. window.close() ends the page with no URL (exit reason 4)
     */
    static final int PAGE_B_MS = 400;
    static final String PLAIN = String.join("\n",
        "(function () {",
        "  if (window.__nxPlain || window.top !== window) return;",
        "  window.__nxPlain = true;",
        "  var host = window." + BRIDGE + ", keys = {}, order = ['L', 'R', 'X', 'Y', 'B', 'A'], at = -1, bar = null, timer = 0;",
        "  var toPage = window.__nxPress, polled = window.__nxPolled;",
        "  var mine = null, shown = false, did = false, wait = 0;",   // mine: what the launcher gave the focus to; shown: its cursor shows on a page that reads the pad; did: the page answered A
        "  function acted() { did = true; }",
        "  ['click', 'focusin', 'change', 'submit', 'hashchange', 'popstate', 'beforeunload', 'pagehide'].forEach(function (t) { window.addEventListener(t, acted, true); });",
        "  var watch = new MutationObserver(acted);",
        "  function seen(what) {",
        "    return Array.prototype.filter.call(document.querySelectorAll(what), function (e) { return !e.closest('#__nxbar') && e.offsetParent !== null; });",
        "  }",
        "  function links() {",   // a page with neither links nor buttons: what it lets the focus go to
        "    var l = seen('a[href],button,[onclick]');",
        "    return l.length ? l : seen('input,select,textarea,[tabindex]').filter(function (e) { return e.tabIndex >= 0 && !e.disabled; });",
        "  }",
        "  function sync() {",   // the page moved the focus itself: go on from there
        "    var l = links(), i = l.indexOf(document.activeElement); if (i >= 0 && i !== at) at = i;",
        "  }",
        "  function mark(n, scroll) {",
        "    var l = links(); if (!l.length) { at = -1; return; }",
        "    at = Math.max(0, Math.min(n, l.length - 1));",
        "    l.forEach(function (e, i) {",
        "      var on = i === at && (shown || !polled()), r = e.closest('section,li,tr');",   // a page that reads the pad draws its own cursor
        "      if (r && r.querySelectorAll('a[href],button').length === 1) {",   // the only link of its row: the whole row lights up
        "        r.style.borderRadius = '10px'; r.style.background = on ? 'rgba(255,179,0,.20)' : ''; r.style.boxShadow = on ? 'inset 0 0 0 4px #ffb300' : '';",
        "      } else { e.style.outline = on ? '5px solid #ffb300' : ''; e.style.outlineOffset = on ? '5px' : ''; }",
        "      e.classList.toggle('focus', on);",
        "    });",
        "    if (document.activeElement !== l[at]) mine = l[at];",
        "    l[at].focus({ preventScroll: true });",
        "    if (scroll) l[at].scrollIntoView({ block: 'center' });",
        "  }",
        "  function press(k) {",   // true: the page took it
        "    if (k in keys) { var f = keys[k] && keys[k].fn; if (typeof f === 'function') { try { f(); } catch (e) { if (host) host.log('footer ' + k + ': ' + e); } } return true; }",
        "    if (k === 'A') { sync(); var l = links(); if (at >= 0 && l[at]) l[at].click(); return true; }",
        "    return false;",
        "  }",
        "  function ask() {",   // A goes to a page that reads the pad: what it does from now on is its answer
        "    clearTimeout(wait); did = false;",
        "    watch.observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true });",
        "  }",
        "  function answer() {",   // A was let go
        "    clearTimeout(wait);",
        "    wait = setTimeout(function () {",
        "      if (watch.takeRecords().length) did = true;",
        "      watch.disconnect(); if (did || !links().length) return;",
        "      if (shown || document.activeElement !== mine && links().indexOf(document.activeElement) >= 0) { press('A'); return; }",
        "      shown = true; mark(at, true);",
        "    }, " + PAGE_B_MS + ");",
        "  }",
        "  function draw() {",
        "    if (window.__nxNoFooter && !Object.keys(keys).length) return;",   // the game asked for a page without the footer, and the page uses none
        "    if (!bar) {",
        "      bar = document.createElement('div'); bar.id = '__nxbar'; bar.dir = 'ltr';",
        "      bar.setAttribute('style', 'position:fixed;left:0;right:0;bottom:0;height:56px;line-height:56px;z-index:99999;background:rgba(20,20,20,.9);color:#fff;'",
        "        + 'font:24px sans-serif;text-align:right;padding:0 28px;box-sizing:border-box');",
        "      document.documentElement.appendChild(bar);",
        "    }",
        "    bar.textContent = '';",
        "    order.forEach(function (k) {",   // A and B without a word of the page's have none: only the page knows its language
        "      var a = k in keys ? keys[k] : (k === 'A' && links().length) || k === 'B' ? { label: '' } : null; if (!a) return;",
        "      var s = document.createElement('span'), b = document.createElement('b');",
        "      s.setAttribute('style', 'display:inline-block;margin-left:34px;line-height:56px;cursor:pointer');",
        "      b.textContent = k;",
        "      b.setAttribute('style', 'display:inline-block;min-width:34px;height:34px;line-height:34px;border-radius:17px;background:#fff;color:#141414;'",
        "        + 'text-align:center;margin-right:10px;padding:0 6px;box-sizing:border-box');",
        "      s.appendChild(b); s.appendChild(document.createTextNode(a.label || (k === 'B' ? '\\u21A9' : k === 'A' ? '\\u2713' : '')));",
        "      s.addEventListener('click', function () { if (k === 'A' && !(k in keys) && polled()) { window.__nxPad(k, true); window.__nxPad(k, false); } else if (!press(k) && k === 'B' && host) host.back(); });",
        "      bar.appendChild(s);",
        "    });",
        "  }",
        "  var footer = window.nx.footer;",
        "  footer.setAssign = function (k, label, f) { keys[String(k).toUpperCase()] = { label: label, fn: f }; draw(); };",
        "  footer.unsetAssign = function (k) { keys[String(k).toUpperCase()] = null; draw(); };",   // null: the button does nothing, as on the console
        "  window.nx.canHistoryBack = function () { return false; };",
        "  window.close = function () { acted(); if (host) host.closed(); };",
        "  function move(k, d) {",
        "    var was = document.activeElement; if (!toPage(k, true) || document.activeElement !== was) return;",   // the page's own
        "    sync(); step(d);",
        "  }",
        "  function step(d) { if (links().length) mark(at < 0 ? 0 : at + d, true); else window.scrollBy(0, d * 150); }",
        "  window.__nxPad = function (k, down) {",
        "    k = String(k).toUpperCase(); var d = k === 'UP' || k === 'LEFT' ? -1 : k === 'DOWN' || k === 'RIGHT' ? 1 : 0;",
        "    if (d) {",   // a direction held repeats
        "      clearTimeout(timer); if (!down) { toPage(k, false); return true; }",
        "      move(k, d); var again = function () { move(k, d); timer = setTimeout(again, 130); }; timer = setTimeout(again, 380);",
        "      return true;",
        "    }",
        "    var own = k === 'A' && !(k in keys) && polled();",
        "    if (own && down) ask();",
        "    var left = toPage(k, down);",   // false: the page took its key
        "    if (own) { if (!left) did = true; if (!down) answer(); return true; }",
        "    return down && left ? press(k) : true;",
        "  };",
        "  window.__nxBack = function () {",
        "    toPage('B', true); toPage('B', false);",
        "    if (press('B')) return true;",
        "    if (!polled()) return false;",
        "    setTimeout(function () { if (!('B' in keys) && host) host.back(); }, " + PAGE_B_MS + ");",
        "    return true;",
        "  };",
        "  var style = document.createElement('style');",   // the page ends where the footer starts, as on the console
        "  style.textContent = window.__nxNoFooter ? '' : 'html{box-sizing:border-box;padding-bottom:56px!important}';",
        "  document.documentElement.appendChild(style);",
        "  window.addEventListener('load', function () { sync(); mark(at, false); draw(); });",
        "})();");

    /** What a page the game waits for may reach: its own files (a web socket is a request WebApplet's client never sees) */
    static final String POLICY = "default-src 'self' data: blob: 'unsafe-inline' 'unsafe-eval'";

    /**
     * An HTML file with the stand-in and the button icons' font first (after the head tag when there is one, else before everything) and VIEWPORT last in the
     * head (before its end tag; without one, with the stand-in), as UTF-8
     */
    static byte[] inject(byte[] html) { return inject(html, false); }
    /** plain: a page the game waits for, PLAIN after the stand-in */
    static byte[] inject(byte[] html, boolean plain) { return inject(html, plain, true); }
    /** footer: false when the game asked for the page without the console's footer */
    static byte[] inject(byte[] html, boolean plain, boolean footer) {
        String s = new String(html, StandardCharsets.UTF_8), tag = "<script>" + SHIM + (plain && !footer ? "\nwindow.__nxNoFooter = true;" : "") + (plain ? "\n" + PLAIN : "") + "</script>" + FONT_CSS;
        int at = 0, h = find(s, "<head", true);
        if (h >= 0) { int e = s.indexOf('>', h); if (e >= 0) at = e + 1; }
        else { int d = find(s, "<!doctype", false); if (d >= 0) { int e = s.indexOf('>', d); if (e >= 0) at = e + 1; } }
        int end = find(s, "</head", true);
        StringBuilder b = new StringBuilder(s.length() + tag.length() + VIEWPORT.length());
        if (end >= at) b.append(s, 0, at).append(tag).append(s, at, end).append(VIEWPORT).append(s, end, s.length());
        else b.append(s, 0, at).append(tag).append(VIEWPORT).append(s, at, s.length());
        return b.toString().getBytes(StandardCharsets.UTF_8);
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
    /** The script that presses (down) or lets go of controller button k (PAD_NAMES) in the page */
    static String pad(String k, boolean down) { return "window.__nxPad && window.__nxPad(" + quote(k) + ", " + down + ");"; }
    /** The script for Back: its value is true when the page took it (its B) */
    static final String BACK = "(window.__nxBack ? window.__nxBack() : false)";

    /** The on-screen controls' Switch buttons by bit (dev.peanuts.touch.ControlsDoc.PRESS's order), by the names the page's controller uses */
    static final String[] PAD_NAMES = {"A", "B", "X", "Y", "LS", "RS", "L", "R", "ZL", "ZR", "PLUS", "MINUS", "LEFT", "UP", "RIGHT", "DOWN"};
    static final int BIT_B = 1, BIT_LEFT = 12, BIT_UP = 13, BIT_RIGHT = 14, BIT_DOWN = 15;
    /** A stick (x right, y up, -1 to 1) as D-pad bits: past half way */
    static long stickBits(float x, float y) {
        return (x > 0.5f ? 1L << BIT_RIGHT : x < -0.5f ? 1L << BIT_LEFT : 0) | (y > 0.5f ? 1L << BIT_UP : y < -0.5f ? 1L << BIT_DOWN : 0);
    }
    /** The script for what changed between two sets of held buttons (bits as PAD_NAMES; B is left out: it is Back, WebApplet): lets go first, then presses; null for none */
    static String padEdges(long was, long now) {
        StringBuilder b = new StringBuilder();
        for (int pass = 0; pass < 2; pass++)
            for (int i = 0; i < PAD_NAMES.length; i++) {
                if (i == BIT_B) continue;
                boolean w = (was >> i & 1) != 0, n = (now >> i & 1) != 0;
                if (w != n && n == (pass == 1)) b.append(pad(PAD_NAMES[i], n));
            }
        return b.length() == 0 ? null : b.toString();
    }

    /** The page's size: the console's browser shows a page at 1280x720 (Super Mario 3D All-Stars' pause menu is laid out for it) */
    static final int PAGE_W = 1280, PAGE_H = 720;
    /**
     * Where the page's view goes: the game's picture (x, y, width, height in the screen's pixels) as whole pixels {x, y, width, height}; null without a picture.
     * The view is the picture's size and the page's viewport is PAGE_W CSS pixels wide (VIEWPORT), so the WebView fits the page's width to the picture's
     */
    static int[] fit(float x, float y, float w, float h) {
        if (!(w >= 2 && h >= 2)) return null;
        return new int[] {Math.round(x), Math.round(y), Math.round(w), Math.round(h)};
    }
    /** The 16:9 picture in the middle of a screen, for a screen with no picture rectangle of its own (x, y, width, height) */
    static float[] middle(int sw, int sh) {
        if (sw <= 0 || sh <= 0) return null;
        float w = sw, h = w * PAGE_H / PAGE_W;
        if (h > sh) { h = sh; w = h * PAGE_W / PAGE_H; }
        return new float[] {(sw - w) / 2, (sh - h) / 2, w, h};
    }
    /** The page's viewport, put last in its head so it wins over the page's own (width=device-width): PAGE_W CSS pixels across the view, as on the console */
    static final String VIEWPORT = "<meta name=\"viewport\" content=\"width=" + PAGE_W + ",user-scalable=no\">";

    /**
     * The console's button icons (the shared font's extension, nintendo_ext: private-use characters such as U+E0E0 for A) for the page: served at FONT_PATH
     * (WebApplet: the firmware's own font when the player added a firmware, else the app's stand-in) and used before the page's own fonts for those characters
     */
    static final String FONT_PATH = "__nx/nintendo_ext.ttf";
    static final String FONT_CSS = "<style>@font-face{font-family:'nx-ext';src:url('/" + FONT_PATH + "') format('truetype');unicode-range:U+E000-E1FF;}"
            + "html{font-family:'nx-ext',sans-serif;}</style>";

    /**
     * A page's files are named from its own folder (X.htdocs): the console serves that folder as the site's root, so a path that climbs past it (css/'s
     * ../../img/a.png, which the WebView resolves to /img/a.png) still means X.htdocs/img/a.png. The folder of a page's file, null when it is not in one
     */
    static String siteRoot(String rel) {
        if (rel == null) return null;
        int s = rel.indexOf('/');
        String first = s < 0 ? null : rel.substring(0, s);
        return first != null && first.endsWith(".htdocs") && pathOk(first) ? first : null;
    }
    /** Where a file the page asked for is when it is not where the URL says: under the page's own root, null when that is no other place */
    static String underRoot(String rel, String root) {
        if (rel == null || root == null || rel.startsWith(root + "/")) return null;
        String p = root + "/" + rel;
        return pathOk(p) ? p : null;
    }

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
    static final int EXIT_NO_CHOICE = 0, EXIT_BACK = 2, EXIT_REQUESTED = 3, EXIT_CALLBACK_URL = 4, EXIT_WINDOW_CLOSED = 5;
}
