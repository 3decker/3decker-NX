package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/** PadTouch on the JVM (dm/tools/tests/test_android_emu_screens.py). Prints "ok" or throws */
public final class PadTouchJvmTest {
    private static final List<String> said = new ArrayList<>();
    private static final List<Runnable> waits = new ArrayList<>();
    private static long delay;

    private static void is(String want) {
        String got = String.join(" ", said);
        said.clear();
        if (!got.equals(want)) throw new AssertionError("want: " + want + "\ngot: " + got);
    }

    public static void main(String[] args) {
        PadTouch t = new PadTouch(new PadTouch.Out() {
            @Override public void down(int x, int y) { said.add("down" + x + "," + y); }
            @Override public void move(int x, int y) { said.add("move" + x + "," + y); }
            @Override public void up(int x, int y) { said.add("up"); }
            @Override public void liftMain() { said.add("main"); }
            @Override public void later(Runnable r, long ms) { waits.add(r); delay = ms; }
        });
        t.down(0, 5, 6, 1000);
        t.move(0, 7, 8);
        t.up(0, 7, 8, 1500);
        is("main down5,6 move7,8 up");   // a long touch: lifted at once
        t.down(0, 1, 1, 2000);
        t.up(0, 1, 1, 2010);
        is("main down1,1");   // a quick tap is held
        if (delay != PadTouch.HOLD_MS - 10) throw new AssertionError("held for " + delay);
        waits.remove(0).run();
        is("up");
        t.down(0, 1, 1, 3000);
        t.up(0, 1, 1, 3005);
        t.down(1, 2, 2, 3020);
        is("main down1,1 up main down2,2");   // two quick taps are two
        waits.remove(0).run();
        is("");   // the first one's lift does not end the second
        t.down(2, 9, 9, 3030);
        t.move(2, 9, 9);
        t.up(2, 9, 9, 3040);
        is("");   // a second finger is none
        t.cancel();
        t.cancel();
        is("up");   // once
        t.up(1, 2, 2, 3200);
        is("");
        t.down(3, 4, 4, 4000);
        t.fresh();
        t.down(0, 6, 6, 5000);
        is("main down4,4 up main down6,6");   // a lift Android never told does not hold the screen for good
        t.up(0, 6, 6, 5500);
        t.fresh();
        is("up");
        System.out.println("ok");
    }
}
