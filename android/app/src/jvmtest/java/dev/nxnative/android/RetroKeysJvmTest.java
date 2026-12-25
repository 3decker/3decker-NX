package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/** 3DECKER-NX: RetroKeys, run by dm/tools/tests/test_android_retro_play.py */
public final class RetroKeysJvmTest {
    private static void yes(boolean v, String why) { if (!v) throw new AssertionError(why); }

    public static void main(String[] a) {
        RetroKeys k = new RetroKeys();
        List<Integer> up = new ArrayList<>();
        k.letGo(up::add);
        yes(up.isEmpty(), "nothing held");
        k.sent(true, 22); k.sent(true, 96); k.sent(true, 99); k.sent(false, 96); k.sent(true, 22);
        k.letGo(up::add);
        yes(up.equals(List.of(22, 99)), "what was held goes up, the one already let go does not: " + up);
        k.letGo(up::add);
        yes(up.size() == 2, "only once");
        k.sent(false, 22);   // its own key up, told late
        k.sent(true, 22);
        k.letGo(up::add);
        yes(up.equals(List.of(22, 99, 22)), "pressed again after the menu");
        System.out.println("ok");
    }
}
