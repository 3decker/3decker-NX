package dev.nxnative.android;

import java.util.HashMap;
import java.util.Map;

/** 3DECKER-NX: PicturePreset: what each pick changes, and Off puts back exactly what was there. Run by dm/tools/tests/test_android_picture_preset.py */
public final class PicturePresetJvmTest {
    private static int n;
    private static void eq(Object want, Object got) { n++; if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("want " + want + ", got " + got); }

    private static final int[] PLAIN = {0, 0, 100, 0, 0, 0};

    /** The phone's file for one game, and a tap as PicturePresetUi.pick does it */
    private static final class Game {
        final Map<String, String> own = new HashMap<>();
        String kept;
        boolean scales = true, touches = true;
        int scaleDefault = 4;

        PicturePreset.Now now() {
            int[] fx = PLAIN.clone();
            if (own.containsKey("picture_fx")) { String[] p = own.get("picture_fx").split(","); for (int i = 0; i < 6; i++) fx[i] = Integer.parseInt(p[i]); }
            return new PicturePreset.Now(Integer.parseInt(own.getOrDefault("res_scale", "" + scaleDefault)), fx, Integer.parseInt(own.getOrDefault("distant_tex", "0")), scales, touches);
        }
        void write(Map<String, String> v) { for (Map.Entry<String, String> e : v.entrySet()) if (e.getValue() == null) own.remove(e.getKey()); else own.put(e.getKey(), e.getValue()); }
        void tap(int pick) {
            write(PicturePreset.back(kept, own));
            kept = null;
            if (pick == PicturePreset.OFF) return;
            Map<String, String> v = PicturePreset.values(pick, now());
            kept = PicturePreset.kept(pick, own, v);
            write(v);
            eq(pick, PicturePreset.pick(kept));
        }
        Game with(String k, String v) { own.put(k, v); return this; }
    }

    public static void main(String[] a) {
        // what each writes in a game nobody touched
        Game g = new Game();
        g.tap(PicturePreset.CRISP);
        eq("70,0,100,0,0,0", g.own.get("picture_fx")); eq("1", g.own.get("distant_tex")); eq(null, g.own.get("res_scale"));
        g.tap(PicturePreset.PRETTY);   // from one pick to the next: not on top of it
        eq("0,0,100,0,0,1", g.own.get("picture_fx")); eq("2", g.own.get("distant_tex")); eq("5", g.own.get("res_scale"));
        g.tap(PicturePreset.FAST);
        eq("{res_scale=3}", g.own);
        g.tap(PicturePreset.OFF);
        eq("{}", g.own); eq(null, g.kept);

        // Off after any row of picks: exactly the player's own, present or absent
        for (Game p : new Game[] {new Game(), new Game().with("res_scale", "8"), new Game().with("res_scale", "4"), new Game().with("picture_fx", "40,35,112,2,1,0").with("distant_tex", "4"),
                new Game().with("distant_tex", "0").with("res_scale", "2").with("picture_fx", "0,0,100,0,0,0")}) {
            String before = new java.util.TreeMap<>(p.own).toString();
            for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) { p.tap(i); p.tap(j); p.tap(j); p.tap(0); eq(before, new java.util.TreeMap<>(p.own)); }
        }

        // colors, dark areas and the help for color blindness stay in every pick; what is already better stays
        Game b = new Game().with("picture_fx", "100,35,112,2,1,1").with("res_scale", "8").with("distant_tex", "3");
        b.tap(PicturePreset.PRETTY);
        eq("picture_fx=100,35,112,2,1,1 8 3", "picture_fx=" + b.own.get("picture_fx") + " " + b.own.get("res_scale") + " " + b.own.get("distant_tex"));
        b.tap(PicturePreset.FAST);
        eq("0,35,112,2,0,0", b.own.get("picture_fx")); eq("3", b.own.get("res_scale")); eq("0", b.own.get("distant_tex"));

        // a phone whose games start at 0.75x: Fast goes one step lower, and at 0.5x there is no lower one
        Game low = new Game(); low.scaleDefault = 3; low.tap(PicturePreset.FAST); eq("2", low.own.get("res_scale"));
        low = new Game(); low.scaleDefault = 2; low.tap(PicturePreset.FAST); eq("{}", low.own); eq(PicturePreset.FAST, PicturePreset.pick(low.kept)); low.tap(0); eq("{}", low.own);

        // changed by hand after a pick: the player's, Off and another pick leave it
        Game h = new Game();
        h.tap(PicturePreset.PRETTY);
        eq(false, PicturePreset.touched(h.kept, h.own));
        h.own.put("res_scale", "6");
        eq(true, PicturePreset.touched(h.kept, h.own));
        h.tap(PicturePreset.OFF);
        eq("{res_scale=6}", h.own);
        h.tap(PicturePreset.PRETTY); h.own.remove("res_scale"); h.own.remove("picture_fx"); h.tap(0); eq("{}", h.own);   // set back to Default by hand, or Reset to defaults

        // a game the scale or the touch-ups do nothing in: nothing written for them, and a pick that could do nothing is not offered
        Game s = new Game(); s.scales = false;
        eq("true true false", PicturePreset.works(1, s.now()) + " " + PicturePreset.works(2, s.now()) + " " + PicturePreset.works(3, s.now()));
        s.tap(PicturePreset.PRETTY); eq(null, s.own.get("res_scale"));
        Game v = new Game(); v.scales = v.touches = false;
        for (int i = 1; i < 4; i++) { eq(false, PicturePreset.works(i, v.now())); eq("{}", PicturePreset.values(i, v.now())); }
        eq(true, PicturePreset.works(0, v.now()));

        // a kept line nobody can read changes nothing
        for (String x : new String[] {null, "", "x", "off\nres_scale - 5", "pretty\nres_scale", "pretty\n\n"}) eq("{}", PicturePreset.back(x, new HashMap<>(java.util.Collections.singletonMap("res_scale", "5"))));
        System.out.println("ok " + n);
    }
}
