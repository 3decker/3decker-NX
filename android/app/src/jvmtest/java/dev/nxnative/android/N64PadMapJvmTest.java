package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** 3DECKER-NX: the Nintendo 64 buttons of a controller (N64PadMap) and what reaches the core with them (N64Pad); test_android_n64_pad.py runs it */
public final class N64PadMapJvmTest {
    /** KeyEvent's codes a controller sends */
    private static final int KA = 96, KB = 97, KX = 99, KY = 100, KL1 = 102, KR1 = 103, KL2 = 104, KR2 = 105, KTHUMBL = 106, KSTART = 108, KSELECT = 109, KBACK = 4, KMODE = 110, KUP = 19;
    /** The RetroPad's, as the core reads them: A is B, B is Y, Z is L2 */
    private static final int RA = 97, RB = 100, RZ = 104, RL = 102, RR = 103;

    private static void is(Object want, Object got) { if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("want " + want + ", got " + got); }

    /** A controller with these buttons, and all it told the core */
    private static final class Pad {
        final List<String> said = new ArrayList<>();
        final N64Pad pad;
        Pad(N64PadMap m) {
            pad = new N64Pad(m, new N64Pad.Out() {
                @Override public void key(boolean down, int key) { said.add((down ? "+" : "-") + key); }
                @Override public void c(float x, float y) { said.add("c" + x + "," + y); }
            });
        }
        String said() { String s = String.join(" ", said); said.clear(); return s; }
        void press(int key) { pad.key(key, true); pad.key(key, false); }
    }

    private static int src(String s) { return PadMap.source(s); }

    private static N64PadMap map(Object... pairs) {
        N64PadMap m = new N64PadMap();
        for (int i = 0; i < pairs.length; i += 2) m.assign((Integer) pairs[i], src((String) pairs[i + 1]));
        return m;
    }

    public static void main(String[] args) {
        stored();
        assigned();
        usualButtons();
        triggers();
        cButtons();
        letGo();
        capture();
        System.out.println("ok");
    }

    private static void stored() {
        is(true, N64PadMap.parse(null).usual());
        is(true, N64PadMap.parse("").usual());
        is("", new N64PadMap().spec());
        N64PadMap m = map(N64PadMap.Z, "BUTTON_R2", N64PadMap.C_UP, "BUTTON_Y");
        m.clear(N64PadMap.START);
        is(false, m.usual());
        is(m.spec(), N64PadMap.parse(m.spec()).spec());
        is(true, m.spec().contains("Z=BUTTON_R2") && m.spec().contains("START=NONE") && m.spec().contains("C_UP=BUTTON_Y"));
        is(true, N64PadMap.parse("nothing,Z=WHAT,Q=BUTTON_A,Z=BACK,=,Z").usual());   // what cannot be read changes nothing; Back is the menu's
        m = N64PadMap.parse("Z=BUTTON_L1");   // the one named keeps the button
        is(N64PadMap.Z, m.target(src("BUTTON_L1")));
        is(N64PadMap.NONE, m.source[N64PadMap.L]);
        m = N64PadMap.parse("L=BUTTON_A,R=BUTTON_A");
        is(N64PadMap.L, m.target(src("BUTTON_A")));
        is(N64PadMap.NONE, m.source[N64PadMap.R]);
        m.reset();
        is("", m.spec());
        for (int s = 0; s < N64PadMap.SOURCES; s++) {   // no button twice, whatever is assigned
            N64PadMap a = new N64PadMap();
            for (int t = 0; t < N64PadMap.TARGETS.length; t++) a.assign(t, (s + t * 5) % N64PadMap.SOURCES);
            int[] used = Arrays.stream(a.source).filter(x -> x != N64PadMap.NONE).toArray();
            is(used.length, Arrays.stream(used).distinct().count());
        }
    }

    private static void assigned() {
        N64PadMap m = new N64PadMap();
        is(N64PadMap.L, m.assign(N64PadMap.Z, src("BUTTON_L1")));   // a swap: L goes to the left trigger
        is(src("BUTTON_L2"), m.source[N64PadMap.L]);
        is(N64PadMap.NONE, m.assign(N64PadMap.Z, src("BUTTON_L1")));   // the same again changes nothing
        is(N64PadMap.NONE, m.assign(N64PadMap.R, src("BUTTON_R2")));   // a free button: nobody loses one
        is(N64PadMap.A, m.assign(N64PadMap.C_DOWN, src("BUTTON_A")));   // a C button had none to give back
        is(N64PadMap.NONE, m.source[N64PadMap.A]);
        is(N64PadMap.NONE, N64PadMap.sourceOfKey(KBACK));
        is(N64PadMap.NONE, N64PadMap.sourceOfKey(KMODE));
    }

    /** One change leaves every other button as the screen sends it without a map, the A/B and X/Y swap of the RetroPad included */
    private static void usualButtons() {
        Pad p = new Pad(map(N64PadMap.C_UP, "BUTTON_THUMBR"));
        for (int k : new int[] {KA, KX, KL2, KL1, KR1, KSTART, KUP, KB, KY, KR2, KSELECT}) p.press(k);
        is("+97 -97 +100 -100 +104 -104 +102 -102 +103 -103 +108 -108 +19 -19 +96 -96 +99 -99 +105 -105 +109 -109", p.said());
        is(false, p.pad.takes(KBACK));   // the menu's
        is(false, p.pad.takes(KMODE));
        is(false, p.pad.takes(KTHUMBL));   // it presses nothing here
        // the swap is not applied to the player's own choice: the right face button as A is A, and the bottom one takes nothing
        p = new Pad(map(N64PadMap.A, "BUTTON_B"));
        p.press(KB);
        is("+" + RA + " -" + RA, p.said());
        p.press(KA);
        is("", p.said());
        p = new Pad(map(N64PadMap.A, "BUTTON_X"));   // A and B the other way round
        p.press(KX);
        p.press(KA);
        is("+" + RA + " -" + RA + " +" + RB + " -" + RB, p.said());
    }

