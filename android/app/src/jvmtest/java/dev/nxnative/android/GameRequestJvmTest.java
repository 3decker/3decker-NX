package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/** GameRequest (Request this game, the Not supported yet cards) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_game_request.py. */
public final class GameRequestJvmTest {
    public static void main(String[] args) throws java.io.IOException {
        GameRequest.Entry e = new GameRequest.Entry("0100abcd00010000", null, "Some Game [0100ABCD00010800][v131072].nsp", "v131072", "/storage/emulated/0/Games/x.nsp", 5, false);
        System.out.println("entry\t" + e.titleId + "|" + e.console + "|" + e.shown());
        System.out.println("console2\t" + new GameRequest.Entry("0400ABCD00010000", "Switch 1", "x", "", "", 0, false).console);
        System.out.println("body\t" + GameRequest.sendBody(e, "1.6.4", "Phone X1", "Adreno (TM) 750"));
        System.out.println("clean\t" + GameRequest.cleanName("Game_Name {US} [v0]  - .xci") + "|" + GameRequest.cleanName(null) + "|" + GameRequest.cleanVersion("1.2.0\"<x>"));
        // file names that name a web site (made up): the lines of the file args[0] names (Windows loses an argument's letters), each one cleaned as a request's name, then as a report's
        for (String a : java.nio.file.Files.readAllLines(java.nio.file.Paths.get(args[0]))) System.out.println("site" + a + "\t" + GameRequest.cleanName(a) + "|" + Feedback.siteTags(a));
        GameRequest.Entry bad = new GameRequest.Entry("0100ABCD00010800", null, "0100ABCD [example.com] Gme.nsp", "", "", 0, false);
        System.out.println("named\t" + bad.named("Real Game").shown() + "|" + bad.named("Real Game").part + "|" + bad.named("").shown() + "|" + bad.named(null).shown() + "|" + bad.named("0100ABCD00010000").shown());
        System.out.println("sitetitle\t" + Feedback.title(Feedback.Kind.CRASH, "Some Game - Example.COM", "GPU", null, 0) + "|" + Feedback.report(Feedback.Kind.CRASH, 0, java.util.Map.of("game", "example.com Some Game (0100ABCD00010000)")).replace("\n", "~"));
        System.out.println("id\t" + GameRequest.validId("0100ABCD00010000") + " " + GameRequest.validId("0400abcd00010000") + " " + GameRequest.validId("0500ABCD00010000") + " " + GameRequest.validId(null));
        // an update's, an add-on's, a program's, a game's own and a Switch 2 update's title ID; then what is not a title ID
        System.out.println("base\t" + GameRequest.baseId("0100ed400eec2800") + " " + GameRequest.baseId("0100152000023001") + " " + GameRequest.baseId("0100ABCD00010001") + " " + GameRequest.baseId("0100ABCD00010000")
                + " " + GameRequest.baseId("0400ABCD00010800") + " " + GameRequest.baseId("not an id") + " " + GameRequest.baseId(null));
        GameRequest.Entry update = new GameRequest.Entry("0100ED400EEC2800", "Switch 1", "0100ED400EEC2800", "", "", 0, false);
        System.out.println("update\t" + update.titleId + " " + update.part + " " + e.part + " " + GameRequest.sendBody(update, "2.0.2", "Phone", "GPU").contains("\"title_id\":\"0100ED400EEC2000\""));
        java.util.Set<String> none = java.util.Set.of(), one = java.util.Set.of("0100ABCD00010000"), two = java.util.Set.of("0400ABCD00010000");
        GameRequest.Entry g2 = new GameRequest.Entry("0400ABCD00010000", "Switch 2", "x", "", "", 0, false);
        // on no list; tried on the Switch 2 side; the same once its profile is here; on the Switch 1 list, and on both; a Switch 2 game on its list
        System.out.println("place\t" + GameRequest.place(e, none, none, false) + " " + GameRequest.place(e, none, one, false) + " " + GameRequest.place(e, none, one, true) + " "
                + GameRequest.place(e, one, none, true) + " " + GameRequest.place(e, one, one, true) + " " + GameRequest.place(g2, none, two, false)
                + " " + new GameRequest.Entry("0100ABCD00010000", "Switch 2", "x", "", "", 0, false).console);
        System.out.println("converted\t" + GameRequest.converted("01001cd475d56000") + " " + GameRequest.converted("01001CE75E3C2000") + " " + GameRequest.converted("0100ABCD00010000") + " " + GameRequest.converted(null));
        System.out.println("count\t" + GameRequest.count("{\"id\":\"x\",\"count\":12}") + " " + GameRequest.count("{\"error\":\"x\"}") + " " + GameRequest.count(null));
        List<GameRequest.Entry> list = new ArrayList<>();
        list = GameRequest.put(list, e);
        GameRequest.Entry tabbed = new GameRequest.Entry("0400ABCD00020000", "Switch 2", "A\tB\nC", "", "content://x/y", 9, true);
        list = GameRequest.put(list, tabbed);
        list = GameRequest.put(list, new GameRequest.Entry("0100ABCD00010000", "Switch 1", "Some Game", "v196608", "/other.nsp", 11, false));
        String text = GameRequest.format(list);
        System.out.println("format\t" + text.replace("\t", "|").replace("\n", "~"));
        List<GameRequest.Entry> back = GameRequest.parse(text + "garbage line\n0100\tbad\n");
        System.out.println("parse\t" + back.size() + " " + back.get(0).version + " " + back.get(0).file + " " + back.get(1).requested + " " + back.get(1).name);
        System.out.println("without\t" + GameRequest.without(back, "0100abcd00010000").size());
        System.out.println("url\t" + GameRequest.URL + " " + GameRequest.countUrl("0100abcd00010000"));
    }
}
