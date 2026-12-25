package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/** GameRequest (Request this game, the Not supported yet cards) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_game_request.py. */
public final class GameRequestJvmTest {
    public static void main(String[] args) {
        GameRequest.Entry e = new GameRequest.Entry("0100abcd00010000", null, "Some Game [0100ABCD00010800][v131072].nsp", "v131072", "/storage/emulated/0/Games/x.nsp", 5, false);
        System.out.println("entry\t" + e.titleId + "|" + e.console + "|" + e.shown());
        System.out.println("console2\t" + new GameRequest.Entry("0400ABCD00010000", "Switch 1", "x", "", "", 0, false).console);
        System.out.println("body\t" + GameRequest.sendBody(e, "1.6.4", "Phone X1", "Adreno (TM) 750"));
        String id = "0123456789ABCDEF0123456789ABCDEF";
        GameRequest.Entry b = new GameRequest.Entry("0100ABCD00010000", null, "Some Game", "v0", "", 5, false).withBuild(id + "0000000000000000");
        System.out.println("buildbody\t" + GameRequest.sendBody(b, "1.8.1", "P", "G"));
        System.out.println("buildstore\t" + GameRequest.format(List.of(b)).replace("\t", "|").replace("\n", "~") + " " + GameRequest.parse(GameRequest.format(List.of(b))).get(0).build);
        System.out.println("buildkey\t" + GameRequest.buildOfKey("0100ABCD00010000:0:" + id) + "|" + GameRequest.buildOfKey(null) + "|" + GameRequest.cleanBuild("/storage/x") + "|" + GameRequest.cleanBuild("0".repeat(32)));
        System.out.println("clean\t" + GameRequest.cleanName("Game_Name {US} [v0]  - .xci") + "|" + GameRequest.cleanName(null) + "|" + GameRequest.cleanVersion("1.2.0\"<x>"));
        System.out.println("id\t" + GameRequest.validId("0100ABCD00010000") + " " + GameRequest.validId("0400abcd00010000") + " " + GameRequest.validId("0500ABCD00010000") + " " + GameRequest.validId(null));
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
