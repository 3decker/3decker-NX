package dev.nxnative.android;

/** 3DECKER-NX: DonateRule on the JVM (tools/release/test_kofi.py); prints "ok" or throws */
public final class DonateRuleJvmTest {
    private static final String PAGE = "https://ko-fi.com/x";
    private static void is(boolean want, boolean got, String what) { if (want != got) throw new AssertionError(what); }

    /** A free Home: nothing shown before, nothing first, Home in front, nothing over it */
    private static boolean free(DonateRule r, boolean seen) { return r.now(DonateRule.due(true, PAGE, true, seen), false, false, true, false); }

    public static void main(String[] a) {
        // due: once, with a page, after the welcome steps, and only while its switch is on
        is(true, DonateRule.due(true, PAGE, true, false), "due");
        is(false, DonateRule.due(true, PAGE, true, true), "seen once: never again");
        is(false, DonateRule.due(true, null, true, false), "no page, no window");
        is(false, DonateRule.due(false, PAGE, true, false), "the switch turns it off");
        is(false, DonateRule.due(true, PAGE, false, false), "a new installation: after the welcome steps");

        DonateRule r = new DonateRule();
        r.opened();
        is(true, free(r, false), "a free Home");
        is(false, free(r, true), "once");
        r.left(); r.opened();
        is(false, free(r, true), "nor at a later opening");

        // another window in this opening: not after it either, but at the next one
        r = new DonateRule();
        r.opened(); r.covered();
        is(false, r.may(true, false), "a window was over Home"); is(false, free(r, false), "and it closed: still not in this opening");
        r.left(); r.opened();
        is(true, free(r, false), "the next opening");
        r = new DonateRule();
        r.opened();
        is(false, r.now(true, false, false, true, true), "a window over Home when the wait ends");
        is(false, free(r, false), "it closed: not in this opening");
        r.opened();
        is(true, free(r, false), "the next opening");

        // it gives way without losing its place in this opening: a window about a report is still being looked for, Settings is open
        r = new DonateRule();
        r.opened();
        is(false, r.now(true, false, true, true, false), "a report's window first");
        is(false, r.now(true, false, false, false, true), "Settings is open");
        is(true, free(r, false), "nothing came: now");
        is(false, r.now(true, true, false, true, false), "one of Home's windows showed in this start");

        // a game that starts: a shortcut or a frontend asks for it before Home resumes
        r = new DonateRule();
        r.starting(); r.opened();
        is(false, r.may(true, false), "a game starts"); is(false, free(r, false), "a game starts, the wait ended");
        r.left(); r.opened();
        is(true, free(r, false), "back on Home after it");
        // the greeting's days
        is(false, DonateRule.newYear(12, 23), "before"); is(true, DonateRule.newYear(12, 24), "the first day"); is(true, DonateRule.newYear(12, 31), "the last night");
        is(true, DonateRule.newYear(1, 1), "New Year"); is(true, DonateRule.newYear(1, 15), "the last day"); is(false, DonateRule.newYear(1, 16), "after"); is(false, DonateRule.newYear(7, 1), "summer");
        System.out.println("ok");
    }
}
