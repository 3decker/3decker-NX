package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.view.View;
import android.widget.TextView;

import java.util.List;

/**
 * 3DECKER-NX: a game added with no profile (GameRequest, the pure part): kept on the phone as a "Not supported yet" card (All consoles, AllGamesActivity), and
 * its sheet: what is missing, how many players already asked for it (the Worker's /request/count, only when it answers), Request this game (sent with no
 * account to the Worker's /request; the prefilled GitHub form, AboutData.requestGame, when there is no Worker or the send fails), what the request carries,
 * and, on a card, Remove. A card whose game has a profile now (an update brought it) offers Add it now: the file the player picked goes through Add game again.
 * Used by Home's Add game (MainActivity.wrongConsole) and, through S2Hooks.requestGame, by the Switch 2 side.
 */
public final class GameRequestUi {
    private GameRequestUi() {}

    private static final String PREF = "tdx_game_requests", LIST = "list";

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    // ---- the cards ----

    static synchronized List<GameRequest.Entry> cards(Context c) {
        return GameRequest.parse(c.getSharedPreferences(PREF, Context.MODE_PRIVATE).getString(LIST, ""));
    }

    private static synchronized void save(Context c, List<GameRequest.Entry> list) {
        c.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().putString(LIST, GameRequest.format(list)).apply();
    }

    /** A game added with no profile kept as a card (the same title ID's card replaced) */
    static synchronized void keep(Context c, GameRequest.Entry e) {
        if (!GameRequest.validId(e.titleId)) return;
        save(c, GameRequest.put(cards(c), e));
    }

    static synchronized boolean kept(Context c, String titleId) {
        for (GameRequest.Entry x : cards(c)) if (x.titleId.equalsIgnoreCase(titleId)) return true;
        return false;
    }

    static synchronized void remove(Context c, String titleId) { save(c, GameRequest.without(cards(c), titleId)); }

    private static synchronized void requested(Context c, String titleId) {
        List<GameRequest.Entry> list = cards(c);
        for (GameRequest.Entry x : list) if (x.titleId.equals(titleId)) x.requested = true;
        save(c, list);
    }

    /** Whether this app runs the game now: a Switch 1 profile (or one of its other programs), or one of the Switch 2 side's tested games */
    static boolean supported(GameRequest.Entry e) {
        if (GameRequest.SWITCH2.equals(e.console)) {
            for (String line : S2.profiles().split("\n")) if (line.split("\t", 2)[0].trim().equalsIgnoreCase(e.titleId)) return true;
            return false;
        }
        return Profile.of(e.titleId) != null || !Profile.otherPrograms(e.titleId).isEmpty();
    }

    /** The game's name that does not come from its file's: the app's list, else the one a .nup on the phone holds; "" for neither */
    private static String knownName(Context c, GameRequest.Entry e) {
        String n = GameFinder.listedName(c, e.titleId);
        if (!n.isEmpty() || !e.file.startsWith("/")) return n;
        try {
            java.io.File f = new java.io.File(e.file);
            Nup.Meta m = Nup.isNup(f) ? Nup.peek(f).gameMeta() : null;
            return m == null || m.title == null ? "" : m.title;
        } catch (java.io.IOException | RuntimeException x) { return ""; }
    }

    // ---- the sheet ----

