package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.List;

/**
 * 3DECKER-NX: "The 3decker-NX team answered you" (asked by the owner, 2026-12-28): the team can answer a comment that came with the stars (OpinionForm) or the thank-you (Wishes),
 * with no account and no new data: the answer is kept for the random number that comment went with (POST /reply/check, tools/reports/worker/reply.js). Only an installation that
 * sent a comment asks, at most once a day, at the app's start and right behind the reports' check (FollowUp.checked). The two are not one request: GitHub not answering
 * stops the reports' only, and the reports' keys never travel with these numbers. The window shows once, over a free Home and one a start as the others (FollowUp.windowShown),
 * after one about a report and before the rest. Every answer stays in Settings › Help › Answers from the team. The texts are plain: a link in one does not open.
 */
final class TeamReplies {
    private TeamReplies() {}

    static final String OPINION_ID = "opinion_id", THANKS_ID = "thanks_id";
    /** The last comment of each kind; "": none went. Missing with a number there: an app before this one sent it */
    static final String OPINION_SAID = "opinion_said", THANKS_SAID = "thanks_said";
    static final String MAY_ANSWER = "The team may answer you here, in the app.";
    private static final String KEPT = "team_replies", ASKED = "team_replies_asked", FROM = "team_replies_from";
    private static final String URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/reply/check");
    private static final long WAIT_MS = 1000;   // after a window about a report (600), before the thank-you and the opinion (1500)
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** A comment was sent (or none with it): from now on there may be an answer */
    static void said(Context c, String which, String text) {
        String s = text == null ? "" : text.trim();
        SharedPreferences.Editor e = Prefs.of(c).edit();
        if (!s.isEmpty()) e.putString(which, s).putLong(FROM, System.currentTimeMillis()); else if (which.equals(THANKS_SAID)) e.putString(which, "");   // an earlier opinion's comment may still get one
        e.apply();
    }

    private static String id(SharedPreferences p, String id, String said) {
        String s = p.getString(id, "");
        return Replies.mayHave(s, p.getString(said, null)) ? s : "";
    }

    /** Whether to ask now */
    static boolean due(Context c) {
        SharedPreferences p = Prefs.of(c);
        if (BuildConfig.NX_TEST && new java.io.File(c.getExternalFilesDir(null), "reply-again").delete()) p.edit().remove(ASKED).commit();   // the test app only: asks again without waiting a day
        return !URL.isEmpty() && !(id(p, OPINION_ID, OPINION_SAID) + id(p, THANKS_ID, THANKS_SAID)).isEmpty() && Replies.time(p.getLong(ASKED, 0), p.getLong(FROM, 0), System.currentTimeMillis());
    }

    /** Asks, when it is time (not on the screen's thread). Without a connection the next start tries again; any answer of the server, also a refusal, is enough for the day */
    static void check(Context c) {
        if (!due(c)) return;
        SharedPreferences p = Prefs.of(c);
        String opinion = id(p, OPINION_ID, OPINION_SAID), thanks = id(p, THANKS_ID, THANKS_SAID);
        int[] code = {0};
        String[] got = FollowUp.fetch(URL, Replies.body(opinion, thanks, Replies.last(all(c))), code);
        android.util.Log.i("nxnative", "team answers asked: " + code[0]);
        if (code[0] == 0) return;
        long now = System.currentTimeMillis();
        SharedPreferences.Editor e = p.edit().putLong(ASKED, now);
        if (p.getLong(FROM, 0) == 0) e.putLong(FROM, now);
        e.apply();
        if (got == null) return;
        try {
            org.json.JSONObject o = new org.json.JSONObject(got[0]);
            if (o.optBoolean("quiet") && !p.contains(THANKS_SAID)) p.edit().putString(THANKS_SAID, "").apply();   // an older app's thank-you, sent without a comment: not asked about again
            org.json.JSONArray a = o.optJSONArray("replies");
            if (a == null || a.length() == 0) return;
            synchronized (TeamReplies.class) {
                List<Replies.Reply> all = all(c);
                for (int i = 0; i < a.length(); i++) {
                    org.json.JSONObject x = a.getJSONObject(i), words = x.optJSONObject("text");
                    if (words == null) continue;
                    Replies.Reply r = new Replies.Reply();
                    r.n = x.optInt("n"); r.opinion = "opinion".equals(x.optString("kind")); r.day = x.optString("day"); r.about = x.optString("about");
                    for (java.util.Iterator<String> k = words.keys(); k.hasNext(); ) { String l = k.next(); r.text(l, words.optString(l)); }
                    Replies.add(all, r, p.getString(r.opinion ? OPINION_SAID : THANKS_SAID, null));
                }
                p.edit().putString(KEPT, Replies.write(all)).apply();
            }
        } catch (org.json.JSONException x) { /* nothing to show */ }
    }

    private static List<Replies.Reply> all(Context c) { return Replies.read(Prefs.of(c).getString(KEPT, "")); }

    /** Whether there is an answer to read again (the row in Settings › Help) */
    static boolean any(Context c) { return !all(c).isEmpty(); }

    /** n shown; 0: all of them */
    private static synchronized void seen(Context c, int n) {
        List<Replies.Reply> all = all(c);
        for (Replies.Reply r : all) if (n == 0 || r.n == n) r.seen = true;
        Prefs.of(c).edit().putString(KEPT, Replies.write(all)).apply();
    }

    /** Home may be free now (OpinionForm.again's places) */
    static void again(MainActivity a) {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
        if (FollowUp.windowShown() || Replies.next(all(a)) == null) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            Replies.Reply r = Replies.next(all(a));
            if (r == null || FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null) return;   // again() comes back
            show(a, r);
        }, WAIT_MS);
    }

    private static void words(MainActivity a, dev.peanuts.ui.Sheet.Body box, Replies.Reply r) {
        if (!r.about.trim().isEmpty()) {
            box.note(t(a, "You wrote:"));
            box.under(Ui.small(a, Replies.quote(r.about)));
        }
        box.text(r.text(dev.peanuts.ui.Lang.pick(a, "en", "es", "pt"))).setTextIsSelectable(true);
    }

    private static void show(MainActivity a, Replies.Reply r) {
        FollowUp.windowIsShown();
        android.util.Log.i("nxnative", "team answer window shown");
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        words(a, box, r);
        box.note(t(a, "You can read it again in Settings › Help › Answers from the team."));
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "The 3decker-NX team answered you")).setView(box);
        sh.setPositiveButton("Close", null);
        sh.setNegativeButton("Write back", (d, w) -> AskDevForm.open(a));   // its answer comes back to the app too, and it does not change the player's stars
        sh.setOnDismissListener(d -> { if (!a.isChangingConfigurations()) seen(a, r.n); else FollowUp.windowGone(); });   // a fold makes the screen anew: shown again there
        sh.show().setCanceledOnTouchOutside(false);   // a tap meant for Home as it opened does not close it unread
    }

    /** Settings › Help › Answers from the team: all that the phone keeps, newest first */
    static void open(MainActivity a) {
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        List<Replies.Reply> all = all(a);
        for (int i = all.size() - 1; i >= 0; i--) {
            box.group(dev.peanuts.ui.Sheet.heading(a, all.get(i).day));
            words(a, box, all.get(i));
        }
        seen(a, 0);
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Answers from the team")).setView(box)
                .setPositiveButton("Close", null)
                .setNegativeButton("Write back", (d, w) -> AskDevForm.open(a))
                .show();
    }
}
