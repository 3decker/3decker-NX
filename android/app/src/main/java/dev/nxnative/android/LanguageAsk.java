package dev.nxnative.android;

import android.widget.EditText;

/**
 * 3DECKER-NX: "Which language should come next?", once for each installation (asked by the owner, 2026-12-25): the app speaks Spanish, English, Portuguese, Indonesian, Korean, Thai, French, Arabic, Vietnamese and Russian. It comes in a
 * start of its own, after the team's thank-you and the tutorial's window were seen, and waits until Home is free, as they do. Only Send sends, and the window says what: the
 * language, a random number made for this only and the app's version (POST /language, tools/reports/worker/language.js); it is not published. When it cannot be sent, a later
 * start tries again with the same number. Indonesian, Korean, Thai, French, Arabic, Vietnamese and Russian are in the app now: they are no longer offered, and someone who was asked before and may have answered one of
 * them (the choice was not kept) is told once, on a phone that shows signs of that language.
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
    private static final String SEEN = "language_asked", OWED = "language_owed", TOLD_ID = "indonesian_told", TOLD_KO = "korean_told", TOLD_TH = "thai_told", TOLD_FR = "french_told", TOLD_AR = "arabic_told", TOLD_VI = "vietnamese_told", TOLD_RU = "russian_told";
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
        if (FollowUp.windowShown()) return;
        if (tellIndonesian(a) || tellKorean(a) || tellThai(a) || tellFrench(a) || tellArabic(a) || tellVietnamese(a) || tellRussian(a)) return;
        if (!due(a)) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (!due(a) || FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null) return;   // again() comes back
            show(a);
        }, WAIT_MS);
    }

    /** One of these language codes is among the phone's languages, or its SIM or network is of that country (read on the phone, never sent) */
    private static boolean phoneOf(MainActivity a, String country, String... languages) {
        android.os.LocaleList l = android.content.res.Resources.getSystem().getConfiguration().getLocales();
        for (int i = 0; i < l.size(); i++) if (java.util.Arrays.asList(languages).contains(l.get(i).getLanguage())) return true;
        android.telephony.TelephonyManager t = a.getSystemService(android.telephony.TelephonyManager.class);
        return t != null && (country.equalsIgnoreCase(t.getSimCountryIso()) || country.equalsIgnoreCase(t.getNetworkCountryIso()));
    }

    private static boolean tellIndonesian(MainActivity a) {
        return tell(a, "id", TOLD_ID, () -> phoneOf(a, "id", "in", "id"), "Sekarang ada Bahasa Indonesia!",
                "3decker-NX sekarang tersedia dalam Bahasa Indonesia, terjemahan kami sendiri. Koreksi sangat diterima. Bahasa bisa diganti kapan saja di Pengaturan, Bahasa aplikasi.",
                "Nanti saja", "Pakai Bahasa Indonesia");
    }

    private static boolean tellKorean(MainActivity a) {
        return tell(a, "ko", TOLD_KO, () -> phoneOf(a, "kr", "ko"), "이제 한국어를 쓸 수 있어요!",
                "이제 3decker-NX를 한국어로 쓸 수 있어요. 저희가 직접 번역했으며, 고칠 점은 언제든 알려주세요. 언어는 설정의 '앱 언어'에서 언제든 바꿀 수 있어요.",
                "나중에", "한국어 사용");
    }

    private static boolean tellThai(MainActivity a) {
        return tell(a, "th", TOLD_TH, () -> phoneOf(a, "th", "th"), "ตอนนี้มีภาษาไทยแล้ว",
                "ตอนนี้ 3decker-NX มีภาษาไทยแล้ว เราแปลเอง ยินดีรับคำแก้ไข เปลี่ยนภาษาได้ทุกเมื่อใน การตั้งค่า, ภาษาของแอป",
                "ไว้ทีหลัง", "ใช้ภาษาไทย");
    }

    private static boolean tellFrench(MainActivity a) {
        return tell(a, "fr", TOLD_FR, () -> phoneOf(a, "fr", "fr"), "Le français est arrivé !",
                "3decker-NX est maintenant disponible en français, traduit par nous. Les corrections sont les bienvenues. Vous pouvez changer de langue à tout moment dans Paramètres, Langue de l'app.",
                "Plus tard", "Passer en français");
    }

    /** The countries of the Arab League, by their SIM or network: a phone there is often in English or French */
    private static final String[] ARABIC = {"ae", "bh", "dj", "dz", "eg", "iq", "jo", "km", "kw", "lb", "ly", "ma", "mr", "om", "ps", "qa", "sa", "sd", "so", "sy", "tn", "ye"};

    private static boolean tellArabic(MainActivity a) {
        return tell(a, "ar", TOLD_AR, () -> { for (String c : ARABIC) if (phoneOf(a, c, "ar")) return true; return false; }, "التطبيق متاح الآن بالعربية!",
                "أصبح 3decker-NX متاحًا بالعربية بترجمة من فريقنا، ونرحب بتصحيحاتك. يمكنك تغيير اللغة في أي وقت من الإعدادات، لغة التطبيق.",
                "لاحقًا", "استخدام العربية");
    }

    private static boolean tellVietnamese(MainActivity a) {
        return tell(a, "vi", TOLD_VI, () -> phoneOf(a, "vn", "vi"), "Đã có Tiếng Việt!",
                "3decker-NX giờ đã có Tiếng Việt, do chúng tôi tự dịch và chưa có người bản ngữ nào kiểm tra. Nếu thấy chỗ sai, hãy báo cho chúng tôi. Bạn có thể đổi ngôn ngữ bất cứ lúc nào trong Cài đặt, Ngôn ngữ của app.",
                "Để sau", "Dùng Tiếng Việt");
    }

    private static boolean tellRussian(MainActivity a) {
        return tell(a, "ru", TOLD_RU, () -> phoneOf(a, "ru", "ru"), "Теперь и на русском!",
                "3decker-NX теперь есть на русском. Перевели мы сами, и носитель языка его ещё не проверял. Если увидите ошибку, сообщите нам. Сменить язык можно в любой момент: Настройки, Язык приложения.",
                "Позже", "Включить русский");
    }

    /** Once, in the new language whatever language shows: it can be picked now. Only for those the question was already put to, and not where it shows already */
    private static boolean tell(MainActivity a, String code, String told, java.util.function.BooleanSupplier phone, String title, String message, String later, String use) {
        if (!Prefs.of(a).getBoolean(SEEN, false) || Prefs.of(a).getBoolean(told, false) || code.equals(dev.peanuts.ui.Lang.lang(a)) || !phone.getAsBoolean()) return false;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (Prefs.of(a).getBoolean(told, false) || FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null) return;
            FollowUp.windowIsShown();
            new dev.peanuts.ui.Sheet(a)
                    .setTitle(title)
                    .setMessage(message)
                    .setNegativeButton(later, null)
                    .setPositiveButton(use, (d, w) -> { dev.peanuts.ui.Lang.code(a, code); a.recreate(); })
                    .setOnDismissListener(d -> { if (!a.isChangingConfigurations()) Prefs.of(a).edit().putBoolean(told, true).apply(); else FollowUp.windowGone(); })
                    .show();
        }, WAIT_MS);
        return true;
    }

    private static void show(MainActivity a) {
        FollowUp.windowIsShown();
        java.util.List<String[]> offered = new java.util.ArrayList<>();
        for (String[] l : LANGS) if (!l[0].equals("id") && !l[0].equals("ko") && !l[0].equals("th") && !l[0].equals("fr") && !l[0].equals("ar") && !l[0].equals("vi") && !l[0].equals("ru")) offered.add(l);   // the app has these now; their rows stay in LANGS, which the server's list mirrors
        String[] names = new String[offered.size()];
        for (int i = 0; i < names.length; i++) { String[] l = offered.get(i); names[i] = l[0].equals("fine") || l[0].equals("other") ? t(a, l[1]) : l[1]; }
        int[] pick = {0};
        new dev.peanuts.ui.Sheet(a)
                .setTitle(t(a, "Which language should come next?"))
                .setMessage(t(a, "Choose the language you would like the app to have. Only your choice, a random number and the app's version are sent. It is anonymous, and only the team reads it."))
                .setSingleChoiceItems(names, 0, (d, w) -> pick[0] = w)
                .setNegativeButton("Not now", null)
                .setPositiveButton("Send", (d, w) -> { if (offered.get(pick[0])[0].equals("other")) other(a); else answer(a, offered.get(pick[0])[0], ""); })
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
