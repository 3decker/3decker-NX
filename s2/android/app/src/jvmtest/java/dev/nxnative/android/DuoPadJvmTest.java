package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/** One controller for two players (DuoPad): what each player's controller gets */
public final class DuoPadJvmTest {
    private static final int PAD = 7, A = 96, B = 97, L3 = DuoPad.L3, R3 = DuoPad.R3;
    private static final int[] AX = {0, 1, DuoPad.LT, DuoPad.RT};
    private static final List<String> got = new ArrayList<>();
    private static Runnable late;
    private static int turns;

    private static String who(int d) { return d == PAD ? "1" : d == DuoPad.SECOND ? "2" : "other" + d; }
    private static void want(String what, String... w) { if (!got.equals(List.of(w))) throw new AssertionError(what + ": " + got); got.clear(); }
    private static DuoPad pad() {
        got.clear(); turns = 0;
        return new DuoPad(new DuoPad.Out() {
            @Override public boolean key(int d, int c, boolean x) { got.add(who(d) + (x ? "+" : "-") + c); return true; }
            @Override public boolean axes(int d, int[] a, float[] v) { StringBuilder b = new StringBuilder(who(d)); for (float f : v) b.append(' ').append(f); got.add(b.toString()); return true; }
        }, (ms, r) -> late = r, () -> turns++);
    }
    private static void tap(DuoPad p) { p.key(PAD, L3, true); p.key(PAD, L3, false); late.run(); }

    public static void main(String[] args) {
        DuoPad p = pad();
        p.key(PAD, A, true); p.key(PAD, A, true); p.key(PAD, A, false); want("the controller's own player first", "1+96", "1-96");
        tap(p); want("a tap is not the game's"); if (p.turn() != 1 || turns != 1) throw new AssertionError("the turn");
        p.key(PAD, A, true); p.key(PAD, A, false); want("then the other", "2+96", "2-96");

        p = pad(); p.key(PAD, B, true); tap(p); p.key(PAD, B, false); want("held at the change: stays held", "1+97");
        p.key(PAD, B, true); p.key(PAD, B, false); want("the other has the same button", "2+97", "2-97");
        tap(p); want("back: nobody holds it any more", "1-97");

        p = pad(); p.key(PAD, L3, true); late.run(); want("held longer: the game's", "1+106"); p.key(PAD, L3, false); want("and let go", "1-106"); if (p.turn() != 0) throw new AssertionError("no change");

        p = pad(); p.axes(PAD, AX, new float[] {1, 0, 0, 1}); want("sticks", "1 1.0 0.0 0.0 1.0");
        tap(p); want("the trigger stays pulled, the stick rests, the other's trigger waits", "1 0.0 0.0 0.0 1.0", "2 1.0 0.0 0.0 0.0");
        p.axes(PAD, AX, new float[] {0, 1, 0, 0}); p.axes(PAD, AX, new float[] {0, 1, 0, 1}); want("let go and pulled again: the other's", "2 0.0 1.0 0.0 0.0", "2 0.0 1.0 0.0 1.0");
        p.axes(PAD, AX, new float[] {0, 0, 0, 0}); got.clear(); tap(p); want("back: the trigger is let go", "2 0.0 0.0 0.0 0.0", "1 0.0 0.0 0.0 0.0");

        p = pad(); p.key(PAD, L3, true); p.key(PAD, R3, true); late.run(); want("both sticks"); p.key(PAD, A, true); want("both", "1+96", "2+96");
        p.key(PAD, R3, false); want("one again: the waiting one lets go", "2-96"); p.key(PAD, L3, false); p.key(PAD, A, false); want("the rest is the first's", "1-96"); if (p.turn() != 0) throw new AssertionError("no change after both");

        p = pad(); p.key(PAD, B, true); tap(p); p.key(PAD, A, true); got.clear(); p.release(); want("all let go", "1-97", "2-96"); p.key(PAD, A, false); want("nothing twice");
        p.key(9, A, true); want("another controller plays by itself", "other9+96");
        p.gone(PAD); p.key(9, A, false); got.clear(); if (p.turn() != 1) throw new AssertionError("the turn stays");
        System.out.println("ok");
    }
}
