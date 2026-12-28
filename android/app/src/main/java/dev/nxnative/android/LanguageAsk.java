package dev.nxnative.android;

import android.widget.EditText;

/**
 * 3DECKER-NX: "Which language should come next?", once for each installation (asked by the owner, 2026-12-25): the app speaks Spanish, English and Portuguese. It comes in a
 * start of its own, after the team's thank-you and the tutorial's window were seen, and waits until Home is free, as they do. Only Send sends, and the window says what: the
 * language, a random number made for this only and the app's version (POST /language, tools/reports/worker/language.js); it is not published. When it cannot be sent, a later
 * start tries again with the same number.
 */
final class LanguageAsk {
    private LanguageAsk() {}

    /** language.js's WANTS, each in its own language; its test reads this table */
    static final String[][] LANGS = {
        {"fine", "The app is already in my language"},
        {"id", "Bahasa Indonesia"},
        {"fr", "Français"},
        {"de", "Deutsch"},
        {"it", "Italiano"},
        {"ru", "Русский"},
        {"tr", "Türkçe"},
        {"ar", "العربية"},
        {"hi", "हिन्दी"},
        {"vi", "Tiếng Việt"},
        {"th", "ไทย"},
        {"ja", "日本語"},
        {"ko", "한국어"},
        {"zh", "中文"},
        {"pl", "Polski"},
        {"other", "Another language"},
    };
    private static final int TEXT_MAX = 40;
    private static final String SEEN = "language_asked", OWED = "language_owed";
    private static final String URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/language");
    private static final long WAIT_MS = 2500;   // after the thank-you's and the tutorial's waits
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;
    private static boolean tried;

    private static String t(MainActivity a, String en) { return dev.peanuts.ui.Lang.any(a, en); }

    private static boolean due(MainActivity a) {
        return !URL.isEmpty() && dev.peanuts.PeanutsPrefs.setupDone(a) && Prefs.of(a).getBoolean(TutorialTip.SEEN, false) && !Prefs.of(a).getBoolean(SEEN, false);
    }

    /** Home may be free now (OpinionForm.again's places) */
    static void again(MainActivity a) {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
        if (BuildConfig.NX_TEST && new java.io.File(a.getExternalFilesDir(null), "language-again").delete()) Prefs.of(a).edit().remove(SEEN).commit();   // the test app only: the window once more
        send(a);
        if (!due(a) || FollowUp.windowShown()) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (!due(a) || FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null) return;   // again() comes back
            show(a);
        }, WAIT_MS);
    }

    private static void show(MainActivity a) {
        FollowUp.windowIsShown();
        String[] names = new String[LANGS.length];
        for (int i = 0; i < names.length; i++) names[i] = LANGS[i][0].equals("fine") || LANGS[i][0].equals("other") ? t(a, LANGS[i][1]) : LANGS[i][1];
        int[] pick = {0};
        new dev.peanuts.ui.Sheet(a)
                .setTitle(t(a, "Which language should come next?"))
                .setMessage(t(a, "Choose the language you would like the app to have. Only your choice, a random number and the app's version are sent. It is anonymous, and only the team reads it."))
                .setSingleChoiceItems(names, 0, (d, w) -> pick[0] = w)
                .setNegativeButton("Not now", null)
                .setPositiveButton("Send", (d, w) -> { if (LANGS[pick[0]][0].equals("other")) other(a); else answer(a, LANGS[pick[0]][0], ""); })
                .setOnDismissListener(d -> { if (!a.isChangingConfigurations()) Prefs.of(a).edit().putBoolean(SEEN, true).apply(); else FollowUp.windowGone(); })   // a fold makes the screen anew: shown again there
                .show();
    }

    private static void other(MainActivity a) {
        EditText text = new EditText(a);
        text.setHint(t(a, "Name of the language"));
        text.setSingleLine(true);
        text.setFilters(new android.text.InputFilter[] {new android.text.InputFilter.LengthFilter(TEXT_MAX)});
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Another language")).setView(text)
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Send", (d, w) -> { if (!text.getText().toString().trim().isEmpty()) answer(a, "other", text.getText().toString()); })
                .show();
    }

    /** The body of one answer (pure) */
    static String body(String id, String version, boolean test, String want, String text) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("^\\d+\\.\\d+\\.\\d+").matcher(version);
        return "{\"id\":" + Feedback.quote(id) + ",\"app\":" + Feedback.quote((m.find() ? m.group() : "0.0.0") + (test ? "-test" : "")) + ",\"want\":" + Feedback.quote(want)
                + ",\"text\":" + Feedback.quote(Feedback.scrubWords(text.trim(), TEXT_MAX)) + "}";
    }

    private static void answer(MainActivity a, String want, String text) {
        byte[] r = new byte[16];
        new java.security.SecureRandom().nextBytes(r);
        StringBuilder id = new StringBuilder();
        for (byte b : r) id.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        Prefs.of(a).edit().putString(OWED, body(id.toString(), BuildConfig.VERSION_NAME, BuildConfig.NX_TEST, want, text)).apply();
        tried = false;
        send(a);
        android.widget.Toast.makeText(a, t(a, "Thank you!"), android.widget.Toast.LENGTH_SHORT).show();
    }

    /** What is still owed goes now, once a start: 200 or a refusal of the body itself (400) ends it, anything else waits for a later start */
    private static void send(MainActivity a) {
        String json = Prefs.of(a).getString(OWED, "");
        if (json.isEmpty() || URL.isEmpty() || tried) return;
        tried = true;
        android.content.Context c = a.getApplicationContext();
        new Thread(() -> {
            int got = OpinionForm.post(URL, json);
            android.util.Log.i("nxnative", "language answer sent: " + got);
            if (got == 200 || got == 400) Prefs.of(c).edit().remove(OWED).apply();
        }, "language-send").start();
    }
}
