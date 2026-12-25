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
        yes(!k.axesLetGo(), "no stick was sent");
        k.axesSent(); k.axesSent();
        yes(k.axesLetGo() && !k.axesLetGo(), "the sticks go to rest once");
        RetroUnsaved u = new RetroUnsaved();
        yes(u.show() == null, "nothing to tell");
        yes(u.failed("full", false) == null && "full".equals(u.show()), "failed while leaving: told on the way back");
        yes(u.show() == null && u.failed("full", false) == null && u.show() == null && u.failed("full", true) == null, "once a run");
        u = new RetroUnsaved();
        u.failed("full", false); u.saved();
        yes(u.show() == null, "written meanwhile: nothing to tell");
        yes("full".equals(u.failed("full", true)), "in front: told at the time");
        System.out.println("ok");
    }
}
