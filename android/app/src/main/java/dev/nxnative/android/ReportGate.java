package dev.nxnative.android;

/**
 * 3DECKER-NX: what a report of a problem needs before Send: the log, or a few words. With neither, nobody can use it; but a log does
 * not always exist (stuck at 0 %, an emulator without one), so it is never required. Plain Java: dm/tools/tests/test_android_report_gate.py.
 */
final class ReportGate {
    private ReportGate() {}

    enum Next {
        /** It goes */
        SEND,
        /** Neither, and this game has no log to add: a few words */
        WORDS,
        /** Neither, and a log is there, left out: a few words, or the log with one tap */
        WORDS_OR_LOG,
        /** With words, and a log is there, left out: said once that it may not be enough, then it goes as it is */
        SAY_ONCE
    }

    /** logThere: the game has one with something in it; logIn: it goes with the report; said: SAY_ONCE was shown for this report */
    static Next next(Feedback.Kind k, String what, boolean logThere, boolean logIn, boolean said) {
        if (k == Feedback.Kind.WORKS || logThere && logIn) return Next.SEND;
        if (!words(what)) return logThere ? Next.WORDS_OR_LOG : Next.WORDS;
        return logThere && !said ? Next.SAY_ONCE : Next.SEND;
    }

    /** Something said: two letters or digits, in any alphabet (one word can be enough: "멈춤"); not blank, "..." or one stray key */
    static boolean words(String what) { return what != null && what.codePoints().filter(Character::isLetterOrDigit).limit(2).count() == 2; }
}
