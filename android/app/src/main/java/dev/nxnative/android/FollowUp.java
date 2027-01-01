package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * 3DECKER-NX: "We need more information", and from 1.8.0 "News about your report" (the label aviso: something to tell, nothing to answer; Close or Still happens). The reports this phone sent keep their number and the Worker's key (an HMAC of the number: only this
 * phone has it). When the owner labels a report necesita-info on GitHub and writes a question, the app shows it at start, in a popup, with a box
 * for the answer and the game's newest log (cleaned as a report's: Feedback.logExcerpt). Only the numbers and keys of this phone's own reports are
 * sent to ask; nothing else about the player. At the start it waits for a Home with nothing else on it (OpinionForm.busy), and shows one window a start. Reports sent by an app before this one kept no key and cannot be asked.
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
     *  a build report's question offers the preparation's log, not a game run's), and from 1.8.0 the app's version and what WorksNow needs (ReportList) */
    static void remember(Context c, String n, String key, String report) {
        if (n == null || key == null || !key.matches("[0-9a-f]{32}")) return;
        StringBuilder out = new StringBuilder(ReportList.line(n, key, report));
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

    /** The reports kept, for the report form and WorksNow */
    static String kept(Context c) { return prefs(c).getString("reports", ""); }

    static boolean hasReports(Context c) { return !URL.isEmpty() && !prefs(c).getString("reports", "").isEmpty(); }

    /** What the developer wrote, for the notification: report number, title, words and kind (ReportList: a question about a report, news about it, or the answer to a question
     *  the player asked with Ask the developer, AskDevForm) */
    static final class Ask {
        final String n, id, title, text, kind;   // id: the developer's comment
        Ask(String n, String id, String title, String text, String kind) { this.n = n; this.id = id; this.title = title; this.text = text; this.kind = kind; }
    }

    private static String category(String[] kept) { return kept != null && kept.length > 3 ? kept[3] : ""; }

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
                String kind = ReportList.kindOf(o.optString("kind"), category(mine.get(n)));
                if (!ReportList.shows(kind, category(mine.get(n)))) continue;
                return new Ask(n, id, o.optString("title"), o.optString("text"), kind);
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
        boolean soon = System.currentTimeMillis() - prefs(a).getLong("asked_at", 0) < EVERY_MS;
        checking = true;
        if (!soon && ask(a, false) >= 0) return;
        if (TeamReplies.due(a)) new Thread(() -> checked(a), "reply-check").start(); else checking = false;   // no report to ask about now: the team's answers alone
    }

    /** The control interface's followup command (dev.peanuts.ctl.Ctl): the same check at once; the number of reports asked about, -1 when there are none */
    public static int checkNow(MainActivity a) {
        if (URL.isEmpty()) return -1;
        checked = true;
        return ask(a, true);
    }

    // ---- The window waits for Home (3DECKER-NX) ----

    /** What the developer wrote about one report, and what the player typed so far (a fold makes the screen anew) */
    private static final class Item {
        MainActivity a; String n, key, tid, category, id, title, text, kind, draft = ""; boolean still;
    }
    private static Item owed, open;   // to show once Home is free; showing now
    private static boolean shown;     // a window about a report, or the opinion's, showed in this start (this process)
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;

    private static volatile boolean checking;   // the start's check still asks: the opinion window lets it come first

    /** A window about a report is due, or the start's checks (this one and TeamReplies') still run */
    static boolean owed() { return owed != null || checking; }
    static boolean windowShown() { return shown; }
    static void windowIsShown() { shown = true; }
    static void windowGone() { shown = false; }   // Wishes: its window was left unread

    /** Home may be free now (OpinionForm.again's places): shows what is owed after a moment, unless a window showed already in this start; then it comes at the next one */
    static void again(MainActivity a) {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
        if (owed == null) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (owed == null || OpinionForm.showing()) return;   // its closing gives Home the focus: again() comes back
            if (shown) { owed = null; return; }
            String busy = OpinionForm.busy(a);
            if (busy != null) { android.util.Log.i("nxnative", "report window not shown: " + busy + "; it waits for Home"); return; }
            Item i = owed;
            owed = null;
            show(a, i);
            OpinionForm.again(a);
        }, 600);
    }

    /** Home shows (again): the window of a screen that a fold closed, on this one */
    static void resume(MainActivity a) {
        Item i = open;
        if (i == null || i.a == a) return;
        open = null;
        if (i.a.isChangingConfigurations()) show(a, i);
    }

    private static void show(MainActivity a, Item i) {
        i.a = a;
        open = i;
        shown = true;
        if (ReportList.QUESTION.equals(i.kind)) answer(a, i);
        else if (ReportList.NEWS.equals(i.kind) && !i.still) news(a, i);
        else question(a, i);
    }

    /** The window closed: not to come back with the next screen, unless a fold closed it */
    private static void closed(MainActivity a, Item i) { if (open == i && i.a == a && !a.isChangingConfigurations()) open = null; }

    private static void keep(android.widget.EditText e, Item i) {
        e.setText(i.draft);
        e.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
            @Override public void afterTextChanged(android.text.Editable s) { i.draft = s.toString(); }
        });
    }

    /** now: the player tapped the notification: the window at once, over whatever Home shows */
    private static int ask(MainActivity a, boolean now) {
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
            String[] got = null;
            try { got = check(pairs); }
            finally { if (got == null) checked(a); }
            if (got == null) return;
            // the hour starts only when there was nothing to show: a question shown and lost (the app closed, the phone folded) comes back at the next start
            boolean[] found = {false};
            try {
                org.json.JSONArray asks = new org.json.JSONObject(got[0]).optJSONArray("asks");
                if (asks == null) return;
                java.util.Set<String> seen = p.getStringSet("seen", java.util.Collections.emptySet());
                for (int i = 0; i < asks.length(); i++) {
                    org.json.JSONObject o = asks.getJSONObject(i);
                    String n = String.valueOf(o.optInt("n")), id = String.valueOf(o.optLong("id"));
                    String[] f = byN.get(n);
                    if (f == null || seen.contains(n + ":" + id)) continue;
                    Item it = new Item();
                    it.n = n; it.key = f[1]; it.tid = f[2]; it.category = f.length > 3 ? f[3] : null; it.id = id; it.title = o.optString("title"); it.text = o.optString("text");
                    it.kind = ReportList.kindOf(o.optString("kind"), category(f));
                    it.draft = Unsent.answer(p.getString(UNSENT, ""), n + ":" + id, System.currentTimeMillis());   // the words of an answer that could not be sent
                    if (!ReportList.shows(it.kind, category(f))) continue;
                    a.runOnUiThread(() -> {
                        if (now && !a.isFinishing() && !a.isDestroyed()) { owed = null; show(a, it); return; }
                        owed = it;   // also when this screen is gone (a fold): the new one asks again()
                        if (a.resumed) again(a);
                    });
                    found[0] = true;
                    return;   // one at a time: the next one shows at a later start
                }
            } catch (org.json.JSONException e) { /* nothing to show */ }
            finally {
                if (!found[0]) p.edit().putLong("asked_at", System.currentTimeMillis()).apply();
                checked(a);
            }
        }, "followup-check").start();
        return byN.size();
    }

    /** The start's check ended (not on the screen's thread): the team's answers to the player's comments are asked for right behind it, at most once a day, and then the other
     *  windows need not wait any more */
    private static void checked(MainActivity a) {
        TeamReplies.check(a.getApplicationContext());
        a.runOnUiThread(() -> { checking = false; if (a.resumed) OpinionForm.again(a); });
    }

    /** News about a report: read, and that is all, or it still happens, which opens the answer box with the newest log */
    private static void news(MainActivity a, Item i) {
        FollowUpJob.cancel(a, i.n);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, ReportList.heading(i.kind, i.text)).replace("{}", i.n) + "\n" + i.title);
        box.group(Ui.small(a, i.text)).setTextIsSelectable(true);
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, ReportList.title(i.kind, i.text))).setView(box);
        sh.setPositiveButton("Close", (d, w) -> seen(a, i.n, i.id));
        sh.setNegativeButton("Still happens", (d, w) -> { i.still = true; MAIN.post(() -> { if (!a.isFinishing() && !a.isDestroyed()) show(a, i); }); });
        sh.setOnCancelListener(d -> seen(a, i.n, i.id));   // Back, as Close
        sh.setOnDismissListener(d -> { if (!i.still) closed(a, i); });
        sh.show().setCanceledOnTouchOutside(false);   // a tap meant for Home as it opened does not close it unread
    }

    /** The question of a report: the owner's words, an answer box and "Attach the game's newest log" (a build report: the preparation's log, with the end of
     *  the failed step's own log, Feedback.stepLog); also news that the player says still happens (still). category: the report's ("build", ...), null for one
     *  remembered by an app before 1.6.1 */
    private static void question(MainActivity a, Item i) {
        FollowUpJob.cancel(a, i.n);
        String n = i.n, key = i.key, tid = i.tid, category = i.category, id = i.id;
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        if (i.still) box.text(t(a, "Tell the developer what happens now. The newest log helps the most."));
        else {
            box.text(t(a, ReportList.heading(i.kind, i.text)).replace("{}", n) + "\n" + i.title);
            box.group(Ui.small(a, i.text)).setTextIsSelectable(true);
        }
        android.widget.EditText answer = new android.widget.EditText(a);
        answer.setHint(t(a, "Your answer (optional)"));
        answer.setMinLines(2); answer.setMaxLines(6);
        answer.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        keep(answer, i);
        box.group(answer);
        // an older report (no category kept) whose game was never played: its preparation's log
        boolean build = Feedback.Kind.BUILD.key.equals(category) || category == null && !tid.isEmpty() && FeedbackFlow.lastLog(a, tid) == null;
        java.io.File log = tid.isEmpty() ? null : build ? FeedbackFlow.buildLog(a, tid) : FeedbackFlow.lastLog(a, tid);
        android.widget.CheckBox attach = new android.widget.CheckBox(a);
        attach.setText(t(a, build ? "Attach the preparation log (its first and last lines and some from between, without file names, folders or keys): it shows where it stopped"
                : "Attach the game's newest log (without file names, folders or keys): play until the problem happens again first, then answer"));
        attach.setChecked(true);
        SentLog sent = SentLog.of(log);
        if (log != null) {
            box.group(attach);
            SentLogUi logPart = new SentLogUi(a, sent);   // 3DECKER-NX: the very text that goes, as a report's window shows it
            box.under(logPart);
            attach.setOnCheckedChangeListener((v, on) -> logPart.show(on ? sent : null));
        }
        box.note(t(a, i.still ? "Your answer and the app's version are added to the public report on GitHub." : "Your answer is added to the public report on GitHub."));
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, i.still ? "Still happens" : ReportList.title(i.kind, i.text))).setView(box);
        sh.setPositiveButton("Send", (d, w) -> {
            String words = Feedback.scrubWords(answer.getText().toString().trim(), i.still ? 2900 : 3000);   // no paths, file names or e-mail, as a report
            send(a, n, key, id, i.still ? ReportList.still(BuildConfig.VERSION_NAME, words) : words, words, attach.isChecked() ? sent : null, false);
        });
        sh.setNeutralButton("Don't ask again", (d, w) -> seen(a, n, id));
        sh.setNegativeButton("Later", (d, w) -> prefs(a).edit().putLong("asked_at", 0).apply());   // asked again at the next start
        sh.setOnDismissListener(d -> closed(a, i));
        sh.show();
    }

    /** 3DECKER-NX (Ask the developer): the developer's answer to the player's question n, with a box to answer back (posted through /followup like a
     *  report's answer). Answered, closed or opened on GitHub, that answer is not shown again; the developer's next one is */
    private static void answer(MainActivity a, Item i) {
        String n = i.n, key = i.key, id = i.id;
        FollowUpJob.cancel(a, n);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, ReportList.heading(i.kind, i.text)).replace("{}", n) + "\n" + i.title);
        android.widget.TextView q = box.group(Ui.small(a, i.text));
        q.setTextIsSelectable(true);
        android.widget.EditText reply = new android.widget.EditText(a);
        reply.setHint(t(a, "Your reply (optional)"));
        reply.setMinLines(2); reply.setMaxLines(6);
        reply.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        keep(reply, i);
        box.group(reply);
        box.note(t(a, "Your reply is added to your public question on GitHub. Don't write personal data (email, phone)."));
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, ReportList.title(i.kind, i.text))).setView(box);
        sh.setPositiveButton("Send", (d, w) -> send(a, n, key, id, Feedback.scrubWords(reply.getText().toString().trim(), 3000), null, true));
        sh.setNeutralButton("See it", (d, w) -> { seen(a, n, id); a.openLink("https://github.com/" + Feedback.REPO + "/issues/" + n); });
        sh.setNegativeButton("Close", (d, w) -> seen(a, n, id));
        sh.setOnDismissListener(d -> closed(a, i));
        android.app.AlertDialog dialog = sh.show();
        android.widget.Button send = dialog.getButton(android.content.DialogInterface.BUTTON_POSITIVE);
        if (send == null) return;
        send.setEnabled(!i.draft.trim().isEmpty());   // a reply first; Close puts the answer away
        reply.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
            @Override public void afterTextChanged(android.text.Editable s) { send.setEnabled(s.toString().trim().length() > 0); }
        });
    }

    private static void seen(Context c, String n, String id) {
        java.util.Set<String> s = new java.util.HashSet<>(prefs(c).getStringSet("seen", java.util.Collections.emptySet()));
        s.add(n + ":" + id);
        prefs(c).edit().putStringSet("seen", s).putString(UNSENT, Unsent.withAnswer(prefs(c).getString(UNSENT, ""), n + ":" + id, null, System.currentTimeMillis())).apply();
    }

    /** 3DECKER-NX (report #1179: answers refused for a whole day, and each time the words were gone): the words of answers that could not be sent, in the box again when their
     *  window shows (Unsent.withAnswer); gone once sent or put away */
    private static final String UNSENT = "unsent_answers";

    private static void send(MainActivity a, String n, String key, String id, String text, SentLog log, boolean answer) { send(a, n, key, id, text, text, log, answer); }

    /** answer: a reply to the developer's answer to the player's question (Ask the developer); words: what the player wrote of the text, kept when it cannot be sent */
    private static void send(MainActivity a, String n, String key, String id, String text, String words, SentLog log, boolean answer) {
        if (text.isEmpty() && log == null) { dev.peanuts.ui.Toasts.makeText(a, t(a, "Write an answer or attach the log."), android.widget.Toast.LENGTH_LONG).show(); return; }
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Sending…"), android.widget.Toast.LENGTH_SHORT).show();
        String once = SendOnce.key("followup", n, id, text, log == null ? "null" : log.name);
        if (!SendOnce.begin(once)) return;   // 3DECKER-NX: on its way already
        new Thread(() -> {
            String excerpt = log == null ? null : log.text();
            int code = post(body(n, key, text, excerpt));
            if (code == 413 && excerpt != null) code = post(body(n, key, text, Unsent.part(excerpt, 16_000)));
            int got = code;
            SendOnce.end(once);
            if (got / 100 != 2 && got != 409)   // here, not on the screen: it may be gone
                prefs(a).edit().putString(UNSENT, Unsent.withAnswer(prefs(a).getString(UNSENT, ""), n + ":" + id, words, System.currentTimeMillis())).apply();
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
        String[] got = fetch(URL + "/check", "{\"r\":" + org.json.JSONObject.quote(pairs) + ",\"news\":1}", code);   // news: this app knows how to show them
        return got == null && code[0] == 404 ? fetch(URL + "?r=" + pairs, null, code) : got;
    }

    /** GET (body null) or POST with the app's header: {answer}, or null when there is none (code[0]: the HTTP status, 0 when none came) */
    static String[] fetch(String url, String body, int[] code) {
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