    /**
     * The game's sheet. card: opened from its card (Remove is offered; changed runs after a change), else from Add game (the card is kept first, and the sheet
     * says where it stays; extra: a line more). A card whose game is supported now offers Add it now instead (add: the caller's way to add its file)
     */
    static void sheet(Activity a, GameRequest.Entry asAdded, boolean card, Runnable add, Runnable changed, String extra) {
        GameRequest.Entry e = asAdded.named(knownName(a, asAdded));   // what the sheet shows is what is sent
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        if (card && supported(e)) {
            box.text(dev.peanuts.ui.Lang.any(a, e.shown() + " has a profile in 3decker-NX now. Add it again to play it."));
            sh.setTitle(e.shown()).setView(box);
            if (add != null) sh.setPositiveButton(t(a, "Add it now"), (d, w) -> { remove(a, e.titleId); add.run(); if (changed != null) changed.run(); });
            sh.setNeutralButton(t(a, "Remove"), (d, w) -> { remove(a, e.titleId); if (changed != null) changed.run(); });
            sh.setNegativeButton(t(a, "Close"), null).show();
            return;
        }
        if (e.part && supported(e)) {   // the file is an update or DLC of a game the app has (GameRequest.baseId gave its title ID): nothing to request, its base game is what is missing
            sh.setTitle(t(a, "No base game found")).setMessage(t(a, "An update or DLC: its base game is not in your folders. Add the base game and both show as one."))
                    .setPositiveButton("OK", null).show();
            return;
        }
        String switch2 = GameRequest.converted(e.titleId);
        if (switch2 != null) {   // a Switch 2 game a PC tool converted for the original Switch: nothing to request, the app has the Switch 2 game
            box.text(dev.peanuts.ui.Lang.format(a, "{} ({}) is a Switch 2 game converted for the original Switch with a PC tool. This app does not run converted games.", e.shown(), e.titleId));
            box.text(dev.peanuts.ui.Lang.format(a, "It runs the Switch 2 game itself: add your own dump of it ({}) on the Switch 2 side.", switch2));
            sh.setTitle(t(a, "A converted Switch 2 game")).setView(box);
            if (card) sh.setNeutralButton(t(a, "Remove"), (d, w) -> { remove(a, e.titleId); if (changed != null) changed.run(); });
            sh.setNegativeButton(t(a, "Close"), null).show();
            return;
        }
        box.text(dev.peanuts.ui.Lang.any(a, e.shown() + " (" + e.titleId + ") does not have a profile in 3decker-NX yet, so it cannot be played for now."));
        if (extra != null && !extra.isEmpty()) box.text(extra);
        if (!card && kept(a, e.titleId)) box.text(t(a, "It stays in All consoles as Not supported yet. When an update brings its profile, you can add it from there."));
        TextView count = box.text("");
        count.setVisibility(View.GONE);
        box.note(t(a, "Request this game sends its name, title ID, version and console, the app's version, your phone's model and its GPU. Never your game files, keys or folders."));
        if (e.requested) box.note(t(a, "You already requested it from this phone."));
        box.add(Ui.button(a, t(a, "See compatible games"), Ui.Kind.TONAL, v -> GameFinder.open(a)), 8);   // 3DECKER-NX: the list of games with a profile (GameFinder)
        sh.setTitle(card ? e.shown() : t(a, "No profile yet")).setView(box);
        sh.setPositiveButton(t(a, "Request this game"), (d, w) -> send(a, e, changed));
        if (card) sh.setNeutralButton(t(a, "Remove"), (d, w) -> { remove(a, e.titleId); if (changed != null) changed.run(); });
        sh.setNegativeButton(t(a, "Close"), null).show();
        askCount(a, e.titleId, n -> {
            if (n <= 0) return;
            count.setText(dev.peanuts.ui.Lang.any(a, n == 1 ? "Already requested by 1 player" : "Already requested by " + n + " players"));
            count.setVisibility(View.VISIBLE);
        });
    }

    /** Home's Library card of a game with no profile (its game page, GameSheet: the Library keeps that card itself): the request sheet, Switch 1 */
    public static void forLibrary(Activity a, String titleId, String name, long version) {
        if (!GameRequest.validId(titleId)) return;
        sheet(a, new GameRequest.Entry(titleId, GameRequest.SWITCH1, name, version > 0 ? "v" + version : "", "", 0, false), false, null, null, null);
    }

    /** Add game (Home's, or the Switch 2 side's): a game with no profile: kept as a card, then its sheet (extra: a line more, such as another region's release) */
    static void added(Activity a, GameRequest.Entry e, String extra) {
        if (!e.file.isEmpty() && GameRequest.converted(e.titleId) == null && !(e.part && supported(e))) keep(a, e);   // a file to add again later: a card
        sheet(a, e, false, null, null, extra);
    }

    // ---- the Worker ----

    private static final java.util.Map<String, long[]> COUNTS = new java.util.HashMap<>();   // title ID → {count, when}: asked at most every 10 minutes

