package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.Intent;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/**
 * 3DECKER-NX: pass the app's link to a friend: Android's own share menu, Copy link, or a QR code for a friend beside the player. Offered in the thank-you after an opinion
 * (OpinionForm), to everybody alike and not for 30 days after Not now, and always from Settings › Help › Share 3decker-NX. Each tap adds one to a total (the Worker's
 * /hit), with nothing about the player or the friend.
 */
final class ShareApp {
    private ShareApp() {}

    private static final String HIT_URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/hit");
    private static final String NOT_NOW = "share_not_now_at";
    private static final int THANKS = 0, MENU = 1, CODE = 2;

    /** The sheet that shows, so a fold brings it back; stars: the opinion's, in THANKS */
    private static final class Open { MainActivity a; int what, stars; }
    private static Open open;

    private static String t(android.content.Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** From Settings */
    static void menu(MainActivity a) { show(a, MENU, 0); }

    /** The opinion was sent */
    static void thanks(MainActivity a, int stars) { show(a, THANKS, stars); }

    /** Home shows (again): the sheet of a screen that a fold closed, on this one */
    static void resume(MainActivity a) {
        Open o = open;
        if (o == null || o.a == a) return;
        open = null;
        if (o.a.isChangingConfigurations()) show(a, o.what, o.stars);
    }

    private static void show(MainActivity a, int what, int stars) {
        Open o = new Open();
        o.a = a; o.what = what; o.stars = stars;
        open = o;
        dev.peanuts.ui.Sheet s = what == CODE ? code(a) : links(a, what == THANKS, stars);
        s.setOnDismissListener(d -> { if (open == o && !a.isChangingConfigurations()) { open = null; shown = null; } });
        AlertDialog d = s.show();
        shown = d;
    }
    private static AlertDialog shown;

    private static dev.peanuts.ui.Sheet links(MainActivity a, boolean thanks, int stars) {
        dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(a);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        boolean offer = !thanks || ShareLink.offer(Prefs.of(a).getLong(NOT_NOW, 0), System.currentTimeMillis());
        if (thanks) {   // after 1 or 2 stars the help comes first, then the same offer as for everybody
            box.text(t(a, stars > 2 ? "Your opinion was sent. We read them all to decide what to improve."
                    : "Your opinion was sent. If a game gave you trouble, open its page and tap Report this game: that report brings what we need to fix it. For anything else, ask the developer."));
            if (stars <= 2) box.group(button(a, t(a, "Ask the developer"), Ui.Kind.TONAL, v -> { close(); AskDevForm.open(a); }));
        }
        if (offer) {
            box.text(t(a, "Do you know someone who would like it? Pass them the link."));
            box.group(button(a, t(a, "Share"), thanks && stars <= 2 ? Ui.Kind.TONAL : Ui.Kind.PRIMARY, v -> { count(ShareLink.SHARE); close(); share(a); }));
            box.group(button(a, t(a, "Copy link"), Ui.Kind.TONAL, v -> { count(ShareLink.COPY); copy(a); }));
            box.group(button(a, t(a, "Show QR"), Ui.Kind.TONAL, v -> { count(ShareLink.QR); close(); show(a, CODE, 0); }));
            box.note(t(a, "The page helps your friend pick the right version. We only count how many times the link is shared and opened, not who does it."));
        }
        s.setTitle(t(a, thanks ? "Thank you!" : "Share 3decker-NX")).setView(box);
        if (!offer) s.setPositiveButton("OK", null);
        else if (thanks) s.setNegativeButton("Not now", (d, w) -> Prefs.of(a).edit().putLong(NOT_NOW, System.currentTimeMillis()).apply());
        else s.setNegativeButton("Close", null);
        return s;
    }

    /** Ui.button with its words over as many lines as a large font needs */
    private static Button button(MainActivity a, String s, Ui.Kind k, android.view.View.OnClickListener l) {
        Button b = Ui.button(a, s, k, l);
        b.setSingleLine(false);
        return b;
    }

    private static void close() { AlertDialog d = shown; shown = null; if (d != null && d.isShowing()) d.dismiss(); }

    /** Android's share menu with the message, which the player can change in the app they pick */
    private static void share(MainActivity a) {
        Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TITLE, "3decker-NX")
                .putExtra(Intent.EXTRA_TEXT, dev.peanuts.ui.ArabicText.plain(t(a, "I'm using 3decker-NX to play my own games from several consoles on Android. It's free and open source. See which version fits your phone: {}")
                        .replace("{}", ShareLink.link(ShareLink.SHARE))));
        try { a.startActivity(Intent.createChooser(i, null)); }
        catch (android.content.ActivityNotFoundException e) { copy(a); }
    }

