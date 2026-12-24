package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.DialogInterface;
import android.os.Build;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/**
 * 3DECKER-NX: "How is 3decker-NX going for you?" on Home, after an update of the app and then once a week (Opinion.due), and always from Settings › Help › Give us your
 * opinion. It waits a moment and shows only over a Home with nothing else on it: never over a game or beside another window. What was typed stays when a fold makes the
 * screen anew and when it could not be sent.
 */
final class OpinionForm {
    private OpinionForm() {}

    static final String URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/opinion");
    private static final String OFF = "opinion_off", VERSION = "opinion_version", AT = "opinion_at";
    private static final long WAIT_MS = 1500;

    /** The form that shows, and what it holds */
    private static final class Form { MainActivity a; boolean asked; int stars; String text = "", recommend = ""; }
    private static Form form;
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;
    private static java.lang.ref.WeakReference<MainActivity> home = new java.lang.ref.WeakReference<>(null);

    private static String t(android.content.Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** Home shows and nothing else was offered: asks in a moment, if it is time and Home still has the screen to itself */
    static void later(MainActivity a) {
        if (URL.isEmpty() || !dev.peanuts.PeanutsPrefs.setupDone(a) || form != null || !due(a)) return;
        if (waiting != null) MAIN.removeCallbacks(waiting);
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (form == null && a.resumed && !a.isFinishing() && !a.isDestroyed() && a.onHome() && a.hasWindowFocus() && !dev.peanuts.Installer.gameRunning(a) && due(a)) show(a, new Form(), true);
        }, WAIT_MS);
    }

    private static boolean due(MainActivity a) {
        android.content.SharedPreferences p = Prefs.of(a);
        long installed = 0, updated = 0;
        try {
            android.content.pm.PackageInfo i = a.getPackageManager().getPackageInfo(a.getPackageName(), 0);
            installed = i.firstInstallTime; updated = i.lastUpdateTime;
        } catch (android.content.pm.PackageManager.NameNotFoundException e) { return false; }
        return Opinion.due(p.getBoolean(OFF, false), BuildConfig.VERSION_NAME, p.getString(VERSION, null), p.getLong(AT, 0), installed, updated, System.currentTimeMillis());
    }

    /** From Settings, whenever the player wants */
    static void open(MainActivity a) {
        if (URL.isEmpty()) { a.openLink(dev.peanuts.ui.AboutData.REQUEST_GAME); return; }
        show(a, new Form(), false);
    }

    /** Home shows (again): a form whose screen a fold closed comes back on this one; any other one left is let go */
    static void resume(MainActivity a) {
        home = new java.lang.ref.WeakReference<>(a);
        ShareApp.resume(a);   // the thank-you with the link to share, as this form
        Form f = form;
        if (f == null || f.a == a) return;
        form = null;
        if (f.a.isChangingConfigurations()) show(a, f, f.asked);
    }

    private static void asked(MainActivity a) {
        Prefs.of(a).edit().putString(VERSION, BuildConfig.VERSION_NAME).putLong(AT, System.currentTimeMillis()).apply();
    }

    private static String app() { return "3decker-NX " + BuildConfig.VERSION_NAME + " " + BuildConfig.NX_FLAVOR; }
    private static String device() { return Build.MANUFACTURER + " " + Build.MODEL; }
    private static String gpu(MainActivity a) {
        String g = GpuGl.name() != null ? GpuGl.name() : Prefs.of(a).getString(LightMode.GPU_KEY, "");
        return g.replace("Qualcomm ", "").replace("(TM) ", "");
    }
    private static String android() { return Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")"; }
    private static String lang(MainActivity a) { String l = dev.peanuts.ui.Lang.lang(a); return l.isEmpty() ? "en" : l; }

    /** asked: Home asks (Not now, Don't ask again); else the player opened it */
    private static void show(MainActivity a, Form f, boolean asked) {
        f.a = a;
        f.asked = asked;
        form = f;
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "Tap the stars. It helps us know what to improve."));
        TextView lines = Ui.small(a, "");
        lines.setTypeface(android.graphics.Typeface.MONOSPACE);
        EditText text = new EditText(a);
        text.setText(f.text);
        text.setMinLines(2);
        text.setMaxLines(5);
        text.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        text.setFilters(new android.text.InputFilter[] {new android.text.InputFilter.LengthFilter(Opinion.TEXT_MAX)});
        text.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
            @Override public void afterTextChanged(android.text.Editable e) { f.text = e.toString(); }
        });
        LinearLayout row = new LinearLayout(a);
        Button[] stars = new Button[5];
        LinearLayout friend = new LinearLayout(a);
        Button[] would = new Button[3];
        Button[] send = {null};
        Runnable paint = () -> {
            for (int i = 0; i < 5; i++) {
                stars[i].setText(i < f.stars ? "★" : "☆");
                stars[i].setTextColor(a.getColor(i < f.stars ? R.color.bn_accent : R.color.bn_text_2));
                stars[i].setSelected(i == f.stars - 1);
            }
            text.setHint(t(a, f.stars == 1 || f.stars == 2 ? "What went wrong? (optional)" : "Your comment (optional)"));
            for (int i = 0; i < 3; i++) {
                boolean on = Opinion.RECOMMEND[i].equals(f.recommend);
                String word = t(a, Opinion.RECOMMEND_WORDS[i]);
                would[i].setText(on ? "✓ " + word : word);
                would[i].setContentDescription(word);
                would[i].setSelected(on);
                would[i].setTextColor(a.getColor(on ? R.color.bn_accent : R.color.bn_text_2));
            }
            lines.setText(Opinion.lines(f.stars, f.recommend, app(), device(), gpu(a), android(), lang(a)));
            if (send[0] != null) send[0].setEnabled(f.stars > 0);
        };
        for (int i = 0; i < 5; i++) {
            int n = i + 1;
            stars[i] = Ui.button(a, "☆", Ui.Kind.QUIET, v -> { f.stars = n; paint.run(); });
            stars[i].setTextSize(30);
            stars[i].setPadding(0, 0, 0, 0);
            stars[i].setMinWidth(0);
            stars[i].setMinimumWidth(0);
            stars[i].setContentDescription(t(a, n == 1 ? "1 star" : "{} stars").replace("{}", String.valueOf(n)));
            row.addView(stars[i], new LinearLayout.LayoutParams(0, Ui.dp(a, 56), 1));
        }
        box.group(row);
        for (int i = 0; i < 3; i++) {
            String is = Opinion.RECOMMEND[i];
            would[i] = Ui.button(a, "", Ui.Kind.QUIET, v -> { f.recommend = is.equals(f.recommend) ? "" : is; paint.run(); });   // the same one again: no answer
            friend.addView(would[i], new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        }
        box.group(dev.peanuts.ui.Sheet.heading(a, t(a, "Would you recommend it to a friend? (optional)")));
        box.under(friend);
        box.group(text);
        box.note(t(a, "Opinions are public on GitHub: don't write personal data (email, phone). This goes with your comment:"));
        box.under(lines);
        Button privacy = Ui.button(a, t(a, "Privacy"), Ui.Kind.QUIET, v -> dev.peanuts.ui.LegalText.privacy(a));
        privacy.setLayoutParams(new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        box.add(privacy, dev.peanuts.ui.Sheet.NOTE);

        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "How is 3decker-NX going for you?")).setView(box);
        sh.setPositiveButton("Send", (d, w) -> send(a, f));
        sh.setNegativeButton(asked ? "Not now" : "Cancel", null);
        if (asked) sh.setNeutralButton("Don't ask again", (d, w) -> Prefs.of(a).edit().putBoolean(OFF, true).apply());
        sh.setOnDismissListener(d -> {
            if (form != f || f.a != a || a.isChangingConfigurations()) return;   // a fold: resume shows it again
            form = null;
            asked(a);
        });
        AlertDialog dialog = sh.show();
        send[0] = dialog.getButton(DialogInterface.BUTTON_POSITIVE);
        paint.run();
    }

    private static void send(MainActivity a, Form f) {
        String json = Opinion.sendBody(f.stars, f.recommend, f.text, app(), device(), gpu(a), android(), lang(a));
        String once = SendOnce.key("opinion", json);
        if (!SendOnce.begin(once)) return;   // on its way already
        Toast.makeText(a, t(a, "Sending…"), Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            int got = post(json);
            SendOnce.end(once);
            a.runOnUiThread(() -> done(a, f, got));
        }, "opinion-send").start();
    }

    /** The POST's HTTP code (-1: none) */
    private static int post(String json) {
        try {
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(URL).openConnection();
            c.setConnectTimeout(15_000); c.setReadTimeout(30_000);
            c.setRequestMethod("POST"); c.setDoOutput(true);
            byte[] bytes = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
            c.setFixedLengthStreamingMode(bytes.length);   // never sent again on its own (FeedbackFlow.post)
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            c.setRequestProperty("X-3decker-NX", "1");
            c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
            try (java.io.OutputStream o = c.getOutputStream()) { o.write(bytes); }
            int code = c.getResponseCode();
            c.disconnect();
            return code;
        } catch (java.io.IOException | RuntimeException e) { return -1; }
    }

    private static void done(MainActivity from, Form f, int got) {
        MainActivity now = home.get(), a = (from.isFinishing() || from.isDestroyed()) && now != null && now.resumed ? now : from;   // a fold while it was sent: on the new screen
        if (a.isFinishing() || a.isDestroyed()) {   // the screen was made anew meanwhile: said in a line, on whichever shows
            Toast.makeText(a.getApplicationContext(), t(a, got == 200 ? "Your opinion was sent. Thank you!" : "Could not send it"), Toast.LENGTH_LONG).show();
            return;
        }
        if (got == 200) {
            ShareApp.thanks(a, f.stars);
            return;
        }
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Could not send it"))
                .setMessage(t(a, got == 429 ? "Too many opinions today. Try again tomorrow from Settings, Help." : "Check the internet connection and try again."))
                .setPositiveButton(t(a, "Back to my opinion"), (d, w) -> show(a, f, false))
                .setNegativeButton("Close", null).show();
    }
}
