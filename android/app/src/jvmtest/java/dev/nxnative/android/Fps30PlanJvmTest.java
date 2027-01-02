package dev.nxnative.android;

/** Fps30Plan (Run at 30 fps): which games the switch for all games acts on, the game's memory, and the check that the phone reaches 30. Run by dm/tools/tests/test_android_fps30.py */
public final class Fps30PlanJvmTest {
    static int n;
    static void is(Object got, Object want, String what) { n++; if (!got.equals(want)) throw new AssertionError(what + ": " + got + ", not " + want); }

    static Profile game(String speed) { Profile p = new Profile("0100000000000000", "", 0, "", "", "", ""); p.speed30 = speed; return p; }

    public static void main(String[] a) {
        // what 30 is in a game
        is(Fps30Plan.kind(null, false, true), Fps30Plan.UNKNOWN, "no profile");
        is(Fps30Plan.kind(game(""), false, true), Fps30Plan.UNKNOWN, "a profile that says nothing");
        is(Fps30Plan.kind(game("keeps"), false, true), Fps30Plan.KEEPS, "known to keep its speed");
        is(Fps30Plan.kind(game("slow"), false, true), Fps30Plan.SLOW, "known to count frames");
        is(Fps30Plan.kind(game(""), true, true), Fps30Plan.CAP_OPEN, "30 in the list, no word on the speed");
        is(Fps30Plan.kind(game("slow"), true, true), Fps30Plan.CAP_SLOW, "30 in the list, known slow");
        Profile p = game(""); p.fpsLimit = 60;
        is(Fps30Plan.kind(p, true, true), Fps30Plan.CAP_OPEN, "a plain limit of 60 says nothing of 30");
        p.fpsLimitMin = 30;
        is(Fps30Plan.kind(p, true, true), Fps30Plan.CAP, "a lowest limit of 30 names it");
        p.presentOnly = true;
        is(Fps30Plan.kind(p, true, true), Fps30Plan.CAP_OPEN, "paced only: not measured");
        p = game(""); p.decoupled = true;
        is(Fps30Plan.kind(p, true, true), Fps30Plan.CAP, "Full game speed");
        is(Fps30Plan.kind(p, true, false), Fps30Plan.CAP_OPEN, "Full game speed off");
        p = game(""); p.fpsLimit = 60; p.fpsModes = "20,30,60";
        is(Fps30Plan.kind(p, true, true), Fps30Plan.CAP, "the profile names 30");
        p = game(""); p.fpsTarget = 60;
        is(Fps30Plan.kind(p, true, true), Fps30Plan.CAP, "the profile's engine limit");
        p = game(""); p.fpsLocks = "00,nrs_mode_u8,x";
        is(Fps30Plan.kind(p, true, true), Fps30Plan.CAP, "the game's own 30 fps form");

        // the stored pair: fps30 alone keeps its first meaning
        is(Fps30Plan.every(false, false), Fps30Plan.OFF, "nothing stored");
        is(Fps30Plan.every(true, false), Fps30Plan.KNOWN, "fps30 alone, as the first version stored it");
        is(Fps30Plan.every(true, true), Fps30Plan.EVERY, "all games");
        is(Fps30Plan.every(false, true), Fps30Plan.OFF, "fps30 off is off");

        // who wins
        for (int k = 1; k <= 6; k++) for (int every = 0; every <= 2; every++) for (boolean cap : new boolean[] {false, true}) for (Boolean own : new Boolean[] {null, false, true}) {
            boolean lim = Fps30Plan.limiter(k, own, every, cap), c = Fps30Plan.cap(k, own, every, cap), on = lim || c;
            String at = "kind " + k + ", setting " + every + ", own " + own + ", picked " + cap;
            n++;
            if (lim && c) throw new AssertionError("two places at once: " + at);
            if (lim && !Fps30Plan.row(k) || c && Fps30Plan.row(k)) throw new AssertionError("the wrong place: " + at);
            if (c && cap) throw new AssertionError("over the cap the player picked: " + at);
            boolean want;
            if (own != null) want = own && (Fps30Plan.row(k) || !cap);
            else if (cap || every == 0) want = false;
            else if (k == Fps30Plan.CAP || k == Fps30Plan.KEEPS) want = true;
            else if (k == Fps30Plan.SLOW || k == Fps30Plan.CAP_SLOW) want = false;
            else want = every == 2;
            if (on != want) throw new AssertionError((on ? "on: " : "off: ") + at);
        }

        // a game that closes soon after
        int s = Fps30Plan.starts(0);
        is(Fps30Plan.closed(s, true), true, "a crash in its first run");
        is(Fps30Plan.closed(s, false), false, "swiped away, or ended for memory");
        is(Fps30Plan.closed(Fps30Plan.stopped(s), true), false, "the player stopped it");
        is(Fps30Plan.closed(Fps30Plan.ran(s), true), false, "it ran long enough");
        is(Fps30Plan.closed(Fps30Plan.starts(Fps30Plan.ran(s | Fps30Plan.TOLD)), true), false, "a later crash is not blamed on it");
        is(Fps30Plan.isOut(Fps30Plan.out(s)), true, "out");
        is(Fps30Plan.closed(Fps30Plan.out(s), true), false, "said once");
        is(Fps30Plan.isOut(Fps30Plan.again(Fps30Plan.out(s))), false, "the player turned it on again");
        java.util.Map<String, String> run = ExitNotice.parse("title=x\nstate=running\n");
        is(ExitNotice.fault(ExitNotice.cause(run, ExitNotice.USER_REQUESTED, 0, null, false, "")), false, "swiped away");
        is(ExitNotice.fault(ExitNotice.cause(run, ExitNotice.OTHER, 0, "SwipeUpClean", false, "")), false, "swiped away, as Xiaomi says it");
        is(ExitNotice.fault(ExitNotice.cause(run, ExitNotice.LOW_MEMORY, 0, null, false, "")), false, "memory");
        is(ExitNotice.fault(ExitNotice.cause(run, ExitNotice.SIGNALED, 9, null, false, "")), false, "killed, nobody says why");
        is(ExitNotice.fault(ExitNotice.cause(run, ExitNotice.NONE, 0, null, false, "")), false, "Android 10: no exit info");
        is(ExitNotice.fault(ExitNotice.cause(run, ExitNotice.CRASH_NATIVE, 11, null, false, "")), true, "a crash");
        is(ExitNotice.fault(ExitNotice.cause(ExitNotice.parse("state=native"), ExitNotice.NONE, 0, null, false, "")), true, "a crash the app saw");

        // going back in a run that started at 30
        java.util.List<String> none = java.util.Collections.emptyList(), owned = java.util.Arrays.asList("DM_FPS_LIMIT=60", "DM_FPS_LIMIT=0");
        is(Fps30Plan.startLimit(none, 0), 0, "a game with no limit gets none");
        is(Fps30Plan.startLimit(none, 60), 60, "the profile's own, which the host takes by itself");
        is(Fps30Plan.startLimit(owned, 60), 0, "Game owned: none, the last line counts");
        is(Fps30Plan.ran(s | Fps30Plan.TOLD) & Fps30Plan.TOLD, Fps30Plan.TOLD, "the line stays said");

        // the phone reaches 30
        is(play(30, 60, 30), "", "a steady 30");
        is(play(29, 29, 29), "", "29 is over 95 %");
        is(play(23, 34, 23), "off on stay-off", "Mario Kart World's trap: faster without the limit");
        is(play(23, 24, 23), "off on slow", "too slow for 30 with or without");
        is(play(23, 24, 30), "off on", "the heavy scene was over");
        Fps30Plan.Watch w = new Fps30Plan.Watch();
        for (int t = 0; t < 600; t++) is(w.tick(t % 60 < 20 ? 8 : 30), Fps30Plan.Watch.NONE, "loads of 20 s change nothing");
        w = new Fps30Plan.Watch();
        for (int t = 0; t < 600; t++) is(w.tick(0), Fps30Plan.Watch.NONE, "no frames yet");
        System.out.println("ok " + n);
    }

    /** What the check does in 10 minutes at held fps with the limit, free without, again when it is back */
    static String play(int held, int free, int again) {
        Fps30Plan.Watch w = new Fps30Plan.Watch();
        StringBuilder out = new StringBuilder();
        boolean on = true, back = false;
        for (int t = 0; t < 600; t++) {
            int r = w.tick(on ? back ? again : held : free);
            if (r == Fps30Plan.Watch.OFF) { on = false; out.append(" off"); }
            if (r == Fps30Plan.Watch.ON) { on = back = true; out.append(" on"); }
            if (r == Fps30Plan.Watch.STAY_OFF) { on = false; out.append(" stay-off"); }
            if (r == Fps30Plan.Watch.TOO_SLOW) out.append(" slow");
        }
        return out.toString().trim();
    }
}
