package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.text.InputType;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;

/**
 * 3DECKER-NX: Settings › Help › Ask the developer. A topic, the question and, if the player ticks it, the newest log (Feedback.logExcerpt: its start and
 * end, no file names, folders or keys); this phone's model, GPU, Android and the app's version go with it (SuggestIdea.device). Review shows what will be
 * sent, then it goes with no account to the reports Worker's /ask (AskDev), which opens a public issue labeled pregunta. Its number and key are kept
 * (FollowUp.remember, category "question"): when the developer answers on GitHub, the answer shows in a popup at the app's start (FollowUp.answer).
 */
final class AskDevForm {
    private AskDevForm() {}

    static final String URL = SuggestIdea.ASK_URL;

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** What will be sent */
    private static final class Draft { String topic, topicWords, question, device, log = ""; }

    static void open(MainActivity a) {
        if (URL.isEmpty()) { a.openLink(SuggestIdea.helpUrl(a)); return; }
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "Ask the developer anything about the app. It goes straight to them, with no account, and the answer comes back here, in the app."));
        String[] topic = {null};
        Button topicButton = Ui.button(a, t(a, "What is it about?"), Ui.Kind.TONAL, null);
        topicButton.setOnClickListener(v -> {
            String[] items = new String[AskDev.TOPICS.length];
            for (int i = 0; i < items.length; i++) items[i] = t(a, AskDev.TOPICS[i][1]);
            new dev.peanuts.ui.Sheet(a).setTitle(t(a, "What is it about?")).setItems(items, (d, w) -> {
                topic[0] = AskDev.topic(w);
                topicButton.setText(items[w]);
            }).setNegativeButton("Cancel", null).show();
        });
        box.group(topicButton);
        EditText question = new EditText(a);
        question.setHint(t(a, "Your question"));
        question.setMinLines(3);
        question.setMaxLines(8);
        question.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        box.group(question);
        java.io.File log = LogProvider.newest(a);
        CheckBox attach = new CheckBox(a);
        attach.setText(t(a, "Attach the newest log (without file names, folders or keys)"));
        if (log != null) box.group(attach);
        box.note(t(a, "Your phone's model, GPU and Android version go with it. Questions are public on GitHub: don't write personal data (email, phone)."));

        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "Ask the developer")).setView(box);
        sh.setPositiveButton(t(a, "Review"), null);
        sh.setNegativeButton(t(a, "Cancel"), null);
        AlertDialog dialog = sh.show();
        dialog.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener(v -> {   // stays open when something is missing
            String missing = AskDev.missing(topic[0], question.getText().toString());
            if (missing != null) { dev.peanuts.ui.Toasts.makeText(a, t(a, missing), Toast.LENGTH_SHORT).show(); return; }
            Draft d = new Draft();
            d.topic = topic[0];
            d.topicWords = topicButton.getText().toString();
            d.question = Feedback.scrubWords(question.getText().toString().trim(), AskDev.MAX);
            d.device = SuggestIdea.device(a);
            dialog.hide();
            if (log == null || !attach.isChecked()) { preview(a, dialog, d); return; }
            dev.peanuts.ui.Toasts.makeText(a, t(a, "Cleaning the logs…"), Toast.LENGTH_SHORT).show();
            new Thread(() -> {
                String x = Feedback.logExcerpt(log, AskDev.LOG_MAX);
                d.log = x == null ? "" : x;
                a.runOnUiThread(() -> preview(a, dialog, d));
            }, "ask-dev-log").start();
        });
    }

    private static void preview(MainActivity a, AlertDialog form, Draft d) {
        if (a.isFinishing() || a.isDestroyed()) return;
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "Questions are public on GitHub, so others with the same doubt find the answer too."));
        box.group(Ui.small(a, d.topicWords));
        TextView q = box.group(Ui.small(a, d.question));
        q.setTextIsSelectable(true);
        TextView dev = box.group(Ui.small(a, d.device));
        dev.setTypeface(android.graphics.Typeface.MONOSPACE);
        if (!d.log.isEmpty()) {
            box.group(Ui.small(a, t(a, "Logs: {} KB of text, without folders, file names or keys").replace("{}", String.valueOf(Math.max(1, d.log.length() / 1024)))));
            box.under(Ui.button(a, t(a, "See the logs"), Ui.Kind.QUIET, v -> {
                TextView l = Ui.small(a, d.log);
                l.setTypeface(android.graphics.Typeface.MONOSPACE);
                l.setTextIsSelectable(true);
                new dev.peanuts.ui.Sheet(a).setTitle(t(a, "The logs as they will be sent")).setView(l).setPositiveButton("OK", null).show();
            }));
        }
        box.note(t(a, "The developer's answer shows here when you open the app."));
        boolean[] kept = {false};
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "This is what will be sent")).setView(box)
                .setPositiveButton("Send", (x, w) -> { kept[0] = true; form.dismiss(); send(a, d); })
                .setNeutralButton(t(a, "Edit"), (x, w) -> { kept[0] = true; form.show(); })
                .setNegativeButton("Cancel", null)
                .setOnDismissListener(x -> { if (!kept[0]) form.dismiss(); })
                .show();
    }

    private static void send(MainActivity a, Draft d) {
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Sending…"), Toast.LENGTH_SHORT).show();
        String lang = dev.peanuts.ui.Lang.lang(a);
        String once = SendOnce.key("ask", d.topic, d.question, d.log);
        if (!SendOnce.begin(once)) return;   // 3DECKER-NX: on its way already
        new Thread(() -> {
            int[] got = {-1}; String[] reply = {""};
            post(AskDev.sendBody(d.topic, lang, d.question, d.device, d.log), got, reply);
            if (got[0] == 413 && !d.log.isEmpty()) {   // too big (a Worker before 1.6.2's takes no log): a smaller part of the log, then none
                post(AskDev.sendBody(d.topic, lang, d.question, d.device, Feedback.textExcerpt(d.log, AskDev.LOG_SMALL)), got, reply);
                if (got[0] == 413) post(AskDev.sendBody(d.topic, lang, d.question, d.device, ""), got, reply);
            }
            SendOnce.end(once);
            a.runOnUiThread(() -> done(a, got[0], reply[0]));
        }, "ask-dev-send").start();
    }

    /** One POST to the Worker's /ask: its HTTP code (-1: none) and reply */
    private static void post(String json, int[] got, String[] reply) {
        int code = -1; String body = "";
        try {
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(URL).openConnection();
            c.setConnectTimeout(15_000); c.setReadTimeout(30_000);
            c.setRequestMethod("POST"); c.setDoOutput(true);
            byte[] bytes = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
            c.setFixedLengthStreamingMode(bytes.length);
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            c.setRequestProperty("X-3decker-NX", "1");
            c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
            try (java.io.OutputStream o = c.getOutputStream()) { o.write(bytes); }
            code = c.getResponseCode();
            java.io.InputStream in = code < 400 ? c.getInputStream() : c.getErrorStream();
            if (in != null) try (java.io.InputStream i = in) {
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[4096]; int r;
                while ((r = i.read(buf)) > 0 && out.size() < 65536) out.write(buf, 0, r);
                body = new String(out.toByteArray(), java.nio.charset.StandardCharsets.UTF_8);
            }
            c.disconnect();
        } catch (java.io.IOException | RuntimeException e) { body = String.valueOf(e); }
        got[0] = code; reply[0] = body;
    }

    private static void done(MainActivity a, int got, String reply) {
        String n = AskDev.number(reply), key = AskDev.key(reply);
        boolean ok = got == 200 && n != null;
        if (ok && key != null) FollowUp.remember(a.getApplicationContext(), n, key, "category: " + AskDev.CATEGORY);   // the developer's answer comes back at the app's start; also when the screen is gone (a fold)
        if (a.isFinishing() || a.isDestroyed()) return;
        if (ok) {
            new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Thank you!"))
                    .setMessage(t(a, "Your question #{} was sent to the developer. The answer shows here when you open the app.").replace("{}", n))
                    .setPositiveButton("OK", (x, w) -> FollowUp.askNotifications(a))
                    .setNeutralButton("See it", (x, w) -> a.openLink("https://github.com/" + Feedback.REPO + "/issues/" + n)).show();
        } else {
            new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Could not send it"))
                    .setMessage(t(a, got == 429 ? "Too many messages today. Try again tomorrow." : "Check the internet connection and try again."))
                    .setPositiveButton("OK", null).show();
        }
    }
}
