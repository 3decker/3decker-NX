package dev.nxnative.android;

/** 3DECKER-NX: DriverGuard's count of a game's crashes in a row with one driver, and when the System driver is offered. Prints "ok" or throws */
public final class DriverFailsJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    public static void main(String[] args) {
        String s = DriverFails.bump(null, "turnip-a");
        check(DriverFails.count(s) == 1, "the first crash: " + s);
        check(!DriverFails.offer(DriverFails.count(s), null, "turnip-a"), "not asked after one crash");
        s = DriverFails.bump(s, "turnip-a");
        check(DriverFails.count(s) == 2, "the second in a row: " + s);
        check(DriverFails.offer(DriverFails.count(s), null, "turnip-a"), "asked after two in a row");
        check(!DriverFails.offer(DriverFails.count(s), "turnip-a", "turnip-a"), "not asked again after Keep this driver");
        check(DriverFails.offer(DriverFails.count(s), "turnip-b", "turnip-a"), "a kept other driver does not count");
        check(DriverFails.count(DriverFails.bump(s, "turnip-b")) == 1, "another driver starts again at 1");
        check(DriverFails.count(DriverFails.bump("turnip-a\tx", "turnip-a")) == 1, "a damaged count starts again");
        System.out.println("ok");
    }
}