    /** The players who asked for this game, from the Worker (on a thread; shown only when it answers) */
    private static void askCount(Activity a, String titleId, java.util.function.IntConsumer shown) {
        String url = GameRequest.countUrl(titleId);
        if (url.isEmpty()) return;
        synchronized (COUNTS) {
            long[] k = COUNTS.get(titleId);
            if (k != null && System.currentTimeMillis() - k[1] < 600_000) { shown.accept((int) k[0]); return; }
        }
        new Thread(() -> {
            String[] r = http("GET", url, null, 8_000);
            int n = r[0].equals("200") ? GameRequest.count(r[1]) : -1;
            if (n < 0) return;
            synchronized (COUNTS) { COUNTS.put(titleId, new long[] {n, System.currentTimeMillis()}); }
            a.runOnUiThread(() -> { if (!a.isFinishing() && !a.isDestroyed()) shown.accept(n); });
        }, "game-request-count").start();
    }

    /** Request this game: to the Worker; the GitHub form when there is none or the send fails */
    static void send(Activity a, GameRequest.Entry e, Runnable changed) {
        if (GameRequest.URL.isEmpty()) { github(a, e); return; }
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Sending…"), android.widget.Toast.LENGTH_SHORT).show();
        String gpu = GpuGl.name() != null ? GpuGl.name() : Prefs.of(a).getString(LightMode.GPU_KEY, "");
        String body = GameRequest.sendBody(e, BuildConfig.VERSION_NAME, android.os.Build.MANUFACTURER + " " + android.os.Build.MODEL, gpu);
        new Thread(() -> {
            String[] r = http("POST", GameRequest.URL, body, 30_000);
            a.runOnUiThread(() -> {
                if (a.isFinishing() || a.isDestroyed()) return;
                if (r[0].equals("200")) {
                    requested(a, e.titleId);
                    e.requested = true;
                    int n = GameRequest.count(r[1]);
                    if (n > 0) synchronized (COUNTS) { COUNTS.put(e.titleId, new long[] {n, System.currentTimeMillis()}); }
                    new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Thank you!"))
                            .setMessage(n > 1 ? dev.peanuts.ui.Lang.any(a, "Your request was sent. " + n + " players have asked for this game.")
                                    : t(a, "Your request was sent to the developer."))
                            .setPositiveButton("OK", null).show();
                    if (changed != null) changed.run();
                    return;
                }
                new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Could not send it"))
                        .setMessage(t(a, r[0].equals("429") ? "Too many messages today. Try again tomorrow." : "Check the internet connection and try again.")
                                + "\n\n" + t(a, "You can also ask for it on GitHub, with a GitHub account: the form opens filled in."))
                        .setPositiveButton(t(a, "Open on GitHub"), (d, w) -> github(a, e))
                        .setNegativeButton(t(a, "Close"), null).show();
            });
        }, "game-request-send").start();
    }

    /** The prefilled game request form on GitHub (Discussions › Ideas) */
    private static void github(Activity a, GameRequest.Entry e) {
        String url = dev.peanuts.ui.AboutData.requestGame(e.shown(), e.titleId, e.version.isEmpty() ? null : e.version, e.console);
        try { a.startActivity(new android.content.Intent(android.content.Intent.ACTION_VIEW, android.net.Uri.parse(url))); }
        catch (android.content.ActivityNotFoundException x) { dev.peanuts.ui.Toasts.makeText(a, "No app can open " + url, android.widget.Toast.LENGTH_LONG).show(); }
    }

    /** {status code or "-1", body} */
    private static String[] http(String method, String url, String json, int timeout) {
        int code = -1; String body = "";
        try {
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(url).openConnection();
            c.setConnectTimeout(Math.min(timeout, 15_000)); c.setReadTimeout(timeout);
            c.setRequestMethod(method);
            c.setRequestProperty("X-3decker-NX", "1");
            c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
            if (json != null) {
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                try (java.io.OutputStream o = c.getOutputStream()) { o.write(json.getBytes(java.nio.charset.StandardCharsets.UTF_8)); }
            }
            code = c.getResponseCode();
            java.io.InputStream in = code < 400 ? c.getInputStream() : c.getErrorStream();
            if (in != null) try (java.io.InputStream i = in) {
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[4096]; int r;
                while ((r = i.read(buf)) > 0 && out.size() < 16384) out.write(buf, 0, r);
                body = new String(out.toByteArray(), java.nio.charset.StandardCharsets.UTF_8);
            }
            c.disconnect();
        } catch (java.io.IOException | RuntimeException x) { body = String.valueOf(x); }
        return new String[] {String.valueOf(code), body};
    }
}
