package dev.nxnative.android;

/** 3DECKER-NX: the drivers tried with a game and when a report first asks for more. Prints "ok" or throws */
public final class DriversTriedJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    public static void main(String[] args) {
        String s = DriversTried.add(null, "System");
        check(DriversTried.names(s).size() == 1, "the first: " + s);
        check(DriversTried.add(s, "System").equals(s), "the same driver counts once");
        check(DriversTried.add(s, null).equals(s) && DriversTried.names("").isEmpty(), "none known adds nothing");
        s = DriversTried.add(DriversTried.add(s, "Turnip A"), "Turnip\nB");
        check(DriversTried.names(s).size() == 3, "a name stays on one line: " + s);
        check(DriversTried.count("2") == 2 && DriversTried.count("12") == 12, "the number a report carries");
        check(DriversTried.count(null) == -1 && DriversTried.count("0") == -1 && DriversTried.count("x") == -1, "none known (a Switch 2 side made before it)");
        String many = "";
        for (int i = 0; i < 40; i++) many = DriversTried.add(many, "d" + i);
        check(DriversTried.names(many).size() == 12 && many.endsWith("d39"), "the newest are kept");
        for (Feedback.Kind k : Feedback.Kind.values()) {
            boolean gpu = k == Feedback.Kind.CRASH || k == Feedback.Kind.GRAPHICS || k == Feedback.Kind.PERFORMANCE;
            check(DriversTried.ask(k, 2, false) == gpu, k + " with 2");
            check(DriversTried.ask(k, -1, false) == gpu, k + " when not known");
            check(!DriversTried.ask(k, 3, false), k + " with 3");
            check(!DriversTried.ask(k, 0, true), k + " after Send it anyway");
        }
        System.out.println("ok");
    }
}
