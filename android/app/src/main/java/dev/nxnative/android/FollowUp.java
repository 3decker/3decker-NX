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

    /** After a report was sent: its number, key and game's title id (from the report's "game: Name (id)" line) */
    static void remember(Context c, String n, String key, String report) {
        if (n == null || key == null || !key.matches("[0-9a-f]{32}")) return;
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("(?m)^game: .*\\(([0-9A-Fa-f]{16})\\)").matcher(report == null ? "" : report);
        String tid = m.find() ? m.group(1) : "";
        StringBuilder out = new StringBuilder(n + "|" + key + "|" + tid);
        int kept = 1;
        for (String l : prefs(c).getString("reports", "").split("\n")) {
            if (l.isEmpty() || l.startsWith(n + "|") || kept >= KEEP) continue;
            out.append('\n').append(l); kept++;
        }
        prefs(c).edit().putString("reports", out.toString()).apply();
    }

    /** At start: ask the Worker whether a report of this phone has a question, and show the first one not answered or put aside */
    static void onStart(MainActivity a) {
        if (checked || URL.isEmpty()) return;
        checked = true;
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
                    a.runOnUiThread(() -> { if (!a.isFinishing() && !a.isDestroyed()) show(a, n, f[1], f[2], id, title, text); });
                    shown[0] = true;
                    return;   // one at a time: the next one shows at a later start
                }
            } catch (org.json.JSONException e) { /* nothing to show */ }
            finally { if (!shown[0]) p.edit().putLong("asked_at", System.currentTimeMillis()).apply(); }
        }, "followup-check").start();
        return byN.size();
    }

    /** The question of report n: the owner's words, an answer box and "Attach the game's newest log" */
    static void show(MainActivity a, String n, String key, String tid, String id, String title, String text) {
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "The developer has a question about your report #{}:").replace("{}", n) + "\n" + title);
        android.widget.TextView q = box.group(Ui.small(a, text));
        q.setTextIsSelectable(true);
        android.widget.EditText answer = new android.widget.EditText(a);
        answer.setHint(t(a, "Your answer (optional)"));
        answer.setMinLines(2); answer.setMaxLines(6);
        answer.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        box.group(answer);
        java.io.File log = tid.isEmpty() ? null : FeedbackFlow.lastLog(a, tid);
        android.widget.CheckBox attach = new android.widget.CheckBox(a);
        attach.setText(t(a, "Attach the game's newest log (without file names, folders or keys): play until the problem happens again first, then answer"));
        attach.setChecked(true);
        if (log != null) box.group(attach);
        box.note(t(a, "Your answer is added to the public report on GitHub."));
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "We need more information")).setView(box);
        sh.setPositiveButton("Send", (d, w) -> send(a, n, key, id, Feedback.scrub(answer.getText().toString().trim(), 3000), log != null && attach.isChecked() ? log : null));   // no paths, file names or e-mail, as a report
        sh.setNeutralButton("Don't ask again", (d, w) -> seen(a, n, id));
        sh.setNegativeButton("Later", (d, w) -> prefs(a).edit().putLong("asked_at", 0).apply());   // asked again at the next start
        sh.show();
    }

    private static void seen(Context c, String n, String id) {
        java.util.Set<String> s = new java.util.HashSet<>(prefs(c).getStringSet("seen", java.util.Collections.emptySet()));
        s.add(n + ":" + id);
        prefs(c).edit().putStringSet("seen", s).apply();
    }

    private static void send(MainActivity a, String n, String key, String id, String text, java.io.File log) {
        if (text.isEmpty() && log == null) { android.widget.Toast.makeText(a, t(a, "Write an answer or attach the log."), android.widget.Toast.LENGTH_LONG).show(); return; }
        android.widget.Toast.makeText(a, t(a, "Sending…"), android.widget.Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            String excerpt = Feedback.logExcerpt(log);
            int code = post(body(n, key, text, excerpt));
            if (code == 413 && excerpt != null) code = post(body(n, key, text, Feedback.logExcerpt(log, 16_000)));
            int got = code;
            a.runOnUiThread(() -> {
                if (got / 100 == 2 || got == 409) seen(a, n, id);   // 409: the question was closed meanwhile
                if (a.isFinishing() || a.isDestroyed()) return;
                android.widget.Toast.makeText(a, t(a, got / 100 == 2 ? "Thank you! Your answer was added to report #{}." : "Could not send it. It will be asked again at the next start.").replace("{}", n),
                        android.widget.Toast.LENGTH_LONG).show();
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
            try (java.io.OutputStream o = c.getOutputStream()) { o.write(json.getBytes(java.nio.charset.StandardCharsets.UTF_8)); }
            int code = c.getResponseCode();
            c.disconnect();
            return code;
        } catch (java.io.IOException | RuntimeException e) { return -1; }
    }
}
