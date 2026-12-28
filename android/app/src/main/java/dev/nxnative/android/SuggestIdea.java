package dev.nxnative.android;

import android.content.Context;

/**
 * 3DECKER-NX: Settings › Help › Suggest an improvement. The player writes an idea (a new option, a change, a console, anything), with a contact if they want an
 * answer, and it goes with no account to the reports Worker's /ask (3decker-NX-reports worker/worker.js), which opens it as an issue labeled idea and chat; GitHub
 * mails it to the owner. Also the Help chat row: the Worker's /help page (worker/help.js), in the app's language.
 */
final class SuggestIdea {
    private SuggestIdea() {}

    static final String ASK_URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/ask");
    static final String HELP_URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/help");

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** The help chat page, in the app's language (es, pt or en; English for Indonesian, which it lacks) */
    static String helpUrl(Context c) {
        String l = dev.peanuts.ui.Lang.web(c);
        return HELP_URL + "?lang=" + (l.isEmpty() ? "en" : l);
    }

    /** The compatibility table the Worker builds from the reports (worker/compat.js), in the app's language */
    static String compatUrl(Context c) {
        String l = dev.peanuts.ui.Lang.web(c);
        return HELP_URL.replaceAll("/help$", "/compat") + "?lang=" + (l.isEmpty() ? "en" : l);
    }

    /** What the idea carries about the phone: model, GPU, Android and app version (no account, file or folder) */
    static String device(Context c) {
        String gpu = GpuGl.name() != null ? GpuGl.name() : Prefs.of(c).getString(LightMode.GPU_KEY, "");
        return android.os.Build.MANUFACTURER + " " + android.os.Build.MODEL + (gpu.isEmpty() ? "" : ", " + gpu) + ", Android " + android.os.Build.VERSION.RELEASE
                + ", 3decker-NX " + BuildConfig.VERSION_NAME;
    }

    static void open(MainActivity a) {
        if (ASK_URL.isEmpty()) { a.openLink(dev.peanuts.ui.AboutData.REQUEST_GAME); return; }
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "Ask for a new option, a change, a fix or anything you would like in the app. It goes straight to the developer, with no account."));
        android.widget.EditText idea = new android.widget.EditText(a);
        idea.setHint(t(a, "Your idea"));
        idea.setMinLines(3);
        idea.setMaxLines(8);
        idea.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        box.group(idea);
        android.widget.EditText contact = new android.widget.EditText(a);
        contact.setHint(t(a, "Your Facebook, email or @ (optional, for an answer)"));
        contact.setSingleLine(true);
        box.group(contact);
        box.note(t(a, "Your phone's model and GPU go with it. Ideas are public on GitHub, so leave out anything private."));
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "Suggest an improvement")).setView(box);
        sh.setPositiveButton(t(a, "Send"), (d, w) -> {
            String text = idea.getText().toString().trim();
            if (text.length() < 3) { android.widget.Toast.makeText(a, t(a, "Write your idea first"), android.widget.Toast.LENGTH_SHORT).show(); return; }
            send(a, text, contact.getText().toString().trim());
        });
        sh.setNegativeButton(t(a, "Cancel"), null).show();
    }

    private static void send(MainActivity a, String idea, String contact) {
        android.widget.Toast.makeText(a, t(a, "Sending…"), android.widget.Toast.LENGTH_SHORT).show();
        String lang = dev.peanuts.ui.Lang.web(a);
        String json;
        try {
            json = new org.json.JSONObject().put("kind", "idea").put("lang", lang.isEmpty() ? "en" : lang)
                    .put("question", idea.length() > 2000 ? idea.substring(0, 2000) : idea)
                    .put("contact", contact.length() > 120 ? contact.substring(0, 120) : contact)
                    .put("device", device(a).length() > 160 ? device(a).substring(0, 160) : device(a)).toString();
        } catch (org.json.JSONException e) { return; }
        new Thread(() -> {
            int code = -1; String body = "";
            try {
                java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(ASK_URL).openConnection();
                c.setConnectTimeout(15_000); c.setReadTimeout(30_000);
                c.setRequestMethod("POST"); c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                c.setRequestProperty("X-3decker-NX", "1");
                c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
                byte[] bytes = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
                c.setFixedLengthStreamingMode(bytes.length);   // 3DECKER-NX: never sent again on its own (FeedbackFlow.post)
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
            int got = code; String reply = body;
            a.runOnUiThread(() -> {
                if (a.isFinishing() || a.isDestroyed()) return;
                java.util.regex.Matcher m = java.util.regex.Pattern.compile("\"number\":(\\d+)").matcher(reply);
                if (got == 200 && m.find()) {
                    String n = m.group(1);
                    new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Thank you!"))
                            .setMessage(t(a, "Your idea #{} was sent to the developer.").replace("{}", n))
                            .setPositiveButton("OK", null)
                            .setNeutralButton(t(a, "See it"), (d, w) -> a.openLink("https://github.com/" + Feedback.REPO + "/issues/" + n)).show();
                } else {
                    new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Could not send it"))
                            .setMessage(t(a, got == 429 ? "Too many messages today. Try again tomorrow." : "Check the internet connection and try again."))
                            .setPositiveButton("OK", null).show();
                }
            });
        }, "idea-send").start();
    }
}
