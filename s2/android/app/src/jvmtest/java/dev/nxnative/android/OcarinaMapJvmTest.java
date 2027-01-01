package dev.nxnative.android;

import java.util.List;

/** OcarinaMap: what the host says of the player and an area, places on a picture, a dungeon's floors, the pictures asked for (plain main, as the other JvmTests) */
public final class OcarinaMapJvmTest {
    static int fails;
    static void check(boolean ok, String what) { if (!ok) { fails++; System.out.println("FAIL " + what); } }
    static boolean near(float a, float b) { return Math.abs(a - b) < .001f; }

    public static void main(String[] args) {
        // where the player is
        check(OcarinaMap.live(null) == null && OcarinaMap.live("") == null && OcarinaMap.live("a b") == null && OcarinaMap.live("A 1 x 0 0 1 0") == null, "no answer or a broken one");
        OcarinaMap.Live l = OcarinaMap.live("Graveyard_Adult 1 10.5 -2 30 1 1.5708");
        check(l != null && l.area.equals("Graveyard_Adult") && l.placed && l.turned && near(l.x, 10.5f) && near(l.y, -2) && near(l.z, 30), "a place");
        check(OcarinaMap.live("other").other && OcarinaMap.live("none").area.isEmpty() && !OcarinaMap.live("none").other, "another version, and no save");
        check(l.same(OcarinaMap.live("Graveyard_Adult 1 10.51 -2 30 1 1.5708")) && !l.same(OcarinaMap.live("Graveyard_Adult 1 11 -2 30 1 1.5708")) && !l.same(null), "the same place");
        // an arrow that points up: down the map, right, up
        check(near(OcarinaMap.turn(0), 180) && near(OcarinaMap.turn((float) Math.PI / 2), 90) && near(OcarinaMap.turn((float) Math.PI), 0), "the arrow's turn");

        // an area outdoors
        OcarinaMap.Area a = OcarinaMap.area("MAP Graveyard_Adult 10 -20 200 0 0 0\nP S 10 0 -20 -1 1\nP S 110 0 -20 -1 0\nP H 10 0 30 -1 -1\n");
        check(a != null && near(a.u(10), .5f) && near(a.u(110), 1) && near(a.v(-20, 1), .5f) && near(a.v(30, .5f), 1), "places on the picture");
        check(a.floor(l) == -1 && a.floorName(-1).isEmpty(), "no floors outdoors");
        check(a.count('S')[0] == 1 && a.count('S')[1] == 2 && a.count('S')[2] == 0 && a.count('H')[2] == 1 && a.count('T')[1] == 0 && !a.done(), "what the player has");
        check(OcarinaMap.area("MAP A 0 0 1 0 0 0\nP S 0 0 0 -1 1\n").done() && !OcarinaMap.area("MAP A 0 0 1 0 0 0\n").done(), "all found");
        List<String> f = OcarinaMap.pictures(a, -1);
        check(f.size() == 3 && f.get(0).equals("UI/CustomTex/Map/Field/Graveyard_Adult_00.bntx.zs") && f.get(1).endsWith("Graveyard_Adult_Child_00.bntx.zs"), "the picture outdoors " + f);
        check(OcarinaMap.area(null) == null && OcarinaMap.area("") == null && OcarinaMap.area("MAP A 0 x 1 0 0 0\n") == null && OcarinaMap.area("MAP A\n") == null, "no area, or a broken one");

        // a dungeon: B1, 1F (the way in), 2F
        a = OcarinaMap.area("MAP Cave 0 0 50 1 1 3\nFL -10\nFL 0\nFL 12\nP T 1 -9 1 0 0\n");
        check(a.floorName(0).equals("B1") && a.floorName(1).equals("1F") && a.floorName(2).equals("2F"), "the floors' names");
        String[] at = {"-30", "-10.2", "-1", "-0.3", "5", "11.6", "40"}; int[] on = {0, 0, 0, 1, 1, 2, 2};
        for (int i = 0; i < at.length; i++) check(a.floor(OcarinaMap.live("Cave 1 0 " + at[i] + " 0 0 0")) == on[i], "the floor at " + at[i]);
        check(a.floor(OcarinaMap.live("Cave 0 0 0 0 0 0")) == 1 && a.floor(null) == 1, "no place: the way in");
        f = OcarinaMap.pictures(a, 0);
        check(f.size() == 20 && f.get(0).equals("UI/CustomTex/Map/Dungeon/Cave_B1_Main.bntx.zs") && f.get(1).endsWith("Cave_B1_State00_Main.bntx.zs") && f.get(5).endsWith("Cave_B1_Lv1_Main.bntx.zs"), "a floor's pictures " + f);

        check(OcarinaMap.title("Graveyard/Graveyard_Adult").equals("Graveyard") && OcarinaMap.title("HountedWasteland_Child").equals("Haunted Wasteland") && OcarinaMap.title("InsideTheDekuTree").equals("Inside the Deku Tree")
                && OcarinaMap.title("BottomOfTheWell").equals("Bottom of the Well"), "the names to read");
        if (fails > 0) System.exit(1);
        System.out.println("OcarinaMapJvmTest ok");
    }
}
