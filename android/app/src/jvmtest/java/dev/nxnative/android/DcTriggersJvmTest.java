package dev.nxnative.android;

/** 3DECKER-NX: DcTriggers, run by dm/tools/tests/test_android_dc.py */
public final class DcTriggersJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] args) {
        check(DcTriggers.travel(0) == 0 && DcTriggers.travel(0.03f) == 0 && DcTriggers.travel(-1) == 0, "rest");
        check(DcTriggers.travel(1) == 1 && DcTriggers.travel(0.97f) == 1 && DcTriggers.travel(2) == 1, "whole");
        check(Math.abs(DcTriggers.travel(0.5f) - 0.5f) < 0.001f, "half");
        float last = 0;
        for (int i = 0; i <= 100; i++) { float v = DcTriggers.travel(i / 100f); check(v >= last && v <= 1, "it only goes up: " + i); last = v; }
        DcTriggers t = new DcTriggers();
        check(t.buttons(4), "buttons, until an axis moves");
        check(!t.first(4, 0, 0.02f) && t.buttons(4), "an axis at rest says nothing");
        check(t.first(4, 0.1f, 0) && !t.buttons(4), "the first press");
        check(!t.first(4, 0.9f, 1) && !t.first(4, 0, 0) && !t.buttons(4), "once");
        check(t.buttons(5), "another controller");
        System.out.println("ok");
    }
}