    private static void copy(MainActivity a) {
        android.content.ClipboardManager cm = a.getSystemService(android.content.ClipboardManager.class);
        if (cm == null) return;
        cm.setPrimaryClip(android.content.ClipData.newPlainText("3decker-NX", ShareLink.link(ShareLink.COPY)));
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Link copied"), Toast.LENGTH_SHORT).show();
    }

    /** The QR code, dark on white in every theme, with the page's address under it */
    private static dev.peanuts.ui.Sheet code(MainActivity a) {
        int n = ShareLink.SIDE + 2 * ShareLink.QUIET, k = Math.max(4, Ui.dp(a, 232) / n);
        int[] px = new int[n * k * n * k];
        for (int y = 0; y < n * k; y++) for (int x = 0; x < n * k; x++)
            px[y * n * k + x] = ShareLink.dark(x / k - ShareLink.QUIET, y / k - ShareLink.QUIET) ? 0xFF000000 : 0xFFFFFFFF;
        ImageView v = new ImageView(a);
        v.setImageDrawable(new android.graphics.drawable.BitmapDrawable(a.getResources(), android.graphics.Bitmap.createBitmap(px, n * k, n * k, android.graphics.Bitmap.Config.ARGB_8888)));
        v.setScaleType(ImageView.ScaleType.CENTER);   // whole pixels: never resized
        v.setContentDescription(t(a, "QR code with the app's link"));
        LinearLayout.LayoutParams at = new LinearLayout.LayoutParams(n * k, n * k);
        at.gravity = android.view.Gravity.CENTER_HORIZONTAL;
        v.setLayoutParams(at);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "Your friend points their phone's camera here."));
        box.group(v);
        TextView link = Ui.body(a, ShareLink.SHOWN);
        link.setGravity(android.view.Gravity.CENTER_HORIZONTAL);
        link.setTextIsSelectable(true);
        box.under(link);
        dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(a);
        s.setTitle(t(a, "Share 3decker-NX")).setView(box).setNegativeButton("Close", null);
        return s;
    }

    /** One more tap in the day's total: in the background, once, and whatever comes back changes nothing here */
    private static void count(String way) {
        if (HIT_URL.isEmpty()) return;
        Thread th = new Thread(() -> {
            try {
                java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(HIT_URL).openConnection();
                c.setConnectTimeout(8_000); c.setReadTimeout(8_000);
                c.setRequestMethod("POST"); c.setDoOutput(true);
                byte[] b = ShareLink.tap(way).getBytes(java.nio.charset.StandardCharsets.UTF_8);
                c.setFixedLengthStreamingMode(b.length);   // never sent again on its own
                c.setRequestProperty("Content-Type", "application/json");
                c.setRequestProperty("X-3decker-NX", "1");
                c.setRequestProperty("User-Agent", "3decker-NX");   // not Android's own, which names the phone
                try (java.io.OutputStream o = c.getOutputStream()) { o.write(b); }
                c.getResponseCode();
                c.disconnect();
            } catch (java.io.IOException | RuntimeException ignored) { }
        }, "share-count");
        th.setDaemon(true);
        th.start();
    }
}
