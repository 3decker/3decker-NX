package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * 3DECKER-NX: "We need more information". The reports this phone sent keep their number and the Worker's key (an HMAC of the number: only this
 * phone has it). When the owner labels a report necesita-info on GitHub and writes a question, the app shows it at start, in a popup, with a box
 * for the answer and the game's newest log (cleaned as a report's: Feedback.logExcerpt). Only the numbers and keys of this phone's own reports are
 * sent to ask; nothing else about the player. Reports sent by an app before this one kept no key and cannot be asked.
 */
public final class FollowUp {
    private FollowUp() {}

    static final String URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/followup");
    private static final String PREFS = "followup";
    private static final int KEEP = 30;                       // the newest reports remembered
    private static final long EVERY_MS = 60L * 60 * 1000;     // ask the Worker at most once an hour
    private static boolean checked;                           // once per process start

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }
    /** MODE_MULTI_PROCESS: the in-game menu's Send a report remembers its report in the game's process (InGamePanel), read again here in the launcher's */
    @SuppressWarnings("deprecation")
    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE | Context.MODE_MULTI_PROCESS); }

    /** After a report was sent: its number, key, game's title id (from the report's "game: Name (id)" line) and category (its "category: " line; report #217:
     *  a build report's question offers the preparation's log, not a game run's) */
    static void remember(Context c, String n, String key, String report) {
        if (n == null || key == null || !key.matches("[0-9a-f]{32}")) return;
        String r = report == null ? "" : report;
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("(?m)^game: .*\\(([0-9A-Fa-f]{16})\\)").matcher(r);
        String tid = m.find() ? m.group(1) : "";
        java.util.regex.Matcher k = java.util.regex.Pattern.compile("(?m)^category: ([a-z]+)$").matcher(r);
        StringBuilder out = new StringBuilder(n + "|" + key + "|" + tid + "|" + (k.find() ? k.group(1) : ""));
        int kept = 1;
        for (String l : prefs(c).getString("reports", "").split("\n")) {
            if (l.isEmpty() || l.startsWith(n + "|") || kept >= KEEP) continue;
            out.append('\n').append(l); kept++;
        }
        prefs(c).edit().putString("reports", out.toString()).apply();
        FollowUpJob.schedule(c);   // a notification when the developer asks about it (FollowUpJob)
    }

    /** The extra of the notification's tap (FollowUpJob): the report's number; MainActivity then shows its question at once */
    static final String EXTRA = "3decker_followup";
    static boolean fromNotification(android.content.Intent i) { return i != null && i.hasExtra(EXTRA); }

    static boolean hasReports(Context c) { return !URL.isEmpty() && !prefs(c).getString("reports", "").isEmpty(); }

    /** A question for the notification: report number, title and the developer's words; answer: the developer's answer to a question the player asked
     *  (Ask the developer, AskDevForm), not a question about a report */
    static final class Ask {
        final String n, id, title, text; final boolean answer;   // id: the developer's comment
        Ask(String n, String id, String title, String text, boolean answer) { this.n = n; this.id = id; this.title = title; this.text = text; this.answer = answer; }
    }

    /** 3DECKER-NX (Ask the developer): the Worker's ask is the answer to the player's own question (its kind, or the category kept with it) */
    static boolean isAnswer(org.json.JSONObject o, String[] kept) {
        return AskDev.CATEGORY.equals(o.optString("kind")) || kept != null && kept.length > 3 && AskDev.CATEGORY.equals(kept[3]);
    }

    /** FollowUpJob: the first question not answered, put aside or notified already; null when there is none. told() marks it once its notification is up */
    static Ask newQuestion(Context c) {
        if (URL.isEmpty()) return null;
        SharedPreferences p = prefs(c);
        StringBuilder r = new StringBuilder();
        java.util.Map<String, String[]> mine = new java.util.HashMap<>();
        for (String l : p.getString("reports", "").split("\n")) {
            String[] f = l.split("\\|", -1);
            if (f.length < 3) continue;
            if (r.length() > 0) r.append(',');
            r.append(f[0]).append('.').append(f[1]);
            mine.put(f[0], f);
        }
        if (r.length() == 0) return null;
        String[] got = check(r.toString());
        if (got == null) return null;
        try {
            org.json.JSONArray asks = new org.json.JSONObject(got[0]).optJSONArray("asks");
            if (asks == null) return null;
            java.util.Set<String> seen = p.getStringSet("seen", java.util.Collections.emptySet()), told = p.getStringSet("notified", java.util.Collections.emptySet());
            for (int i = 0; i < asks.length(); i++) {
                org.json.JSONObject o = asks.getJSONObject(i);
                String n = String.valueOf(o.optInt("n")), id = String.valueOf(o.optLong("id"));
                if (!mine.containsKey(n) || seen.contains(n + ":" + id) || told.contains(n + ":" + id)) continue;
                return new Ask(n, id, o.optString("title"), o.optString("text"), isAnswer(o, mine.get(n)));
            }
        } catch (org.json.JSONException e) { /* nothing to tell */ }
        return null;
    }

    /** The question's notification was posted: not posted again */
    static void told(Context c, Ask q) {
        java.util.Set<String> t = new java.util.HashSet<>(prefs(c).getStringSet("notified", java.util.Collections.emptySet()));
        t.add(q.n + ":" + q.id);
        prefs(c).edit().putStringSet("notified", t).apply();
    }

    /** After the thank-you of a sent report: Android 13+ asks once for notifications, so a question about the report can reach the player */
    static void askNotifications(android.app.Activity a) {
        if (android.os.Build.VERSION.SDK_INT < 33 || URL.isEmpty() || prefs(a).getBoolean("asked_notify", false)) return;
        if (a.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) == android.content.pm.PackageManager.PERMISSION_GRANTED) return;
        prefs(a).edit().putBoolean("asked_notify", true).apply();
        a.requestPermissions(new String[] {android.Manifest.permission.POST_NOTIFICATIONS}, 0x3f01);
    }

    /** At start: ask the Worker whether a report of this phone has a question, and show the first one not answered or put aside */
    static void onStart(MainActivity a) {
        if (checked || URL.isEmpty()) return;
        checked = true;
        FollowUpJob.schedule(a);
        if (System.currentTimeMillis() - prefs(a).getLong("asked_at", 0) < EVERY_MS) return;
        ask(a);
    }

    /** The control interface's followup command (dev.peanuts.ctl.Ctl): the same check at once; the number of reports asked about, -1 when there are none */
    public static int checkNow(MainActivity a) {
        if (URL.isEmpty()) return -1;
        checked = true;
        return ask(a);
    }

    private static int ask(MainActivity a) {
        SharedPreferences p = prefs(a);
        String reports = p.getString("reports", "");
        if (reports.isEmpty()) return -1;
        StringBuilder r = new StringBuilder();
        java.util.Map<String, String[]> byN = new java.util.HashMap<>();
        for (String l : reports.split("\n")) {
            String[] f = l.split("\\|", -1);
            if (f.length < 3) continue;
            if (r.length() > 0) r.append(',');
            r.append(f[0]).append('.').append(f[1]);
            byN.put(f[0], f);
        }
        if (r.length() == 0) return -1;
        String pairs = r.toString();
        new Thread(() -> {
            String[] got = check(pairs);
            if (got == null) return;
            // the hour starts only when there was nothing to show: a question shown and lost (the app closed, the phone folded) comes back at the next start
            boolean[] shown = {false};
            try {
                org.json.JSONArray asks = new org.json.JSONObject(got[0]).optJSONArray("asks");
                if (asks == null) return;
                java.util.Set<String> seen = p.getStringSet("seen", java.util.Collections.emptySet());
                for (int i = 0; i < asks.length(); i++) {
                    org.json.JSONObject o = asks.getJSONObject(i);
                    String n = String.valueOf(o.optInt("n")), id = String.valueOf(o.optLong("id"));
                    String[] f = byN.get(n);
                    if (f == null || seen.contains(n + ":" + id)) continue;
                    String title = o.optString("title"), text = o.optString("text");
                    boolean answer = isAnswer(o, f);
                    a.runOnUiThread(() -> {
                        if (a.isFinishing() || a.isDestroyed()) return;
                        if (answer) answer(a, n, f[1], id, title, text); else show(a, n, f[1], f[2], f.length > 3 ? f[3] : null, id, title, text);
                    });
                    shown[0] = true;
                    return;   // one at a time: the next one shows at a later start
                }
            } catch (org.json.JSONException e) { /* nothing to show */ }
            finally { if (!shown[0]) p.edit().putLong("asked_at", System.currentTimeMillis()).apply(); }
        }, "followup-check").start();
        return byN.size();
    }

    /** The question of report n: the owner's words, an answer box and "Attach the game's newest log" (a build report: the preparation's log, with the end of
     *  the failed step's own log, Feedback.stepLog). category: the report's ("build", ...), null for one remembered by an app before 1.6.1 */
    static void show(MainActivity a, String n, String key, String tid, String category, String id, String title, String text) {
        FollowUpJob.cancel(a, n);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "The developer has a question about your report #{}:").replace("{}", n) + "\n" + title);
        android.widget.TextView q = box.group(Ui.small(a, text));
        q.setTextIsSelectable(true);
        android.widget.EditText answer = new android.widget.EditText(a);
        answer.setHint(t(a, "Your answer (optional)"));
        answer.setMinLines(2); answer.setMaxLines(6);
        answer.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        box.group(answer);
        // an older report (no category kept) whose game was never played: its preparation's log
        boolean build = Feedback.Kind.BUILD.key.equals(category) || category == null && !tid.isEmpty() && FeedbackFlow.lastLog(a, tid) == null;
        java.io.File log = tid.isEmpty() ? null : build ? FeedbackFlow.buildLog(a, tid) : FeedbackFlow.lastLog(a, tid);
        android.widget.CheckBox attach = new android.widget.CheckBox(a);
        attach.setText(t(a, build ? "Attach the preparation log (its first and last lines, without file names, folders or keys): it shows where it stopped"
                : "Attach the game's newest log (without file names, folders or keys): play until the problem happens again first, then answer"));
        attach.setChecked(true);
        if (log != null) box.group(attach);
        box.note(t(a, "Your answer is added to the public report on GitHub."));
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "We need more information")).setView(box);
        sh.setPositiveButton("Send", (d, w) -> send(a, n, key, id, Feedback.scrubWords(answer.getText().toString().trim(), 3000), log != null && attach.isChecked() ? log : null));   // no paths, file names or e-mail, as a report
        sh.setNeutralButton("Don't ask again", (d, w) -> seen(a, n, id));
        sh.setNegativeButton("Later", (d, w) -> prefs(a).edit().putLong("asked_at", 0).apply());   // asked again at the next start
        sh.show();
    }

    /** 3DECKER-NX (Ask the developer): the developer's answer to the player's question n, with a box to answer back (posted through /followup like a
     *  report's answer). Answered, closed or opened on GitHub, that answer is not shown again; the developer's next one is */
    static void answer(MainActivity a, String n, String key, String id, String title, String text) {
        FollowUpJob.cancel(a, n);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "The developer answered your question #{}:").replace("{}", n) + "\n" + title);
        android.widget.TextView q = box.group(Ui.small(a, text));
        q.setTextIsSelectable(true);
        android.widget.EditText reply = new android.widget.EditText(a);
        reply.setHint(t(a, "Your reply (optional)"));
        reply.setMinLines(2); reply.setMaxLines(6);
        reply.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        box.group(reply);
        box.note(t(a, "Your reply is added to your public question on GitHub. Don't write personal data (email, phone)."));
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "Answer from the developer")).setView(box);
        sh.setPositiveButton("Send", (d, w) -> send(a, n, key, id, Feedback.scrubWords(reply.getText().toString().trim(), 3000), null, true));
        sh.setNeutralButton("See it", (d, w) -> { seen(a, n, id); a.openLink("https://github.com/" + Feedback.REPO + "/issues/" + n); });
        sh.setNegativeButton("Close", (d, w) -> seen(a, n, id));
        android.app.AlertDialog dialog = sh.show();
        android.widget.Button send = dialog.getButton(android.content.DialogInterface.BUTTON_POSITIVE);
        if (send == null) return;
        send.setEnabled(false);   // a reply first; Close puts the answer away
        reply.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
            @Override public void afterTextChanged(android.text.Editable s) { send.setEnabled(s.toString().trim().length() > 0); }
        });
    }

    private static void seen(Context c, String n, String id) {
        java.util.Set<String> s = new java.util.HashSet<>(prefs(c).getStringSet("seen", java.util.Collections.emptySet()));
        s.add(n + ":" + id);
        prefs(c).edit().putStringSet("seen", s).apply();
    }

    private static void send(MainActivity a, String n, String key, String id, String text, java.io.File log) { send(a, n, key, id, text, log, false); }

    /** answer: a reply to the developer's answer to the player's question (Ask the developer) */
    private static void send(MainActivity a, String n, String key, String id, String text, java.io.File log, boolean answer) {
        if (text.isEmpty() && log == null) { dev.peanuts.ui.Toasts.makeText(a, t(a, "Write an answer or attach the log."), android.widget.Toast.LENGTH_LONG).show(); return; }
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Sending…"), android.widget.Toast.LENGTH_SHORT).show();
        String once = SendOnce.key("followup", n, id, text, String.valueOf(log));
        if (!SendOnce.begin(once)) return;   // 3DECKER-NX: on its way already
        new Thread(() -> {
            String excerpt = Feedback.logExcerpt(log);
            int code = post(body(n, key, text, excerpt));
            if (code == 413 && excerpt != null) code = post(body(n, key, text, Feedback.logExcerpt(log, 16_000)));
            int got = code;
            SendOnce.end(once);
            a.runOnUiThread(() -> {
                if (got / 100 == 2 || got == 409) seen(a, n, id);   // 409: the question was closed meanwhile
                if (a.isFinishing() || a.isDestroyed()) return;
                if (got / 100 == 2)   // a window, not a toast: the player sees that the answer arrived (a toast went by unnoticed in testing)
                    new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Answer sent"))
                            .setMessage(t(a, answer ? "Thank you! Your reply was added to your question #{}." : "Thank you! Your answer was added to report #{}.").replace("{}", n))
                            .setPositiveButton("OK", null).show();
                else dev.peanuts.ui.Toasts.makeText(a, t(a, answer ? "Could not send it. The answer shows again at the next start." : "Could not send it. It will be asked again at the next start."), android.widget.Toast.LENGTH_LONG).show();
                if (got / 100 != 2 && got != 409) prefs(a).edit().putLong("asked_at", 0).apply();
            });
        }, "followup-send").start();
    }

    private static String body(String n, String key, String text, String log) {
        try {
            org.json.JSONObject o = new org.json.JSONObject();
            o.put("n", Integer.parseInt(n)); o.put("key", key); o.put("text", text);
            if (log != null) o.put("log", log);
            return o.toString();
        } catch (org.json.JSONException | NumberFormatException e) { return "{}"; }
    }

    /** The questions on these reports ("n.key,n.key"): the keys go in a POST body (POST /followup/check), not in a URL that logs keep;
     *  a Worker without that route (404) is asked the 1.5.4 way, GET /followup?r= */
    private static String[] check(String pairs) {
        int[] code = {0};
        String[] got = fetch(URL + "/check", "{\"r\":" + org.json.JSONObject.quote(pairs) + "}", code);
        return got == null && code[0] == 404 ? fetch(URL + "?r=" + pairs, null, code) : got;
    }

    /** GET (body null) or POST with the app's header: {answer}, or null when there is none (code[0]: the HTTP status, 0 when none came) */
    private static String[] fetch(String url, String body, int[] code) {
        try {
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(url).openConnection();
            c.setConnectTimeout(10_000); c.setReadTimeout(20_000);
            c.setRequestProperty("X-3decker-NX", "1");
            c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
            if (body != null) {
                byte[] b = body.getBytes(java.nio.charset.StandardCharsets.UTF_8);
                c.setRequestMethod("POST"); c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                c.setFixedLengthStreamingMode(b.length);
                try (java.io.OutputStream o = c.getOutputStream()) { o.write(b); }
            }
            code[0] = c.getResponseCode();
            if (code[0] != 200) { c.disconnect(); return null; }
            try (java.io.InputStream i = c.getInputStream()) {
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[4096]; int r;
                while ((r = i.read(buf)) > 0 && out.size() < 65536) out.write(buf, 0, r);
                return new String[]{new String(out.toByteArray(), java.nio.charset.StandardCharsets.UTF_8)};
            } finally { c.disconnect(); }
        } catch (java.io.IOException | RuntimeException e) { return null; }
    }

    private static int post(String json) {
        try {
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(URL).openConnection();
            c.setConnectTimeout(15_000); c.setReadTimeout(30_000);
            c.setRequestMethod("POST"); c.setDoOutput(true);
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            c.setRequestProperty("X-3decker-NX", "1");
            c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
            byte[] bytes = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
            c.setFixedLengthStreamingMode(bytes.length);   // 3DECKER-NX: never sent again on its own (FeedbackFlow.post)
            try (java.io.OutputStream o = c.getOutputStream()) { o.write(bytes); }
            int code = c.getResponseCode();
            c.disconnect();
            return code;
        } catch (java.io.IOException | RuntimeException e) { return -1; }
    }
}
