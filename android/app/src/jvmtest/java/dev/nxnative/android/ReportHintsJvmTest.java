package dev.nxnative.android;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 3DECKER-NX: ReportHints, run by dm/tools/tests/test_android_usability.py */
public final class ReportHintsJvmTest {
    private static void eq(Object want, Object got) { if (!java.util.Objects.equals(want, got)) throw new AssertionError("want " + want + ", got " + got); }

    public static void main(String[] a) {
        String r = Feedback.report(Feedback.Kind.GRAPHICS, 2, Map.of("game", "X (0100)"));
        Map<String, String> none = new LinkedHashMap<>(), two = new LinkedHashMap<>();
        eq(r, ReportHints.with(r, Feedback.Kind.GRAPHICS, none));   // nothing tapped: the report as before
        two.put("looks_wrong", ReportHints.LOOKS.answers[0]);
        two.put("slow_when", "not a graphics question");
        eq(r + "\nlooks_wrong: Black screen", ReportHints.with(r, Feedback.Kind.GRAPHICS, two));
        eq(true, r.startsWith("format: "));   // the server reads the first line
        eq(0, ReportHints.questions(Feedback.Kind.WORKS).size());
        eq("prepare_stopped", ReportHints.questions(Feedback.Kind.BUILD).get(0).key);   // a Prepare that stopped has its own question, not the game's
        eq("r\nprepare_stopped: The app closed by itself", ReportHints.with("r", Feedback.Kind.BUILD, java.util.Map.of("prepare_stopped", "The app closed by itself")));
        eq("r", ReportHints.with("r", Feedback.Kind.BUILD, java.util.Map.of()));   // Skip: the report as before
        eq("1.8.2", ReportHints.newer(Feedback.Kind.BUILD, "1.8.2"));
        eq(null, ReportHints.newer(Feedback.Kind.BUILD, null));
        eq(null, ReportHints.newer(Feedback.Kind.CRASH, "1.8.2"));
        for (Feedback.Kind k : Feedback.Kind.values()) for (ReportHints.Question q : ReportHints.questions(k)) {
            eq(true, q.key.matches("[a-z_]+"));
            eq(q.answers.length, q.chips.length);
            if (a.length > 0) for (String s : q.chips) System.out.println("text\t" + s);
            for (String s : q.answers) { eq(false, s.contains("\n")); eq(false, s.contains(": ")); }
        }
        if (a.length > 0) for (Feedback.Kind k : Feedback.Kind.values()) {
            for (String s : ReportHints.write(k)) System.out.println("text\t" + s);
            System.out.println("text\t" + k.words);
            String s = Feedback.report(k, k == Feedback.Kind.WORKS ? 4 : 0, Map.of("game", "Test Game (0100AAAAAAAAA000)", "app", "3decker-NX 2.1.8 standard", "gpu", "Adreno 750", "device", "Some Phone"));   // a problem has no stars
            Map<String, String> first = new LinkedHashMap<>();
            for (ReportHints.Question q : ReportHints.questions(k)) first.put(q.key, q.answers[0]);
            System.out.println("report\t" + k + "\t" + Feedback.title(k, "Test Game", null, null, k == Feedback.Kind.WORKS ? 4 : 0) + "\t" + ReportHints.with(s, k, first).replace("\n", "|"));
        }
        // #362: the picture fix recommended on and off by the player; not one that is only a suggestion the other way, nor one still following the advice
        String on = Recommend.onOff(true), off = Recommend.onOff(false);
        List<Recommend.State> st = List.of(
                new Recommend.State(Recommend.OPTION + "A", "Picture fix", off, true, on),
                new Recommend.State(Recommend.OPTION + "B", "Recommended off", on, true, off),
                new Recommend.State(Recommend.OPTION + "C", "Followed", on, false, on),
                new Recommend.State(Recommend.OPTION + "D", "No advice", off, true, null),
                new Recommend.State(Recommend.FPS_CAP, "Frame rate", "60", true, on));
        eq("Picture fix", ReportHints.names(ReportHints.off(st)));
        eq("", ReportHints.names(ReportHints.off(List.of())));
        eq(null, ReportHints.extras(0, false));
        eq("Play without cheats", ReportHints.extrasButton(5, false));
        eq("Play without mods", ReportHints.extrasButton(0, true));
        eq("Play without cheats or mods", ReportHints.extrasButton(1, true));
        System.out.println("ok");
    }
}