    private static void triggers() {
        N64PadMap any = map(N64PadMap.C_UP, "BUTTON_THUMBR");
        Pad xbox = new Pad(any);   // its triggers are axes only
        xbox.pad.axes(0.4f, 0, 0, 0);
        is("", xbox.said());
        xbox.pad.axes(0.6f, 0, 0, 0);
        xbox.pad.axes(1, 0, 0, 0);
        xbox.pad.axes(0.4f, 0, 0, 0);   // still held
        is("+" + RZ, xbox.said());
        xbox.pad.axes(0.2f, 0, 0, 0);
        is("-" + RZ, xbox.said());
        Pad pro = new Pad(any);   // ZL is a key
        pro.press(KL2);
        is("+" + RZ + " -" + RZ, pro.said());
        Pad both = new Pad(any);   // a controller that sends both: pressed once, let go with the last of the two
        both.pad.key(KL2, true);
        both.pad.axes(1, 0, 0, 0);
        both.pad.key(KL2, false);
        is("+" + RZ, both.said());
        both.pad.axes(0, 0, 0, 0);
        is("-" + RZ, both.said());
        Pad moved = new Pad(map(N64PadMap.Z, "BUTTON_R2"));   // Z on the right trigger; the left one is free
        moved.pad.axes(1, 0, 0, 0);
        is("", moved.said());
        moved.pad.axes(0, 1, 0, 0);
        moved.pad.axes(0, 0, 0, 0);
        is("+" + RZ + " -" + RZ, moved.said());
        Pad swapped = new Pad(map(N64PadMap.Z, "BUTTON_L1"));
        swapped.press(KL1);
        swapped.pad.axes(1, 0, 0, 0);
        is("+" + RZ + " -" + RZ + " +" + RL, swapped.said());
        Pad hat = new Pad(map(N64PadMap.R, "DPAD_UP"));   // the D-pad as an axis can be moved too: up and R change places
        hat.pad.axes(0, 0, 0, -1);
        hat.pad.axes(0, 0, 0, 0);
        hat.press(KR1);
        is("+" + RR + " -" + RR + " +19 -19", hat.said());
    }

    private static void cButtons() {
        Pad p = new Pad(map(N64PadMap.C_UP, "BUTTON_Y", N64PadMap.C_RIGHT, "BUTTON_B"));
        p.pad.key(KY, true);
        is("c0.0,-1.0", p.said());
        p.pad.key(KB, true);
        is("c1.0,-1.0", p.said());
        p.pad.key(KY, false);
        p.pad.key(KB, false);
        is("c1.0,0.0 c0.0,0.0", p.said());
        p.pad.stick(-0.75f, 0.5f);   // the stick goes on working
        is("c-0.75,0.5", p.said());
        p.pad.key(KB, true);   // a button wins in its own direction, and the stick is back when it is let go
        p.pad.stick(-1, 0.5f);
        p.pad.key(KB, false);
        is("c1.0,0.5 c1.0,0.5 c-1.0,0.5", p.said());
        p = new Pad(map(N64PadMap.C_LEFT, "BUTTON_R2"));   // a trigger as a C button
        p.pad.axes(0, 1, 0, 0);
        p.pad.axes(0, 0, 0, 0);
        is("c-1.0,0.0 c0.0,0.0", p.said());
    }

    /** The map changes, the menu opens or the controller leaves with a button held: the screen lets go of what was sent (RetroKeys), and nothing comes back by itself */
    private static void letGo() {
        RetroKeys held = new RetroKeys();
        List<String> core = new ArrayList<>();
        N64Pad.Out out = new N64Pad.Out() {
            @Override public void key(boolean down, int key) { held.sent(down, key); core.add((down ? "+" : "-") + key); }
            @Override public void c(float x, float y) { held.axesSent(); core.add("c" + x + "," + y); }
        };
        N64Pad p = new N64Pad(map(N64PadMap.C_UP, "BUTTON_Y", N64PadMap.Z, "BUTTON_L1"), out);
        p.key(KL1, true);
        p.key(KY, true);
        held.letGo(k -> core.add("-" + k));
        p.clear();
        is(true, held.axesLetGo());   // a C button held by a key alone: the stick goes to rest too
        is("[+104, c0.0,-1.0, -104]", core);
        core.clear();
        p.key(KL1, false);   // let go behind the menu
        p.key(KY, false);
        N64Pad next = new N64Pad(map(N64PadMap.Z, "BUTTON_R1"), out);
        next.key(KL1, false);
        is("[]", core);
        next.key(KR1, true);
        is("[+104]", core);
    }

    /** "Press the button you want" takes what was pressed when it is let go: a key, an Xbox trigger, the hat; a button held since before does not count */
    private static void capture() {
        List<String> got = new ArrayList<>();
        N64Pad.Held h = new N64Pad.Held((s, down) -> { if (!down) got.add(PadMap.SOURCES[s]); });
        h.key(src("BUTTON_A"), false);
        h.axes(0.9f, 0, 0, 0);
        is("[]", got);
        h.axes(0, 0, 0, 0);
        h.axes(0, 0, 1, 0);
        h.axes(0, 0, 0, 0);
        h.key(src("BUTTON_L2"), true);
        h.key(src("BUTTON_L2"), false);
        is("[BUTTON_L2, DPAD_RIGHT, BUTTON_L2]", got);
    }
}
